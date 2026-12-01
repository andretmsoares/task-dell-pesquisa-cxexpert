---
title: Argo Workflows
type: technology
category: workflow-orchestration
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - orchestration
  - argo-workflows
  - kubernetes
sources:
  - https://github.com/argoproj/argo-workflows
  - https://api.github.com/repos/argoproj/argo-workflows/releases/latest
  - https://argo-workflows.readthedocs.io/en/latest/workflow-concepts/
  - https://argo-workflows.readthedocs.io/en/latest/workflow-templates/
  - https://argo-workflows.readthedocs.io/en/latest/cron-workflows/
  - https://argo-workflows.readthedocs.io/en/latest/synchronization/
  - https://argo-workflows.readthedocs.io/en/latest/retries/
  - https://argo-workflows.readthedocs.io/en/latest/workflow-archive/
  - https://argo-workflows.readthedocs.io/en/latest/scaling/
  - https://argo-workflows.readthedocs.io/en/latest/metrics/
  - https://argo-workflows.readthedocs.io/en/latest/workflow-controller-configmap/
  - https://argo-workflows.readthedocs.io/en/latest/cli/argo_stop/
  - https://argo-workflows.readthedocs.io/en/latest/cli/argo_terminate/
  - https://argo-workflows.readthedocs.io/en/latest/rest-api/
  - https://raw.githubusercontent.com/argoproj/argo-workflows/main/docs/cron-workflows.md
  - https://raw.githubusercontent.com/argoproj/argo-workflows/main/docs/retries.md
---

# Argo Workflows

Parte de [[Comparativo-Orchestrators]]. Relacionadas: [[Kubernetes-Jobs]], [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]].

## Resumo

Motor de workflows **nativo do Kubernetes**, implementado como CRD: cada passo é um pod/contêiner. Estado fica no recurso `Workflow` (etcd). Sem fila externa, sem SDK Python obrigatório. Muito forte em Kubernetes (semáforos, mutex, CronWorkflow, suspend/stop/terminate), mas **cada job vira N pods** e a API do FastAPI precisaria submeter Workflows YAML/JSON.

