---
title: Matriz Comparativa
type: comparison
category: decision
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - matriz
  - comparacao
sources:
  - https://kubernetes.io/docs/concepts/workloads/controllers/job/
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
  - https://docs.temporal.io/temporal-service/persistence
  - https://docs.celeryq.dev/en/stable/userguide/workers.html
  - https://docs.hatchet.run/home/cron-runs
  - https://pypi.org/pypi/celery/json
---

# Matriz Comparativa (seção 9 das Instruções)

Consolidação independente de [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]], [[Garantias-de-Execucao]], [[Recuperacao-de-Falhas]], [[Retry-e-Backoff]], [[Idempotencia]] e [[Servicos-Gerenciados]]. Critérios e pesos: [[Criterios-de-Decisao]]; nota ponderada: [[Matriz-Ponderada]]; decisão: [[Recomendacao-Arquitetural]].

**Legenda** (conforme [[Padrao-de-Documentacao]]): **N** = Nativo, **C** = Configurável (configuração/componente adicional), **I** = Implementação adicional (código próprio), **P** = Parcial, **X** = Não suportado, **?** = não verificado em fonte oficial (não prova ausência). Observações curtas ao lado de cada classe.

**Colunas**: [[Celery-RabbitMQ]] · [[Celery-Redis]] · [[Dramatiq]] · [[RQ]] · [[Temporal]] · [[Prefect]] · [[Airflow]] · [[Kubernetes-Jobs]] · [[Argo-Workflows]].

> [!warning] Aviso de verificação
> As células vêm das notas dos outros agentes, cruzadas entre si. Só foram **re-verificados por este agente** (2026-11-17): Celery revoke/statedb/cancel_consumer, versão e licença do Celery, SQL Server ausente na persistência do Temporal, cron do Hatchet (UTC), parâmetros de K8s Job/CronJob. O restante mantém o rótulo original. Nada aqui é confirmado na Dell.

