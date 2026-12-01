---
title: Imagens Docker Aprovadas
type: pending-validation
category: infra-dell
status: pending-validation
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - docker
  - imagens
sources:
  - https://argo-workflows.readthedocs.io/en/latest/installation/
  - https://airflow.apache.org/docs/helm-chart/stable/index.html
---

# Imagens Docker Aprovadas

> [!warning] Sem acesso interno
> Não foi possível acessar nenhum registry ou lista de imagens aprovadas da Dell. **Nenhuma imagem está "Confirmada na Dell".** A coluna Dell é toda "Pendente de validação interna". O que está preenchido são imagens/charts oficiais **públicos** (fonte para a equipe pedir aprovação).

## Imagens e charts públicos por ferramenta

Nomes de imagem abaixo são conhecimento do agente, **não verificados nesta sessão** salvo onde há link `[OFICIAL]`. Confirmar tags e digests no Docker Hub/registry oficial antes de pedir aprovação.

| Ferramenta | Componentes a containerizar | Imagem/chart público | Verificação | Dell |
|---|---|---|---|---|
| Celery / Dramatiq / RQ / Taskiq | Imagem própria do backend (Python) com comando de worker diferente; sem imagem oficial do Celery | Base Python (`python`) | `[INFERENCIA]` | Imagem base Python aprovada? Pendente |
| RabbitMQ | Broker | `rabbitmq` (Docker Hub); RabbitMQ Cluster Operator (GitHub rabbitmq/cluster-operator) | Operador citado por busca, MPL | Pendente |
| Redis | Broker/backend | `redis` (Docker Hub, licença muda por versão); alternativa `valkey/valkey` | Ver [[Licencas-e-Custos]] | Pendente |
| PostgreSQL | Metadados | `postgres` (Docker Hub) | `[INFERENCIA]` | Pendente |
| Temporal | Server, UI, admin-tools | `temporalio/server`, `temporalio/ui`, `temporalio/admin-tools`; Helm `temporalio/helm-charts` | `[INFERENCIA]`, não verificado | Pendente |
| Prefect | Server/worker | `prefecthq/prefect` | `[INFERENCIA]` | Pendente |
| Airflow | Webserver/API, scheduler, workers | Imagem `apache/airflow`; Helm chart oficial 1.22.0 exige K8s >= 1.30.13 e Helm >= 3.19.0 | [OFICIAL](https://airflow.apache.org/docs/helm-chart/stable/index.html) | Pendente |
| Argo Workflows | Controller, argo-server | Manifests oficiais (GitHub releases); Helm da comunidade (argo-helm); CRDs v4 com server-side apply | [OFICIAL](https://argo-workflows.readthedocs.io/en/latest/installation/) | Pendente |
| Kubernetes Jobs/CronJobs | Apenas imagem do backend | nenhuma nova | n/a | Já usa imagem do backend, a validar |
| Kueue | Controller | Manifests/Helm do projeto | [OFICIAL](https://kueue.sigs.k8s.io/docs/overview/) | Pendente |

## Pontos para validar com segurança
- Registry permitido (Artifactory interno? espelho do Docker Hub?), digest pinning, scan de vulnerabilidades, usuário não-root, imagens base permitidas.
- Se imagens de terceiros podem ser puxadas diretamente ou só via espelho aprovado.

Perguntas formais: [[Pendencias-Infraestrutura]]. Relacionadas: [[KOB]], [[DDC]], [[Servicos-Gerenciados]], [[Licencas-e-Custos]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]].

Validação cruzada 2026-11-17: sem fonte interna Dell acessível; todas as afirmações sobre a Dell permanecem [DELL-NAO-CONFIRMADO]. Nenhum dado Dell foi validado ou inventado. Ver [[Validacao-Cruzada]].
