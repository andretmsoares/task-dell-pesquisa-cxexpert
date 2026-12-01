---
title: Hatchet
type: technology
category: workflow-orchestration
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - orchestration
  - hatchet
  - postgres
sources:
  - https://github.com/hatchet-dev/hatchet
  - https://api.github.com/repos/hatchet-dev/hatchet/releases/latest
  - https://docs.hatchet.run/home/concurrency
  - https://docs.hatchet.run/home/cron-runs
  - https://docs.hatchet.run/home/priority
  - https://docs.hatchet.run/home/cancellation
  - https://docs.hatchet.run/home/retry-policies
  - https://docs.hatchet.run/self-hosting
  - https://hatchet.run/pricing
  - https://docs.hatchet.run/v1/pausing-workflows
  - https://docs.hatchet.run/v1/timeouts
---

# Hatchet

Parte de [[Comparativo-Orchestrators]]. Relacionadas: [[Temporal]], [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]], [[Comparativo-Task-Queues]].

## Resumo

Motor de orquestração de tarefas em background, agentes de IA e workflows duráveis, que usa **Postgres como camada de durabilidade** (RabbitMQ opcional). Combina o modelo "fila de tarefas" (retries, cron, prioridade, rate limit, concorrência) com DAGs e durable tasks. É o candidato com melhor proporção "recursos de fila + UI" por componente de infraestrutura.

