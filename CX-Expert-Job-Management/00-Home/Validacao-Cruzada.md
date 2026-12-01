---
title: Validação Cruzada
type: research
category: reference
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - validacao-cruzada
  - qualidade
sources:
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/job.md
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/cron-jobs.md
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/reference/command-line-tools-reference/feature-gates/JobPodFailurePolicy.md
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/reference/command-line-tools-reference/feature-gates/JobBackoffLimitPerIndex.md
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/reference/command-line-tools-reference/feature-gates/JobManagedBy.md
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/reference/kubectl/generated/kubectl_create/kubectl_create_job.md
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/tasks.rst
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/workers.rst
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/configuration.rst
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/periodic-tasks.rst
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/routing.rst
  - https://raw.githubusercontent.com/celery/celery/main/docs/getting-started/backends-and-brokers/redis.rst
  - https://raw.githubusercontent.com/celery/celery/main/docs/getting-started/backends-and-brokers/rabbitmq.rst
  - https://raw.githubusercontent.com/celery/kombu/main/kombu/transport/pyamqp.py
  - https://raw.githubusercontent.com/rabbitmq/rabbitmq-website/main/docs/quorum-queues/index.md
  - https://raw.githubusercontent.com/rabbitmq/rabbitmq-website/main/docs/consumers.md
  - https://raw.githubusercontent.com/rabbitmq/rabbitmq-website/main/docs/priority.md
  - https://raw.githubusercontent.com/rabbitmq/rabbitmq-server/main/LICENSE
  - https://raw.githubusercontent.com/redis/redis/unstable/LICENSE.txt
  - https://raw.githubusercontent.com/restatedev/restate/main/LICENSE
  - https://docs.temporal.io/encyclopedia/workflow/workflow-pause
  - https://docs.temporal.io/develop/python/workflows/cancellation
  - https://docs.temporal.io/evaluate/development-production-features/schedules
  - https://raw.githubusercontent.com/temporalio/sdk-python/main/temporalio/worker/_worker.py
  - https://docs.hatchet.run/home/cron-runs
  - https://docs.hatchet.run/home/priority
  - https://docs.hatchet.run/v1/pausing-workflows
  - https://docs.hatchet.run/v1/timeouts
  - https://raw.githubusercontent.com/procrastinate-org/procrastinate/main/docs/howto/advanced/cron.md
  - https://raw.githubusercontent.com/procrastinate-org/procrastinate/main/docs/howto/advanced/cancellation.md
  - https://raw.githubusercontent.com/procrastinate-org/procrastinate/main/procrastinate/sql/schema.sql
  - https://raw.githubusercontent.com/Bogdanp/dramatiq/master/dramatiq/middleware/retries.py
  - https://raw.githubusercontent.com/Bogdanp/dramatiq/master/dramatiq/brokers/redis.py
  - https://raw.githubusercontent.com/taskiq-python/taskiq/master/taskiq/receiver/receiver.py
  - https://raw.githubusercontent.com/rq/rq/master/rq/defaults.py
  - https://raw.githubusercontent.com/argoproj/argo-workflows/main/docs/cron-workflows.md
  - https://raw.githubusercontent.com/apache/airflow/main/airflow-core/docs/administration-and-deployment/scheduler.rst
  - https://pypi.org/pypi/celery/json
  - https://pypi.org/pypi/rq/json
  - https://pypi.org/pypi/dramatiq/json
  - https://dl.k8s.io/release/stable.txt
---

# Validação Cruzada

Revisão independente (agente validador) das notas de [[Celery]], [[Celery-RabbitMQ]], [[Celery-Redis]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]], [[Kubernetes-Jobs]], [[Temporal]], [[Hatchet]], [[Procrastinate]], [[Licencas-e-Custos]], [[KOB]] e das notas de 05-Reliability-Performance. Padrão em [[Padrao-de-Documentacao]]; exigência na seção 17 de [[Instrucoes-Originais]]. Decisão final em [[Recomendacao-Arquitetural]] e [[Matriz-Comparativa]].

Data de acesso de todas as fontes: **2026-11-17**. Método: documentação oficial lida pelo texto-fonte no GitHub (rst/md dos repositórios de documentação, código-fonte) ou pela página oficial; APIs do GitHub e do PyPI para versões e licenças. Quando a página retornava resumo (ferramenta de leitura com modelo auxiliar), o trecho citado foi conferido contra o texto-fonte sempre que havia arquivo bruto disponível.

## 1. Itens verificados

Resultado: **confirmado**, **corrigido** (a nota estava errada e foi editada), **refutado** (afirmação descartada), **inconclusivo**.

### 1.1 Kubernetes

