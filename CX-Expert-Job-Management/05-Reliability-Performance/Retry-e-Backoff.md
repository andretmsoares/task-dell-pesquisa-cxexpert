---
title: Retry, Backoff, Timeouts e DLQ
type: research
category: reliability
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - reliability
  - retry
  - backoff
  - timeout
  - dlq
sources:
  - https://docs.celeryq.dev/en/stable/userguide/tasks.html
  - https://docs.celeryq.dev/en/stable/userguide/configuration.html
  - https://dramatiq.io/guide.html
  - https://dramatiq.io/cookbook.html
  - https://python-rq.org/docs/exceptions/
  - https://python-rq.org/docs/
  - https://docs.temporal.io/encyclopedia/retry-policies
  - https://docs.temporal.io/encyclopedia/detecting-activity-failures
  - https://www.prefect.io/docs/v3/concepts/flows
  - https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html
  - https://argo-workflows.readthedocs.io/en/latest/retries/
  - https://kubernetes.io/docs/concepts/workloads/controllers/job/
  - https://www.rabbitmq.com/docs/quorum-queues
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/job.md
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/tasks.rst
  - https://raw.githubusercontent.com/rq/rq/master/rq/defaults.py
  - https://raw.githubusercontent.com/Bogdanp/dramatiq/master/dramatiq/middleware/retries.py
---

# Retry, Backoff, Timeouts e DLQ

Relacionadas: [[Garantias-de-Execucao]], [[Idempotencia]], [[Recuperacao-de-Falhas]], [[Cenarios-de-Falha]], [[Metricas]], [[Matriz-Comparativa]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]].

Acesso a todas as fontes: 2026-11-17.

## 1. Conceitos

- **Retry**: reexecução após falha. Só é segura com [[Idempotencia]].
- **Backoff exponencial**: espera crescente (`base * 2^n`), com teto (`max`).
- **Jitter**: aleatoriedade na espera para evitar "thundering herd" (todos os retries sincronizados). [INFERENCIA/prática consolidada; a doc do Celery o confirma como motivação: "randomizes each backoff delay... so tasks don't all retry at once"].
- **Erro transitório vs permanente**: só transitórios (timeout de rede, 429/503, deadlock SQL 1205) devem ser re-tentados; permanentes (validação, 4xx) devem ir direto para falha/DLQ.
- **Timeout soft vs hard**: soft = sinaliza o código para limpar (exceção); hard = mata o processo/pod. Cancelar != timeout != pausar.
- **Poison message**: mensagem que sempre derruba o worker/ falha; sem limite, vira loop infinito. **DLQ** = destino final inspecionável.
- **Retry budget/circuit breaker**: limitar retries globais para não amplificar indisponibilidade de dependência (ex.: SQL Server fora). [INFERENCIA]

## 2. Políticas por ferramenta

| Ferramenta | Retry nativo | Backoff | Jitter | Timeout soft | Timeout hard | DLQ/poison | Classificação |
|---|---|---|---|---|---|---|---|
| [[Celery]] | `autoretry_for`, `max_retries=3`; `retry()` manual | `retry_backoff` (desligado por padrão; 1s dobrando), `retry_backoff_max=600s` | `retry_jitter` ligado por padrão | `task_soft_time_limit` (`SoftTimeLimitExceeded`) | `task_time_limit` (mata o processo filho) | Sem DLQ nativa; depende de DLX do RabbitMQ / delivery-limit do quorum (20) | Configurável |
| [[Dramatiq]] | middleware Retries, `max_retries=20` | `min_backoff=15s` a `max_backoff=7 dias` | (não verificado) | n/a | `time_limit` padrão 10 min, best-effort | DLQ nativa, 7 dias | Nativo |
| [[RQ]] | `Retry(max, interval)` desde 1.5.0 | lista de intervalos (`[10,30,60]`) = backoff manual; sem exponencial/jitter nativos | Não | n/a | `job_timeout` (interrompe e marca failed) | `FailedJobRegistry` (retenção `failure_ttl` padrão 1 ano) | Parcial |
| [[Temporal]] | RetryPolicy da Activity | coef. 2.0, intervalo inicial 1s, máx 100s | (não verificado) | Heartbeat Timeout, Schedule-To-Start (só alerta) | Start-To-Close, Schedule-To-Close | Sem DLQ; falha vira estado do workflow; Activity retenta por padrão **ilimitadamente** | Nativo |
| [[Prefect]] | `retries`, `retry_delay_seconds` no flow/task | lista/ `exponential_backoff` (não verificado nesta pesquisa) | `retry_jitter_factor` (nome citado, não verificado em doc) | n/a | `timeout_seconds` (não verificado) | Estado Failed/Crashed; sem DLQ | Nativo (detalhes não verificados) |
| [[Airflow]] | `retries`, `retry_delay` | `retry_exponential_backoff`, `max_retry_delay` | (não verificado) | n/a | `execution_timeout` (SIGTERM e depois SIGKILL após `killed_task_cleanup_time`) | Sem DLQ; task fica `failed` | Nativo |
| [[Argo-Workflows]] | `retryStrategy.limit`, `retryPolicy`, `expression` | `backoff` (duration/factor/maxDuration; campos não listados na doc consultada) | Não verificado | n/a | `activeDeadlineSeconds` (não verificado) | Sem DLQ | Nativo (detalhes não verificados) |
| [[Kubernetes-Jobs]] | `backoffLimit` (padrão 6) | exponencial 10s, 20s, 40s... teto **10 min** [corrigido na validação cruzada 2026-11-17; a doc oficial diz "capped at ten minutes" e [[Kubernetes-Jobs]] já trazia 10 min] | Não | n/a | `activeDeadlineSeconds` | Job `Failed`; `podFailurePolicy` | Nativo. Valores [verificado em 2026-11-17 na validação cruzada: kubernetes.io job.md] |