- Versão verificada: **v0.114.2**, publicada em 2026-10-26 `[OFICIAL]` (https://api.github.com/repos/hatchet-dev/hatchet/releases/latest, acesso 2026-11-17). Versão 0.x: **API ainda não estabilizada em 1.0**; verificar compatibilidade a cada upgrade `[INFERENCIA]`.
- Licença **MIT**, ~8,3 mil estrelas; SDKs Python, TypeScript, Go e Ruby `[OFICIAL]` (https://github.com/hatchet-dev/hatchet).

## Modelo de execução e persistência

- Workers (nossos pods) conectam por gRPC ao engine; tarefas e eventos persistem em Postgres, incluindo observabilidade `[OFICIAL]` (README e https://docs.hatchet.run/self-hosting).
- Tipos: tarefas simples, DAGs, durable tasks (pausam/retomam por sleep e esperas de evento).
- Postgres precisa ser fornecido; SQL Server não é suportado. Disponibilidade de Postgres na Dell: [DELL-NAO-CONFIRMADO].

## Retry, backoff, timeout

- `retries=N`; `backoff_factor` e `backoff_max`; `NonRetryableError` e `RetryAfterError` `[OFICIAL]` (https://docs.hatchet.run/home/retry-policies). Exemplo oficial: fator 2, teto 10 s → 2, 4, 8, 10, 10... s.
- Timeouts: `execution_timeout` (padrão **60 s**) e `schedule_timeout` (padrão **5 min**), definidos no decorador da task (Python aceita `timedelta`) `[OFICIAL]` (https://docs.hatchet.run/v1/timeouts, verificado na validação cruzada 2026-11-17). Ver [[Retry-e-Backoff]].

## Agendamento e sob demanda

- Cron em **UTC** (5 ou 6 campos); definido no código (`on_crons`) ou **dinamicamente via API**/dashboard; nome+expressão únicos; apagar um trigger não cancela instâncias em curso `[OFICIAL]` (https://docs.hatchet.run/home/cron-runs).
- Se o **engine** estiver fora na hora do tick, a ocorrência é **pulada e não repetida**; se só os workers estiverem fora, a run é criada e espera na fila (mesma fonte). Sobreposição: nova instância ou política de concorrência. **Timezone não é nativo** (precisa converter para UTC) → não atende "timezone" plenamente; DST exige tratamento próprio.
- Execução sob demanda: SDK/API (`run`, `run_no_wait`); runs agendadas para data específica existem ("scheduled runs") `[OFICIAL, parcial]`.

## Concorrência e prioridade

- **Concorrência** por chave CEL: `max_runs` por chave com estratégias `GROUP_ROUND_ROBIN` (enfileira por grupo e rodízio), `CANCEL_IN_PROGRESS`, `CANCEL_NEWEST`; chave constante dá limite global por workflow; chave por `input.tipo` dá limite por tipo `[OFICIAL]` (https://docs.hatchet.run/home/concurrency).
- **Prioridade**: 3 níveis (1 baixa, 2 média, 3 alta), por run ou padrão do workflow; só ordena runs **do mesmo workflow**, sem garantia entre workflows diferentes `[OFICIAL]` (https://docs.hatchet.run/home/priority). Limitação relevante para filas heterogêneas.
- Slots por worker e rate limiting (inclusive dinâmico por usuário) `[OFICIAL]` (README).

## Cancelamento e pausa

- Cancelamento é **cooperativo**: o worker recebe o sinal; em Python tarefas síncronas consultam `ctx.is_cancelled`, assíncronas usam `ctx.aio_cancel()` `[OFICIAL]` (https://docs.hatchet.run/home/cancellation). Cancelar também ocorre por desligamento gracioso e pela estratégia `CANCEL_IN_PROGRESS`.
- **Pausa de workflow** existe `[OFICIAL]` (https://docs.hatchet.run/v1/pausing-workflows, validação cruzada 2026-11-17): `pause(queue_ttl=..., paused_workflow_cron_run_queue_behavior=..., paused_workflow_scheduled_run_queue_behavior=...)` e `unpause()` (async: `aio_pause`/`aio_unpause`); para novas runs daquele workflow em todos os workers; runs em curso **não** são interrompidas; runs por evento/manual ficam na fila até o `queue_ttl` (dashboard sugere 24 h; expiradas são canceladas); cron e agendadas usam `QUEUE` (padrão) ou `DROP`. É diferente de **pausar um worker** (só aquele worker para de pegar tarefas). Não é suspensão de uma run individual. Pausar fila: sem conceito separado de fila.

## Observabilidade

UI web em tempo real, OpenTelemetry, **métricas Prometheus**, multi-tenancy e papéis `[OFICIAL]` (README). Ver [[Metricas]].

## Integração Python/FastAPI

SDK Python com tarefas assíncronas; documentação de "lifespans" do worker (resultado de busca; não aberto). FastAPI dispara runs via cliente e consulta status pela API do Hatchet `[INFERENCIA]`.

## Infraestrutura, custos, licença

- Engine + API + dashboard + Postgres; RabbitMQ opcional; **Hatchet Lite** (imagem única) para dev ou baixo throughput; Helm para Kubernetes `[OFICIAL]` (https://docs.hatchet.run/self-hosting).
- Cloud `[OFICIAL]` (https://hatchet.run/pricing, acesso 2026-11-17): pay-as-you-go com 1 M runs/mês gratuitos, depois US$ 30 por milhão de runs (eventos US$ 5/M); retries não cobrados; limites de 100 workers; plano Custom sob cotação com SSO/RBAC/auditoria. Motor OSS MIT gratuito.

## Limitações e pontos negativos

- Projeto jovem (0.x) e comunidade bem menor que [[Temporal]]/Celery.
- Cron só em UTC e ocorrências perdidas durante queda do engine não são reexecutadas.
- Prioridade restrita a 3 níveis e por workflow.
- Pausa atua no workflow inteiro, não em uma run; `queue_ttl` obrigatório (validação cruzada 2026-11-17).
- Fila e engine dependem de Postgres: throughput limitado pelo banco `[INFERENCIA]`; desempenho não verificado por benchmark independente.

## Classificação resumida

| Requisito | Classe | Observação |
|---|---|---|
| Persistência | Nativo | Postgres |
| Prioridade | Parcial | 3 níveis, por workflow |
| Concorrência global/tipo | Nativo | CEL keys + `max_runs` |
| Cron | Nativo/Parcial | UTC apenas; dinâmico via API |
| Timezone | Implementação adicional | Converter para UTC |
| Retry/backoff | Nativo | |
| Cancelamento | Nativo (cooperativo) | |
| Pausa | Parcial | Pausa de workflow inteiro (novas runs) e de worker; não suspende run individual (validação cruzada) |
| UI/Prometheus | Nativo | |

Validação cruzada 2026-11-17: confirmados v0.114.2, MIT, cron somente UTC e ocorrência pulada (não reexecutada) se o engine estiver fora, prioridade 1/2/3 com padrão 1 e válida só entre runs de um mesmo workflow. Preenchidos pausa de workflow e timeouts (antes "não verificado"). Ver [[Validacao-Cruzada]].