| # | Afirmação | Nota de origem | Resultado | Fonte | Acesso |
|---|---|---|---|---|---|
| 1 | `backoffLimit` padrão 6; backoff 10 s, 20 s, 40 s... com teto de 10 min | [[Kubernetes-Jobs]] | Confirmado | job.md (kubernetes/website) | 2026-11-17 |
| 2 | Teto do backoff do Job = 6 min | [[Retry-e-Backoff]] | **Corrigido para 10 min** (contradizia [[Kubernetes-Jobs]]) | job.md | 2026-11-17 |
| 3 | `activeDeadlineSeconds` precede `backoffLimit`; timer reiniciado ao suspender/retomar | [[Kubernetes-Jobs]] | Confirmado | job.md | 2026-11-17 |
| 4 | `ttlSecondsAfterFinished` estável desde 1.23; sem o campo o Job não é limpo | [[Kubernetes-Jobs]] | Confirmado | job.md | 2026-11-17 |
| 5 | Job `suspend` estável desde 1.24; envia SIGTERM; pods não contam para `completions` | [[Kubernetes-Jobs]] | Confirmado | job.md | 2026-11-17 |
| 6 | `podFailurePolicy` estável desde 1.31, `restartPolicy: Never`, ações FailJob/Ignore/Count/FailIndex | [[Kubernetes-Jobs]] | Confirmado | job.md + feature gate JobPodFailurePolicy (stable 1.31) | 2026-11-17 |
| 7 | `backoffLimitPerIndex` estável desde 1.33 | [[Kubernetes-Jobs]] | Confirmado | feature gate JobBackoffLimitPerIndex | 2026-11-17 |
| 8 | `managedBy` (sem versão estável citada) | [[Kubernetes-Jobs]] | Complementado: estável desde 1.35 (beta 1.32-1.34) | feature gate JobManagedBy | 2026-11-17 |
| 9 | Job pode iniciar o programa duas vezes (at-least-once) | [[Kubernetes-Jobs]], [[Garantias-de-Execucao]] | Confirmado ("the same program may sometimes be started twice") | job.md | 2026-11-17 |
| 10 | CronJob `concurrencyPolicy` Allow (padrão)/Forbid/Replace; `startingDeadlineSeconds`; `suspend` não afeta Jobs em curso | [[Kubernetes-Jobs]], [[KOB]] | Confirmado | cron-jobs.md | 2026-11-17 |
| 11 | CronJob `timeZone` estável desde 1.27; `CRON_TZ`/`TZ` em `.spec.schedule` não suportados | [[Kubernetes-Jobs]] (antes "não verificado") | Confirmado e preenchido | cron-jobs.md | 2026-11-17 |
| 12 | Mais de 100 agendamentos perdidos: só o mais recente roda (`TooManyMissedTimes`); histórico 3/1 | [[Kubernetes-Jobs]], [[KOB]] (antes "não verificado") | Confirmado e preenchido | cron-jobs.md | 2026-11-17 |
| 13 | CronJob pode criar 2 Jobs ou nenhum; Jobs devem ser idempotentes | [[Kubernetes-Jobs]], [[Garantias-de-Execucao]] | Confirmado | cron-jobs.md | 2026-11-17 |
| 14 | `kubectl create job --from=cronjob/...` | [[Kubernetes-Jobs]] | Confirmado (antes [INFERENCIA]) | kubectl_create_job.md | 2026-11-17 |
| 15 | Kueue v0.20.6 (2026-11-12), Apache-2.0, ~3,2 mil estrelas | [[Kubernetes-Jobs]], [[Licencas-e-Custos]] | Confirmado (licença antes "não confirmada") | API GitHub kubernetes-sigs/kueue | 2026-11-17 |
| 16 | `podReplacementPolicy` e versões mínimas do Kubernetes para o Kueue | [[Garantias-de-Execucao]], [[Kubernetes-Jobs]] | Inconclusivo (não verificados) | n/a | 2026-11-17 |

### 1.2 Celery, RabbitMQ e Redis

