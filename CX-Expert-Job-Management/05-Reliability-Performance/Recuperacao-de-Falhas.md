---
title: Recuperação de Falhas e Jobs Presos
type: research
category: reliability
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - reliability
  - recovery
  - heartbeat
  - reaper
sources:
  - https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html
  - https://docs.celeryq.dev/en/stable/userguide/configuration.html
  - https://www.rabbitmq.com/docs/confirms
  - https://python-rq.org/docs/workers/
  - https://python-rq.org/docs/exceptions/
  - https://docs.temporal.io/encyclopedia/event-history
  - https://docs.temporal.io/encyclopedia/detecting-activity-failures
  - https://www.prefect.io/docs/v3/advanced/detect-zombie-flows
  - https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html
  - https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/scheduler.html
  - https://argo-workflows.readthedocs.io/en/latest/cron-workflows/
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
---

# Recuperação de Falhas e Jobs Presos em "running"

Relacionadas: [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Cenarios-de-Falha]], [[Metricas]], [[Matriz-Comparativa]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]].

Acesso às fontes: 2026-11-17.

## 1. O problema do "job preso"

Um job em `running` cujo worker morreu é indistinguível, para quem só olha o estado, de um job lento. Sem **detecção de liveness** (heartbeat/lease/ack timeout) ele fica preso para sempre. Hoje, no scheduler dentro do processo FastAPI, esse é exatamente o risco (restart de pod perde a fila em memória e deixa estados órfãos) [contexto: Instruções originais, seção 2].

