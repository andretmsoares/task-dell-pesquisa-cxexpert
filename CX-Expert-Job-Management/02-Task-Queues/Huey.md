---
title: Huey
type: technology
category: task-queue
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - task-queue
  - huey
sources:
  - https://huey.readthedocs.io/en/latest/
  - https://huey.readthedocs.io/en/latest/guide.html
  - https://huey.readthedocs.io/en/latest/consumer.html
  - https://api.github.com/repos/coleifer/huey
  - https://github.com/steventen/python_queue_benchmark
---

# Huey

Ver [[Comparativo-Task-Queues]], [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]].

## 1. Atividade (verificado em 2026-11-17)

| Item | Valor | Fonte |
|---|---|---|
| Versão atual | **3.5.4**, release 2026-11-01 | [OFICIAL] https://api.github.com/repos/coleifer/huey/releases/latest |
| Último push | 2026-11-05 | API GitHub |
| Estrelas / contribuidores | ~6,06 mil / ~72 | API GitHub |
| Licença | MIT | API GitHub |
| Mantenedor | Essencialmente um autor (coleifer) [INFERENCIA, histórico não quantificado] | |

## 2. Arquitetura

"A lightweight alternative" com zero dependências além de `redis-py` (Redis) ou `psycopg` (Postgres). **Armazenamentos**: Redis (ou Valkey/Redict), **PostgreSQL**, SQLite, sistema de arquivos e memória. O **consumer** (`huey_consumer`) executa tarefas em **threads (padrão), processos (`-k process`) ou greenlets (`-k greenlet`)**; padrão **1 worker** (`-w`); scheduler interno verifica a cada 1 s (`-s`, até 60). Health check reinicia workers mortos (10 s). Fila = lista; schedule = sorted set; resultados em hash (`RedisHuey`) ou chaves com expiração (`RedisExpireHuey`, padrão 86400 s). [OFICIAL] https://huey.readthedocs.io/en/latest/ , guide.html, consumer.html. **Sem SQL Server.** Há `PostgresHuey`, `SqliteHuey`.

## 3. Funcionalidades

| Tema | Achado | Fonte |
|---|---|---|
| Retry/backoff | `retries`, `retry_delay`, **`retry_backoff` (multiplicador; ex. 10, 20, 40 s)**; `RetryTask(delay=...)` explícito | [OFICIAL] guide.html |
| Timeout | `timeout` por tarefa em segundos. Process workers: `SIGALRM`; greenlet: `gevent.Timeout`; **threads NÃO suportam timeout duro** (só cooperativo `task.check_timeout()`) | [OFICIAL] guide.html |
| Prioridade | Inteiro por tarefa/chamada; maior primeiro; padrão 0; **Redis exige `PriorityRedisHuey`/`PriorityRedisExpireHuey`** (o `RedisHuey` simples não suporta) | [OFICIAL] guide.html |
| Concorrência global | `-w N` workers por consumer (+ várias instâncias) | [OFICIAL] consumer.html |
| Concorrência por tipo | Lock de tarefa (API exata não confirmada nesta leitura): impede execuções concorrentes do mesmo lock; segunda tentativa levanta `TaskLockedException` e **não executa**; `ttl` de lock para consumer morto (Redis 7.4+/Valkey 9+). Limite N>1 por tipo: não nativo | [OFICIAL] guide.html |
| Agendamento | `delay`/`eta`, `schedule`, `periodic_task(crontab(...))` com granularidade de **1 minuto**. **Timezone: "o guia não cobre timezones"** (não verificado) | [OFICIAL] guide.html |
| Duplicação cron em réplicas | **"It is crucial that only one consumer be configured to enqueue periodic tasks"**; os demais devem usar `-n/--no-periodic`. Sem outra salvaguarda | [OFICIAL] consumer.html |
| Pause/resume | Revoke/restore de uma instância ou de **todas as instâncias de uma tarefa** (efeito "pausa" do tipo); para periódicas `revoke_once` e `revoke_until` (datetime). Não pausa fila nem worker | [OFICIAL] guide.html |
| Cancelar pendente | `Result.revoke()` apenas **antes de começar**; reversível com `restore()` | [OFICIAL] guide.html |
| Cancelar em execução | Não ("provided the task has not started executing yet"). Há `CancelExecution` levantada de dentro da tarefa (uso interno/cooperativo) | [OFICIAL] guide.html |
| Persistência/recuperação | Depende do storage. **"Huey does not guarantee at-least-once delivery of messages, and does not do acknowledgement of completed tasks."** Se o consumer é terminado no meio de uma tarefa, "those tasks will be lost". `SIGNAL_INTERRUPTED` permite re-enfileirar; `SIGTERM` interrompe tarefas, `SIGINT` é o desligamento gracioso (invertível com `--graceful-signal=TERM`), `--shutdown-timeout` | [OFICIAL] consumer.html |
| Garantia | **At-most-once** (explícito na doc) | [OFICIAL] |
| Status/progresso | Resultado por `Result.get()`; progresso customizado não encontrado nas páginas lidas | Não verificado |
| FastAPI | Sem integração; API síncrona para enfileirar; padrão API→Huey→consumer [INFERENCIA] | |
| Dashboard/Prometheus/OTel | Não encontrados nas páginas lidas; **sinais** (`SIGNAL_ERROR`, `SIGNAL_TIMEOUT`, `SIGNAL_INTERRUPTED`) executados síncronamente no consumer servem de gancho para métricas customizadas | [OFICIAL] guide.html; resto não verificado |

## 4. Benchmark independente

Huey (threads) 4,15 s; (processos) 3,62 s para 20.000 no-ops/10 workers; enfileirar 2,40 s. [BENCHMARK-INDEP] https://github.com/steventen/python_queue_benchmark (mesmas ressalvas).

## 5. Limitações

1. **Sem acks e sem at-least-once**: perda de tarefa em crash/rollout; inadequado como único mecanismo para "análise não pode se perder" sem reenqueue próprio.
2. Cancelamento só antes de iniciar; timeouts duros só em processos/greenlets.
3. Cron só de um consumer (config manual `-n`); sem proteção contra duplicação; granularidade de minuto.
4. Sem catálogo de jobs nem UI oficial; pouca observabilidade pronta.
5. Mantenedor único; ecossistema pequeno.
6. Sem SQL Server.

## 6. Quando faria sentido

Tarefas leves, tolerantes a perda ou reconstruíveis (ex.: notificações), ou como ferramenta de apoio. Para o CX Expert, a ausência de acks é o ponto decisivo contra, salvo se a aplicação reenfileirar sozinha jobs que ficam "running" no banco de negócio [INFERENCIA]. Redis/Postgres na Dell: [DELL-NAO-CONFIRMADO].

Validação cruzada 2026-11-17: versão 3.5.4 (2026-11-01) e MIT confirmadas pela API do GitHub e PyPI. Ver [[Validacao-Cruzada]].