| # | Afirmação | Nota de origem | Resultado | Fonte | Acesso |
|---|---|---|---|---|---|
| 17 | Celery 5.7.0 atual, Flower 2.2.0, licença BSD-3-Clause | [[Celery]] | Confirmado | https://pypi.org/pypi/celery/json | 2026-11-17 |
| 18 | `acks_late` dá at-least-once; padrão é ack antecipado | [[Celery-RabbitMQ]], [[Garantias-de-Execucao]] | Confirmado | tasks.rst ("acknowledged in advance, just before it's executed") | 2026-11-17 |
| 19 | Mesmo com `acks_late`, morte do processo filho gera ack; `task_reject_on_worker_lost` pode gerar loops | [[Celery-RabbitMQ]] | Confirmado | configuration.rst | 2026-11-17 |
| 20 | `task_retry_on_worker_lost` (5.7): limitado por `max_retries`, não cobre morte do worker inteiro, não conta no delivery limit | [[Celery-RabbitMQ]] | Confirmado | configuration.rst e rabbitmq.rst | 2026-11-17 |
| 21 | `revoke` em memória (50.000 IDs), `--statedb`; `terminate` só prefork/eventlet/gevent; "never programmatically" | [[Celery]], [[Celery-RabbitMQ]] | Confirmado | workers.rst | 2026-11-17 |
| 22 | `rate_limit` é por instância de worker | [[Celery]] | Confirmado | tasks.rst | 2026-11-17 |
| 23 | Beat: só um scheduler por schedule; `-B` não recomendado; tarefas podem sobrepor; last-run perdido sem arquivo | [[Celery]], [[Celery-RabbitMQ]] | Confirmado | periodic-tasks.rst | 2026-11-17 |
| 24 | `--concurrency=auto` (5.7, Linux, cgroup) | [[Celery]] | Confirmado | workers.rst | 2026-11-17 |
| 25 | Celery não usa publisher confirms por padrão | [[Garantias-de-Execucao]] (era [HIPOTESE]) | Confirmado: opt-in (`confirm_publish=True` "enables") | kombu pyamqp.py; rabbitmq.rst | 2026-11-17 |
| 26 | Redis: `visibility_timeout` padrão 1 h; reentrega em loop se ETA/retry exceder | [[Celery-Redis]] | Confirmado | redis.rst | 2026-11-17 |
| 27 | Prioridade Redis: 0 = maior, 4 níveis por padrão, "approximate at best" | [[Celery-Redis]] | Confirmado | routing.rst | 2026-11-17 |
| 28 | Quorum queue: delivery limit padrão 20 desde RabbitMQ 4.0; descarte ou DLX | [[Celery-RabbitMQ]] | Confirmado (e desde 4.3 o limite usa delivery-count, sem contar devoluções) | quorum-queues (rabbitmq-website) e rabbitmq.rst | 2026-11-17 |
| 29 | Prioridade estrita 0-31 em quorum só no 4.3+; antes 2 buckets; `x-max-priority` ignorado | [[Celery-RabbitMQ]] | Confirmado | quorum-queues | 2026-11-17 |
| 30 | `consumer_timeout` 30 min; desde 4.3 só filas quorum | [[Celery-RabbitMQ]] | Confirmado | consumers.md | 2026-11-17 |
| 31 | Classic: `x-max-priority` 1-255, recomendado 2 a 4 | [[Celery-RabbitMQ]] | Confirmado | priority.md | 2026-11-17 |
| 32 | Quorum: ~32 bytes por mensagem, WAL 512 MiB, ~5000 filas | [[Celery-RabbitMQ]] | Confirmado | quorum-queues | 2026-11-17 |
| 33 | Autoscale não funciona com quorum (global QoS desligado); Native Delayed Delivery automático | [[Celery-RabbitMQ]] | Confirmado | rabbitmq.rst | 2026-11-17 |
| 34 | Backoff Celery (1, 2, 4, 8 s; teto 600 s; jitter) | [[Retry-e-Backoff]] | Confirmado | tasks.rst | 2026-11-17 |
| 35 | `db+mssql://` como result backend do Celery; Celery transport SQLAlchemy em SQL Server | [[Celery]] | Inconclusivo (não verificado) | n/a | 2026-11-17 |
| 36 | Comparação Redis vs RabbitMQ para Celery em benchmarks independentes | [[Celery-Redis]] | Inconclusivo (nada encontrado, como a nota já dizia) | n/a | 2026-11-17 |

### 1.3 Temporal

| # | Afirmação | Nota de origem | Resultado | Fonte | Acesso |
|---|---|---|---|---|---|
| 37 | Servidor v1.32.2, SDK Python 1.36.1, MIT | [[Temporal]] | Confirmado | API GitHub temporalio/temporal; https://pypi.org/pypi/temporalio/json | 2026-11-17 |
| 38 | Parâmetros Python de concorrência (antes "não verificado") | [[Temporal]] | Preenchido: `max_concurrent_activities`, `max_concurrent_workflow_tasks`, `max_concurrent_local_activities`, `max_concurrent_nexus_tasks` (exclusivos com `tuner`; 100 slots por padrão), `max_activities_per_second`, `max_task_queue_activities_per_second` | temporalio/worker/_worker.py | 2026-11-17 |
| 39 | Cancel = gracioso (SIGTERM), Terminate = imediato (kill); cancelar activity exige heartbeat | [[Temporal]] | Confirmado | docs.temporal.io/develop/python/workflows/cancellation | 2026-11-17 |
| 40 | Workflow Pause: server 1.30+, flag `frontend.WorkflowPauseEnabled`, CLI 1.6.0+, UI 2.47.2+; activities em curso não interrompidas; signals aceitos; Updates/Queries rejeitados; timeouts seguem; Cloud só por convite | [[Temporal]] | Confirmado (acrescentado: cancel é registrado e só vale após Unpause) | docs.temporal.io/encyclopedia/workflow/workflow-pause | 2026-11-17 |
| 41 | Schedules: overlap policies (Skip padrão), Catchup Window 1 ano/10 s, timezone só por SDK/API, workflow pausado conta como em execução | [[Temporal]] | Confirmado | docs.temporal.io/evaluate/development-production-features/schedules | 2026-11-17 |
| 42 | Pausa de Task Queue inexistente; Workflow ID reuse policy; sandbox | [[Temporal]] | Inconclusivo (não reverificado) | n/a | 2026-11-17 |

