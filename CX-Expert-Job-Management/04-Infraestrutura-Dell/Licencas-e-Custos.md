---
title: Licenças e Custos
type: reference
category: infra-dell
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - licenca
  - custos
sources:
  - https://redis.io/legal/licenses/
  - https://www.theregister.com/2025/05/01/redis_returns_to_open_source/
  - https://www.rabbitmq.com/licensing
  - https://github.com/rabbitmq/cluster-operator
  - https://temporal.io/pricing
  - https://www.prefect.io/pricing
  - https://kueue.sigs.k8s.io/docs/overview/
  - https://raw.githubusercontent.com/redis/redis/unstable/LICENSE.txt
  - https://raw.githubusercontent.com/rabbitmq/rabbitmq-server/main/LICENSE
  - https://pypi.org/pypi/dramatiq/json
  - https://pypi.org/pypi/rq/json
  - https://pypi.org/pypi/celery/json
  - https://raw.githubusercontent.com/restatedev/restate/main/LICENSE
  - https://api.github.com/repos/kubernetes-sigs/kueue
---

# Licenças e Custos

> [!warning] Sem acesso interno
> Custos de serviços gerenciados Dell/DDC, contratos corporativos e política de licenças da Dell **não foram acessados**. Abaixo, só dados públicos (acesso 2026-11-17). Política jurídica da Dell sobre AGPL/SSPL/BSL é **Pendente de validação interna**.

## Infraestrutura

| Componente | Licença | Observações | Fonte |
|---|---|---|---|
| Redis (<= 7.2) | BSD-3 (confirmado no LICENSE.txt do repositório redis/redis em 2026-11-17) | Última versão sob licença permissiva | [Register](https://www.theregister.com/2025/05/01/redis_returns_to_open_source/) |
| Redis 7.4 a 7.x | RSALv2 / SSPLv1 (duplo) | Não aprovadas pela OSI; RSALv2 impede oferecer Redis como serviço gerenciado; SSPL exige abrir a pilha de gestão do serviço. Mudança em março de 2024 | busca 2026-11-17 |
| Redis 8+ | RSALv2, SSPLv1 **ou AGPLv3** (à escolha) | AGPLv3 é aprovada pela OSI (anúncio em 2025-05-01). Uso interno como broker sem modificar o código raramente aciona obrigações de AGPL `[INFERENCIA]`; **jurídico Dell deve validar**. Ver [redis.io](https://redis.io/legal/licenses/) | OFICIAL + imprensa |
| Valkey | BSD-3 | Fork do Redis 7.2.4 sob Linux Foundation, lançado em 2024-03-28; apoiado por AWS, Google, Oracle e outros. Compatível com protocolo Redis; verificar compatibilidade de Celery/RQ/Dramatiq `[HIPOTESE]` | busca |
| RabbitMQ | MPL 2.0 (confirmado no arquivo LICENSE do rabbitmq-server em 2026-11-17); copyright Broadcom | Há edição comercial (Tanzu RabbitMQ) com recursos extras (ex.: Warm Standby Replication); suporte comunitário limitado; Cluster Operator também MPL | [rabbitmq.com](https://www.rabbitmq.com/licensing), [GitHub](https://github.com/rabbitmq/cluster-operator). A URL de licença oficial não foi lida diretamente (só via busca) |
| PostgreSQL | PostgreSQL License (permissiva) | `[INFERENCIA]`, não verificado nesta sessão | n/a |
| Kueue | **Apache-2.0** (API do GitHub, validação cruzada 2026-11-17) | Projeto Kubernetes SIG | [OFICIAL](https://api.github.com/repos/kubernetes-sigs/kueue) |

## Ferramentas

| Ferramenta | Licença do núcleo | Versão paga / cloud | Preço público |
|---|---|---|---|
| Celery, Dramatiq, RQ | **Celery BSD-3-Clause** (PyPI); **RQ BSD-2-Clause** (PyPI); **Dramatiq LGPL-3.0-or-later** (PyPI classifier; GitHub: LGPL-3.0) `[OFICIAL]` (validação cruzada 2026-11-17). LGPL: validar com jurídico Dell | não há | custo só de infra |
| Temporal Server | MIT (API do GitHub e PyPI `temporalio`, validação cruzada 2026-11-17) | Temporal Cloud | Pay-as-you-go a partir de US$ 0/mês, Business a partir de US$ 500/mês (ou 10% do gasto), US$ 50 por milhão de Actions nos primeiros 5M, descendo até US$ 25; Enterprise sob contato; crédito de US$ 150 por 90 dias. [OFICIAL](https://temporal.io/pricing) (preços não reconferidos na validação) |
| Prefect | Apache 2.0 (API do GitHub, validação cruzada) | Prefect Cloud | Hobby grátis (2 usuários, 5 deployments); Starter US$ 100/mês; Team US$ 100/usuário/mês; Enterprise custom (SSO, RBAC, SLA 99,9%). [OFICIAL](https://www.prefect.io/pricing) |
| Airflow | Apache 2.0 (API do GitHub, validação cruzada) | Astronomer e similares | Preço da Astronomer **não pesquisado** (pendente) |
| Argo Workflows, K8s Jobs | Apache 2.0 (Argo: API do GitHub, validação cruzada) | n/a | custo só de infra |

Nota: Temporal Cloud e Prefect Cloud são SaaS externos; dados de análises de clientes sairiam da Dell, o que provavelmente é bloqueado por política `[HIPOTESE]` (validar com segurança, ver [[Pendencias-Infraestrutura]]).

## Recursos típicos (CPU/memória)
**Não verificado nesta sessão.** Não registrar números sem benchmark; ver [[Metricas]] e [[Plano-de-Benchmark]]. Estimativas qualitativas `[INFERENCIA]`: Redis/RabbitMQ e workers leves; Temporal (frontend, history, matching, worker + DB + visibilidade) e Airflow (scheduler, API, workers, Postgres) são os mais pesados.

## Custo interno Dell
Desconhecido. Pendente: modelo de cobrança do DDC/KOB (chargeback), custo de serviços gerenciados.

Relacionadas: [[KOB]], [[DDC]], [[Servicos-Gerenciados]], [[Imagens-Aprovadas]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]], [[Recomendacao-Arquitetural]]

Validação cruzada 2026-11-17: licenças preenchidas/confirmadas (Celery BSD-3, RQ BSD-2, Dramatiq LGPL-3.0+, Temporal MIT, Kueue/Argo/Airflow/Prefect Apache-2.0, RabbitMQ MPL 2.0, Restate BUSL 1.1). Redis: o LICENSE do repositório confirma BSD-3 até 7.2 e, a partir do 8.0, RSALv2 / SSPLv1 / AGPLv3 à escolha (7.4 sob RSALv2/SSPLv1 não foi reaberto individualmente). Preços de Temporal/Prefect Cloud e política jurídica Dell não foram reverificados. Ver [[Validacao-Cruzada]].
