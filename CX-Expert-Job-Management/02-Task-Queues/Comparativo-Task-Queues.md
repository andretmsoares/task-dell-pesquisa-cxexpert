---
title: Comparativo Task Queues
type: comparison
category: task-queue
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - task-queue
  - comparison
sources:
  - https://docs.celeryq.dev/en/stable/userguide/workers.html
  - https://www.rabbitmq.com/docs/quorum-queues
  - https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/
  - https://dramatiq.io/guide.html
  - https://python-rq.org/docs/
  - https://taskiq-python.github.io/guide/scheduling-tasks.html
  - https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/advanced/cron.md
  - https://huey.readthedocs.io/en/latest/consumer.html
  - https://github.com/agronholm/apscheduler
  - https://github.com/tobymao/saq
  - https://github.com/steventen/python_queue_benchmark
  - https://api.github.com/repos/celery/celery
  - https://pypi.org/pypi/rq/json
  - https://raw.githubusercontent.com/taskiq-python/taskiq/master/taskiq/receiver/receiver.py
  - https://api.github.com/repos/sibson/redbeat/releases/latest
---

# Comparativo de Task Queues e Schedulers

Notas por ferramenta: [[Celery]], [[Celery-RabbitMQ]], [[Celery-Redis]], [[Dramatiq]], [[RQ]], [[Taskiq]], [[Procrastinate]], [[Huey]], [[APScheduler]], [[SAQ]]. Conceitos transversais: [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]]. Matriz global (inclui orquestradores): [[Matriz-Comparativa]]. Decisão final: [[Recomendacao-Arquitetural]].

Classificação: **Nativo / Configurável / Implementação adicional / Parcial / Não suportado**. Rótulos de evidência: [OFICIAL], [BENCHMARK-INDEP], [COMUNIDADE], [INFERENCIA], [HIPOTESE], [DELL-NAO-CONFIRMADO].

## 1. Distinções obrigatórias

| Operação | Significado | Quem faz o quê |
|---|---|---|
| **Pausar fila** | Parar de entregar mensagens de uma fila; mensagens ficam guardadas | Celery: `cancel_consumer` nos workers (a fila no broker não é pausada). RQ: `rq suspend` (todos os workers do Redis). Huey: revoke de tipo de tarefa. Demais: não encontrado |
| **Pausar worker** | Um worker para de pegar trabalho novo (e termina o atual) | Warm shutdown/SIGTERM em quase todos; Celery remote control |
| **Suspender workflow** | Congelar uma cadeia/DAG no meio | Nenhuma fila de tarefas avaliada oferece. Orquestradores (ver [[Matriz-Comparativa]]) |
| **Cancelar execução** | Interromper um job que já roda | Celery: `revoke(terminate=True)` (mata processo filho); RQ: `send_stop_job_command`; Procrastinate: abort cooperativo; SAQ: abort; Dramatiq: pacote de terceiros; Taskiq: pacote de terceiros; Huey: não |
| **Pausar agendamento** | Desligar o gatilho | APScheduler `pause_job`; Huey `revoke_until` |

## 2. Atividade dos repositórios (verificada em 2026-11-17 via API do GitHub e PyPI)

| Ferramenta | Versão atual | Última release | Último push | Estrelas | Licença |
|---|---|---|---|---|---|
| Celery | 5.7.0 | 2026-11-05 | 2026-11-17 | ~29,2 mil | BSD-3-Clause (PyPI) |
| Flower | 2.2.0 | 2026-09-22 (PyPI) | n/d | n/d | BSD |
| Dramatiq | 2.2.1 | 2026-09-02 | 2026-11-10 | ~5,3 mil | LGPL-3.0+ |
| RQ | 3.0 | 2026-10-28 | 2026-11-14 | ~10,7 mil | BSD-2-Clause (PyPI; corrigido na validação cruzada) |
| Taskiq | 0.13.0 | 2026-09-26 | 2026-11-07 | ~2,4 mil | MIT |
| Procrastinate | 3.11.0 | 2026-11-10 | 2026-11-16 | ~1,46 mil | MIT |
| Huey | 3.5.4 | 2026-11-01 | 2026-11-05 | ~6,06 mil | MIT |
| APScheduler | 3.11.3 (4.0.0a6 pré-release, 2025-04) | 2026-06-28 | 2026-10-26 | ~7,7 mil | MIT |
| SAQ | 0.26.5 (tag; sem releases no GitHub) | n/d | 2026-11-16 | ~902 | MIT |
| RedBeat | v2.4.2 (2026-07-27, API do GitHub; validação cruzada) | 2026-07-27 | 2026-10-09 | ~1,06 mil | Apache-2.0 |

