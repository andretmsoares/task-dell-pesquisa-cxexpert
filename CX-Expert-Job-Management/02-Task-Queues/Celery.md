---
title: Celery
type: technology
category: task-queue
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - task-queue
  - celery
  - python
sources:
  - https://docs.celeryq.dev/en/stable/userguide/workers.html
  - https://docs.celeryq.dev/en/stable/userguide/tasks.html
  - https://docs.celeryq.dev/en/stable/userguide/optimizing.html
  - https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html
  - https://docs.celeryq.dev/en/stable/userguide/routing.html
  - https://docs.celeryq.dev/en/stable/userguide/monitoring.html
  - https://docs.celeryq.dev/en/stable/userguide/configuration.html
  - https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/index.html
  - https://flower.readthedocs.io/en/latest/
  - https://flower.readthedocs.io/en/latest/prometheus-integration.html
  - https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/celery/celery.html
  - https://fastapi.tiangolo.com/tutorial/background-tasks/
  - https://api.github.com/repos/celery/celery
  - https://pypi.org/pypi/celery/json
  - https://pypi.org/pypi/flower/json
  - https://github.com/sibson/redbeat
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/workers.rst
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/configuration.rst
---

# Celery (visão geral de arquitetura)

Notas relacionadas: [[Celery-RabbitMQ]] | [[Celery-Redis]] | [[Comparativo-Task-Queues]] | [[Garantias-de-Execucao]] | [[Idempotencia]] | [[Retry-e-Backoff]] | [[Recuperacao-de-Falhas]] | [[Metricas]] | [[Matriz-Comparativa]] | [[Recomendacao-Arquitetural]]

## 1. Resumo

Celery é o sistema de filas de tarefas distribuídas mais usado do ecossistema Python. Ele **não é um gerenciador de jobs completo**: é uma biblioteca de workers + um protocolo de mensagens, que depende de um **broker** externo para transportar mensagens e (opcionalmente) de um **result backend** para guardar estado/resultados. Agendamento (Beat) e monitoramento (Flower) são processos separados. Quem precisa de "estado de job consultável pela API", "cancelar execução", "limite de concorrência por tipo" etc. encontra apenas parte pronta e precisa de implementação adicional (ver tabela da seção 5).

## 2. Verificação de atividade (feita em 2026-11-17)

| Item | Valor | Fonte / rótulo |
|---|---|---|
| Versão atual | **5.7.0** (nome "Collider" no README do PyPI) | [OFICIAL] https://pypi.org/pypi/celery/json (acessado 2026-11-17) |
| Última release | 2026-11-05 (tag v5.7.0). Antes: 5.7.0rc1 (18 out), 5.7.0b1 (6 out), 5.7.0a1 (22 set), 5.6.3 (26 mar) | [OFICIAL] https://api.github.com/repos/celery/celery/releases/latest e https://github.com/celery/celery/releases (acessado 2026-11-17; a página HTML não mostra o ano, o ano vem da API) |
| Último push no repositório | 2026-11-17 | [OFICIAL] https://api.github.com/repos/celery/celery |
| Estrelas / issues abertas (inclui PRs) | ~29,2 mil / 814 | idem |
| Contribuidores | ~1628 (contagem do GitHub, inclui anônimos) | [OFICIAL] API de contribuidores do GitHub, acessado 2026-11-17 |
| Licença | BSD-3-Clause (PyPI). A API do GitHub retorna "NOASSERTION"/"Other" para o arquivo LICENSE, então a classificação automática do GitHub não confirma; o PyPI declara BSD-3-Clause | [OFICIAL] https://pypi.org/pypi/celery/json |
| Flower (monitor) | 2.2.0, enviado ao PyPI em 2026-09-22, licença BSD | [OFICIAL] https://pypi.org/pypi/flower/json |

Avaliação: projeto muito ativo e maduro. Ponto de atenção: o número de issues abertas é alto (814) e há muitas combinações de broker/pool/feature com comportamentos diferentes [INFERENCIA].

## 3. Responsabilidade de cada componente

```mermaid
flowchart LR
  API[FastAPI<br/>producer] -- send_task/apply_async --> B[(Broker<br/>RabbitMQ ou Redis)]
  BEAT[Celery Beat<br/>scheduler] -- publica tarefas na hora --> B
  B -- entrega --> W[Celery Worker<br/>pool prefork/threads/gevent]
  W -- estado/resultado --> R[(Result backend<br/>Redis / SQLAlchemy / ...)]
  W -- eventos --> F[Flower<br/>UI + /metrics]
  API -- AsyncResult --> R
```

