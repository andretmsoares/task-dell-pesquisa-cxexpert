---
title: SAQ (Simple Async Queue)
type: technology
category: task-queue
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - task-queue
  - saq
  - asyncio
sources:
  - https://github.com/tobymao/saq
  - https://github.com/tobymao/saq/blob/master/README.md
  - https://github.com/tobymao/saq/blob/master/docs/monitoring.md
  - https://github.com/tobymao/saq/blob/master/docs/comparison.md
  - https://github.com/tobymao/saq/blob/master/benchmarks/README.md
  - https://github.com/tobymao/saq/blob/master/saq/job.py
  - https://github.com/tobymao/saq/blob/master/saq/worker.py
  - https://github.com/tobymao/saq/blob/master/saq/queue/postgres.py
  - https://api.github.com/repos/tobymao/saq
---

# SAQ

Ver [[Comparativo-Task-Queues]], [[Taskiq]], [[RQ]], [[Procrastinate]], [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]].

Informações obtidas do README, dos docs e do código-fonte no GitHub (via API) em 2026-11-17. [OFICIAL]; o que não está nesses arquivos é marcado "não verificado".

## 1. Atividade

| Item | Valor |
|---|---|
| Versão | **0.26.5** (`saq/__init__.py` no HEAD; a API de releases do GitHub retorna vazio, só há tags; a tag mais recente listada foi v0.26.5). Pré-1.0 |
| Último push/commit | 2026-11-16 |
| Estrelas / contribuidores | ~902 / ~43 |
| Licença | MIT |

Fonte: https://api.github.com/repos/tobymao/saq e arquivos do repositório. Projeto pequeno (poucos contribuidores) [INFERENCIA].

## 2. Arquitetura

"Simple and performant job queueing framework built on top of asyncio and redis or postgres." Inspirado no ARQ; mais rápido que RQ/ARQ segundo o próprio projeto; Web UI opcional. Instalação por extras: `saq[redis]`, `saq[postgres]`, `saq[web]`. **Sem SQL Server.** Worker assíncrono (`concurrency` padrão 10 por processo; `--workers` para vários processos), hooks `startup/shutdown/before_process/after_process`, `CronJob` com `croniter`. Heartbeat, "sweep" de jobs travados (intervalo 60 s) e verificação de abort (1 s). Sinais SIGINT/SIGTERM, `shutdown_grace_period_s` e `cancellation_hard_deadline_s`. [OFICIAL] README, `saq/worker.py`.

## 3. Funcionalidades (código `saq/job.py`)

| Tema | Achado |
|---|---|
| Timeout | `timeout` por job, **padrão 10 s** (0 = desabilitado) |
| Retry/backoff | `retries` (padrão 1), `retry_delay`, `retry_backoff` (True = exponencial com jitter; número = atraso máximo) |
| Prioridade / grupo | `priority` e `group_key` ("only one job per group can be active at any time") **somente no backend Postgres** (`priorities` padrão (0, 32767) no `PostgresQueue`). No Redis não há prioridade |
| Concorrência | Global por worker (`concurrency`); por tipo: `group_key` (Postgres) = no máximo 1 ativo por grupo; limite N>1 por tipo não nativo |
| Agendamento | `scheduled=epoch` por job; `CronJob(function, cron, unique=True, ...)` — `unique` evita duplicar na mesma fila. **Garantia contra duplicação entre réplicas**: com Postgres há advisory locks para coordenar (sweep/schedule); no Redis, a doc lida não descreve explicitamente [não verificado] |
| Timezone | Não verificado (usa croniter; nada documentado nos arquivos lidos) |
| Status/progresso | `Status`: new, queued, active, aborting, aborted, failed, complete. Campos `progress` (0.0-1.0), `meta`, `attempts`, `error` (stack trace), `worker_id`, `touched`; `job.update()` serve de heartbeat |
| Cancelamento | `abort` (estados `aborting`→`aborted`); o worker consulta a cada 1 s e cancela a asyncio task; jobs cancelados por redeploy são tratados diferente de falha (README) |
| Pause/resume | Não encontrado |
| Recuperação | Heartbeat + **sweep** de jobs travados; "more robust failure handling" segundo o README; semântica exata (at-least-once vs at-most-once) **não verificada** — validar em PoC |
| Dashboard | **Web UI embutida** (`--web`, porta 8080, basic auth por `AUTH_USER`/`AUTH_PASSWORD`) e **montável em FastAPI/Starlette** (`saq.web.starlette.saq_web`) |
| FastAPI | Async nativo; UI montável no app FastAPI; produzir jobs com `await queue.enqueue(...)` |
| Prometheus/OTel | Não encontrados nos arquivos lidos |

## 4. Benchmarks (do próprio projeto; fonte interessada)

N=1000, segundos. `docs/comparison.md`: SAQ enqueue 0,180 / noop 0,920 / sleep 2,822; ARQ 0,543 / 5,009 / 5,014; RQ 0,486 / 14,94 / 58,90. `benchmarks/README.md` (mais novo): SAQ enqueue 0,095 / noop 0,405 / sleep 2,924; SAQ-Postgres 0,135 / 0,508 / 2,825; ARQ 0,157 / 5,022 / 29,59; RQ 0,219 / 15,10 / 80,07. **Divergência**: os dois arquivos do mesmo repositório mostram números diferentes para o mesmo benchmark; tratar como [OFICIAL-parcial, autoria interessada], não como benchmark independente. O benchmark independente de Steven Yue não inclui SAQ.

## 5. Limitações

1. Pré-1.0 e pequeno; documentação concisa; poucos detalhes de garantias.
2. Prioridade/grupo só em Postgres; sem SQL Server.
3. Async-only (tarefas devem ser `async def`).
4. Sem pause/resume, sem Prometheus/OTel documentados.
5. Timeout padrão de 10 s e retries=1: configurações para análises longas precisam ser explícitas.

## 6. Avaliação

Interessante pela UI embutida em FastAPI, status/progresso/abort nativos e pela opção Postgres, mas com menos maturidade e menos evidência de comportamento sob falha que Celery/Dramatiq. Candidato a PoC secundário. Disponibilidade de Redis/Postgres na Dell: [DELL-NAO-CONFIRMADO].

Validação cruzada 2026-11-17: versão 0.26.5 e licença MIT confirmadas no PyPI. Ver [[Validacao-Cruzada]].