Fontes: `https://api.github.com/repos/<org>/<repo>` e `/releases/latest`, https://pypi.org/pypi/celery/json, https://pypi.org/pypi/dramatiq/json, https://pypi.org/pypi/flower/json (acesso 2026-11-17). Todas as ferramentas têm atividade recente; as menos maduras são Taskiq (0.x), SAQ (0.x) e APScheduler 4.x (alpha). ARQ (python-arq/arq, v0.28.0 de 2026-04-16, MIT) foi vista de passagem e não foi aprofundada.

## 3. Matriz comparativa

Legenda das colunas: C+R = Celery+RabbitMQ; C+Rd = Celery+Redis; Dram = Dramatiq; Tskq = Taskiq; Proc = Procrastinate; APS = APScheduler 3.x.

| Critério | C+R | C+Rd | Dram | RQ | Tskq | Proc | Huey | APS | SAQ |
|---|---|---|---|---|---|---|---|---|---|
| Backends | RabbitMQ | Redis | RabbitMQ, Redis | Redis | RMQ, Redis, NATS, SQS, Kafka, PG (3º) | PostgreSQL | Redis, PG, SQLite | Memória/SQL/Mongo | Redis, PG |
| SQL Server | Não suportado (broker); backend `db+mssql` não verificado | idem | Não suportado | Não suportado | Não suportado | Não suportado | Não suportado | Não verificado | Não suportado |
| Prioridade | Configurável (classic x-max-priority; quorum estrita só RMQ 4.3+) | Parcial (emulada, 4 degraus) | Parcial (por worker; RMQ max_priority) | Parcial (ordem de filas) | Configurável (só aio-pika) | Nativo (int; risco de starvation) | Configurável (precisa PriorityRedisHuey) | Não suportado | Parcial (só Postgres) |
| Concorrência global | Parcial (por worker, soma) | Parcial | Parcial | Parcial (nº workers) | Parcial | Parcial | Parcial | Parcial (pool/max_instances) | Parcial |
| Concorrência por tipo | Implementação adicional (filas/workers dedicados; rate_limit é por worker) | idem | Configurável (ConcurrentRateLimiter distribuído) | Nativo (RateLimit v3.0, global entre workers) | Implementação adicional | Configurável (lock/queueing_lock/filas) | Parcial (lock por tarefa) | Parcial (`max_instances` por job, só no processo) | Parcial (`group_key`, só PG) |
| Cron + timezone | Configurável (Beat; `timezone`) | idem | Implementação adicional (APScheduler) | Parcial (CronScheduler novo; tz local; rq-scheduler estagnado) | Configurável (labels/sources; `cron_offset`) | Nativo (`tzinfo`) | Parcial (crontab 1 min; tz não documentado) | Nativo (3.x) | Parcial (CronJob; tz não verificado) |
| Sem duplicar cron entre réplicas | Implementação adicional (1 Beat ou RedBeat) | Configurável (RedBeat lock) | Implementação adicional | Parcial (1 scheduler/fila com failover 15 min) | Implementação adicional ("only one instance") | **Nativo** (banco garante 1x por período) | Implementação adicional (`-n` nos demais) | Implementação adicional (3.x); 4.x tem leases (alfa) | Parcial (advisory locks PG; Redis não verificado) |
| Sob demanda | Nativo | Nativo | Nativo | Nativo | Nativo | Nativo | Nativo | Parcial (agenda; não é fila) | Nativo |
| Retry/backoff | Nativo | Nativo | Nativo (20 tentativas padrão) | Parcial (lista de intervalos; exige scheduler) | Configurável (SmartRetryMiddleware) | Nativo (`exponential_wait`) | Nativo (`retry_backoff`) | Não suportado | Nativo |
| Timeout | Nativo (hard/soft) | Nativo | Nativo (10 min, best-effort) | Nativo (`job_timeout`) | Parcial (label `timeout`, pouco documentado) | Não verificado | Parcial (duro só em processo/greenlet) | Não suportado | Nativo (padrão 10 s) |
| Pausar fila | Parcial (`cancel_consumer`) | Parcial | Não suportado | Parcial (`rq suspend` global) | Não suportado | Não suportado | Parcial (revoke por tipo) | Parcial (pausar jobs/scheduler) | Não suportado |
| Cancelar pendente | Parcial (revoke em memória) | Parcial | Configurável (abort de terceiro) | Nativo | Implementação adicional | Nativo | Nativo (antes de iniciar) | Nativo (remove job) | Nativo |
| Cancelar em execução | Parcial (terminate mata processo) | Parcial | Configurável (dramatiq-abort, terceiros) | Nativo (`send_stop_job_command`) | Implementação adicional (taskiq-cancellation 0.0.1) | Nativo cooperativo (`abort=True`) | Não suportado | Não suportado | Nativo (abort) |
| Excluir job | Implementação adicional | idem | Parcial (DLQ/requeue) | Nativo (`job.delete()`) | Implementação adicional | Nativo (`delete_job=True`) | Parcial (revoke) | Nativo (remove job) | Parcial (não verificado) |
| Persistência/recuperação após queda de pod | Configurável (acks_late + reject/retry_on_worker_lost + quorum) | Parcial (depende de AOF; recuperação em ~visibility timeout) | Nativo/Configurável (ack/requeue; heartbeat no Redis) | Parcial (abandonado → failed; sem reexecução) | Configurável (depende de ack_type e broker) | Configurável (precisa tarefa `retry_stalled_jobs`) | **Não suportado** (sem ack; perde tarefa) | Parcial (job store; 3.x sem coordenação) | Parcial (heartbeat + sweep; semântica não verificada) |
| Garantia de execução | At-most-once (padrão) / at-least-once (acks_late) | idem, mais fraco | At-least-once | At-most-once efetivo [INFERENCIA] | Depende do ack_type; padrão do core `when_saved` (divergência no aio-pika) | At-least-once com stalled retry | At-most-once (explícito) | n/a | Não verificada |
| Status e progresso | Configurável (result backend + `update_state`; PENDING ambíguo) | idem | Parcial (Results middleware; sem progresso) | Nativo (`job.meta`) | Configurável (`ProgressTracker`, backend adequado) | Parcial (tabelas e eventos; sem progresso nativo) | Parcial (resultado) | Não suportado | Nativo (`progress`, `meta`, status) |
| FastAPI | Configurável (padrão de projeto) | idem | Parcial (sync; threadpool) | Parcial (sync) | **Nativo** (`taskiq-fastapi`) | Configurável (async-first) | Parcial (sync) | Configurável (lifespan) | Nativo-ish (UI montável no FastAPI; async) |
| UI/Dashboard | Configurável (Flower) | idem | Não suportado (oficial) | Configurável (rq-dashboard separado) | Parcial (dashboard de terceiros) | Parcial (shell CLI; portal "not yet") | Não suportado | Não suportado | Nativo (Web UI) |
| Prometheus | Configurável (via Flower) | idem | Nativo (middleware) | Implementação adicional (exporter não verificado) | Nativo (middleware) | Implementação adicional (SQL/exporter) | Implementação adicional | Implementação adicional | Não verificado |
| Tracing OTel | Configurável (instrumentação contrib) | idem | Não verificado | Não verificado | Nativo (instrumentor) | Implementação adicional | Não verificado | Não verificado | Não verificado |
| Dependências externas | RabbitMQ + backend + Beat + Flower | Redis + Beat/RedBeat + Flower | RMQ ou Redis + APS | Redis | RMQ/Redis + scheduler | PostgreSQL | Redis/PG | opcional DB | Redis ou PG |
| Complexidade operacional | Alta [INFERENCIA] | Média-alta | Média | Baixa-média | Média | Média (um banco novo) | Baixa | Baixa | Baixa-média |

