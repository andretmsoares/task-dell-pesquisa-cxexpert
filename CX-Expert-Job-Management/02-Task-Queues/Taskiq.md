---
title: Taskiq
type: technology
category: task-queue
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - task-queue
  - taskiq
  - asyncio
sources:
  - https://taskiq-python.github.io/
  - https://taskiq-python.github.io/available-components/brokers.html
  - https://taskiq-python.github.io/available-components/middlewares.html
  - https://taskiq-python.github.io/available-components/schedule-sources.html
  - https://taskiq-python.github.io/guide/scheduling-tasks.html
  - https://taskiq-python.github.io/guide/architecture-overview.html
  - https://taskiq-python.github.io/guide/cli.html
  - https://taskiq-python.github.io/guide/state-and-deps.html
  - https://taskiq-python.github.io/framework_integrations/taskiq-with-fastapi.html
  - https://github.com/taskiq-python/taskiq
  - https://github.com/taskiq-python/taskiq-aio-pika
  - https://github.com/taskiq-python/taskiq-redis
  - https://pypi.org/project/taskiq-cancellation/
  - https://api.github.com/repos/taskiq-python/taskiq
  - https://github.com/steventen/python_queue_benchmark
---

# Taskiq

Ver [[Comparativo-Task-Queues]], [[Celery]], [[Dramatiq]], [[SAQ]], [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]].

## 1. Atividade (verificado em 2026-11-17)

| Item | Valor | Fonte |
|---|---|---|
| Versão atual | **0.13.0** (2026-09-26). **Pré-1.0**: API pode mudar [INFERENCIA pelo número de versão] | [OFICIAL] https://api.github.com/repos/taskiq-python/taskiq/releases/latest |
| Último push | 2026-11-07 | API GitHub |
| Estrelas / contribuidores | ~2,4 mil / ~87 | API GitHub |
| Licença | MIT | API GitHub |
| Plugins mantidos pela equipe | taskiq-fastapi 0.5.0 (2026-04-18); taskiq-aio-pika 0.6.1 (2026-09-16); taskiq-redis 1.2.4 (2026-09-28) | API GitHub |
| Dashboard | Não oficial: danfimov/taskiq-dashboard (46 estrelas, push 2026-11-01), "broker-agnostic admin dashboard" | [COMUNIDADE] busca no GitHub |

## 2. Arquitetura

"Consider taskiq as an asyncio celery implementation." Totalmente assíncrono; roda funções sync e async, mas **não se pode enviar tarefas de forma síncrona** ("doesn't work for synchronous projects"). Componentes: broker (`kick`/`listen`), worker (CLI `taskiq worker`, padrão 2 processos), result backend (padrão `DummyResultBackend`, que **não guarda nada**), scheduler separado (`taskiq scheduler`) e middlewares. Fluxo: `kiq` → `pre_send` → `kick` → `post_send` → worker `listen` → `pre_execute` → execução → `post_execute` → salvar resultado → `post_save`. [OFICIAL] https://taskiq-python.github.io/ e architecture-overview.html

## 3. Brokers

Oficiais (pacotes separados): AioPika (RabbitMQ), Redis, NATS, SQS, Kafka. Terceiros: PostgreSQL (`taskiq-postgresql`), `taskiq-aio-sqs`, YDB, Azure Service Bus. Dev: InMemory, ZeroMQ (1 worker). **Não há broker para SQL Server.** [OFICIAL] https://taskiq-python.github.io/available-components/brokers.html

**taskiq-redis**: três tipos: PubSub e ListQueue **não suportam acks** (mensagem perdida se o worker morre); **Stream** suporta acks e é o recomendado quando durabilidade importa. Result backend Redis: use `result_ex_time` (expiração). [OFICIAL] https://github.com/taskiq-python/taskiq-redis

**taskiq-aio-pika**: prioridade de mensagens (`priority`; recomenda ler as desvantagens de filas priorizadas do RabbitMQ), filas **quorum por padrão** com `delivery_limit` (só para quorum), delays por dead-letter ou plugin de delayed exchange, retries de publicação (`kick`). [OFICIAL] https://github.com/taskiq-python/taskiq-aio-pika

## 4. Acks e garantias

Tipos (`AcknowledgeType`): `when_received`, `when_executed`, `when_saved`, `manual`. No código atual do worker o padrão é **`WHEN_SAVED`** (ack depois de salvar no result backend) e há override por label `ack_type` da tarefa. [OFICIAL] https://github.com/taskiq-python/taskiq (arquivos `taskiq/acks.py`, `taskiq/cli/worker/args.py`, `taskiq/receiver/receiver.py`, lidos via API do GitHub em 2026-11-17).

**Divergência**: o README do taskiq-aio-pika afirma que `ack_time="when_received"` é o padrão ("pode perder mensagem se o worker cair durante a tarefa") enquanto o código do worker do taskiq core define `WHEN_SAVED`. Pode haver diferença entre o que o core define e o que o broker aplica; **validar em PoC**. A página de arquitetura não descreve os tipos de ack. Em qualquer caso, "tasks can run more than once after a connection loss"; idempotência é necessária. Ver [[Garantias-de-Execucao]].

