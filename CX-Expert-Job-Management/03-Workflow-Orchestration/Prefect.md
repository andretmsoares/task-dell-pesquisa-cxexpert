---
title: Prefect
type: technology
category: workflow-orchestration
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - orchestration
  - prefect
sources:
  - https://github.com/PrefectHQ/prefect
  - https://api.github.com/repos/PrefectHQ/prefect/releases/latest
  - https://www.prefect.io/docs/v3/concepts/work-pools
  - https://www.prefect.io/docs/v3/concepts/global-concurrency-limits
  - https://www.prefect.io/docs/v3/concepts/schedules
  - https://www.prefect.io/docs/v3/advanced/cancel-workflows
  - https://www.prefect.io/docs/v3/how-to-guides/workflows/retries
  - https://www.prefect.io/docs/v3/concepts/flows
  - https://www.prefect.io/docs/v3/how-to-guides/self-hosted/server-cli
  - https://www.prefect.io/pricing
---

# Prefect

Parte de [[Comparativo-Orchestrators]]. Ver também [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]]. Alternativas próximas: [[Airflow]], [[Temporal]].

## Resumo

Framework Python de orquestração (flows e tasks decorados) pensado para pipelines de dados, com modelo de **deployments + work pools + workers** que lança cada run em infraestrutura (processo, Docker, Kubernetes job). Bom em agendamento, concorrência e UI; **não é durable execution** no sentido do Temporal: se o processo do flow morre, a run vira `Crashed` e a recuperação é por retry de flow, não por replay.

