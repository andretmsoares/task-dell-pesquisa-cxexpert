---
title: Garantias de Execução (entrega, execução e efeito único)
type: research
category: reliability
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - reliability
  - at-least-once
  - exactly-once
  - acks-late
sources:
  - https://docs.celeryq.dev/en/stable/userguide/tasks.html
  - https://docs.celeryq.dev/en/stable/userguide/configuration.html
  - https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html
  - https://www.rabbitmq.com/docs/quorum-queues
  - https://www.rabbitmq.com/docs/confirms
  - https://dramatiq.io/guide.html
  - https://dramatiq.io/motivation.html
  - https://docs.temporal.io/encyclopedia/event-history
  - https://docs.temporal.io/activity-definition
  - https://docs.temporal.io/encyclopedia/detecting-activity-failures
  - https://python-rq.org/docs/workers/
  - https://python-rq.org/docs/exceptions/
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
  - https://kubernetes.io/docs/concepts/workloads/controllers/job/
  - https://www.prefect.io/docs/v3/advanced/detect-zombie-flows
  - https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/job.md
  - https://raw.githubusercontent.com/celery/kombu/main/kombu/transport/pyamqp.py
  - https://raw.githubusercontent.com/Bogdanp/dramatiq/master/dramatiq/brokers/redis.py
  - https://raw.githubusercontent.com/apache/airflow/main/airflow-core/docs/administration-and-deployment/scheduler.rst
---

# Garantias de Execução

Pasta 05-Reliability-Performance. Relacionadas: [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Cenarios-de-Falha]], [[Metricas]], [[Matriz-Comparativa]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]]. Ferramentas: [[Celery]], [[Dramatiq]], [[RQ]], [[Temporal]], [[Prefect]], [[Airflow]], [[Argo-Workflows]], [[Kubernetes-Jobs]].

Todas as consultas desta nota foram feitas em 2026-11-17. Rótulos de evidência conforme [[Padrao-de-Documentacao]].

## 1. Três garantias que NÃO são a mesma coisa

| Camada | Pergunta | Quem responde |
|---|---|---|
| **Entrega da mensagem** | A mensagem que representa o job chegou ao broker/banco e vai chegar a algum consumidor? | Broker/store (RabbitMQ, Redis, tabela SQL, event history) |
| **Execução da tarefa** | O código do job rodou (e quantas vezes)? Foi reexecutado após crash? | Runtime do worker + política de ack + mecanismo de recuperação |
| **Efeito único no negócio** | O resultado visível no CX Expert (linha de análise gravada, e-mail enviado, ticket atualizado) aconteceu exatamente uma vez? | **A aplicação**: idempotência, dedupe, transações. Nenhuma ferramenta garante isso sozinha para efeitos externos |

Semânticas clássicas:
- **At-most-once**: no máximo uma execução; pode perder. Ocorre quando o ack é dado *antes* de executar (padrão do Celery).
- **At-least-once**: ao menos uma execução; pode duplicar. Ocorre quando o ack é dado *depois* de executar, ou quando o estado só é considerado concluído após persistência confirmada.
- **Exactly-once**: na prática, "at-least-once + efeito idempotente" ("effectively-once"). [INFERENCIA] Nenhuma fonte oficial consultada promete exactly-once de execução para código arbitrário com efeitos externos; a documentação do Temporal diz explicitamente que uma Activity "may be executed multiple times and may even partially complete more than once" (ver abaixo).

## 2. O que cada ferramenta realmente garante

Classificação do padrão: Nativo / Configurável / Implementação adicional / Parcial / Não suportado.

### Celery ([[Celery]])

