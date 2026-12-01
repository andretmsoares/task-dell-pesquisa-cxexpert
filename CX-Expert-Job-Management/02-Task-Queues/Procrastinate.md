---
title: Procrastinate
type: technology
category: task-queue
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - task-queue
  - procrastinate
  - postgresql
sources:
  - https://procrastinate.readthedocs.io/en/stable/
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/advanced/cancellation.md
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/advanced/cron.md
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/advanced/locks.md
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/advanced/queueing_locks.md
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/advanced/priorities.md
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/advanced/retry.md
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/advanced/shutdown.md
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/advanced/events.md
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/production/retry_stalled_jobs.md
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/production/monitoring.md
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/production/concurrency.md
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/basics/connector.md
  - https://api.github.com/repos/procrastinate-org/procrastinate
  - https://github.com/steventen/python_queue_benchmark
  - https://raw.githubusercontent.com/procrastinate-org/procrastinate/main/procrastinate/sql/schema.sql
  - https://raw.githubusercontent.com/procrastinate-org/procrastinate/main/docs/howto/advanced/cron.md
  - https://raw.githubusercontent.com/procrastinate-org/procrastinate/main/docs/howto/advanced/cancellation.md
---

# Procrastinate

Ver [[Comparativo-Task-Queues]], [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]]. Comparação com outras filas baseadas em banco (Huey com Postgres, SAQ com Postgres) em [[Comparativo-Task-Queues]], seção "Filas baseadas em banco".

## 1. Resumo e atividade (verificado em 2026-11-17)

"Open-source Python 3.10+ distributed task processing library ... leveraging PostgreSQL 13+ to store task definitions, manage locks and dispatch tasks." Jobs são linhas em tabelas (`procrastinate_jobs`, `procrastinate_events`...). [OFICIAL] https://procrastinate.readthedocs.io/en/stable/

| Item | Valor | Fonte |
|---|---|---|
| Versão atual / release | **3.11.0**, 2026-11-10 | [OFICIAL] https://api.github.com/repos/procrastinate-org/procrastinate/releases/latest |
| Último push | 2026-11-16 | API GitHub |
| Estrelas / contribuidores | ~1,46 mil / ~90 | API GitHub |
| Licença | MIT | API GitHub |

Observação: a documentação em Markdown foi lida no branch `main` do GitHub (pode estar à frente da versão estável publicada no Read the Docs) [INFERENCIA].

## 2. PostgreSQL vs necessidade de SQL Server

- O backend é **exclusivamente PostgreSQL 13+**. Conectores: `PsycopgConnector` e `AiopgConnector` (assíncronos; únicos que rodam workers); `SyncPsycopgConnector`, `Psycopg2Connector`, `SQLAlchemyPsycopg2Connector` (somente para *deferir* jobs). [OFICIAL] howto/basics/connector.md
- O CX Expert usa **SQL Server**. Procrastinate **não funciona sobre SQL Server**. Adotá-lo significa **adicionar um PostgreSQL** como componente de fila/estado de jobs, ao lado do SQL Server de negócio. Consequências [INFERENCIA]: (a) perde-se a possibilidade de enfileirar o job na **mesma transação** do dado de negócio (não há transação distribuída entre os dois bancos), exigindo padrão outbox/idempotência; (b) dois bancos para operar/backup; (c) disponibilidade de PostgreSQL gerenciado ou instalável no KOB: [DELL-NAO-CONFIRMADO].
- Vantagem: elimina Redis/RabbitMQ; durabilidade e backup vêm do Postgres; consultas SQL diretas ao estado dos jobs.
- Mecanismos de despacho: `LISTEN/NOTIFY` + polling (`fetch_job_polling_interval`; `listen_notify=False` desativa). `FOR UPDATE OF jobs SKIP LOCKED` **confirmado** no schema SQL (`procrastinate/sql/schema.sql`, linha ~277) na validação cruzada 2026-11-17 `[OFICIAL]`.

## 3. Funcionalidades solicitadas