| Componente | O que faz | O que NÃO faz |
|---|---|---|
| **Celery (app + worker)** | Define tarefas, serializa mensagens, consome do broker, executa em um pool (prefork, threads, gevent, eventlet, solo), aplica retry, time limits, rate limit por worker, reporta estados. [OFICIAL] https://docs.celeryq.dev/en/stable/userguide/workers.html | Não persiste mensagens (isso é do broker); não tem catálogo central de jobs; não limita concorrência global por tipo de tarefa. |
| **Broker** (RabbitMQ, Redis, SQS...) | Armazena e entrega mensagens, roteamento, confirmação (ack), redelivery. A durabilidade das mensagens é responsabilidade dele. Brokers "stable": RabbitMQ, Redis, Amazon SQS; "experimental": Kafka, GCP Pub/Sub. [OFICIAL] https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/index.html | Não sabe o que é "job", não agenda cron, não expõe estado de negócio. |
| **Beat** | Processo agendador: a cada tick publica no broker as tarefas devidas (cron/intervalo/solar). "celery beat is a scheduler; It kicks off tasks at regular intervals." Persiste o último run em arquivo local (`celerybeat-schedule`) por padrão. [OFICIAL] https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html | Não executa tarefas; **deve haver apenas um** por schedule (ver seção 6); não impede sobreposição de execuções ("the tasks may overlap"). |
| **Flower** | UI web e API HTTP de monitoramento/administração baseada em eventos dos workers: lista workers/tarefas, revoga/termina tarefas, ajusta pool, rate limit e time limit; autenticação básica/OAuth; endpoint `/metrics` Prometheus. [OFICIAL] https://docs.celeryq.dev/en/stable/userguide/monitoring.html e https://flower.readthedocs.io/en/latest/ | Não é fonte durável de verdade: depende de eventos (`worker_send_task_events`) e o estado de histórico fica em memória do Flower (a doc consultada não descreve persistência; "não verificado"). |
| **Result backend** | Guarda estado (`PENDING`, `STARTED`, `RETRY`, `SUCCESS`, `FAILURE`, `REVOKED`, estados customizados) e resultado. Redis, SQLAlchemy (`db+postgresql://`, `db+mysql://`, `db+oracle://` aparecem na doc), etc. `result_expires` padrão 1 dia; com backend de banco o Beat precisa estar rodando para expirar. [OFICIAL] https://docs.celeryq.dev/en/stable/userguide/configuration.html | Não é um banco de jobs de negócio: ID desconhecido retorna `PENDING` (não distingue "inexistente" de "ainda na fila"). [OFICIAL] https://docs.celeryq.dev/en/stable/userguide/tasks.html |

## 4. Recursos relevantes ao CX Expert (resumo; detalhes por broker nas notas específicas)

