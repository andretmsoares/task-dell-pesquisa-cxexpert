---
title: RQ (Redis Queue)
type: technology
category: task-queue
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - task-queue
  - rq
  - redis
sources:
  - https://python-rq.org/docs/
  - https://python-rq.org/docs/workers/
  - https://python-rq.org/docs/jobs/
  - https://python-rq.org/docs/exceptions/
  - https://python-rq.org/docs/scheduling/
  - https://python-rq.org/docs/monitoring/
  - https://github.com/rq/rq
  - https://api.github.com/repos/rq/rq/releases/latest
  - https://api.github.com/repos/rq/rq-scheduler
  - https://api.github.com/repos/Parallels/rq-dashboard
  - https://github.com/steventen/python_queue_benchmark
  - https://pypi.org/pypi/rq/json
  - https://raw.githubusercontent.com/rq/rq/master/rq/defaults.py
---

# RQ (Redis Queue)

Ver [[Comparativo-Task-Queues]], [[Celery-Redis]], [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]].

## 1. Atividade (verificado em 2026-11-17)

| Item | Valor | Fonte |
|---|---|---|
| Versão atual | **v3.0** (2026-10-28). Anteriores: v2.12 (2026-08-30), v2.11 (2026-08-17), v2.10 (2026-06-20) | [OFICIAL] https://api.github.com/repos/rq/rq/releases |
| Último push | 2026-11-14 | https://api.github.com/repos/rq/rq |
| Estrelas / contribuidores | ~10,7 mil / ~383 | API GitHub |
| Requisitos | Redis >= 5 ou Valkey >= 7.2; `redis-py` >= 5.0.1 (v3.0) | [OFICIAL] https://github.com/rq/rq (README) e notas da v3.0 |
| Licença | **BSD-2-Clause** (PyPI `license_expression`; arquivo LICENSE com "Copyright 2012 Vincent Driessen"; a API do GitHub retorna NOASSERTION) | [OFICIAL] https://pypi.org/pypi/rq/json (validação cruzada 2026-11-17) |
| rq-scheduler (separado) | v0.14 (2024-10-29), MIT, último push 2025-05-17: **estagnado** | [OFICIAL] API GitHub |
| rq-dashboard (Parallels) | v0.9.1 (2026-11-06) | [OFICIAL] API GitHub |

A v3.0 traz **breaking changes** relevantes (SpawnWorker exige POSIX, `CronScheduler` agora avalia cron em **timezone local** em vez de UTC, novo status `READY_TO_ENQUEUE`, etc.). Quem adotar RQ deve ler as notas de release. [OFICIAL] https://api.github.com/repos/rq/rq/releases/latest (corpo da release).

## 2. Arquitetura

Redis é o único backend (filas, jobs, registries, workers). Um **worker** executa um job por vez; para cada job ele faz **fork** de um "work horse" ("fail-safe context"); concorrência = mais workers (`rq worker-pool high default low -n 3`). Só roda em sistemas com `fork()` (Windows: usar SimpleWorker; SpawnWorker usa `posix_spawn`). Serializer padrão é **pickle**, que o README alerta não ser seguro. [OFICIAL] https://python-rq.org/docs/workers/ e README.

## 3. Funcionalidades