### 1.4 Hatchet

| # | Afirmação | Nota de origem | Resultado | Fonte | Acesso |
|---|---|---|---|---|---|
| 43 | v0.114.2, MIT | [[Hatchet]] | Confirmado | API GitHub hatchet-dev/hatchet | 2026-11-17 |
| 44 | Cron somente UTC; ocorrência pulada (não reexecutada) se o engine estiver fora | [[Hatchet]] | Confirmado | docs.hatchet.run/home/cron-runs | 2026-11-17 |
| 45 | Prioridade 1/2/3, só dentro de um mesmo workflow | [[Hatchet]] | Confirmado (padrão 1 = baixa) | docs.hatchet.run/home/priority | 2026-11-17 |
| 46 | Pausa de workflow (antes "não verificado") | [[Hatchet]], [[Comparativo-Orchestrators]] | Preenchido: existe `pause(queue_ttl=...)`/`unpause()`; afeta o workflow inteiro, runs em curso continuam; cron/agendadas `QUEUE` ou `DROP`; difere de pausar worker | docs.hatchet.run/v1/pausing-workflows | 2026-11-17 |
| 47 | Timeouts (antes "não verificado") | [[Hatchet]] | Preenchido: `execution_timeout` padrão 60 s, `schedule_timeout` padrão 5 min | docs.hatchet.run/v1/timeouts | 2026-11-17 |

### 1.5 Procrastinate

| # | Afirmação | Nota de origem | Resultado | Fonte | Acesso |
|---|---|---|---|---|---|
| 48 | 3.11.0 (2026-11-10), MIT, PostgreSQL 13+ | [[Procrastinate]] | Confirmado | API GitHub; PyPI | 2026-11-17 |
| 49 | Cron em UTC com `tzinfo`; período deferido uma única vez com vários workers; tarefa com mais de 10 min de atraso não é deferida | [[Procrastinate]] | Confirmado | docs/howto/advanced/cron.md | 2026-11-17 |
| 50 | Abort cooperativo (`abort=True`), job abortado não é retentado | [[Procrastinate]] | Confirmado | cancellation.md | 2026-11-17 |
| 51 | `FOR UPDATE SKIP LOCKED` no fetch (antes "não confirmado") | [[Procrastinate]] | Confirmado (schema.sql) | procrastinate/sql/schema.sql | 2026-11-17 |
| 52 | Retry sem `max_attempts` é indefinido; stalled jobs só com tarefa `retry_stalled_jobs` (heartbeat 10 s); starvation de prioridade ("months") | [[Procrastinate]] | Confirmado | retry.md, retry_stalled_jobs.md, priorities.md | 2026-11-17 |
| 53 | Sem timeout por tarefa | [[Procrastinate]] | Parcialmente confirmado: nenhum parâmetro em `tasks.py`/`app.py` (só `shutdown_graceful_timeout`, `stalled_worker_timeout`); ausência não é prova absoluta | código-fonte | 2026-11-17 |

### 1.6 Outras ferramentas, licenças e versões