| Tema | Achado | Fonte |
|---|---|---|
| Prioridade | Inteiro (positivo/negativo), maior = preferido, padrão 0. **Aviso**: sob carga contínua, job de prioridade baixa pode esperar "months" (starvation) | [OFICIAL] priorities.md |
| Concorrência global | `procrastinate worker --concurrency=N` (sub-workers assíncronos por processo); padrão 1 job por worker; mais réplicas = mais throughput | [OFICIAL] concurrency.md |
| Concorrência por tipo | Não há limite global nativo por tipo. Ferramentas: **filas** (workers dedicados por fila, `--queues`), **`lock`** (jobs com o mesmo lock nunca rodam simultaneamente, ordenados por prioridade/idade; modos `ordered` e `mutex`) e **`queueing_lock`** (no máx. 1 job `todo` com a chave; `AlreadyEnqueued` ao tentar duplicar). Combinar `queueing_lock` + `lock` = no máximo 1 rodando e 1 aguardando | [OFICIAL] locks.md, queueing_locks.md |
| Retry/backoff | `@app.task(retry=RetryStrategy(max_attempts, exponential_wait=5, retry_exceptions={...}))` → 5 s, 25 s, 125 s ...; sem `max_attempts` retenta **indefinidamente**; sem `retry_exceptions` retenta qualquer exceção | [OFICIAL] retry.md |
| Timeout | **Não encontrado** nas páginas lidas (somente `shutdown_graceful_timeout` do worker) | Não verificado |
| Agendamento | `schedule_at`/`schedule_in`; `@app.periodic(cron="...")` (5 campos, 6º opcional para segundos); **o banco garante que cada período seja deferido uma única vez mesmo com vários workers** (HA: basta um worker ativo); timezone por `tzinfo="Europe/Paris"` (padrão UTC; horários inexistentes/duplicados no DST agendados 1x / 2x); worker que sobe recupera períodos perdidos, mas "a task that is more than 10 minutes late will not be deferred" (configurável). Os workers fazem o agendamento: **sem worker, sem cron** | [OFICIAL] cron.md, schedule.md |
| Pause/resume | Não encontrado | Não suportado |
| Cancelar pendente | `app.job_manager.cancel_job_by_id(id[, delete_job=True])` | [OFICIAL] cancellation.md |
| Cancelar em execução | `cancel_job_by_id(id, abort=True)` marca para **abort cooperativo**: tarefa sync verifica `context.should_abort()` e levanta `JobAborted`; tarefa async recebe `asyncio.CancelledError`. Worker recebe NOTIFY e também faz polling enquanto houver job rodando. Job abortado **não é retentado**. Não mata thread/processo | [OFICIAL] cancellation.md |
| Persistência/recuperação | Estado no Postgres. Workers fazem heartbeat (10 s); se o worker morre (SIGKILL/2º SIGTERM), jobs ficam em `doing` "forever" até você **agendar uma tarefa periódica `retry_stalled_jobs`** (usando `get_stalled_jobs`/`retry_job`); isso **não é automático** | [OFICIAL] retry_stalled_jobs.md |
| Garantia | Fila durável (Postgres). Com a tarefa de stalled jobs: **at-least-once**; sem ela, job travado em `doing` (nem perdido nem reexecutado) | [INFERENCIA] |
| Status/progresso | Status em tabela (`todo`, `doing`, `failed` e outros confirmados nas páginas lidas; lista completa de status não verificada), tabela de eventos `procrastinate_events` (deferred, started, deferred_for_retry, failed, succeeded, cancelled, scheduled), `list_jobs`, shell experimental. Progresso customizado não nativo (pode-se gravar em tabela própria) | [OFICIAL] events.md, monitoring.md |
| Shutdown | SIGINT/SIGTERM = graceful; `shutdown_graceful_timeout` aborta o restante; não há kill forçado interno (deixa ao Kubernetes) | [OFICIAL] shutdown.md |
| Middleware | Task middleware e worker middleware (sync/async) | [OFICIAL] middleware.md |
| FastAPI | Sem integração FastAPI oficial; "works with ASGI frameworks" e Django. Async-first: `await task.defer_async()` no lifespan/endpoint | [OFICIAL] overview; resto [INFERENCIA] |
| Dashboard | Shell CLI e healthchecks; **"The administration web portal: Not yet, maybe someday."** | [OFICIAL] monitoring.md |
| Prometheus/OTel | Não documentados; erros vão para logs (Sentry via logging integration). Como o estado está em tabelas SQL, métricas podem ser derivadas por query (exporter próprio) [INFERENCIA] | |

## 4. Benchmark independente

27,46 s para 20.000 no-ops/10 workers (Postgres); enfileirar 17,51 s (o mais lento ao enfileirar). [BENCHMARK-INDEP] https://github.com/steventen/python_queue_benchmark (acessado 2026-11-17; mesmas ressalvas). Postgres como broker custa throughput, o que é provavelmente aceitável para análises longas [HIPOTESE].

## 5. Limitações e pontos negativos

1. **PostgreSQL obrigatório** (conflito com SQL Server).
2. Cron depende de workers ativos; jobs com mais de 10 min de atraso não são retroativos por padrão.
3. Recuperação de jobs travados exige tarefa periódica própria.
4. Sem pause/resume, sem timeout nativo documentado, sem UI web, sem métricas prontas.
5. Retry padrão indefinido se não definir `max_attempts`.
6. Starvation por prioridade; `lock` ordenado pode bloquear fila inteira por um job agendado para o futuro.
7. Comunidade pequena (~90 contribuidores) mas ativa.

## 6. Pontos fortes

Estado transacional e consultável por SQL; cron sem duplicação com réplicas (resolvido pelo banco); locks e `queueing_lock` resolvem "não rodar análise duplicada/concorrente" de forma declarativa; cancelamento cooperativo; sem broker extra. Caso a infraestrutura já ofereça PostgreSQL, é uma opção forte para a [[Recomendacao-Arquitetural]].

Validação cruzada 2026-11-17: confirmados v3.11.0 (2026-11-10), MIT, cron em UTC com `tzinfo`, deferimento único por período com vários workers, limite de 10 min para tarefas atrasadas, abort cooperativo (`abort=True`, sem retry de job abortado), `lock` (modos ordered/mutex), starvation de prioridade ("months"), retry sem `max_attempts` indefinido e `retry_stalled_jobs` manual (heartbeat de 10 s). Timeout por tarefa: nenhum parâmetro encontrado em `tasks.py`/`app.py` (apenas `shutdown_graceful_timeout` e `stalled_worker_timeout`), coerente com a nota. Pause/resume: não encontrado. Ver [[Validacao-Cruzada]].