- **Retry/backoff**: `autoretry_for`, `retry_backoff` (1,2,4,8 s...), `retry_backoff_max` (padrão 600 s), `retry_jitter` (padrão True), `max_retries` (padrão 3). [OFICIAL] https://docs.celeryq.dev/en/stable/userguide/tasks.html. Ver [[Retry-e-Backoff]].
- **Timeout**: `time_limit` (hard, mata o processo filho) e `soft_time_limit` (levanta `SoftTimeLimitExceeded`); funcionam em prefork e gevent; podem ser alterados em runtime. [OFICIAL] https://docs.celeryq.dev/en/stable/userguide/workers.html
- **Status e progresso**: `track_started=True` e `self.update_state(state='PROGRESS', meta={...})`. [OFICIAL] tasks.html
- **Concorrência**: `--concurrency` por worker (padrão = nº de CPUs; 5.7+ aceita `--concurrency=auto` em Linux, usando cota de CPU do cgroup); `--autoscale`; `--max-tasks-per-child`, `--max-memory-per-child` (prefork). [OFICIAL] workers.html. Não existe limite global ou por tipo de tarefa entre workers; `rate_limit` é "por instância de worker, não global" e tarefas limitadas ocupam slots de prefetch. [OFICIAL] tasks.html
- **Prefetch/acks**: padrão é ack antecipado (early); `task_acks_late` + `worker_prefetch_multiplier=1` para tarefas longas. [OFICIAL] https://docs.celeryq.dev/en/stable/userguide/optimizing.html
- **Shutdown**: TERM = warm shutdown (espera tarefas terminarem); QUIT = cold (mata tarefas); soft shutdown 5.5+ desabilitado por padrão (`worker_soft_shutdown_timeout`). [OFICIAL] workers.html. Relevante para rollout de pods: o `terminationGracePeriodSeconds` do pod precisa ser maior que a maior tarefa ou haver acks_late + idempotência [INFERENCIA].
- **Observabilidade**: eventos (`task-received`, `task-started`, `task-succeeded`, `task-failed`, `task-retried`, `task-revoked`...), Flower + Prometheus (`flower_events_total`, `flower_task_runtime_seconds`, `flower_worker_online`, `flower_worker_number_of_currently_executing_tasks`, `flower_worker_prefetched_tasks`, `flower_task_prefetch_time_seconds`, labels `task`, `type`, `worker`). [OFICIAL] https://flower.readthedocs.io/en/latest/prometheus-integration.html. "Prometheus monitoring is not a native part of Celery". Tracing: pacote `opentelemetry-instrumentation-celery`, que deve ser inicializado no sinal `worker_process_init` por causa do prefork. [OFICIAL] https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/celery/celery.html. Ver [[Metricas]].
- **Persistência/SQL Server**: não há broker nativo para SQL Server. O transporte SQLAlchemy do kombu documenta exemplos só para PostgreSQL e MySQL e não suporta prioridade, fanout nem TTL; a doc do Celery o descreve como *backend*, não como broker. [OFICIAL] https://docs.celeryq.dev/projects/kombu/en/stable/reference/kombu.transport.sqlalchemy.html e backends-and-brokers/index.html. Suporte de `db+mssql://` como result backend **não verificado** (a doc só lista exemplos sqlite/mysql/postgresql/oracle). SQL Server pode continuar como banco de negócio/tabela de jobs da aplicação [INFERENCIA].
- **Integração FastAPI**: não há integração oficial; a doc do FastAPI recomenda Celery quando a computação pesada não precisa compartilhar memória com o app e pode rodar em outros processos/servidores, ao custo de configuração mais complexa e de um broker (RabbitMQ ou Redis). [OFICIAL] https://fastapi.tiangolo.com/tutorial/background-tasks/ (acessado 2026-11-17). Padrão usual: API só publica (`send_task` com nome da tarefa, sem importar o código do worker), workers em Deployment separado, endpoint de status lê `AsyncResult`/banco próprio [INFERENCIA]. Detalhes em [[Celery-RabbitMQ]].

## 5. Tabela de aderência (Celery com broker apropriado)

| Requisito | Classificação | Observação |
|---|---|---|
| Fila com prioridade | Configurável | RabbitMQ: `x-max-priority`; Redis: emulado e "approximate at best"; prefetch distorce a ordem. Ver notas por broker. |
| Concorrência global | Parcial | Só por worker (`--concurrency`); global = soma de workers; sem teto central. |
| Concorrência por tipo | Implementação adicional | Roteamento para filas/workers dedicados ou semáforo próprio (ex.: lock em Redis). `rate_limit` é por worker. |
| Cron + timezone | Configurável | Beat com `timezone`; crontab recomendado para horário local fixo (DST). |
| Sem duplicar agendamento entre réplicas | Implementação adicional / Configurável | Beat único (replicas=1) ou RedBeat com lock distribuído. |
| Sob demanda | Nativo | `delay`/`apply_async`/`send_task`. |
| Pausar fila | Parcial | `cancel_consumer`/`add_consumer` nos workers (remote control); mensagens continuam no broker. |
| Pausar worker | Parcial | Idem; ou warm shutdown. Não há "pause" da execução em curso. |
| Pausar/suspender execução | Não suportado | Não há pause de tarefa em execução. |
| Cancelar pendente | Parcial | `revoke` (lista em memória dos workers; some com restart sem `--statedb`). |
| Cancelar em execução | Parcial | `revoke(terminate=True)` mata o processo filho (prefork/gevent/eventlet); a doc diz que é "last resort". |
| Excluir job | Implementação adicional | Não existe remover mensagem por ID do broker; `purge` esvazia a fila. |
| Retry com backoff | Nativo | Ver acima. |
| Timeout | Nativo | hard/soft; limites de pool. |
| Sobreviver a queda de pod | Configurável | Depende de `acks_late` + `reject_on_worker_lost`/`retry_on_worker_lost` + broker durável + idempotência. |
| Status e progresso via API | Configurável | Result backend + `update_state`; sem catálogo de jobs; PENDING ambíguo. |
| UI | Configurável | Flower (componente adicional). |
| Prometheus | Configurável | Via Flower (não nativo). |
| Tracing | Configurável | Instrumentação OpenTelemetry externa. |