- Versão verificada: **3.9.3**, publicada em 2026-11-13 `[OFICIAL]` (https://api.github.com/repos/PrefectHQ/prefect/releases/latest, acesso 2026-11-17).
- Licença: **Apache-2.0**, ~24,2 mil estrelas `[OFICIAL]` (https://github.com/PrefectHQ/prefect).

## Modelo de execução

- Flow = função Python `@flow`; Task = `@task`. Cada flow run passa por estados Scheduled, Pending, Running, Completed/Failed/Cancelled/Crashed, registrados no banco do Prefect `[OFICIAL]` (https://www.prefect.io/docs/v3/concepts/flows). Um run que nunca chega a estado terminal é um "zombie".
- **Deployment** liga o flow a um work pool; **Work pool** = canal entre deployments e workers; tipos hybrid (você roda um worker), push e managed (sem worker). Self-hosted e Cloud suportam Process, Docker, Kubernetes, ECS etc. `[OFICIAL]` (https://www.prefect.io/docs/v3/concepts/work-pools).
- Para o CX Expert `[INFERENCIA]`: o FastAPI chamaria `run_deployment(...)` por análise; um worker Kubernetes criaria um **Job do Kubernetes por run** (isolamento total, mas latência de cold start por análise).

## Persistência e recuperação

- Banco do servidor: SQLite por padrão; **PostgreSQL** para produção. Modo multi-worker exige PostgreSQL **e Redis** (mensageria, ordenação de eventos e leases de concorrência); o servidor se recusa a iniciar com os padrões em memória `[OFICIAL]` (https://www.prefect.io/docs/v3/how-to-guides/self-hosted/server-cli).
- Estado do flow vive no banco; o **código** do flow não é retomado. Falha de infraestrutura → `Crashed`; o que reexecuta é retry de flow/task, ou nova run `[OFICIAL, parcial]`.
- Persistência de resultado precisa ser habilitada (`persist_result=True`) para que retries reaproveitem resultados de subflows `[OFICIAL]` (https://www.prefect.io/docs/v3/how-to-guides/workflows/retries). Ver [[Recuperacao-de-Falhas]].

## Retry, backoff e timeout

- `retries=N` em flow e task; `retry_delay_seconds` (número ou lista), `exponential_backoff(backoff_factor=...)`, `retry_jitter_factor`, `retry_condition_fn`; padrões globais por variáveis de ambiente `[OFICIAL]` (página de retries). Timeout: flows e tasks suportam timeout (nome do parâmetro, `timeout_seconds`, não confirmado na página aberta; não verificado). Ver [[Retry-e-Backoff]].

## Agendamento e execução sob demanda

- Tipos: Cron (com `timezone`, `day_or`), Interval (com `anchor_date`) e RRule; sem expressões `R`/`H` `[OFICIAL]` (https://www.prefect.io/docs/v3/concepts/schedules).
- Tratamento de DST documentado (cron ajusta; intervalos abaixo de 24 h seguem UTC).
- O serviço **Scheduler** do servidor cria runs `Scheduled` à frente (no máximo 100, até 100 dias, ao menos 3, cobertura de 1 h); alterar a schedule apaga e recria as runs não iniciadas (mesma fonte). Duplicidade com várias réplicas de servidor: não verificado.
- "Pausar" schedule = `active=False` na schedule; mantém a configuração (mesma fonte).
- Sob demanda: `run_deployment` via Python ou API REST (REST não aberta; `[INFERENCIA]`).

## Controle de concorrência e prioridade

- **Work queues** dentro de um pool têm prioridade (inteiro, 1 é a maior) e limite de concorrência próprio; o pool tem limite global que não pode ser excedido `[OFICIAL]` (work-pools). Execução = queue de maior prioridade submetida primeiro.
- **Concorrência por tipo de job**: mapeável a uma work queue por tipo com limite próprio, ou limites globais por nome (`concurrency("nome")`) e limites por tag em tasks `[OFICIAL]` (https://www.prefect.io/docs/v3/concepts/global-concurrency-limits).
- Rate limiting por "slot decay" (`slot_decay_per_second`) (mesma fonte).
- Prioridade **por run** (dentro da mesma fila) não verificada; a prioridade é por queue `[INFERENCIA]`.

## Cancelamento e pausa

- Cancelar: estado `CANCELLING`; o worker sinaliza a infraestrutura; após grace period (padrão 30 s) a infra é morta; terminal `CANCELLED` `[OFICIAL]` (https://www.prefect.io/docs/v3/advanced/cancel-workflows).
- Requisitos: a run precisa de deployment e work pool com worker, e infra que suporte cancelamento (**processo, Docker, job Kubernetes**). Sem worker vivo a run pode ficar em `CANCELLING`; um timeout (padrão 300 s) move automaticamente a `CANCELLED` (mesma fonte).
- Subflows inline não podem ser cancelados separadamente do pai.
- **Pausar work queue** impede novas submissões (estado PAUSED) `[OFICIAL]` (work-pools). Pausar schedule = `active=False`. Suspender/pausar um flow em execução (`pause_flow_run`/`suspend_flow_run`): não verificado nesta pesquisa (a página de flows não o cobre).
- Excluir run/deployment pela API: não verificado em detalhe.

## Status, progresso e observabilidade

- UI web com runs, estados, logs, work pools. Progresso customizado: não há campo nativo de percentual verificado `[INFERENCIA]`; usar artefatos/logs ou tabela própria.
- Métricas Prometheus do servidor: não verificadas nesta pesquisa. Ver [[Metricas]].

## Integração Python/FastAPI

Nativo em Python; API e workers separados (worker é processo separado). FastAPI chama a API do Prefect por cliente Python `[INFERENCIA]`. O servidor Prefect é ele próprio um app FastAPI (não verificado em fonte aberta aqui).

## Infraestrutura

Servidor (API + services) + PostgreSQL + Redis (para multi-worker) + workers; execução via jobs Kubernetes. Disponibilidade na Dell: [DELL-NAO-CONFIRMADO].

## Licença e custos: OSS vs Cloud

- Servidor Apache-2.0 sem restrição verificada.
- Cloud `[OFICIAL]` (https://www.prefect.io/pricing, acesso 2026-11-17): Hobby grátis (2 usuários, 5 deployments, retenção 7 dias); Starter US$ 100/mês (20 deployments, 3 work pools custom); Team US$ 100/usuário/mês (100 deployments); Enterprise sob cotação. **SSO, SCIM, RBAC e SLA de 99,9% só no Enterprise**; limites de taxa de API por plano.
- Diferenças para OSS: RBAC, SSO, auditoria e SLA são comerciais; o OSS não os traz verificados. Detalhe de quais automações existem no servidor OSS: não verificado.

## Complexidade operacional

Média: servidor + Postgres + Redis (para escala) + workers e work pool Kubernetes. Mais leve que [[Temporal]] ou [[Argo-Workflows]], mas com latência por run e sem durabilidade intra-flow.

## Limitações e pontos negativos

- Foco em dados/pipelines; modelo "run por deployment" cria overhead para muitos jobs curtos.
- Recuperação após queda = crash + retry, não replay (é at-least-once com reexecução desde o início/etapa).
- Cancelamento depende do worker e do tipo de infra.
- Recursos corporativos (RBAC/SSO/SLA) só no plano pago.
- Concorrência por tipo e prioridade por run exigem desenho de work queues.

## Classificação resumida

| Requisito | Classe | Observação |
|---|---|---|
| Persistência | Nativo | Postgres do servidor |
| Prioridade | Configurável | Por work queue |
| Concorrência global/tipo | Configurável | Limites no pool, queues e globais nomeados |
| Cron/timezone | Nativo | Cron/Interval/RRule |
| Retry/backoff | Nativo | |
| Pausa | Parcial | Fila e schedule sim; flow em execução não verificado |
| Cancelamento | Nativo (com ressalvas) | Depende de worker e infra |
| Recuperação | Parcial | Crash + retry, sem replay |
| UI | Nativo | |

Validação cruzada 2026-11-17: versão 3.9.3 (2026-11-13) e Apache-2.0 confirmadas pela API do GitHub; demais afirmações (zombie runs, preços, heartbeat) não foram reverificadas. Ver [[Validacao-Cruzada]].