| # | Afirmação | Nota de origem | Resultado | Fonte | Acesso |
|---|---|---|---|---|---|
| 54 | Celery BSD-3-Clause | [[Celery]], [[Licencas-e-Custos]] | Confirmado | PyPI | 2026-11-17 |
| 55 | RQ "BSD, variante não confirmada" | [[RQ]], [[Comparativo-Task-Queues]] | **Corrigido: BSD-2-Clause** | https://pypi.org/pypi/rq/json (`license_expression`) | 2026-11-17 |
| 56 | Dramatiq LGPL-3.0-or-later | [[Dramatiq]] | Confirmado | PyPI classifier; API GitHub (LGPL-3.0) | 2026-11-17 |
| 57 | RabbitMQ MPL 2.0 | [[Licencas-e-Custos]] | Confirmado | LICENSE do rabbitmq-server ("licensed under the MPL 2.0") | 2026-11-17 |
| 58 | Redis <= 7.2 BSD-3; 8.x RSALv2/SSPLv1/AGPLv3 | [[Licencas-e-Custos]] | Confirmado (7.4 sob RSALv2/SSPLv1 não reaberto individualmente) | LICENSE.txt do redis/redis | 2026-11-17 |
| 59 | Restate BUSL 1.1; uso interno e produção permitidos; proibido "Public Restate Platform Service" | [[Restate]], [[Comparativo-Orchestrators]] | Confirmado | LICENSE do restatedev/restate | 2026-11-17 |
| 60 | Temporal MIT; Argo, Airflow, Prefect, Kueue Apache-2.0 (antes [INFERENCIA]) | [[Licencas-e-Custos]] | Confirmado | API GitHub (spdx_id) | 2026-11-17 |
| 61 | Dramatiq: `max_retries=20`, `min_backoff` 15 s, `max_backoff` 7 dias, time limit 10 min, DLQ 7 dias, ack só ao fim | [[Dramatiq]], [[Retry-e-Backoff]], [[Garantias-de-Execucao]] | Confirmado (o "up to about 30 days" do guia é inconsistência da própria doc) | código-fonte e motivation.rst | 2026-11-17 |
| 62 | Dramatiq + Redis: redelivery (antes "não verificado") | [[Garantias-de-Execucao]] | Preenchido: `heartbeat_timeout` padrão 60 s no broker Redis | brokers/redis.py | 2026-11-17 |
| 63 | Taskiq: ack padrão `WHEN_SAVED` no core | [[Comparativo-Task-Queues]] | Confirmado no core (`ack_type or AcknowledgeType.WHEN_SAVED`) | taskiq/receiver/receiver.py | 2026-11-17 |
| 64 | RQ v3.0: `CronScheduler` em fuso local; `READY_TO_ENQUEUE`; `failure_ttl` 1 ano; manutenção 600 s | [[RQ]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]] | Confirmado | API GitHub (release) e rq/defaults.py | 2026-11-17 |
| 65 | RedBeat Apache-2.0, release não identificada | [[Celery-Redis]], [[Comparativo-Task-Queues]] | Preenchido: v2.4.2 (2026-07-27), ~1,06 mil estrelas | API GitHub sibson/redbeat | 2026-11-17 |
| 66 | APScheduler 3.11.3, 4.x só alfa (4.0.0a6) | [[APScheduler]] | Confirmado | PyPI e API GitHub | 2026-11-17 |
| 67 | Argo: CronWorkflow (`timezone`, `concurrencyPolicy` padrão Allow, `startingDeadlineSeconds` padrão 0, DST "once, twice, or not at all", só uma instância recuperada); `retryPolicy` padrão OnFailure | [[Argo-Workflows]], [[Garantias-de-Execucao]] | Confirmado | docs/cron-workflows.md, docs/retries.md | 2026-11-17 |
| 68 | Airflow: SQL Server "has not been tested with HA"; PostgreSQL 12+/MySQL 8+ | [[Airflow]], [[Garantias-de-Execucao]] | Confirmado | scheduler.rst | 2026-11-17 |
| 69 | Versões atuais: Airflow 3.4.0, Prefect 3.9.3, Argo v4.1.6, Restate v1.8.1, Huey 3.5.4, Taskiq 0.13.0, SAQ 0.26.5, Dramatiq 2.2.1, RQ 3.0 | notas respectivas | Confirmado (RabbitMQ atual v4.4.1 de 2026-11-16, Redis 8.10.3, Kubernetes v1.37.2: nenhuma nota contradiz) | API GitHub / PyPI / dl.k8s.io | 2026-11-17 |

### 1.7 Não reverificados (fora do tempo desta revisão)

Preços do Temporal Cloud, Prefect Cloud e Hatchet Cloud; heartbeat/zombie runs do Prefect; endpoints REST de Airflow/Argo; benchmarks de [[Benchmarks]] (Steven Yue e artigos); métricas Prometheus em [[Metricas]]; limites de histórico e padrões do Temporal além dos citados. Permanecem com o rótulo original das notas.

## 2. Divergências e inconsistências