Mecanismos genéricos:
- **Ack/redelivery do broker**: a conexão cai -> broker reenfileira o que não foi acked (RabbitMQ: "any delivery that was not acked is automatically requeued" ao fechar o canal; detecção "takes a period of time", depende de heartbeats) [OFICIAL, https://www.rabbitmq.com/docs/confirms].
- **Visibility timeout** (Redis/SQS): a mensagem volta à fila após N segundos sem ack [OFICIAL Celery+Redis: padrão 1h].
- **Heartbeat + timeout** (Temporal, Airflow, Prefect).
- **Lease em tabela + reaper** (implementação própria no SQL Server).
- **Reconciliação do controller** (Kubernetes, Argo).

## 2. Recuperação por ferramenta

| Ferramenta | Como detecta | Como recupera | Latência típica de recuperação | Intervenção manual | Classificação |
|---|---|---|---|---|---|
| [[Celery]] + RabbitMQ | Conexão do consumidor cai (TCP/heartbeat AMQP) | Reenfileira se `acks_late`; se processo filho morreu (OOM) o worker dá ack a menos que `task_reject_on_worker_lost` | Depende do heartbeat AMQP e do shutdown | Tasks perdidas sem acks_late; tarefa "veneno" some após 20 redeliveries | Configurável |
| [[Celery]] + Redis | Visibility timeout (1h padrão) | Reentrega após o timeout | Até 1h por padrão (configurável; ETA acima do valor reentrega) | Ajustar timeout; desligamento cold pode atrasar | Configurável |
| [[Dramatiq]] | Mensagem não acked (ack só ao fim) | Reentrega pelo broker; retries/DLQ | Depende do broker (não medido) | DLQ requer inspeção | Nativo (broker-dependente) |
| [[RQ]] | `last_heartbeat` do worker; registries | Jobs abandonados vão para `FailedJobRegistry`; requeue manual/`Retry` | `maintenance_interval` padrão 600s (tarefas não detalhadas) | Sim: requeue de failed | Parcial |
| [[Temporal]] | Start-To-Close/Heartbeat Timeout (o servidor não detecta crash diretamente) | Nova tentativa da Activity em outro worker; workflow retomado por replay | Igual ao timeout configurado (ex.: heartbeat 10s) | Raramente | Nativo |
| [[Prefect]] | Heartbeat -> automation marca `Crashed` (Cloud: 9 min padrão; versão >=3.6.22 heartbeat 180s) | Marca como Crashed; reexecução requer automation/retry configurado | >= 3x frequência do heartbeat | Sim em self-hosted (criar automação) | Configurável |
| [[Airflow]] | Task instance heartbeat timeout; "zombie tasks" | Marca falha ou retry; scheduler HA adota tarefas órfãs (`orphaned_tasks_check_interval`, `scheduler_health_check_threshold`) | Configurável | Pouca | Nativo |
| [[Kubernetes-Jobs]] | kubelet/controller: Pod falho | Job cria novo Pod (`backoffLimit`) | Segundos + backoff | Não | Nativo |
| [[Argo-Workflows]] | Controller observa Pod/nó | `retryStrategy`; CronWorkflow retoma 1 instância perdida se dentro de `startingDeadlineSeconds` | Segundos | Pouca | Nativo |

Detalhes verificados:
- Temporal [OFICIAL]: "The Temporal Server can't directly detect a Worker crash or lost connection"; use Start-To-Close e Heartbeat; Schedule-To-Start detecta frota de workers subdimensionada. Heartbeat com payload permite retomar do progresso. Se um worker de workflow cai, outro reconstrói o estado pelo Event History.
- Prefect [OFICIAL]: runs que perdem a infra ficam "zombie"; detecção por heartbeat e automation; janela `within` >= 3x frequência; custom state names podem causar falso positivo.
- Airflow [OFICIAL]: HA de scheduler usa row-level locking no banco; *SQL Server não testado* para multi-scheduler; PostgreSQL 12+/MySQL 8+ suportados.
- Argo [OFICIAL]: se o controller cai, `startingDeadlineSeconds` permite executar uma instância perdida (somente 1, independente de quantas foram perdidas).
- K8s CronJob [OFICIAL]: >100 schedules perdidos => só o mais recente roda.
- RQ [OFICIAL parcial]: a doc consultada não explica como jobs de worker morto saem de `StartedJobRegistry`; `AbandonedJobError` existe. **Não verificado** o tempo de detecção.

## 3. Padrão de implementação própria: lease + heartbeat + reaper no SQL Server [INFERENCIA]

Aplicável se o escolhido for Celery/Dramatiq/RQ (ou K8s Jobs) e se quiser **estado de negócio no SQL Server** consistente com o estado da fila.

Colunas: `status`, `locked_by`, `lease_until`, `heartbeat_at`, `attempt`, `max_attempts` (ver [[Idempotencia]]).

- **Heartbeat**: thread no worker estende `lease_until = now + 2*intervalo` a cada N segundos.
- **Reaper/sweeper** (CronJob ou beat com lock único):
```sql
UPDATE job
SET status = CASE WHEN attempt >= max_attempts THEN 'failed' ELSE 'queued' END,
    locked_by = NULL
WHERE status = 'running' AND lease_until < SYSUTCDATETIME();
```
- Reenfileirar também na fila/broker (ou fazer o worker puxar da tabela, padrão "DB como fonte da verdade", ver [[Idempotencia]] 3.5).
- **Fencing por `attempt`** para neutralizar o worker zumbi.
- **Reconciliação ao subir**: a API/worker no startup varre jobs `running` cujo `locked_by` não existe mais.
- Alertas: `count(running AND lease_until < now - X)`.

Cuidados: relógio (usar `SYSUTCDATETIME()` do banco, não dos pods); lease menor que o tempo de GC/pausa; reaper idempotente e com lock único.

## 4. Recuperação em rollouts do Kubernetes

[INFERENCIA]: configurar `terminationGracePeriodSeconds` >= tempo máximo de um job ou reduzir o job a etapas curtas; tratar SIGTERM (Celery `worker_soft_shutdown_timeout`, RQ warm shutdown, Dramatiq e Temporal fecham graciosamente); `preStop` para parar de consumir. Celery+Redis: desligamento cold deixa mensagens não-acked até o visibility timeout (https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html) [OFICIAL]. Ver cenário 11 em [[Cenarios-de-Falha]].

## 5. Métricas de recuperação

MTTR de job (kill -> reexecução iniciada), jobs órfãos > X min, taxa de recuperação automática vs manual: ver [[Metricas]] e [[Plano-de-Benchmark]].

## 6. Lacunas

Tempos reais de detecção/recuperação não são publicados de forma comparável para nenhuma ferramenta; ver [[Benchmarks]]. [DELL-NAO-CONFIRMADO] Quais componentes (Redis/RabbitMQ/PostgreSQL) estão disponíveis no DDC/KOB.

Validação cruzada 2026-11-17: confirmados K8s CronJob (>100 perdidos, apenas o mais recente), Argo (`startingDeadlineSeconds`, uma instância), Airflow (SQL Server sem teste de HA) e Temporal (servidor não detecta crash; heartbeat/Start-To-Close). Detecção de worker morto do RQ permanece não verificada. Ver [[Validacao-Cruzada]].