Nota: onde a tabela diz "não verificado", a funcionalidade não foi encontrada nos documentos oficiais abertos; isso **não prova ausência**. Detalhes e fontes por célula estão nas notas individuais.

## 4. Benchmarks independentes (cautela)

Steven Yue, jun/2024 (atualizado 2025-11-01), M2 Pro 16 GB, Redis (Procrastinate em PostgreSQL), 20.000 no-ops, 10 workers, tempo total em segundos. [BENCHMARK-INDEP] https://github.com/steventen/python_queue_benchmark e https://stevenyue.com/blogs/exploring-python-task-queue-libraries-with-load-test (acesso 2026-11-17):

| Taskiq | Dramatiq (padrão 10p×8t) | Huey (proc/threads) | Celery (threads/proc) | Procrastinate | ARQ | RQ |
|---|---|---|---|---|---|---|
| 2,03 | 1,53 (4,12-4,35 em outras configs) | 3,62 / 4,15 | 11,68 / 17,60 | 27,46 | 35,37 | 51,05 |

Limitações: versões não informadas (podem estar defasadas), jobs no-op (o autor diz não serem realistas), uma máquina de laptop, sem teste de falha, sem RabbitMQ, sem SAQ. Mede **overhead de gerenciamento**, irrelevante para análises de minutos [HIPOTESE]. Benchmarks do SAQ (do próprio projeto) estão em [[SAQ]] e divergem entre arquivos. Não foram encontrados benchmarks verificáveis de Celery+RabbitMQ vs Celery+Redis; ver plano de medição em [[Metricas]].