### Detalhes e fontes

- **Celery** (https://docs.celeryq.dev/en/stable/userguide/tasks.html) [OFICIAL]: `autoretry_for` vazio por padrão; `max_retries=3` (`None` = infinito); `retry_backoff` desligado; `retry_backoff_max=600`; `retry_jitter` ligado; `dont_autoretry_for` desde 5.3. Hard time limit mata o processo; "a time limit event will actually kill the process by force". `Reject(requeue=True)` pode gerar "infinite message loop".
- Armadilha Celery + quorum queue RabbitMQ 4: após 20 redeliveries a mensagem é descartada/dead-lettered; "a task that keeps crashing its worker can disappear" sem log. (https://docs.celeryq.dev/en/stable/userguide/configuration.html; https://www.rabbitmq.com/docs/quorum-queues) [OFICIAL]. Em RabbitMQ 4.3 o limite conta falhas de entrega reais, não nack-requeue simples [OFICIAL].
- Celery e `task_acks_on_failure_or_timeout` (padrão ligado, com `acks_late`): tarefa que falha ou estoura timeout é acked e **não** reenfileirada pelo broker. Retry deve ser por `retry()`/`autoretry_for`. [OFICIAL]
- **Dramatiq** (https://dramatiq.io/guide.html) [OFICIAL]: `retry_when` sobrepõe `max_retries`; `throws` evita retry; o guia menciona "up to about 30 days" de retries, inconsistência que a própria página não resolve. Prioridade só vale entre mensagens já consumidas em memória. Não retenta erros de conexão no startup do worker (sai com código 3), requer wrapper (cookbook).
- **RQ** (https://python-rq.org/docs/exceptions/, /docs/) [OFICIAL]: `Retry(max=3, interval=[10,30,60])`; intervalos exigem workers com `--with-scheduler`; sem intervalo, retry imediato (pior caso: martela a dependência). Sem confirmação se `Retry` cobre job abandonado.
- **Temporal** (https://docs.temporal.io/encyclopedia/retry-policies; /detecting-activity-failures) [OFICIAL]: defaults de Activity: 1s, coef. 2.0, máx 100s, tentativas ilimitadas; **workflows não têm retry por padrão**; Schedule-To-Start "never triggers a retry" e recomenda monitorar `temporal_activity_schedule_to_start_latency`; heartbeat com payload permite retomar progresso; cancelamento só é entregue na Activity via heartbeat.
- **Airflow** (https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html) [OFICIAL]: `execution_timeout` gera `AirflowTaskTimeout`; SLAs removidos no 3.0 (3.1 introduziu Deadline Alerts).
- **Argo** (https://argo-workflows.readthedocs.io/en/latest/retries/) [OFICIAL]: `retryPolicy` padrão OnFailure (ou Always se há `expression`); `expression` pode usar `lastRetry.exitCode/status/duration/message` (permite não retentar erro permanente, p.ex. exit code 2).
- **Kubernetes** [OFICIAL, verificado na validação cruzada 2026-11-17 em https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/job.md]: `backoffLimit` (padrão 6, backoff exponencial 10 s a 10 min), `activeDeadlineSeconds` (precede `backoffLimit`) e `podFailurePolicy` (`FailJob`, `Ignore`, `Count`, `FailIndex`; exige `restartPolicy: Never`).

## 3. Boas práticas (recomendações) [INFERENCIA]

1. Backoff exponencial **com jitter** e teto; limite de tentativas finito (ex.: 5) para análises que chamam LLM (custo).
2. Classificar exceções: `TransientError` (retry), `PermanentError` (sem retry, direto a DLQ/estado `failed`). SQL Server: tratar deadlock (1205) e timeouts como transitórios.
3. Timeout em **duas camadas**: soft < hard; timeout de cada chamada de I/O (httpx/pyodbc) menor que o timeout do job. Timeout do job < visibility timeout/ack timeout do broker (Celery+Redis: 1h por padrão; ETA acima disso reentrega).
4. Heartbeat para jobs longos (Temporal heartbeat; lease em tabela, ver [[Recuperacao-de-Falhas]]).
5. DLQ com alerta e ferramenta de reprocessamento controlado (ver [[Idempotencia]]).
6. Evitar retry em múltiplas camadas multiplicando tentativas (app retry x Celery retry x K8s `backoffLimit` = 3x3x6).
7. Não retentar além do "prazo de utilidade" do resultado (análise de fim de dia obsoleta).

## 4. Métricas associadas

Taxa de retry, tentativas por job, tempo em backoff, tamanho da DLQ, idade da mensagem mais antiga na DLQ: ver [[Metricas]].

Validação cruzada 2026-11-17: CORRIGIDO o teto de backoff do Job (6 min para 10 min). Confirmados: Celery `retry_backoff` (1, 2, 4, 8 s...), `retry_backoff_max` 600 s e jitter padrão; Dramatiq `max_retries=20`, `min_backoff` 15 s, `max_backoff` 7 dias (código-fonte); RQ `failure_ttl` padrão 31536000 s (1 ano) e `Retry(max, interval)`; Argo `backoff` aceita duration, factor, maxDuration e cap (examples/retry-backoff.yaml). Ver [[Validacao-Cruzada]].