| Tema | Achado | Fonte |
|---|---|---|
| Prioridade | **Ordem das filas**: workers leem filas na ordem informada (`high default low`); estratégias `default`, `random`, `round_robin` (fair, não prioridade estrita). Não há prioridade por job dentro da fila (só `at_front=True`) | [OFICIAL] workers, docs |
| Concorrência global | Nº de workers (processos) | [OFICIAL] |
| Concorrência por tipo | **Novo na v3.0**: `queue.enqueue(func, rate_limit=RateLimit(key=..., concurrency=N))`; limite compartilhado entre todos os workers e filas no mesmo Redis; excedentes ficam em status `rate_limited` e entram na fila em ordem de enqueue; conclusão/falha/cancelamento/exclusão libera o slot. **Não está documentado** o que acontece com o slot se o worker morre no meio do job | [OFICIAL] https://python-rq.org/docs/#concurrency-rate-limits |
| Retry/backoff | `Retry(max=3, interval=[10,30,60])` (lista = backoff manual; sem exponencial automático); qualquer `interval` exige `--with-scheduler` | [OFICIAL] exceptions |
| Timeout | `job_timeout` (segundos ou '1h'); worker mata work horse e marca `failed` | [OFICIAL] docs/jobs |
| Agendamento | `enqueue_at`/`enqueue_in` guardados em `ScheduledJobRegistry`; scheduler roda dentro do worker (`--with-scheduler`), verifica a cada 1 s; **"Only a single scheduler can run for a specific queue at any one time"**, com failover: schedulers ociosos checam a cada 15 min se há scheduler ativo. Datetime ingênuo vira timezone local. Cron: `CronScheduler` (v3.0, pouca documentação lida) ou rq-scheduler (estagnado) | [OFICIAL] scheduling + release v3.0 |
| Pause/resume | `rq suspend`/`rq resume`: pausam **todos** os workers do banco Redis (não por fila); jobs em andamento terminam | [OFICIAL] docs |
| Cancelamento pendente | `job.cancel()` (remove da fila, vai para `CanceledJobRegistry`; não deleta); `job.delete()` remove do Redis | [OFICIAL] jobs |
| Cancelamento em execução | `send_stop_job_command()` para o job em execução (vai ao FailedJobRegistry, sem retry automático); v3.0 adiciona `send_stop_execution_command()` | [OFICIAL] jobs e release 3.0 |
| Persistência/recuperação | Estado no Redis (dependente de RDB/AOF, ver [[Celery-Redis]] seção 3). **Jobs abandonados** (worker morto) são coletados pela manutenção de outro worker e **movidos para FailedJobRegistry**, não reexecutados automaticamente; manutenção a cada 600 s por padrão (`--maintenance-interval`) | [OFICIAL] exceptions, workers |
| Garantia | Efetivamente **at-most-once por padrão** (job tirado da fila é movido para StartedJobRegistry; se worker morre, vai para failed) e at-least-once só se você reenfileirar manualmente/`work_horse_killed_handler`. Classificação do agente | [INFERENCIA] com base nos comportamentos oficiais; a doc não declara a garantia |
| Status/progresso | Status: queued, started, finished, failed, deferred, scheduled, stopped, canceled, `rate_limited`. Progresso: `job.meta` + `save_meta()` (padrão oficial) | [OFICIAL] jobs |
| FastAPI | Sem integração oficial; síncrono (enfileirar bloqueia brevemente); API enfileira, worker em Deployment separado [INFERENCIA]. Workers exigem Linux/fork | |
| Dashboard | `rq info` (CLI) e **rq-dashboard** (projeto separado, Flask; "lightweight web-based monitor") | [OFICIAL] monitoring |
| Prometheus/OTel | Não documentados nas páginas lidas; exportadores de terceiros existem na comunidade, **não verificados**; sem instrumentação OTel no repositório contrib | Não verificado |
| Dependências | Reentrega de dependências com `depends_on`/`Dependency(allow_failure=True)` | [OFICIAL] |

## 4. Benchmark independente

RQ foi o mais lento: 51,05 s para 20.000 no-ops com 10 workers (via worker-pool); enfileirar 4,03 s. O autor avisa que o worker-pool era recente. [BENCHMARK-INDEP] https://github.com/steventen/python_queue_benchmark. O benchmark do próprio SAQ (autoria concorrente) também mostra RQ como o mais lento (noop 15 s, sleep 59-80 s para N=1000). [OFICIAL-parcial/concorrente] https://github.com/tobymao/saq (docs/comparison.md e benchmarks/README.md). O modelo fork-por-job explica o overhead [INFERENCIA]. Para análises longas, o overhead pode ser irrelevante.

## 5. Limitações para cenários distribuídos mais complexos

1. Só Redis; durabilidade depende de AOF/RDB; sem broker alternativo.
2. Sem recuperação automática de job abandonado (vai para failed): requer sua rotina de reenqueue + idempotência.
3. Sem prioridade por job; pausa só global (`rq suspend`).
4. Agendamento: um scheduler por fila (failover lento, 15 min); `CronScheduler` novo e mudou de UTC para timezone local; rq-scheduler estagnado.
5. Sem workflow (apenas `depends_on`), sem UI rica oficial (dashboard separado).
6. Linux/fork; pickle; v3.0 com breaking changes recentes.
7. Backoff exponencial não nativo.

## 6. Quando faria sentido

Cargas simples, Python síncrono, já com Redis, aceitando o modelo de falha → failed. Para o CX Expert exige muita implementação adicional em recuperação e cancelamento/agendamento distribuído. Disponibilidade de Redis na Dell: [DELL-NAO-CONFIRMADO].

Validação cruzada 2026-11-17: versão v3.0 (2026-10-28) e ~10,7 mil estrelas confirmadas pela API do GitHub; licença corrigida de "BSD sem variante" para BSD-2-Clause (PyPI); confirmado na release que o `CronScheduler` v3.0 avalia cron em fuso local e que há o status `READY_TO_ENQUEUE`; `failure_ttl` padrão 1 ano e maintenance 600 s confirmados em rq/defaults.py. A página python-rq.org/docs/workers não descreve o que ocorre quando o worker morre abruptamente (permanece não verificado). Ver [[Validacao-Cruzada]].
