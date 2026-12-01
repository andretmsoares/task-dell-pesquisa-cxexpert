---
title: Comparativo de Orchestrators
type: comparison
category: workflow-orchestration
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - orchestration
  - comparison
sources:
  - https://docs.temporal.io/evaluate/development-production-features/schedules
  - https://docs.temporal.io/encyclopedia/workflow/workflow-pause
  - https://www.prefect.io/docs/v3/concepts/work-pools
  - https://www.prefect.io/docs/v3/advanced/cancel-workflows
  - https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/pools.html
  - https://argo-workflows.readthedocs.io/en/latest/synchronization/
  - https://docs.hatchet.run/home/concurrency
  - https://docs.restate.dev/services/invocation/managing-invocations
  - https://kubernetes.io/docs/concepts/workloads/controllers/job/
  - https://kueue.sigs.k8s.io/docs/overview/
  - https://docs.hatchet.run/v1/pausing-workflows
  - https://docs.hatchet.run/v1/timeouts
  - https://raw.githubusercontent.com/restatedev/restate/main/LICENSE
  - https://raw.githubusercontent.com/argoproj/argo-workflows/main/docs/cron-workflows.md
---

# Comparativo de Orchestrators

Consolida: [[Temporal]], [[Prefect]], [[Airflow]], [[Argo-Workflows]], [[Hatchet]], [[Restate]], [[Kubernetes-Jobs]]. Cada célula resume o que foi verificado nas respectivas notas (com fontes lá). Valores não verificados estão marcados. Os conceitos de garantia estão em [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]]; métricas em [[Metricas]]; decisão final em [[Matriz-Comparativa]] e [[Recomendacao-Arquitetural]]. Dell: [DELL-NAO-CONFIRMADO] para tudo que dependa do KOB/DDC.

## Dados de repositório (verificados em 2026-11-17, `[OFICIAL]`)

| Ferramenta | Última release verificada | Licença | Estrelas (aprox.) |
|---|---|---|---|
| Temporal (servidor) | v1.32.2, 2026-11-02 | MIT | 24,5 mil |
| Prefect | 3.9.3, 2026-11-13 | Apache-2.0 | 24,2 mil |
| Airflow | 3.4.0, 2026-11-06 | Apache-2.0 | 47,5 mil |
| Argo Workflows | v4.1.6, 2026-10-22 | Apache-2.0 (CNCF graduado) | 17,1 mil |
| Hatchet | v0.114.2, 2026-10-26 | MIT | 8,3 mil |
| Restate | v1.8.1, 2026-10-21 | **BUSL 1.1** (converte a Apache 2.0 após 4 anos por versão) | 4,7 mil |
| Kueue (extensão de K8s Jobs) | v0.20.6, 2026-11-12 | Apache-2.0 | 3,2 mil |

## Conceitos que não são equivalentes

- **Pausar fila**: parar a admissão/despacho de novos jobs (Prefect work queue PAUSED; Kueue parando a admissão `[INFERENCIA]`; Temporal não tem pausa de Task Queue nativa verificada).
- **Pausar worker**: parar de consumir (drenar o pod); a ferramenta só acumula backlog.
- **Suspender workflow/job**: congelar uma execução específica (Temporal Workflow Pause, Argo suspend, Restate pause, K8s `suspend`, Airflow não tem equivalente por run).
- **Cancelar execução**: pedir parada (gracioso) vs matar (Temporal cancel vs terminate; Argo stop vs terminate; Restate cancel vs kill; Prefect `CANCELLING` com grace period).

## Matriz de aderência

Legenda: **N** Nativo, **C** Configurável, **I** Implementação adicional, **P** Parcial, **X** Não suportado, **?** não verificado.