| Critério | Celery + RabbitMQ | Celery + Redis | Dramatiq | RQ | Temporal | Prefect | Airflow | K8s Jobs/CronJobs | Argo Workflows |
|---|---|---|---|---|---|---|---|---|---|
| Integração Python | N: biblioteca Python | N | N | N | N: SDK oficial | N | N: DAGs em Python | I: cliente `kubernetes` | I: REST/YAML; SDK Python de terceiros não avaliado |
| Integração FastAPI | C: sem integração oficial; API publica com `send_task`, workers em Deployment próprio | C: idem | P: sync, roda em threadpool | P: sync | C: cliente no lifespan; sem guia oficial | C: cliente Python | C: via REST API | I: API do K8s | I: REST do Argo Server (não verificado) |
| Persistência de jobs | C: durável com quorum + mensagens duráveis + confirms; catálogo consultável não existe | P: depende de RDB/AOF; eviction pode corromper | C: broker durável; DLQ por 7 dias | P: Redis; registries com TTL | N: event history em Postgres/MySQL/Cassandra | N: Postgres (SQLite dev) | N: Postgres/MySQL | P: objeto no etcd até o TTL | N: CRD no etcd; archive opcional |
| Prioridade | C: `x-max-priority`; estrita em quorum só no RabbitMQ 4.3+ (divergência) | P: emulada, poucos níveis, aproximada | P: por worker; só entre mensagens já consumidas | P: ordem das filas | C: priority keys, best-effort | C: por work queue | C: `priority_weight` | C: só com Kueue (CRDs) | P: prioridade na fila de sincronização/lock; sem fila global |
| Concorrência global | P: soma dos `--concurrency`; sem teto central | P: idem | P: soma de threads/processos | P: nº de workers | C: slots por worker; soma na Task Queue | N: limite do work pool | N: `parallelism`/pools | C: quota do Kueue; sem Kueue, I | N: `parallelism` do controller |
| Concorrência por tipo | I: filas dedicadas ou semáforo próprio; `rate_limit` é por worker (confirmado) | I: idem | C: `ConcurrentRateLimiter` | C: RateLimit novo na v3.0, não re-verificado | P: Task Queues separadas ou semáforo no código | C: limites nomeados/tags | N: pools | C: ClusterQueue por tipo (Kueue); quota é em recursos | N: semáforos/mutex |
| Agendamento cron | C: Beat (processo único) + `timezone` | C: Beat/RedBeat | I: precisa de APScheduler | P: CronScheduler novo; `rq-scheduler` estagnado | N: Schedules com timezone e overlap policy | N: cron/interval/RRule | N: timetables | N: CronJob (`timeZone` estável desde 1.27, confirmado) | N: CronWorkflow com `timezone` |
| Execução sob demanda | N: `delay`/`apply_async` | N | N | N | N: `start_workflow` | N: `run_deployment` | P: REST/CLI; overhead de DagRun | I: criar Job via API | N: criar Workflow |
| Retry/backoff | N: `autoretry_for`, `retry_backoff`, jitter | N | N: 20 tentativas padrão, backoff exponencial | P: lista de intervalos; exige scheduler | N: retry policy por activity | N | N | N: `backoffLimit` padrão 6, atraso 10 s dobrando, teto 10 min (confirmado); só nível de pod | N: `retryStrategy` |
| Timeout | N: hard/soft time limit (não vale em pool solo/threads) | N | N: 10 min padrão, best-effort | N: `job_timeout` | N: 4 tipos | N (parâmetro exato não verificado) | N: `execution_timeout` | N: `activeDeadlineSeconds` (precedência sobre backoffLimit, confirmado) | C: `activeDeadlineSeconds` (não verificado na página de retry) |
| Pause/resume | P: só `cancel_consumer` nos workers (fila segue no broker); sem pause de execução | P: idem | X: nada oficial | P: `rq suspend` global | N: Workflow Pause (1.30+, flag; Cloud só por convite), pause de Schedule e de Activity | P: pausa de work queue e schedule; run não verificado | P: pausa de DAG | P: `suspend` do Job (SIGTERM aos pods, confirmado) e do CronJob | N: suspend/resume |
| Cancelamento em execução | P: `revoke(terminate=True)` mata o processo filho (confirmado); doc o chama de último recurso | P: idem | C: `dramatiq-abort` de terceiros | N: `send_stop_job_command` | N: cancel gracioso exige heartbeat; terminate | N: depende de worker/infra compatível; relatos de runs presas em CANCELLING `[COMUNIDADE]` | P: marca failed/kill de task | P: delete/suspend, sem compensação | N: stop/terminate |
| Exclusão de jobs | I: não há remoção por ID no broker; `purge` esvazia a fila | I: idem | P: DLQ/requeue | N: `job.delete()` | P: retenção do namespace/batch (não verificado) | ? | N: UI/API `[INFERENCIA]` | N: delete + TTL | N: delete + TTL |
| Consulta de status | C: result backend; `PENDING` é ambíguo (id desconhecido) | C: idem | P: middleware Results | N | N: `describe` | N | N | P: só contagens do Job | N |
| Progresso customizado | C: `update_state` com meta | C: idem | I: sem progresso nativo | N: `job.meta` | N: Query (rejeitada se pausado) | I | I: XCom/logs | I: o pod grava em banco | I |
| Recuperação após falhas | C: `acks_late` + `reject_on_worker_lost` + quorum; tarefa "veneno" pode sumir após 20 redeliveries | P: visibility timeout 1 h por padrão; reentrega espúria | N: ack só no fim; reentrega pelo broker | P: abandonado vai para Failed, sem reexecução automática documentada | N: replay do histórico; activity at-least-once | P: runs zombie detectadas por heartbeat/automação | N: zombies retentadas | P: novo pod até `backoffLimit`; Job `Failed` não reinicia | N: retry por passo; controller reconcilia |
| Escalabilidade horizontal | N: workers; Beat único | N | N | N: scheduler por fila | N: workers e servidor escaláveis | C: Postgres + Redis | N | N: depende do cluster; pressão no etcd com muitos Jobs | P: controller único (hot-standby) |
| UI/Dashboard | C: Flower (componente à parte) | C: Flower | X: sem UI oficial | C: `rq-dashboard` separado | N | N | N | X: só dashboards do cluster | N |
| Prometheus/Grafana | C: via Flower (não nativo) | C: idem | N: middleware Prometheus | I: exporter não verificado | C: métricas + dashboards comunitários | ? | C: StatsD/OTel | C: kube-state-metrics `[INFERENCIA]` | N: porta de métricas do controller |
| Logs e tracing | C: eventos + instrumentação OTel contrib | C | ? | ? | C | N: logs/UI | N: logs por task | C: logs de pods; coleta externa | C: artifacts/logs de pods |
| Compatibilidade Kubernetes | N: Deployments (API, worker, Beat, Flower); possibilidade técnica, Dell não confirmada | N: idem | N | N | N: Helm; 4 serviços + banco | N: worker K8s | N: Helm; chart exige K8s >= 1.30.13 `[OFICIAL via [[Imagens-Aprovadas]]]` | N: nativo | N: nativo; CRDs cluster-scoped |
| Dependências externas | RabbitMQ (+ result backend + Beat + Flower) | Redis (+ Beat/RedBeat + Flower) | RabbitMQ ou Redis (+ APScheduler) | Redis | PostgreSQL/MySQL (+ ES opcional); 4 serviços | Postgres (+ Redis p/ escala) | Postgres/MySQL (+ broker p/ Celery) | Nenhuma; Kueue = CRDs | Opcional Postgres/MySQL; CRDs |
| Complexidade operacional | Alta `[INFERENCIA]` | Média-alta | Média | Baixa-média | Alta | Média | Alta | Baixa (nativo) / média (+Kueue) | Média-alta |
| Licenciamento | BSD-3-Clause (Celery, PyPI confirmado) + RabbitMQ MPL 2.0 (Broadcom; edição comercial à parte) | BSD-3 (Celery) + Redis: BSD até 7.2; RSAL/SSPL em 7.4+; AGPLv3 como opção no 8+; Valkey BSD. Parecer jurídico Dell necessário | **LGPL-3.0+** (não é permissiva; a nota [[Licencas-e-Custos]] a chamou de permissiva por inferência, ver divergências) | BSD (variante não confirmada) | MIT (servidor); Cloud pago | Apache-2.0; RBAC/SSO só no Cloud Enterprise | Apache-2.0 | Apache-2.0 | Apache-2.0 (CNCF graduado) |
| **Extra**: cron sem duplicar entre réplicas | I: um Beat (`replicas: 1`) ou RedBeat; chave de disparo única no catálogo | C: RedBeat com lock | I | P: 1 scheduler por fila, failover ~15 min | N: Schedule único + overlap policy | N | C: `max_active_runs`; scheduler HA por locks de linha | P: `Forbid`, mas doc admite 0 ou 2 Jobs (confirmado) | N: `concurrencyPolicy`; DST pode executar 0/1/2 vezes |
| **Extra**: SQL Server oficial | X (broker); catálogo na aplicação | X | X | X | X (confirmado) | X | X (removido no 2.9.0, não re-verificado) | n/a (sem banco) | X (archive) |

