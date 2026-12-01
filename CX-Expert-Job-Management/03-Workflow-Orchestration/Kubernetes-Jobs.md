---
title: Kubernetes Jobs e CronJobs (orquestração)
type: technology
category: workflow-orchestration
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - kubernetes
  - cronjob
  - kueue
sources:
  - https://kubernetes.io/docs/concepts/workloads/controllers/job/
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
  - https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/job-v1/
  - https://kueue.sigs.k8s.io/docs/overview/
  - https://kueue.sigs.k8s.io/docs/concepts/workload_priority_class/
  - https://github.com/kubernetes-sigs/kueue
  - https://api.github.com/repos/kubernetes-sigs/kueue/releases/latest
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/job.md
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/cron-jobs.md
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/reference/command-line-tools-reference/feature-gates/JobPodFailurePolicy.md
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/reference/command-line-tools-reference/feature-gates/JobBackoffLimitPerIndex.md
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/reference/command-line-tools-reference/feature-gates/JobManagedBy.md
---

# Kubernetes Jobs e CronJobs

Parte de [[Comparativo-Orchestrators]]. Escopo: apenas a **orquestração**. O lado Dell/KOB (permissões, quotas, namespaces) é do agente de infraestrutura (ver [[Recomendacao-Arquitetural]]; Dell: [DELL-NAO-CONFIRMADO]). Relacionadas: [[Argo-Workflows]], [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]].

## Resumo

Jobs e CronJobs são nativos, sem componente extra, e resolvem **executar até concluir**, retry de pod, timeout total e agendamento. Não resolvem fila com prioridade, limite de concorrência por tipo, status de progresso para API nem cancelamento granular. Para suprir isso, existe o **Kueue** (fila/quotas/prioridade), mas mesmo com ele o desenho "um Job por análise" tem custo por pod e pressão sobre a API do cluster `[INFERENCIA]`.

## Jobs `[OFICIAL]`

Fonte: https://kubernetes.io/docs/concepts/workloads/controllers/job/ e referência de JobSpec (acesso 2026-11-17).

| Campo | Comportamento verificado |
|---|---|
| `backoffLimit` | Retries antes de marcar falha; padrão **6**; backoff exponencial 10 s, 20 s, 40 s... com teto de 10 min |
| `backoffLimitPerIndex` | Limite por índice (Indexed Jobs); estável desde v1.33 |
| `activeDeadlineSeconds` | Tempo total ativo; ao estourar, pods encerrados e Job `Failed` com `DeadlineExceeded`; tem precedência sobre `backoffLimit`; o timer reinicia ao retomar de suspensão |
| `ttlSecondsAfterFinished` | Remove Job e pods após o término; estável desde v1.23; recomendado definir |
| `suspend` | Estável desde v1.24; suspender envia **SIGTERM** aos pods ativos (que não contam para `completions`); retomar reinicia `startTime` |
| `parallelism` / `completions` | Pods simultâneos desejados / sucessos necessários; padrão 1/1; `completions` nulo = qualquer sucesso conclui |
| `podFailurePolicy` | Estável desde v1.31; ações FailJob, Ignore, Count, FailIndex por exit code ou condição do pod; exige `restartPolicy: Never` |
| `managedBy` | Delega o controle do Job a outro controlador (usado por multi-cluster); valor imutável; estável desde v1.35 (beta 1.32-1.34) `[OFICIAL]` |

- **Não há reinício automático de um Job já `Failed`**; recuperação exige intervenção ou novo Job.
- **At-least-once explícito**: "o mesmo programa pode às vezes ser iniciado duas vezes", mesmo com parallelism 1 e completions 1; a aplicação deve ser idempotente (mesma página). Ver [[Idempotencia]].
- Persistência: o objeto Job (etcd) mantém estado e histórico até o TTL; logs dos pods perdem-se com a remoção do pod (coleta externa necessária) `[INFERENCIA]`.

## CronJobs

Fonte: https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/ (apenas parte lida; resto marcado como `[INFERENCIA]`/conhecimento geral não verificado).

- `concurrencyPolicy`: **Allow** (padrão), **Forbid** (pula a execução se a anterior ainda roda), **Replace** (substitui a em curso); vale só para Jobs do mesmo CronJob `[OFICIAL]`.
- `startingDeadlineSeconds`: janela para iniciar atrasado; se perdida, ocorrência pulada e contada como falha `[OFICIAL]`.
- `suspend`: suspende futuras execuções sem afetar Jobs em andamento `[OFICIAL]` (diferente de `suspend` do Job).
- `timeZone`: suportado, **estável desde v1.27**; sem `timeZone` usa o fuso do kube-controller-manager; `CRON_TZ`/`TZ` dentro de `.spec.schedule` **não é suportado** (validação rejeita) `[OFICIAL]` (cron-jobs.md, verificado em 2026-11-17 na validação cruzada).
- Mais de 100 schedules perdidos: evento `TooManyMissedTimes` e só a ocorrência mais recente é iniciada; `successfulJobsHistoryLimit` padrão **3**, `failedJobsHistoryLimit` padrão **1** `[OFICIAL]` (validação cruzada 2026-11-17). Se `suspend` volta a `false` sem deadline, inicia um Job da ocorrência perdida mais recente.
- Sem cron sob demanda: criar Job manual a partir do CronJob (`kubectl create job NAME --image=... [--from=cronjob/name]`) `[OFICIAL]` (kubectl create job, validado 2026-11-17).
- O CronJob pode criar dois Jobs ou nenhum em certas circunstâncias; os Jobs "should be idempotent" `[OFICIAL]` (validação cruzada 2026-11-17).