- Versão verificada: **v4.1.6**, publicada em 2026-10-22 `[OFICIAL]` (https://api.github.com/repos/argoproj/argo-workflows/releases/latest, acesso 2026-11-17).
- Licença **Apache-2.0**, ~17,1 mil estrelas, projeto **graduado da CNCF** `[OFICIAL]` (https://github.com/argoproj/argo-workflows).

## Modelo de execução

- `Workflow` define o trabalho **e** guarda o estado da execução ("objeto vivo") `[OFICIAL]` (https://argo-workflows.readthedocs.io/en/latest/workflow-concepts/). Nove tipos de template: Container, Script, Resource, Suspend, Plugin, Container Set, HTTP (definição), Steps e DAG (invocação).
- **WorkflowTemplate**: Workflow reutilizável salvo no cluster; `argo submit --from workflowtemplate/<nome> -p param=valor` ou `workflowTemplateRef` cria uma execução `[OFICIAL]` (https://argo-workflows.readthedocs.io/en/latest/workflow-templates/). Para o CX Expert `[INFERENCIA]`: um WorkflowTemplate "analise" parametrizado e o FastAPI criando Workflows via Argo Server REST.

## Persistência

- Estado vivo: etcd do Kubernetes (limite de tamanho do objeto; o offload de node status em banco existe).
- **Archive** opcional em PostgreSQL 9.4+, MySQL 5.7.8+ ou MariaDB 10.2+; guarda status e resultados, **não** logs dos pods (precisa de artifact repository); TTL `archiveTTL` padrão "para sempre"; produção exige banco de qualidade `[OFICIAL]` (https://argo-workflows.readthedocs.io/en/latest/workflow-archive/). SQL Server não consta.
- Se o controller cai, as execuções continuam (o estado está no CRD) e o controller reconcilia ao voltar `[INFERENCIA]`.

## Recuperação, retry e timeout

- `retryStrategy`: `limit`, `retryPolicy` (Always, OnFailure, OnError, OnTransientError), `expression` (usa `lastRetry.exitCode/status/duration/message`), `backoff` `[OFICIAL]` (https://argo-workflows.readthedocs.io/en/latest/retries/). Subcampos do backoff não listados na página (apontam a um exemplo); `activeDeadlineSeconds` não foi coberto nessa página: não verificado nas páginas abertas, mas existe como campo de Workflow/template `[INFERENCIA]`. Ver [[Retry-e-Backoff]].
- Pod morto = retry conforme a estratégia; granularidade é por passo (pod), sem replay de código. Garantia efetiva: **at-least-once por passo** `[INFERENCIA]`; ver [[Idempotencia]].

## Agendamento e sob demanda

- **CronWorkflow**: lista `schedules` (sintaxe do CronJob), `timezone` IANA (DST considerado), `concurrencyPolicy` (Allow padrão, Replace, Forbid), `startingDeadlineSeconds`, `suspend`, `when` `[OFICIAL]` (https://argo-workflows.readthedocs.io/en/latest/cron-workflows/). Disparo manual de CronWorkflow não documentado nessa página.
- Sob demanda: criar `Workflow` via CLI, `kubectl` ou **Argo Server REST** (autenticação `--auth-mode`, Swagger; endpoints exatos não abertos) `[OFICIAL, parcial]` (https://argo-workflows.readthedocs.io/en/latest/rest-api/).
- `concurrencyPolicy: Forbid` evita duplicar a análise do fim do dia (um scheduler dentro do controller; réplicas do controller em hot-standby).

## Concorrência e prioridade

- **Semáforos e mutex** (`synchronization`): em nível de workflow ou de template; semáforo por ConfigMap ou banco (multi-controller); fila de espera ordenada por **prioridade** do workflow e depois por data de criação `[OFICIAL]` (https://argo-workflows.readthedocs.io/en/latest/synchronization/). Isso dá **limite por tipo de job** (um semáforo por tipo) e **prioridade** nativos. Limitação: workflow que precisa de vários locks pode bloquear outros; locks de controller inativo não são liberados automaticamente.
- Limite global: `parallelism` e `namespaceParallelism` no ConfigMap do controller `[OFICIAL]` (https://argo-workflows.readthedocs.io/en/latest/workflow-controller-configmap/). `parallelism` no spec limita passos dentro de um workflow.
- Escala: o controller **não escala horizontalmente** (só hot-standby); QPS padrão do cliente K8s 20/burst 30; sharding por namespace ou instance ID `[OFICIAL]` (https://argo-workflows.readthedocs.io/en/latest/scaling/).

## Cancelamento e pausa

| Operação | Comportamento | Fonte |
|---|---|---|
| `suspend` (template Suspend / suspender workflow) | Pausa a execução por tempo ou até `argo resume` (CLI/API/UI) | workflow-concepts |
| `argo stop` | Para o workflow executando **exit handlers** | argo_stop |
| `argo terminate` | Para imediatamente **sem** exit handlers | argo_terminate |
| CronWorkflow `suspend: true` | Para novos disparos, mantém o agendamento | cron-workflows |
| Pausar fila | Não existe fila; a espera por semáforo faz as vezes `[INFERENCIA]` | |

Excluir workflow: `kubectl delete`/API; `ttlStrategy` e `podGC` fazem limpeza automática `[OFICIAL, parcial]` (configmap).

## UI, logs, métricas

- Argo Server com UI web (visualização do grafo, logs, resubmit). Métricas Prometheus do controller em `:9090/metrics` (`queue_depth_gauge`, `queue_latency`, `workflow_condition`, `pods_gauge`, `locks_held`, `is_leader` etc.) e métricas customizáveis no spec `[OFICIAL]` (https://argo-workflows.readthedocs.io/en/latest/metrics/). Ver [[Metricas]].
- Progresso: o status do Workflow traz `progress` "N/M" `[INFERENCIA]` (não verificado em página aberta); progresso fino exigiria saída/artefatos do passo.

## Integração Python/FastAPI

Sem SDK obrigatório: o FastAPI chama a REST do Argo Server (ou usa a biblioteca comunitária Hera; não verificada). A análise roda como contêiner da imagem do CX Expert `[INFERENCIA]`. Separação API/worker é intrínseca.

## Infraestrutura

Controller + Argo Server + (opcional) Postgres/MySQL para archive e semáforos multi-controller + artifact repository para logs. **Exige instalar CRDs e permissões de cluster** (ou instalação por namespace); no KOB isso depende de aprovação [DELL-NAO-CONFIRMADO].

## Adequação e complexidade

`[INFERENCIA]`: bom se a equipe já faz GitOps/Argo no KOB e os jobs são contêineres. Para análises curtas e frequentes disparadas pela API, o overhead de pod por job e a pressão no etcd/API server pesam. Complexidade operacional: média-alta (CRDs, RBAC, controller único, TTL/GC, banco de archive).

## Limitações e pontos negativos

- Controller não escala horizontalmente; limites do etcd/CRD.
- Pod por passo = latência e custo por job.
- Progresso/status granulares e payloads exigem desenho próprio.
- Pausa de fila não nativa; sincronização por ConfigMap é local ao controller (banco para multi-controller).
- SQL Server não suportado para archive.

## Classificação resumida

| Requisito | Classe | Observação |
|---|---|---|
| Persistência | Nativo | CRD (etcd) + archive opcional |
| Prioridade | Nativo | Priority na fila de semáforo |
| Concorrência global/tipo | Nativo | parallelism + semáforos |
| Cron/timezone/não duplicar | Nativo | CronWorkflow + concurrencyPolicy |
| Retry/backoff | Nativo | retryStrategy |
| Pausa/suspend | Nativo | Suspend/resume; pausa de fila inexistente |
| Cancelamento | Nativo | stop vs terminate |
| UI/Prometheus | Nativo | |
| Integração FastAPI | Implementação adicional | REST/YAML |

Validação cruzada 2026-11-17: v4.1.6 (2026-10-22) e Apache-2.0 confirmados; CronWorkflow (`timezone`, `concurrencyPolicy` padrão Allow, `startingDeadlineSeconds` padrão 0, só uma instância recuperada, DST "once, twice, or not at all") e `retryPolicy` padrão OnFailure (Always com expression) confirmados na documentação. Ver [[Validacao-Cruzada]].