## Colunas extras (resumo)

Fontes: [[Taskiq]], [[Procrastinate]], [[Hatchet]], [[Restate]], [[Huey]], [[SAQ]], [[APScheduler]]. Mesma legenda. Estas ferramentas têm menos evidência e várias são 0.x.

| Critério | Taskiq | Procrastinate | Hatchet | Restate | Huey | SAQ | APScheduler |
|---|---|---|---|---|---|---|---|
| Backend | RabbitMQ, Redis, NATS, SQS, Kafka | **PostgreSQL 13+ obrigatório** | **Postgres** (+RabbitMQ opcional) | Journal próprio (+S3 em cluster) | Redis, PG, SQLite | Redis, PG | Memória/SQL/Mongo |
| Persistência | C: depende do broker e do ack_type (divergência `when_saved` vs `when_received`) | N: linhas no Postgres | N | N: journal | X: sem ack, perde tarefa | P: heartbeat + sweep, semântica não verificada | P: job store; 3.x sem coordenação |
| Prioridade | C: só aio-pika | N: inteiro; risco de starvation | P: 3 níveis, só no mesmo workflow | ? | C: precisa PriorityRedisHuey | P: só Postgres | X |
| Concorrência global | P | P: `--concurrency` por worker | N: slots + chave constante | ? | P | P | P |
| Concorrência por tipo | I | C: `lock`/`queueing_lock`/filas | N: chave CEL + `max_runs` | ? | P: lock por tarefa | P: `group_key` (PG) | P: `max_instances` só no processo |
| Cron | C | N: `tzinfo`; banco garante 1x por período | P: só UTC (confirmado); ticks perdidos com o engine fora não são repostos (confirmado) | I | P: sem timezone documentado | P | N (3.x) |
| Retry/backoff | C | N: `exponential_wait` | N | N (detalhes ?) | N | N | X |
| Timeout | P | ? (não encontrado) | N: `execution_timeout` padrão 60 s, `schedule_timeout` 5 min (validação cruzada) | ? | P | N | X |
| Pause/resume | X | X | P: pausa por workflow (`pause(queue_ttl=...)`), não por run (validação cruzada) | N | P: revoke por tipo | X | P: pausar job/scheduler |
| Cancelar em execução | I: pacote 0.0.1 | N: cooperativo (`abort=True`) | N: cooperativo | N: cancel/kill | X | N: abort | X |
| Status/progresso | C: `ProgressTracker` | P: tabelas/eventos; sem progresso nativo | N status; progresso I | N | P | N | X |
| FastAPI | N: `taskiq-fastapi` | C: async-first, sem guia oficial | C | ? | P: sync | N-ish: UI montável | C: lifespan |
| UI/Prometheus | P / N | P (shell; portal "not yet") / I | N / N | N / ? | X | N / ? | X / I |
| Licença | MIT | MIT | MIT | **BUSL 1.1** | MIT | MIT | MIT |
| Maturidade | 0.13 | 3.11, comunidade pequena (~90 contrib.) | 0.114 (0.x) | 1.8 | 3.5 | 0.26 (0.x) | 3.11 (4.x alfa) |

Pontos sem fonte no extra: timeout do Procrastinate e prioridade/concorrência do Restate, marcados "?". Atualização pós-validação cruzada (2026-11-17, ver [[Validacao-Cruzada]]): pausa e timeouts do Hatchet foram verificados e as células acima já refletem isso.

## Leitura crítica
1. Nenhuma coluna é "Nativo" em tudo. As combinações de requisitos críticos para o CX Expert (limite por tipo + cancelar em execução + cron sem duplicar + sobreviver a restart) só ficam todas **Nativas** em [[Temporal]] (exceto limite por tipo, Parcial) e, com ressalvas, em Hatchet e Argo.
2. A diferença entre "pausar fila", "pausar worker", "suspender workflow" e "cancelar execução" foi preservada; a linha "Pause/resume" mistura só o que a ferramenta chama de pausa. Detalhe em [[Criterios-de-Decisao]] seção 4.
3. SQL Server: coluna a coluna, ninguém o suporta como backend. Ver restrição central em [[Criterios-de-Decisao]].