## Cancelamento e pausa (distinções)

- **Cancelar**: `kubectl delete job` (apaga pods; envia SIGTERM com grace period) ou `suspend: true`. Não existe "cancelar com compensação" nativo.
- **Pausar** Job: `suspend: true`; **pausar fila**: só com Kueue (parar admissão) `[INFERENCIA]`; **pausar CronJob**: `suspend`.
- Progresso/status: `.status` do Job traz ativos/sucessos/falhas (contagens); progresso de negócio exige que o pod escreva no SQL Server ou outro armazenamento `[INFERENCIA]`.

## Kueue: filas, prioridade e quotas

Fonte: https://kueue.sigs.k8s.io/docs/overview/ e https://github.com/kubernetes-sigs/kueue (acesso 2026-11-17).

- Sistema nativo de Kubernetes para **enfileirar e admitir** Jobs com quotas, fair sharing, cohorts, preempção, `StrictFIFO`/`BestEffortFIFO`; instala-se em cluster vanilla e convive com kube-scheduler e job controllers. Suporta Job, JobSet, RayJob, Pods, Deployments etc. Licença **Apache-2.0**, ~3,2 mil estrelas; última release verificada **v0.20.6**, de 2026-11-12 `[OFICIAL]` (https://api.github.com/repos/kubernetes-sigs/kueue/releases/latest). Ainda série 0.x.
- Prioridade: `WorkloadPriorityClass` via label `kueue.x-k8s.io/priority-class`; workloads ordenados por prioridade em cada ClusterQueue; prioridade de workload independente da do pod `[OFICIAL]` (https://kueue.sigs.k8s.io/docs/concepts/workload_priority_class/). Mecânica de preempção não aberta.
- **Concorrência por tipo** = um ClusterQueue/LocalQueue por tipo com quota (CPU/memória/contagem) `[INFERENCIA]` (limites são por recursos; limite por *número* de jobs exige quota em recursos ou pods). Requer instalar CRDs e controlador no cluster: dependente de aprovação [DELL-NAO-CONFIRMADO]. Versões mínimas do Kubernetes: não verificado.

## Suficiente ou camada adicional?

`[INFERENCIA]`: os recursos nativos **não bastam** para o CX Expert. Faltam: API de submissão/status para o frontend, progresso, prioridade por job (sem Kueue), pausa/retomada com estado, dedupe de submissões e logs consolidados. Seria preciso um **serviço de controle** (FastAPI criando Jobs via API do Kubernetes e guardando estado no SQL Server) e provavelmente Kueue. Isso recria parte do gerenciador atual, só que com o Kubernetes como executor. Aproxima-se de uma versão artesanal de [[Argo-Workflows]]. Por outro lado, para **só a análise de fim do dia** (cron sem dependência de fila), um CronJob com `concurrencyPolicy: Forbid`, `activeDeadlineSeconds` e `backoffLimit` é uma solução simples e válida.

## Limitações e pontos negativos

- Sem fila nativa com prioridade; escala de milhares de Jobs curtos pressiona API server/etcd.
- Latência de start do pod por job; custo.
- At-least-once real; CronJob pode duplicar ou perder execuções.
- Sem UI própria (usa dashboards do cluster); métricas via kube-state-metrics (não verificado).
- Dependências de cluster (CRDs do Kueue) sujeitas à política do KOB.

## Classificação resumida

| Requisito | Classe | Observação |
|---|---|---|
| Persistência | Parcial | Objeto no etcd com TTL |
| Prioridade | Configurável | Só com Kueue |
| Concorrência global/tipo | Configurável | Quotas do Kueue; nativo não tem |
| Cron | Nativo | CronJob + concurrencyPolicy |
| Sob demanda | Implementação adicional | Criar Jobs via API |
| Retry/timeout | Nativo | backoffLimit, activeDeadlineSeconds |
| Pausa | Parcial | suspend |
| Cancelamento | Parcial | delete/suspend, sem compensação |
| Status/progresso | Parcial | Sem progresso de negócio |
| UI | Não suportado | |

Validação cruzada 2026-11-17: confirmados backoffLimit=6 (backoff 10 s, 20 s, 40 s... teto 10 min), activeDeadlineSeconds com precedência sobre backoffLimit, ttlSecondsAfterFinished (estável 1.23), suspend (estável 1.24; SIGTERM; timer de deadline reiniciado), podFailurePolicy (estável 1.31; restartPolicy Never; ações FailJob/Ignore/Count/FailIndex), backoffLimitPerIndex (estável 1.33), concurrencyPolicy (Allow padrão), startingDeadlineSeconds, timeZone (estável 1.27), regra dos 100 agendamentos perdidos e aviso de idempotência; adicionado managedBy estável em 1.35. Itens antes "não verificados" foram preenchidos. Kueue v0.20.6 (2026-11-12), Apache-2.0 e ~3,17 mil estrelas reconfirmados pela API do GitHub. Último Kubernetes estável em dl.k8s.io: v1.37.2. Detalhes em [[Validacao-Cruzada]].