| # | Divergência | Quem afirmou o quê | Evidência | Conclusão adotada |
|---|---|---|---|---|
| D1 | Teto do backoff do Job do Kubernetes | [[Kubernetes-Jobs]] e [[Comparativo-Orchestrators]]: 10 min; [[Retry-e-Backoff]]: 6 min | job.md: "capped at ten minutes" | **10 min**; [[Retry-e-Backoff]] corrigida |
| D2 | Licença do RQ | [[RQ]]/[[Comparativo-Task-Queues]]: BSD sem variante | PyPI `license_expression` = BSD-2-Clause | **BSD-2-Clause**; notas corrigidas |
| D3 | Itens do Kubernetes "não verificados" em [[KOB]], [[Garantias-de-Execucao]], [[Retry-e-Backoff]], [[Kubernetes-Jobs]], enquanto outras notas já os tratavam como fato | Agentes diferentes leram versões truncadas da página | Documentação completa lida no GitHub (kubernetes/website) | Todos confirmados; rótulos atualizados |
| D4 | Hatchet "pausa não verificada" vs anúncio de pausa de workflow | [[Hatchet]] e [[Comparativo-Orchestrators]] | docs.hatchet.run/v1/pausing-workflows | Pausa existe, no nível do workflow (não de uma run); classificada como **Parcial** |
| D5 | Ack padrão do Taskiq | [[Comparativo-Task-Queues]]: core `WHEN_SAVED`, README do aio-pika `when_received` | receiver.py confirma `WHEN_SAVED`; o README atual do aio-pika não menciona ack | **WHEN_SAVED no core**; comportamento específico do aio-pika segue inconclusivo (testar em PoC) |
| D6 | Prioridade em quorum queues com Celery | [[Celery-RabbitMQ]]: doc do Celery fala em `x-max-priority`; RabbitMQ diz que é ignorado em quorum | Ambos confirmados nas fontes originais | Mantida a [HIPOTESE] a validar em PoC (mapeamento do `priority` do Celery para 0-31 do AMQP não foi verificado) |
| D7 | Limites de histórico do Temporal | [[Garantias-de-Execucao]] (lacuna) vs [[Temporal]] (traz os limites) | Cobertos em [[Temporal]] | Sem conflito; lacuna anotada como coberta |
| D8 | Dramatiq: "30 dias" de retries no guia vs 7 dias de `max_backoff` | [[Retry-e-Backoff]] já apontava | Código: `DEFAULT_MAX_BACKOFF = 86400000 * 7` | **7 dias** (código) |
| D9 | Versão do Dramatiq (site 2.2.0 vs 2.2.1) | [[Dramatiq]] | PyPI = 2.2.1 | **2.2.1** |
| D10 | Garantias do RQ após morte abrupta do worker | [[Garantias-de-Execucao]], [[Recuperacao-de-Falhas]] (hipótese: job abandonado vai a Failed) | A página workers do RQ não descreve o caso | Inconclusivo; testar em PoC ([[Plano-de-Benchmark]]) |

Consistência confirmada entre notas: Celery (acks_late, delivery limit 20, visibility 1 h, prioridades), RabbitMQ 4.3 (prioridade estrita, consumer timeout, delivery-count), Temporal (cancel x terminate x pause), versões e licenças citadas em vários arquivos.

## 3. Links internos quebrados

Varredura de todos os `[[...]]` em 00-Home (exceto Instrucoes-Originais), 01-Contexto, 02, 03, 04 (exceto Prompt-Agente-Dell-Interno) e 05.

- **Links reais quebrados (nota que deveria existir e não existe): nenhum.** Todo link aponta para nota existente ou para nota esperada.
- **Notas esperadas, ainda a serem criadas por outros agentes** (citadas e inexistentes no momento da varredura): [[Home]], [[Glossary]], [[Matriz-Comparativa]], [[Criterios-de-Decisao]], [[Recomendacao-Arquitetural]], [[Plano-de-Migracao]], [[Impactos-no-Backend]], [[Avaliacao-Devin]].
- Esperadas e ainda não referenciadas por nenhuma nota nesta varredura: Research-Overview, Matriz-Ponderada, Shortlist, Arquitetura-Proposta, Riscos, Bibliografia, Documentacoes-Oficiais, Artigos-Tecnicos, Repositorios-GitHub.
- `[[Nome-Da-Nota]]` em [[Padrao-de-Documentacao]] é um placeholder de exemplo, não é link real (deve ser ignorado ou escapado em blocos de código).
- Esta nota passou a ser referenciada por `[[Validacao-Cruzada]]` nas notas editadas; deve ser linkada pela [[Home]].

## 4. Pendências

1. Reexecutar a varredura de links quando as notas esperadas forem criadas (inclusive [[Matriz-Comparativa]] e [[Recomendacao-Arquitetural]], citadas por quase todas as notas).
2. Verificar, em PoC, a prioridade do Celery em quorum queues (D6), o ack padrão do Taskiq com aio-pika (D5) e a recuperação de jobs do RQ após morte do worker (D10).
3. Confirmar suporte a SQL Server como result backend do Celery (`db+mssql`) e a existência de scheduler baseado em SQL Server (item 35).
4. Reverificar preços de Temporal/Prefect/Hatchet Cloud e os itens da seção 1.7 antes da decisão final.
5. Pausa de Task Queue e Workflow ID reuse policy do Temporal; `podReplacementPolicy` e versão mínima do Kubernetes para o Kueue no Kubernetes.
6. Tudo sobre a Dell/KOB/DDC continua `[DELL-NAO-CONFIRMADO]`: esta validação não teve acesso a fontes internas e não alterou nenhuma afirmação da Dell.
7. [[Recomendacao-Arquitetural]] e [[Matriz-Comparativa]] devem usar as classificações corrigidas: Hatchet pausa = Parcial; timeouts do Hatchet = Nativo; K8s backoff teto 10 min.

## Rodada 2 (pós-análise do código)