| Critério | Temporal | Prefect | Airflow | Argo Workflows | Hatchet | Restate | K8s Jobs/CronJobs (+Kueue) |
|---|---|---|---|---|---|---|---|
| Integração Python | N: SDK oficial | N: nativo | N: DAGs em Python | I: só via REST/YAML | N: SDK | N: SDK (3.11+) | I: cliente K8s |
| Integração FastAPI | C: cliente no lifespan, sem guia oficial | C: cliente Python | C: REST API | I: REST do Argo Server | C: cliente Python | C: ASGI próprio; FastAPI não verificado | I: API do K8s |
| Persistência | N: Postgres/MySQL/Cassandra | N: Postgres (SQLite dev) | N: Postgres/MySQL | N: CRD + archive opcional | N: Postgres | N: journal próprio + S3 | P: objeto no etcd com TTL |
| Prioridade | C: priority keys, best-effort | C: por work queue | C: `priority_weight` em pool | N: prioridade na fila de lock | P: 3 níveis, só no mesmo workflow | ? | C: só com Kueue |
| Concorrência global | C: slots dos workers | N: limite do work pool | N: `parallelism`/pools | N: `parallelism` do controller | N: slots + chave constante | ? (flow control citado) | C: quota do Kueue |
| Concorrência por tipo | P: Task Queues separadas ou semáforo | C: queue/limites nomeados/tags | N: pools | N: semáforos | N: chave CEL + `max_runs` | ? | C: ClusterQueue por tipo |
| Cron | N: Schedules | N: Cron/Interval/RRule | N: timetables | N: CronWorkflow | N: UTC | I: padrão de guia, sem Python | N: CronJob |
| Timezone / não duplicar | N: Spec com timezone + overlap policy | N: timezone + DST documentado | C: timezone; `max_active_runs` | N: `timezone` + `concurrencyPolicy` | P: só UTC; instância nova ou política | I: manual | N: `timeZone`+`Forbid`, mas pode duplicar |
| Execução sob demanda | N: start_workflow | N: run_deployment | P: REST/CLI, overhead por DagRun | N: criar Workflow | N: run/run_no_wait | N: HTTP call/send | I: criar Job |
| Retry/backoff | N | N | N | N | N | N (detalhes ?) | N: backoffLimit (10 s teto 10 min) |
| Timeout | N: 4 tipos | N (parâmetro ?) | N: execution_timeout | C: activeDeadlineSeconds (não verificado na página de retry) | N: `execution_timeout` 60 s / `schedule_timeout` 5 min (verificado na validação cruzada) | ? | N: activeDeadlineSeconds |
| Pause/resume | N: Workflow Pause 1.30+, Schedule pause | P: fila e schedule; run ? | P: pausa de DAG | N: suspend/resume | P: pausa do workflow inteiro (novas runs), não de uma run (validação cruzada) | N: pause/resume | P: `suspend` |
| Cancelamento em execução | N: cancel (heartbeat) / terminate | N: com worker e infra compatível | P: marcar failed | N: stop / terminate | N: cooperativo | N: cancel / kill | P: delete/suspend |
| Exclusão de jobs | P (retenção/batch; não verificado) | ? | N: UI/API `[INFERENCIA]` | N: delete + TTL | ? | N: purge de concluídos | N: delete + TTL |
| Status | N: describe | N | N | N | N | N: attach/output | P: contagens |
| Progresso customizado | N: Query | I | I: XCom/logs | I | I | I | I |
| Recuperação após falhas | N: replay; at-least-once em activities | P: crash + retry | N: zombies retentados | N: retry por passo | N: retries (Postgres) | N: retomada do journal | P: retry de pod; Job Failed não reinicia |
| Escalabilidade horizontal | N: workers; servidor escalável | C: Postgres+Redis; vários servers | N: múltiplos schedulers/workers | P: controller único (hot-standby) | N: workers; engine ? | C: cluster com S3 | N: depende do cluster |
| UI/Dashboard | N | N | N | N | N | N (introspecção) | X: só cluster |
| Prometheus/Grafana | C: métricas + dashboards comunitários | ? | C: StatsD/OTel | N: porta 9090 | N: Prometheus + OTel | ? | C: kube-state-metrics `[INFERENCIA]` |
| Logs e tracing | C | N logs/UI | N logs por task | C: artifacts | N: OTel | ? | C: logs de pods |
| Compatibilidade Kubernetes | N: Helm | N: worker K8s | N: Helm, KubernetesExecutor | N: nativo | N: Helm | N: operador/Helm | N: nativo |
| Dependências externas | Postgres/MySQL (+ES opcional) | Postgres (+Redis p/ escala) | Postgres/MySQL (+broker p/ Celery) | Opcional: Postgres/MySQL | Postgres (+RabbitMQ opc.) | Volume persistente (+S3 p/ cluster) | Nenhuma; Kueue = CRDs |
| Complexidade operacional | Alta | Média | Alta | Média-alta | Baixa-média | Média | Baixa (nativo) / média (+Kueue) |
| Licenciamento | N: MIT; Cloud pago | N: Apache-2.0; RBAC/SSO só no Cloud Enterprise | N: Apache-2.0 | N: Apache-2.0 | N: MIT; Cloud pago | P: BUSL 1.1 | N: Apache-2.0 |

