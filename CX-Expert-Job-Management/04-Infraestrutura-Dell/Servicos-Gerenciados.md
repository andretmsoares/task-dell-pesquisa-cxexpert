---
title: Serviços Gerenciados (DDC)
type: pending-validation
category: infra-dell
status: pending-validation
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - ddc
  - redis
  - rabbitmq
  - postgresql
sources:
  - https://docs.temporal.io/self-hosted-guide/visibility
  - https://airflow.apache.org/docs/apache-airflow/stable/howto/set-up-database.html
  - https://www.dell.com/en-us/blog/dell-digital-transforms-and-protects-the-developer-experience/
---

# Serviços Gerenciados

> [!warning] Sem acesso interno
> Nenhuma disponibilidade de Redis, RabbitMQ, PostgreSQL ou Temporal gerenciados no DDC foi confirmada. **Todos os itens abaixo são "Pendente de validação interna".** O que há de público é o requisito de cada ferramenta e a possibilidade técnica de autohospedar no KOB.

## Disponibilidade na Dell (itens 2 a 6 da seção 6 das instruções)

| Serviço | Gerenciado no DDC? | Autohospedar no KOB? | Classificação |
|---|---|---|---|
| Redis | Desconhecido | Possível tecnicamente (StatefulSet/operador/Helm), depende de aprovação e licença da versão | Pendente de validação interna / Possibilidade técnica |
| RabbitMQ | Desconhecido | Possível (Cluster Operator, MPL 2.0, exige CRDs) | Pendente / Possibilidade técnica |
| PostgreSQL | Desconhecido | Possível; exigiria PVC | Pendente / Possibilidade técnica |
| SQL Server (já usado pelo CX Expert) | Provavelmente existe, pois o app o usa `[INFERENCIA]` | n/a | Pendente: confirmar se pode hospedar tabelas de jobs |
| Temporal ou orquestrador interno | Desconhecido | Possível, mas pesado (server + persistência + visibilidade) | Pendente |

## Qual backend de banco cada ferramenta aceita (importante porque o app usa SQL Server)

| Ferramenta | Backend | SQL Server? | Fonte |
|---|---|---|---|
| Airflow | PostgreSQL 14-18, MySQL 8.0/8.4; SQLite só dev | **Não**: suporte a MSSQL removido no 2.9.0 | [OFICIAL](https://airflow.apache.org/docs/apache-airflow/stable/howto/set-up-database.html) |
| Temporal (visibilidade) | Elasticsearch 7/8, OpenSearch 2+, MySQL 8.0.17+, PostgreSQL 12+, SQLite; Cassandra removido da visibilidade na v1.24 | Não listado | [OFICIAL](https://docs.temporal.io/self-hosted-guide/visibility) |
| Temporal (persistência) | Cassandra, MySQL, PostgreSQL (fontes secundárias); thread comunitária antiga sem plano para SQL Server | Não confirmado; não há suporte oficial encontrado | [COMUNIDADE]/busca, 2026-11-17 |
| Celery | Broker RabbitMQ/Redis; result backend SQLAlchemy (SQL Server via dialeto, não verificado) | `[HIPOTESE]` | a validar em [[Celery]] |
| Argo Workflows | Persistência/arquivo opcional (Postgres/MySQL) | não verificado | [[Argo-Workflows]] |
| Prefect, Dramatiq, RQ | Prefect: Postgres/SQLite; RQ: Redis; Dramatiq: Redis/RabbitMQ | SQL Server não | `[INFERENCIA]` |

Implicação: com SQL Server como único banco, ferramentas que precisam de Postgres/MySQL/Redis/RabbitMQ obrigam a **pedir um serviço adicional** (gerenciado ou autohospedado). K8s Jobs puros e uma camada própria sobre SQL Server são as únicas opções sem novo serviço de estado `[INFERENCIA]`.

## Fonte pública sobre catálogo
O blog da Dell Digital (2023) fala de ambiente Tanzu Kubernetes mas **não lista serviços gerenciados** [link](https://www.dell.com/en-us/blog/dell-digital-transforms-and-protects-the-developer-experience/). Referência a um "Dell Digital Cloud" como catálogo self-service veio apenas de snippet de busca, não verificado (ver [[DDC]]).

Perguntas: [[Pendencias-Infraestrutura]]. Relacionadas: [[KOB]], [[Imagens-Aprovadas]], [[Licencas-e-Custos]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]], [[Recomendacao-Arquitetural]].

Validação cruzada 2026-11-17: sem fonte interna Dell acessível; todas as afirmações sobre a Dell permanecem [DELL-NAO-CONFIRMADO]. Nenhum dado Dell foi validado ou inventado. Ver [[Validacao-Cruzada]].