## 5. Filas baseadas em banco (Procrastinate, SAQ-Postgres, Huey-Postgres, APScheduler 4.x)

Procrastinate exige PostgreSQL; Huey e SAQ suportam Postgres como opção; APScheduler 4.x suporta PostgreSQL/MySQL/SQLite/MongoDB. **Nenhuma ferramenta avaliada usa SQL Server como backend de fila.** Opções para o CX Expert [INFERENCIA]:
1. Fila em Redis/RabbitMQ + tabela de jobs no SQL Server escrita pela aplicação (modelo híbrido, mais código próprio).
2. Fila em PostgreSQL (Procrastinate) mantendo SQL Server para dados de negócio: um banco a mais; sem transação conjunta.
Disponibilidade de Redis/RabbitMQ/PostgreSQL no ambiente corporativo: [DELL-NAO-CONFIRMADO] (tratado por outro agente em 04-Infraestrutura-Dell).

## 6. Divergências e incertezas encontradas

1. Dramatiq: dramatiq.io mostra 2.2.0; PyPI/GitHub mostram 2.2.1 (2026-09-02). Backoff: tabela em ms vs "15 seconds".
2. Taskiq: padrão de ack é `WHEN_SAVED` no código do core (confirmado em receiver.py na validação cruzada 2026-11-17: `ack_type or AcknowledgeType.WHEN_SAVED`); o README do aio-pika que dizia `when_received` não pôde ser reconfirmado (o README atual não traz a palavra "ack"), então a divergência permanece inconclusiva para o broker aio-pika.
3. Celery: priority em quorum queues: doc do Celery cita `x-max-priority` (ignorado em quorum); estrita só no RabbitMQ 4.3+.
4. SAQ: números de benchmark diferentes em `docs/comparison.md` e `benchmarks/README.md`.
5. Celery: GitHub classifica a licença como NOASSERTION/Other; PyPI declara BSD-3-Clause. RQ: BSD-2-Clause, confirmado pelo PyPI na validação cruzada 2026-11-17.
6. Dramatiq: doc diz prioridade só vale depois de consumida, mas existe `max_priority` no broker RabbitMQ (escalas inversas).