Revisão das notas [[Opcao-Endurecer-Codigo-Atual]], [[Limite-Global-de-Taxa-LLM]], [[Cancelamento-e-Pausa-Cooperativos]] e [[Workers-com-Modelos-Locais]]. Data de acesso: **2026-11-17**. Método: texto-fonte bruto (raw.githubusercontent.com de kubernetes/website, celery, dramatiq, procrastinate, temporalio, kedacore/keda-docs, MicrosoftDocs/sql-docs) e páginas oficiais; a ferramenta de leitura com modelo auxiliar atingiu limite de uso no meio da rodada, então os demais itens foram lidos por download direto.

| # | Afirmação | Nota | Resultado | Fonte | Acesso |
|---|---|---|---|---|---|
| R2-1 | Pod termination: SIGTERM ao processo principal, grace period, depois KILL; padrão 30 s | Opcao | Confirmado | https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/pods/pod-lifecycle.md | 2026-11-17 |
| R2-2 | Ordem `preStop` antes do SIGTERM e grace period incluindo o tempo do `preStop` | Opcao | Inconclusivo (a página só diz que o hook roda antes de `Terminated`; ordem e contagem do grace não aparecem) | mesma página | 2026-11-17 |
| R2-3 | Deployment: `Recreate` mata todos antes de criar; `RollingUpdate` padrão, `maxSurge`/`maxUnavailable` 25% | Opcao | Confirmado | https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/deployment.md | 2026-11-17 |
| R2-4 | Job `suspend`: SIGTERM, grace honrado, não conta em completions, `startTime` reiniciado | Cancelamento | Confirmado | https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/job.md | 2026-11-17 |
| R2-5 | `max_activities_per_second` é por worker (não faz poll se excederia) | Limite | Confirmado | https://raw.githubusercontent.com/temporalio/sdk-python/main/temporalio/worker/_worker.py | 2026-11-17 |
| R2-6 | `max_task_queue_activities_per_second` é server-side, só vale no poll; valores diferentes entre workers da mesma fila "thrash" (último poller vence) | Limite | Confirmado e complementado (precisão numérica exata segue não documentada) | mesma fonte | 2026-11-17 |
| R2-7 | Temporal Activity Pause: heartbeat interrompe, sem heartbeat segue; SDK Python 1.12.0+ (Go 1.34.0, Java 1.29.0, TS 1.12.3, .NET 1.7.0) | Cancelamento | Confirmado | https://docs.temporal.io/activity-operations/pause | 2026-11-17 |
| R2-8 | Versão mínima do servidor e flag self-hosted para Activity Pause | Cancelamento | Inconclusivo (não consta na página; `constants.go` só traz `frontend.WorkflowPauseEnabled`, sem flag de Activity Pause) | https://raw.githubusercontent.com/temporalio/temporal/main/common/dynamicconfig/constants.go | 2026-11-17 |
| R2-9 | Request Cancel tem precedência sobre Pause | Cancelamento | Inconclusivo (a página não afirma; rótulo rebaixado para não verificado) | https://docs.temporal.io/activity-operations/pause | 2026-11-17 |
| R2-10 | Hatchet rate limit global por chave (dinâmica compartilhada = um limite global; estática consumível entre runs); excedeu = reenfileira | Limite | Confirmado | https://docs.hatchet.run/home/rate-limits | 2026-11-17 |
| R2-11 | Hatchet cancelamento cooperativo `ctx.is_cancelled` | Cancelamento | Confirmado | https://docs.hatchet.run/home/cancellation | 2026-11-17 |
| R2-12 | Hatchet pause | Cancelamento | Confirmado no nível do workflow (ver item 46 da rodada 1) | https://docs.hatchet.run/v1/pausing-workflows | 2026-11-17 |
| R2-13 | Procrastinate `cancel_job_by_id(abort=True)`, `context.should_abort()`, `JobAborted`, polling por `fetch_job_polling_interval`, job abortado não é retentado | Cancelamento | Confirmado (pause: nada encontrado, segue não verificado) | https://raw.githubusercontent.com/procrastinate-org/procrastinate/main/docs/howto/advanced/cancellation.md | 2026-11-17 |
| R2-14 | Dramatiq: `ConcurrentRateLimiter`, `BucketRateLimiter`, `WindowRateLimiter` fazem parte do core | Limite | Confirmado (`dramatiq.rate_limits`; backends Redis/Memcached/Stub; abort via pacote de terceiros `dramatiq-abort`) | https://raw.githubusercontent.com/Bogdanp/dramatiq/master/dramatiq/rate_limits/__init__.py ; https://raw.githubusercontent.com/Bogdanp/dramatiq/master/docs/source/reference.rst ; https://raw.githubusercontent.com/Bogdanp/dramatiq/master/docs/source/cookbook.rst | 2026-11-17 |
| R2-15 | `AbortableTask` exige backend de banco | Cancelamento | Confirmado ("will only work with the database backends") | https://raw.githubusercontent.com/celery/celery/main/celery/contrib/abortable.py | 2026-11-17 |
| R2-16 | Celery `terminate`: último recurso, nunca programaticamente | Cancelamento | Confirmado | https://raw.githubusercontent.com/celery/celery/main/docs/userguide/workers.rst | 2026-11-17 |
| R2-17 | `worker_max_memory_per_child` prefork, KiB, sem limite padrão, tarefa em curso termina | Workers | Confirmado | https://raw.githubusercontent.com/celery/celery/main/docs/userguide/configuration.rst | 2026-11-17 |
| R2-18 | `worker_prefetch_multiplier` padrão 4; 1 + `acks_late` limita a reserva a uma tarefa por processo | Workers | Confirmado (`worker_disable_prefetch` só com Redis) | configuration.rst e https://raw.githubusercontent.com/celery/celery/main/docs/userguide/optimizing.rst | 2026-11-17 |
| R2-19 | `worker_process_init` serve para carregar o modelo em cada filho | Workers | **Corrigido**: emitido em filhos do prefork e no `solo`; threads/gevent/eventlet não o emitem | https://raw.githubusercontent.com/celery/celery/main/docs/userguide/signals.rst | 2026-11-17 |
| R2-20 | `worker_pool_start_method` (5.7), padrão `fork` | Workers | Confirmado | configuration.rst | 2026-11-17 |
| R2-21 | READPAST: pula locks de linha, uso em fila, só READ COMMITTED/REPEATABLE READ, bloqueio possível em FK/índices; RCSI exige `READCOMMITTEDLOCK` | Opcao | Confirmado | https://raw.githubusercontent.com/MicrosoftDocs/sql-docs/live/docs/t-sql/queries/hints-transact-sql-table.md | 2026-11-17 |
| R2-22 | UPDLOCK + READPAST sob RCSI | Opcao | Inconclusivo: com UPDLOCK os hints READCOMMITTED/READCOMMITTEDLOCK são "ignored", então o contorno pode não valer; testar | mesma fonte | 2026-11-17 |
| R2-23 | OUTPUT: seção Queues com `DELETE TOP(1) ... WITH (READPAST)`; ordem não garantida | Opcao | Confirmado | https://raw.githubusercontent.com/MicrosoftDocs/sql-docs/live/docs/t-sql/queries/output-clause-transact-sql.md | 2026-11-17 |
| R2-24 | Service Broker como recurso deprecated/descontinuado | Opcao | **Não consta** nas páginas de deprecated do SQL Server 2017, 2019, 2022 e 2025 nem na de descontinuados (ms.date 18/11/2025); aplica-se a SQL Server e Azure SQL Managed Instance | https://raw.githubusercontent.com/MicrosoftDocs/sql-docs/live/docs/database-engine/deprecated-database-engine-features-in-sql-server-2022.md (e as demais versões); https://raw.githubusercontent.com/MicrosoftDocs/sql-docs/live/docs/database-engine/discontinued-database-engine-functionality-in-sql-server.md | 2026-11-17 |
| R2-25 | KEDA RabbitMQ: modos `QueueLength` ou `MessageRate` | Workers | **Corrigido**: 5 modos (`QueueLength`, `MessageRate`, `DeliverGetRate`, `PublishedToDeliveredRatio`, `ExpectedQueueConsumptionTime`); todos exceto `QueueLength` exigem `http` | https://raw.githubusercontent.com/kedacore/keda-docs/main/content/docs/2.22/scalers/rabbitmq-queue.md | 2026-11-17 |
| R2-26 | KEDA Redis Lists (`listName`, `listLength`) e MSSQL (`query`, `targetValue`, `activationTargetValue`) | Workers | Confirmado | https://raw.githubusercontent.com/kedacore/keda-docs/main/content/docs/2.22/scalers/redis-lists.md ; .../mssql.md | 2026-11-17 |
| R2-27 | Integração Celery documentada nos scalers KEDA | Workers | Inconclusivo: nenhuma das 3 páginas (v2.22) menciona Celery; outras páginas do KEDA não foram buscadas | mesmas | 2026-11-17 |

Divergências da rodada 2: a nota de cancelamento afirmava precedência de Cancel sobre Pause "via busca"; a página oficial não a confirma (rótulo rebaixado). A nota de workers descrevia dois modos do scaler RabbitMQ (corrigido para cinco) e omitia que `worker_process_init` não existe nos pools threads/gevent/eventlet. A nota S0 não ressalvava que UPDLOCK anula o contorno `READCOMMITTEDLOCK`.

Pendências da rodada 2: ordem `preStop`/SIGTERM e grace incluindo `preStop` (página de Pods/API não lida); versão mínima e flag do servidor Temporal para Activity Pause; pause no Procrastinate; precisão de `max_task_queue_activities_per_second`; UPDLOCK+READPAST sob RCSI em SQL Server real; Argo `suspend`; Redis Lua/GCRA (documentação oficial não consultada).