- **Padrão = at-most-once por execução** (ack antes de executar). [OFICIAL] "By default, the message is acknowledged just before execution, so a task that has already started is never run again." (https://docs.celeryq.dev/en/stable/userguide/tasks.html, acesso 2026-11-17). Se o worker morrer no meio, o job é perdido (do ponto de vista do broker).
- **at-least-once = Configurável** com `task_acks_late=True`. [OFICIAL] "the task may be executed multiple times should the worker crash in the middle of execution" e "Make sure your tasks are idempotent".
- Pegadinha 1: mesmo com `acks_late`, se o processo filho for morto por `sys.exit()`/sinal (ex.: OOMKill), o worker **dá ack**; para reenfileirar é preciso `task_reject_on_worker_lost=True`, que "can cause message loops" (https://docs.celeryq.dev/en/stable/userguide/configuration.html). [OFICIAL] Nota: a página cita também `task_retry_on_worker_lost` (5.7) com precedência.
- Pegadinha 2: no RabbitMQ 4.0+, quorum queues descartam ou fazem dead-letter após **20 redeliveries por padrão**; o Celery adverte que uma task que derruba o worker repetidamente "can disappear this way, and the worker won't log the drop". [OFICIAL] (mesma página de configuração).
- Pegadinha 3 (Redis): o `visibility_timeout` padrão é **1 hora**; tasks com ETA/countdown/retry que excedam esse tempo são **reentregues e podem executar de novo**, potencialmente em loop. [OFICIAL] (https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html). Redis com RDB padrão pode perder mensagens publicadas desde o último snapshot; AOF `everysec` limita a ~1s. Evicção de chaves sob pressão de memória também pode quebrar o broker. Desligamento "cold" pode deixar mensagens não-acked esperando até o fim do visibility timeout.
- **Entrega**: depende do broker. RabbitMQ com quorum queue + publisher confirms + filas/mensagens duráveis = entrega confirmada após replicação por quórum [OFICIAL, RabbitMQ]. Importante: o Celery por padrão **não** usa publisher confirms [OFICIAL, validação cruzada 2026-11-17: a doc do kombu (pyamqp.py) diz que `confirm_publish=True` em `transport_options` "enables" publisher confirms, ou seja, é opt-in; a doc do Celery recomenda ativá-lo com quorum queues].
- **Efeito único**: Implementação adicional (ver [[Idempotencia]]).

### Dramatiq ([[Dramatiq]])

- Doc oficial de motivação (atualizada pela última vez em 2019, segundo a própria página) lista "Reliable delivery: Yes" e diz que "tasks are only ever acked when they're done processing" (https://dramatiq.io/motivation.html). Ou seja, **at-least-once por padrão, sem opção de ack antecipado**. A página não usa o termo "at-least-once"; é inferência. [OFICIAL + INFERENCIA]
- O guia diz: "Dramatiq assumes all actors are idempotent" (https://dramatiq.io/guide.html). [OFICIAL]
- Retries automáticos por middleware (`max_retries=20`, `min_backoff=15s`, `max_backoff=7 dias`); mensagens que excedem vão para **dead letter queue** mantida por até 7 dias. [OFICIAL]
- Time limit padrão 10 min, "best-effort" (não interrompe syscalls nem código que não segura a GIL). [OFICIAL]
- Em OOMKill/SIGKILL, a mensagem não foi acked, então é reentregue pelo broker (RabbitMQ: ao detectar queda da conexão; Redis: por mecanismo próprio do broker Redis do Dramatiq: no código-fonte (brokers/redis.py) há `heartbeat_timeout` padrão de 60 s e `dead_message_ttl` de 7 dias, verificado na validação cruzada 2026-11-17). [INFERENCIA]
- Efeito único: Implementação adicional.

### RQ ([[RQ]])

- Baseado em Redis; a doc consultada não descreve explicitamente a semântica de ack. O que está documentado: em SIGINT/SIGTERM o worker espera o job atual terminar (warm shutdown); um segundo sinal envia SIGKILL ao filho. Jobs parados vão para `FailedJobRegistry`; `AbandonedJobError` jobs também (https://python-rq.org/docs/workers/ e /exceptions/). [OFICIAL]
- A doc consultada **não** esclarece o que ocorre quando o worker inteiro morre abruptamente (a página diz que `StartedJobRegistry` é limpo e jobs vão para Failed, mas não detalha o gatilho). **Não verificado.** [HIPOTESE] o job é detectado como abandonado após o timeout/TTL do registry e movido para Failed (não reexecutado automaticamente, a menos que haja `Retry`). Validar no [[Plano-de-Benchmark]].
- Semântica prática: **at-most-once com falha visível** (job vai para o registry de falhas) em vez de redelivery automático. [INFERENCIA]
- Retry (`Retry(max, interval)`) é por exceção/falha; se cobre job abandonado não está confirmado na doc. [OFICIAL parcial]
- Persistência depende totalmente da persistência do Redis (RDB/AOF). Não verificado na doc do RQ.

### Temporal ([[Temporal]])

- **Entrega**: tarefas de workflow/activity ficam persistidas no Temporal Service (Cassandra/PostgreSQL/MySQL) e o estado do workflow é reconstruído por **replay do Event History** em outro worker após crash. [OFICIAL] (https://docs.temporal.io/encyclopedia/event-history).
- **Execução de workflow (orquestração)**: efetivamente "uma vez" no sentido lógico, porque o histórico é a fonte da verdade; passos já registrados não são reexecutados no replay (resultados vêm do histórico). Exige código de workflow **determinístico**. [OFICIAL]
- **Execução de Activity: at-least-once.** [OFICIAL] "may be executed multiple times and may even partially complete more than once"; cenário citado: worker termina a Activity mas cai antes de reportar sucesso, o histórico não registra a conclusão, e a Activity é reexecutada (https://docs.temporal.io/activity-definition). A recomendação é chave de idempotência = **Workflow Run ID + Activity ID**, imposta pelo serviço chamado.
- Detecção de crash: o servidor **não** detecta diretamente a queda do worker; usa **Start-To-Close** e **Heartbeat Timeout** (https://docs.temporal.io/encyclopedia/detecting-activity-failures). [OFICIAL]
- **Efeito único**: Parcial. O Temporal dá "exactly-once" no *progresso do workflow*, não nos efeitos colaterais das Activities.

### Prefect ([[Prefect]])

- Estado de runs persistido no Prefect server/Cloud (PostgreSQL/SQLite). Flow que perde a infraestrutura fica em `Running` como "zombie" até detecção; a detecção via heartbeat/automation marca como `Crashed` (Cloud: política "Unresponsive run detection", 9 min por padrão; self-hosted: automação criada manualmente) (https://www.prefect.io/docs/v3/advanced/detect-zombie-flows). [OFICIAL]
- A página **não** diz se runs `Crashed` são reexecutados; resposta de comunidade (Slack archive) diz que não, por padrão. [COMUNIDADE, não verificado diretamente]
- Semântica: **at-most-once por padrão para crash de infraestrutura; at-least-once com retries/automations configurados**. [INFERENCIA]
- Task caching/idempotency keys do Prefect: não verificado nesta pesquisa.

### Airflow ([[Airflow]])

- Estado em banco de metadados; "zombie tasks" (instâncias em running cujo job está inativo) são encontradas e marcadas falhas ou re-tentadas se houver retries (https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html). [OFICIAL]
- Scheduler HA usa row-level locks (`SELECT ... FOR UPDATE`/`SKIP LOCKED`) no banco; **SQL Server não foi testado para HA de scheduler** e MariaDB < 10.6 não é suportado para múltiplos schedulers (https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/scheduler.html). [OFICIAL] Relevante porque o CX Expert já usa SQL Server (mas o metadata DB do Airflow pode ser PostgreSQL separado; ver [[Comparativo-Orchestrators]]).
- Semântica de task: at-least-once com retries; DagRun é a unidade de agendamento (idempotência de agendamento por `data_interval`, [INFERENCIA]).

### Kubernetes Jobs/CronJobs ([[Kubernetes-Jobs]])

- **CronJob**: [OFICIAL] "there are certain circumstances where two Jobs might be created, or no Job might be created. Kubernetes tries to avoid those situations, but does not completely prevent them. Therefore, the Jobs that you define should be idempotent." Se > 100 schedules perdidos, só a mais recente roda (evento `TooManyMissedTimes`). `concurrencyPolicy` (Allow/Forbid/Replace) só vale para Jobs do mesmo CronJob; `startingDeadlineSeconds` limita atraso de início. `timeZone` estável desde v1.27. (https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/)
- **Job**: um Job pode criar mais de um Pod para a mesma unidade de trabalho (falha de nó, eviction, retry) -> at-least-once. `backoffLimit` (padrão 6), `activeDeadlineSeconds`, `podFailurePolicy`, `podReplacementPolicy`. **Verificado na validação cruzada 2026-11-17** em job.md (kubernetes/website): `backoffLimit` padrão 6, `activeDeadlineSeconds` precede `backoffLimit`, `podFailurePolicy` (estável 1.31) e o aviso "the same program may sometimes be started twice". `podReplacementPolicy` não foi verificado.
- Não há fila, prioridade ou concorrência global nativas; o "job" é o Pod.

### Argo Workflows ([[Argo-Workflows]])

- `retryStrategy` (`limit`, `retryPolicy` Always/OnFailure/OnError/OnTransientError, `expression`) por step; `CronWorkflow` com `concurrencyPolicy` e `startingDeadlineSeconds` (padrão 0), executa **uma única instância** para schedules perdidos; DST pode causar execução "once, twice, or not at all" (https://argo-workflows.readthedocs.io/en/latest/retries/ e /cron-workflows/). [OFICIAL]
- Estado do workflow fica em CRDs no etcd; o controller reconcilia. Semântica por step = Pod -> at-least-once com retry. [INFERENCIA]

## 3. Tabela-resumo das garantias

| Ferramenta | Entrega da mensagem | Execução (default) | Execução (configurada) | Efeito único | Rótulo |
|---|---|---|---|---|---|
| Celery + RabbitMQ (quorum) | Forte (quórum + confirms, se habilitados) | At-most-once (ack early) | At-least-once (`acks_late` + `reject_on_worker_lost`) com risco de loop/descarte (limite 20 do quorum) | Implementação adicional | [OFICIAL] |
| Celery + Redis | Fraca/depende de RDB/AOF; visibility timeout 1h | At-most-once | At-least-once; reentrega espúria se > visibility timeout | Implementação adicional | [OFICIAL] |
| Dramatiq (RabbitMQ) | Forte (mesmo broker) | At-least-once | idem + retries/DLQ nativos | Implementação adicional | [OFICIAL+INFERENCIA] |
| RQ (Redis) | Depende da persistência do Redis | Falha visível em registry; sem redelivery automático documentado | `Retry` | Implementação adicional | [OFICIAL parcial] |
| Temporal | Forte (persistido no servidor) | Workflow: lógico exactly-once; Activity: at-least-once | Heartbeat/timeouts/retry policy | Parcial (idempotência nas Activities) | [OFICIAL] |
| Prefect | Persistido no DB do server | Crash -> zombie até automação | Retries + automation de reexecução | Implementação adicional | [OFICIAL parcial] |
| Airflow | Persistido no metadata DB | At-least-once via retries/zombie | idem | Implementação adicional | [OFICIAL] |
| K8s Job/CronJob | etcd | CronJob: 0 ou 2 Jobs possíveis; Job: pode haver >1 Pod | `concurrencyPolicy`, `backoffLimit` | Implementação adicional | [OFICIAL] |
| Argo Workflows | etcd (CRDs) | At-least-once por step com `retryStrategy` | `expression`, `limit` | Implementação adicional | [OFICIAL parcial] |

## 4. Conclusões para o CX Expert

1. [INFERENCIA] Para qualquer ferramenta, planejar **at-least-once + efeito idempotente** (ver [[Idempotencia]]). Exactly-once de efeitos externos (e-mail, chamada a LLM paga, escrita em sistema terceiro) não é entregue por nenhuma ferramenta pesquisada.
2. Celery com defaults é at-most-once: um deploy/kill durante análise perde o job silenciosamente. Para o requisito "prevenção de perda de jobs em quedas de pod", exige `acks_late` + `reject_on_worker_lost` + broker durável + idempotência (Configurável + Implementação adicional).
3. Temporal oferece o modelo de recuperação mais forte (event history), ao custo de operar o servidor e persistência próprios; a idempotência das Activities continua obrigatória.
4. Pausar fila, pausar worker, suspender workflow e cancelar execução são operações diferentes e interagem de forma distinta com essas garantias; ver [[Cenarios-de-Falha]] (cenário 8) e as notas de cada ferramenta.
5. Todos os números de timeouts/limites acima valem para as versões documentadas em 2026-11-17; confirmar versões na implantação.

## 5. Lacunas (não verificado)

- Semântica exata de redelivery do Dramatiq com broker Redis e do RQ após morte do worker inteiro.
- Publisher confirms no Celery por padrão.
- Limites de histórico do Temporal (a página consultada não os traz).
- Hatchet, Restate, Procrastinate, Taskiq, SAQ, Huey, APScheduler: não pesquisados por este agente.
- [DELL-NAO-CONFIRMADO] Qual broker/serviço o DDC/KOB oferece e com qual SLA de durabilidade.

Validação cruzada 2026-11-17: confirmados acks_late/reject_on_worker_lost/retry_on_worker_lost (5.7), delivery limit 20 (RabbitMQ 4.0+; desde 4.3 conta delivery-count e não devoluções por nack), visibility_timeout de 1 h, Dramatiq (ack só ao fim, DLQ 7 dias, time limit 10 min), Temporal (activities at-least-once; cancel = SIGTERM, terminate = kill), Airflow (SQL Server "not tested with HA"), CronJob (0 ou 2 Jobs possíveis). Corrigidos/preenchidos os itens de Kubernetes e confirm_publish. Lacuna: semântica de RQ após morte abrupta do worker segue não confirmada (a página workers do RQ não descreve). Nota: [[Temporal]] traz limites de histórico, então a lacuna "limites de histórico do Temporal" desta seção 5 já está coberta lá. Ver [[Validacao-Cruzada]].
