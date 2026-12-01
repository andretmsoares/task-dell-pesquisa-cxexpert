---
title: KOB (Kubernetes on Dell)
type: pending-validation
category: infra-dell
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - kob
  - kubernetes
sources:
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
  - https://kubernetes.io/docs/concepts/workloads/controllers/job/
  - https://kueue.sigs.k8s.io/docs/overview/
  - https://argo-workflows.readthedocs.io/en/latest/installation/
  - https://www.dell.com/en-us/blog/dell-digital-transforms-and-protects-the-developer-experience/
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/job.md
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/cron-jobs.md
---

# KOB (Kubernetes on Dell)

> [!warning] Sem acesso a fontes internas
> Nesta sessão **não houve acesso** a Confluence, DDC, KOB ou catálogos internos. O MCP do Atlassian existe no ambiente (`plugin_productivity_atlassian`), mas **não está autenticado** e não foi autenticado por este agente. Nenhum fato abaixo sobre o KOB é "Confirmada na Dell". Tudo o que se refere ao KOB é **Pendente de validação interna**; o que é Kubernetes genérico é **Documentada publicamente**. Perguntas para as equipes: [[Pendencias-Infraestrutura]].

## O que se sabe sobre o KOB

| Afirmação | Classificação | Fonte | Confiança |
|---|---|---|---|
| O backend do CX Expert roda no KOB (Kubernetes) com FastAPI + SQL Server | Informada pelo usuário (contexto do projeto), não verificada | [[Instrucoes-Originais]] | Média |
| Significado exato de "KOB", versão do Kubernetes, distribuição (Tanzu? OpenShift? upstream?) | Pendente de validação interna | nenhuma | n/a |
| Busca pública por "KOB" Dell não retornou nada | Documentada publicamente (ausência) | WebSearch, 2026-11-17 | Média |
| A Dell Digital (TI interna) declarou em blog público ter escolhido VMware Tanzu Kubernetes (2023-01-10) | Documentada publicamente (marketing, auto-reportado) | [blog Dell](https://www.dell.com/en-us/blog/dell-digital-transforms-and-protects-the-developer-experience/) | Baixa-média; não prova que o KOB seja Tanzu, e a data é antiga |

`[DELL-NAO-CONFIRMADO]` Não assumir que o KOB é Tanzu. Isso muda tudo (CRDs, PSP/PSA, StorageClass, ingress).

## Recursos nativos de Kubernetes relevantes (Possibilidade técnica de implantação)

Todos `[OFICIAL]`, acessados em 2026-11-17. Se o KOB for Kubernetes conforme, devem estar disponíveis; a versão do cluster precisa ser confirmada. Detalhes por ferramenta em [[Kubernetes-Jobs]].

### CronJob
- `concurrencyPolicy`: `Allow` (padrão), `Forbid` (pula a execução se a anterior não terminou), `Replace`. Vale só para Jobs do mesmo CronJob. [fonte](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/)
- `startingDeadlineSeconds`: atraso máximo permitido; passado o prazo a ocorrência é pulada e contada como falha.
- `suspend`: suspende execuções futuras; não afeta Jobs já iniciados.
- `timeZone` (estável desde v1.27), `successfulJobsHistoryLimit` (3), `failedJobsHistoryLimit` (1) e a regra de "100 agendamentos perdidos": **verificados** na documentação oficial (validação cruzada 2026-11-17) `[OFICIAL]`.
- Limitação: a doc oficial alerta que CronJob pode criar dois Jobs ou nenhum por agendamento; exige Jobs idempotentes (ver [[Idempotencia]]) `[OFICIAL]` (reconfirmado no texto completo em 2026-11-17).

### Job
Valores abaixo **verificados** na documentação oficial do Job (kubernetes/website, job.md e feature gates) em 2026-11-17 `[OFICIAL]`: `backoffLimit` (padrão 6), `activeDeadlineSeconds` (precede backoffLimit), `ttlSecondsAfterFinished` (estável 1.23), `suspend` (estável 1.24), `podFailurePolicy` (estável 1.31), `backoffLimitPerIndex` (estável 1.33), `managedBy` (estável 1.35):
- `backoffLimit` (padrão 6), `activeDeadlineSeconds` (timeout total, prevalece sobre backoffLimit), `ttlSecondsAfterFinished` (limpeza), `parallelism`, `completions`, `completionMode: Indexed`, `suspend`, `podFailurePolicy`, `backoffLimitPerIndex`.
- Sem fila com prioridade, sem limite de concorrência global entre Jobs, sem cancelamento "gracioso" além de deletar o Job/pods, sem estado de negócio. Para isso: Kueue ou camada própria.

### Kueue
Sistema Kubernetes-native de quotas e filas: decide quando um job espera, é admitido ou sofre preempção; filas com prioridade (`StrictFIFO`, `BestEffortFIFO`), quotas, cohorts, métricas Prometheus, integra com Jobs, JobSet, RayJob, Pods. Instala em Kubernetes vanilla (CRDs + controller). [OFICIAL](https://kueue.sigs.k8s.io/docs/overview/). Licença do software não confirmada na página lida (a doc é CC BY 4.0); projeto é do SIG Scheduling do Kubernetes, tipicamente Apache 2.0 `[INFERENCIA]`. Exige instalar CRDs cluster-scoped: **depende de permissão de cluster-admin no KOB**.

### Argo Workflows (impacto no KOB)
Instalação cluster-wide (padrão), namespace-only ou namespace gerenciado; a partir da v4.0 os CRDs usam validação completa e devem ser aplicados com server-side apply; Helm chart é mantido pela comunidade (argo-helm). [OFICIAL](https://argo-workflows.readthedocs.io/en/latest/installation/). Implicação: CRDs são cluster-scoped, então **exigem aprovação da equipe do KOB**. Ver [[Argo-Workflows]].

## O que precisa ser descoberto sobre o KOB

Lista completa em [[Pendencias-Infraestrutura]]. Resumo: versão do K8s, permissão para criar CRDs/operadores, namespaces, quotas, PVC/StorageClass, políticas de segurança de pod, registry permitido, ingress, egress para SQL Server, política de CronJob/Job, quem opera o cluster.

## Notas relacionadas
[[DDC]] · [[Imagens-Aprovadas]] · [[Servicos-Gerenciados]] · [[Licencas-e-Custos]] · [[Comparativo-Orchestrators]] · [[Comparativo-Task-Queues]] · [[Recomendacao-Arquitetural]] · [[Recuperacao-de-Falhas]]

Validação cruzada 2026-11-17: itens de CronJob/Job marcados antes como não verificados foram confirmados na documentação oficial (ver [[Kubernetes-Jobs]] e [[Validacao-Cruzada]]). Kueue: licença Apache-2.0 confirmada pela API do GitHub (https://api.github.com/repos/kubernetes-sigs/kueue). Informações sobre KOB/Dell continuam sem fonte interna.