## 5. Funcionalidades solicitadas

| Tema | Achado | Fonte |
|---|---|---|
| Retry/backoff | `SimpleRetryMiddleware` (retry com mesmos parâmetros, `retry_on_error=True`) e `SmartRetryMiddleware` (`max_retries`, delay fixo, **jitter**, **backoff exponencial** com `max_delay_exponent`) | [OFICIAL] middlewares |
| Timeout | Label `timeout` na tarefa: o receiver usa `anyio.fail_after`; para tarefas sync o código loga "Timeouts for sync tasks don't work in python well" | [OFICIAL] código `receiver.py`; não consta nas páginas de docs lidas |
| Prioridade | Só no broker AioPika (RabbitMQ) | [OFICIAL] taskiq-aio-pika |
| Concorrência global | Por worker: `--workers` (padrão 2) × `--max-async-tasks` (padrão **100**), `--max-prefetch` (padrão 0), `--max-tasks-per-child` | [OFICIAL] cli.html e `args.py` |
| Concorrência por tipo | Não nativo. Filas dedicadas por broker/worker ou semáforo próprio | [INFERENCIA] |
| Agendamento | `TaskiqScheduler` com `LabelScheduleSource` (cron em labels) e `ListRedisScheduleSource`/NATS (schedules dinâmicos em runtime: `schedule_by_cron`, `schedule_by_time`, `schedule_by_interval`, `unschedule`); timezone via `cron_offset` (nome de zona ou timedelta; sem tz = UTC) | [OFICIAL] scheduling-tasks.html, schedule-sources.html |
| Duplicação entre réplicas | **"Please always run only one instance of the scheduler!"** — várias instâncias "may execute one task N times". Sem lock/eleição embutidos; exige réplica única ou lock externo | [OFICIAL] scheduling-tasks.html |
| Pause/resume | Não encontrado | Não suportado |
| Cancelamento | **Sem API nativa**. Pacote de terceiros `taskiq-cancellation` 0.0.1 (2025-11-11, Beta, MIT, estado em Redis + notificação Redis/RabbitMQ): "as the original package doesn't provide a cancellation API" | [COMUNIDADE/terceiros] https://pypi.org/project/taskiq-cancellation/ |
| Persistência/recuperação | Depende do broker/ack. RabbitMQ quorum: redelivery; Redis Stream: ack (a recuperação de mensagens pendentes de consumidor morto não foi verificada) | |
| Status/progresso | `ProgressTracker` (dependência): `set_progress(TaskState.STARTED, meta="10%")`, `get_progress()`. **No-op por padrão** em `AsyncResultBackend`; requer backend que implemente | [OFICIAL] state-and-deps.html |
| FastAPI | **`taskiq-fastapi`**: `taskiq_fastapi.init(broker, "pacote.app:app")`; `TaskiqDepends` reaproveita dependências do FastAPI na tarefa (o `Request` injetado é um mock, não o original); iniciar o broker no `lifespan` (`broker.startup()`/`shutdown()`, protegido por `if not broker.is_worker_process`). Ótimo encaixe com FastAPI assíncrono | [OFICIAL] framework_integrations |
| Prometheus | `PrometheusMiddleware` (precisa `prometheus_client`, porta configurável, ex. 9000) | [OFICIAL] middlewares |
| OpenTelemetry | `TaskiqInstrumentor` (preferido) ou `OpenTelemetryMiddleware`; auto-instrumentação | [OFICIAL] middlewares |
| Dashboard | Nenhum oficial | |

## 6. Benchmark independente

Taskiq (RedisStreamBroker) 2,03 s para 20.000 no-ops com 10 workers; enfileirar 5,97 s. [BENCHMARK-INDEP] https://github.com/steventen/python_queue_benchmark (acessado 2026-11-17; ressalvas: versões não informadas, no-op, M2 Pro). Resultado mais rápido do teste, mas mede overhead.

## 7. Limitações

1. Pré-1.0 (0.13.0), equipe pequena (~87 contribuidores) [INFERENCIA]; documentação com lacunas (acks, timeouts não documentados nas páginas lidas).
2. Sem cancelamento, pause, UI, catálogo de jobs; progresso depende de backend.
3. Scheduler único (risco de duplicação com réplicas).
4. Apenas asyncio para enviar tarefas.
5. Resultados padrão = nada (Dummy). Sem backend SQL oficial para SQL Server.
6. Garantias dependem do broker escolhido; combinações perigosas (ListQueue) perdem mensagens.

## 8. Disponibilidade na Dell

RabbitMQ ou Redis (Streams): [DELL-NAO-CONFIRMADO]. Pendente de validação interna.

Validação cruzada 2026-11-17: versão 0.13.0 (2026-09-26) e MIT confirmadas; ack padrão `AcknowledgeType.WHEN_SAVED` confirmado no core (`receiver.py`). Ver [[Validacao-Cruzada]].