## 6. Riscos de duplicação do Beat com várias réplicas

[OFICIAL] A doc exige "ensure only a single scheduler is running for a schedule at a time"; várias instâncias podem duplicar envios; `-B` embutido no worker "isn't recommended for production use". Não há modo multi-instância suportado no Beat padrão. Alternativa: **RedBeat** (Apache-2.0) guarda agenda no Redis e usa lock distribuído para impedir múltiplos Beats (`redbeat_lock_key`; pode ser desligado com `None`). [OFICIAL] https://github.com/sibson/redbeat e https://redbeat.readthedocs.io/en/latest/intro.html. A página do RedBeat não descreve failover nem `redbeat_lock_timeout`; relato de comunidade de que um erro de configuração da chave de lock num Helm chart fez dois pods agendarem tudo em dobro: [COMUNIDADE] https://python.plainenglish.io/python-celery-beat-ran-every-scheduled-job-twice-after-our-redbeat-migration-a10d31856d4e (aparece em resultado de busca; página não aberta integralmente; tratar como anedota). Mesmo com Beat único, **execuções sobrepostas** (análise do fim do dia disparando enquanto a anterior roda) exigem lock/idempotência na tarefa. Ver [[Idempotencia]].

## 7. Limitações e pontos negativos

1. Sem catálogo de jobs: `PENDING` para ID desconhecido; estado depende do result backend e expira.
2. `revoke` é em memória; `terminate` "must never be called programmatically" segundo a doc (use por administradores); cancelamento em execução mata o processo filho, sem cleanup garantido.
3. Garantias dependem de combinação de settings (`acks_late`, `reject_on_worker_lost`, prefetch) e do broker; padrões são "early ack" (risco de perda).
4. Beat é ponto único de agendamento, com complexidade de HA.
5. Funcionalidades variam por pool e broker (autoscale não funciona com quorum queues; `worker_disable_prefetch` só Redis; time limits não valem para pool solo/threads).
6. Eventos + Flower exigem que workers emitam eventos (custo e ponto adicional).
7. Código assíncrono (asyncio) não é nativo; tarefas são síncronas em pools [INFERENCIA, doc consultada trata pools prefork/threads/gevent/eventlet].
8. Não há suporte de broker para SQL Server.

## 8. Benchmark independente (cautela)

Teste de Steven Yue (junho/2024, atualizado em 2025-11-01), Redis, MacBook Pro M2 Pro 16 GB, 20.000 jobs no-op, 10 workers: Celery com threads 11,68 s, com processos 17,60 s (comparação: Huey ~3,6-4,2 s, Dramatiq ~1,5-4,4 s, Taskiq 2,03 s, RQ 51,05 s, Procrastinate 27,46 s). [BENCHMARK-INDEP] https://github.com/steventen/python_queue_benchmark e https://stevenyue.com/blogs/exploring-python-task-queue-libraries-with-load-test (acessado 2026-11-17). Versões não informadas pelo autor, jobs são no-op e o próprio autor diz que não representa cenário real. Mede overhead de gerenciamento, não a carga do CX Expert. Ver [[Metricas]].

## 9. Disponibilidade na Dell

Redis, RabbitMQ ou PostgreSQL gerenciados no ambiente: [DELL-NAO-CONFIRMADO]. Possibilidade técnica de implantação no KOB (Kubernetes) é compatível com a arquitetura (API, worker, beat, flower como Deployments): **Possibilidade técnica de implantação**, sujeita a validação interna.

Validação cruzada 2026-11-17: confirmados Celery 5.7.0 e Flower 2.2.0 (PyPI), BSD-3-Clause, `--concurrency=auto` (5.7), revoke em memória (50.000 IDs, `--statedb`), terminate só em prefork/eventlet/gevent e "never programmatically", `rate_limit` por instância de worker, Beat com um único scheduler e `-B` não recomendado em produção, perda dos last-run times, RedBeat Apache-2.0 (v2.4.2, 2026-07-27). Nenhuma correção necessária. Ver [[Validacao-Cruzada]].