## 7. Conclusão e shortlist

Critérios decisivos para o CX Expert (perda de job, duplicação, cancelamento em execução, cron sem duplicar entre réplicas, estado/progresso por API, FastAPI, SQL Server):

| Candidato | Veredito | Por quê |
|---|---|---|
| **Celery + RabbitMQ (+ Beat único ou RedBeat, Flower)** | **Shortlist** | Maior maturidade e ecossistema; acks/redelivery robustos; retry/timeout/progresso nativos; observabilidade (Flower, OTel). Pontos fracos: Beat único, cancelamento por kill, sem concorrência global por tipo, sem catálogo de jobs (construir na aplicação), muitos settings |
| **Procrastinate** | **Shortlist (condicionada à disponibilidade de PostgreSQL)** | Resolve nativamente cron sem duplicação entre réplicas, locks/queueing_lock, cancel/abort cooperativo, retry exponencial, estado em SQL consultável, sem broker. Contras: PostgreSQL obrigatório (SQL Server não serve), sem pause, sem UI/métricas, recuperação de stalled jobs manual, timeout não verificado |
| **Dramatiq (+ RabbitMQ) + scheduler com lock** | **Shortlist secundária** | Defaults de retry/timeout/DLQ melhores que o Celery, Prometheus embutido. Contras: cron/cancel/UI dependem de terceiros, LGPL, comunidade menor |
| **Taskiq (+ RabbitMQ quorum)** | **Acompanhar / PoC opcional** | Melhor integração FastAPI async, OTel/Prometheus, retries. Contras: 0.x, scheduler único, sem cancelamento, ack default incerto |
| **Celery + Redis** | Não preferir ao RabbitMQ | Mesma API, garantias mais fracas (visibility timeout 1 h, perda por persistência, prioridade aproximada). Aceitável só se Redis for o único serviço disponível e com AOF |
| SAQ | Reserva | Boa UI/progresso/abort e Postgres, mas pré-1.0 e pouca evidência de garantias |
| RQ | Não recomendado como solução principal | Recuperação (abandonado → failed), agendamento por fila, pause global; v3.0 recente com breaking changes. RateLimit v3.0 é interessante |
| Huey | Descartar para o caso principal | At-most-once explícito, sem acks, cancelamento só antes de iniciar |
| APScheduler | Apenas como gatilho auxiliar | 3.x sem coordenação multi-réplica; 4.x é alfa |

Combinações necessárias: **nenhuma ferramenta de fila atende sozinha** a "limite de concorrência global por tipo", "pause real de execução" e "catálogo de jobs": todas exigem uma **tabela de jobs própria** (por exemplo no SQL Server) e, para cancelamento, **cooperação da tarefa** (flag verificada periodicamente) [INFERENCIA]. Se esses requisitos forem inegociáveis, avaliar os orquestradores (Temporal, Prefect etc.) em [[Matriz-Comparativa]] e [[Recomendacao-Arquitetural]] antes de decidir.

PoCs sugeridos: (1) matar pod durante análise longa e durante ack; (2) rollout do Deployment com análise em curso; (3) cron disparando com 2-3 réplicas; (4) cancelar execução e verificar cleanup; (5) duas réplicas pegando o mesmo job; ver [[Metricas]] e [[Recuperacao-de-Falhas]].

Validação cruzada 2026-11-17: todas as versões, datas e licenças da tabela da seção 2 foram reconferidas (API do GitHub e PyPI) e coincidem, exceto RQ (BSD-2-Clause, corrigido) e RedBeat (v2.4.2, preenchido). APScheduler 4.x segue só em alfa (4.0.0a6 no PyPI). Ver [[Validacao-Cruzada]].