SQL Server **não** é suportado como armazenamento de nenhum deles (Temporal, Prefect, Airflow-HA, Argo-archive, Hatchet exigem Postgres/MySQL); só K8s Jobs e Restate dispensam banco relacional. Isso significa banco adicional (Dell: [DELL-NAO-CONFIRMADO]) ou serviço gerenciado `[INFERENCIA]`.

## Durable execution vs fila de tarefas vs motor de pipelines

| Família | Ferramentas | Característica | Implicação |
|---|---|---|---|
| Durable execution | Temporal, Restate, Hatchet (durable tasks) | Código retomado do ponto de falha | Melhor para jobs longos com etapas; paradigma novo |
| Pipeline/orquestrador de runs | Prefect, Airflow, Argo | Estado por run/passo; recuperação por retry | Bom para batch; overhead por run |
| Primitivas de cluster | K8s Jobs/CronJobs + Kueue | Sem API de jobs de negócio | Exige camada própria |

## Observações cruzadas e divergências

- Prefect: documentação diz que cancelamento exige infra suportada; fontes da comunidade (Linen, respostas geradas por IA) relatam runs presas em `CANCELLING` com worker offline; a doc oficial contrapõe com timeout automático de 300 s. Adotado: oficial, com ressalva `[COMUNIDADE]`.
- Temporal: pausa de workflow é recente; fóruns antigos afirmam que não existe `[COMUNIDADE, desatualizado]`. Adotado: documentação atual (1.30+).
- Hatchet: roda em Postgres; throughput real não verificado (sem benchmark independente encontrado).

## Conclusão e shortlist

`[INFERENCIA]`, com base nas notas individuais. Critério de decisão: requisitos (fila com prioridade, limite global/por tipo, cron com timezone sem duplicar, cancelar em execução, sobreviver a queda de pod), complexidade operacional e restrições prováveis do KOB.

1. **[[Temporal]]**: cobre quase tudo nativamente (schedules com overlap, cancel graceful, signals/queries, workflow pause, retries). Pontos fracos: banco adicional, complexidade, concorrência por tipo parcial. Shortlist, condicionada a infraestrutura Dell (Postgres/Temporal existentes ou aprovação do Cloud).
2. **[[Hatchet]]**: melhor encaixe de "fila de jobs com concorrência por tipo, prioridade, cron, UI e métricas" com apenas Postgres. Riscos: 0.x, cron só UTC, prioridade de 3 níveis por workflow, pausa não verificada. Shortlist como alternativa mais simples ao Temporal.
3. **[[Argo-Workflows]]**: shortlist condicional, se o KOB já oferecer Argo ou permitir CRDs; semáforos + prioridade + CronWorkflow resolvem muito sem broker; custo: pod por job, controller único, integração FastAPI por REST.
4. **[[Prefect]]**: viável como terceira opção "intermediária" (work pools, limites, UI), mas sem durabilidade intra-flow, cancelamento dependente de worker e funcionalidades corporativas atrás do Cloud pago. Shortlist fraca.
5. **Fora da shortlist**: [[Airflow]] (pipelines batch; peso e cancelamento fraco; SQL Server não testado em HA); [[Restate]] (BUSL 1.1, sem cron nativo em Python, concorrência/prioridade não verificadas); [[Kubernetes-Jobs]] sozinho (exige camada de controle), embora CronJob com `Forbid` seja útil apenas para a análise do fim do dia.

Combinação alternativa `[HIPOTESE]` a avaliar com [[Comparativo-Task-Queues]]: se a Dell não aprovar nenhum banco/servidor novo, uma fila de tarefas sobre Redis/RabbitMQ já existente com CronJob do Kubernetes pode ser mais realista que qualquer orquestrador acima. A decisão exige as respostas do agente de infraestrutura.

## Lacunas desta pesquisa

Verificados depois, na validação cruzada 2026-11-17: nomes de parâmetros Python de concorrência do Temporal, timeouts e pausa do Hatchet. Continuam não verificados: métricas Prometheus do Prefect; concorrência/prioridade do Restate; endpoints REST do Airflow e do Argo; versões mínimas do Kubernetes para Kueue; benchmarks independentes de throughput de qualquer ferramenta (nenhum aberto).

Validação cruzada 2026-11-17: versões, licenças e estrelas da tabela de repositórios reconferidas (API do GitHub); BUSL 1.1 do Restate confirmado no arquivo LICENSE (uso interno e produção permitidos; proibido oferecer "Public Restate Platform Service"). Argo cron (timezone, concurrencyPolicy, startingDeadlineSeconds padrão 0, DST "once, twice, or not at all") confirmado. Ver [[Validacao-Cruzada]].
