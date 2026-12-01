---
title: Artigos Técnicos e Benchmarks
type: reference
category: reference
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - referencias
  - artigos
  - benchmarks
sources:
  - https://community.temporal.io/t/temporal-throughput/2263
  - https://dasroot.net/posts/2025/12/building-background-workers-python-celery-rq/
  - https://docs.bswen.com/blog/2026-06-18-celery-alternatives-2026
  - https://judoscale.com/blog/choose-python-task-queue
  - https://stevenyue.com/blogs/exploring-python-task-queue-libraries-with-load-test
  - https://temporal.io/blog/benchmarking-latency-temporal-cloud-vs-self-hosted-temporal
  - https://www.index.dev/skill-vs-skill/celery-vs-dramatiq-vs-huey
  - https://www.windmill.dev/docs/misc/benchmarks/competitors/results/conclusion
  - https://brunseba.github.io/temporal-io-tech-watch/development/fastapi-integration
  - https://python.plainenglish.io/python-celery-beat-ran-every-scheduled-job-twice-after-our-redbeat-migration-a10d31856d4e
  - https://www.theregister.com/2025/05/01/redis_returns_to_open_source/
---

# Artigos Técnicos e Benchmarks

Blogs, artigos, benchmarks, fóruns e relatos de comunidade. Fontes de qualidade variável: leia os sinais de verificação. Contexto e crítica de metodologia em [[Benchmarks]].

> [!info] Convenções
> Datas de acesso: 2026-11-17 (data informada nas notas; vale para todas as fontes salvo indicação). "Não informado" significa que as notas de origem não registram a informação; nada foi inferido. "Título" só é preenchido quando conhecido pelas notas ou pela amostragem desta rodada. Padrão em [[Padrao-de-Documentacao]]. Índice em [[Bibliografia]].

Relacionadas: [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]], [[Validacao-Cruzada]], [[Home]]

## Benchmarks

| # | URL | Título | Autor / organização | Publicação / atualização | Acesso | Tipo de fonte | Usada em | Afirmações sustentadas | Verificação |
|---|---|---|---|---|---|---|---|---|---|
| 1 | https://community.temporal.io/t/temporal-throughput/2263 | não informado | Temporal Community (fórum) | não informado | 2026-11-17 | [COMUNIDADE] fórum oficial, informal | [[Benchmarks]] | ~60 transições/s por vCPU Cassandra, ~150/s por vCPU Temporal (snippet de busca) | FALHOU: HTTP 403 (2026-11-17, WebFetch) |
| 2 | https://dasroot.net/posts/2025/12/building-background-workers-python-celery-rq/ | não informado | dasroot.net (não informado) | dez/2025 (data na URL) | 2026-11-17 | [COMUNIDADE] não verificado | [[Benchmarks]] | Celery ~10.000 t/s RabbitMQ; RQ ~12.500 t/s Redis 7 (alegação de snippet) | Não verificada (notas dizem que não foi aberta) |
| 3 | https://docs.bswen.com/blog/2026-06-18-celery-alternatives-2026 | não informado | bswen (não informado) | 2026-06-18 (data na URL) | 2026-11-17 | [COMUNIDADE] não verificado | [[Benchmarks]] | Celery 5.6.3 vs Dramatiq 2.1.0 (alegação de snippet) | FALHOU: HTTP 403 (2026-11-17, WebFetch; igual ao registrado em Benchmarks) |
| 4 | https://judoscale.com/blog/choose-python-task-queue | não informado | Judoscale | não informado | 2026-11-17 | [COMUNIDADE] secundário (não independente) | [[Benchmarks]] | Resumo de segunda mão do teste de Steven Yue (RQ 51 s vs Celery 12 s) | Não verificada nesta rodada (nota indica consulta em 2026-11-17) |
| 5 | https://stevenyue.com/blogs/exploring-python-task-queue-libraries-with-load-test | Exploring Python Task Queue Libraries with Load Test | Steven Yue | jun/2024; atualizado 2025-11-01 (conforme notas) | 2026-11-17 | [BENCHMARK-INDEP] informal | [[Celery]], [[Celery-Redis]], [[Comparativo-Task-Queues]] | não informado (ver notas ao lado) | Acessível (amostragem 2026-11-17) |
| 6 | https://temporal.io/blog/benchmarking-latency-temporal-cloud-vs-self-hosted-temporal | Benchmarking Latency: Temporal Cloud vs Self-Hosted Temporal (título conforme URL; texto não reproduzido nas notas) | Rob Holland, Meagan Speare (Temporal Technologies) | 2024-05-22 | 2026-11-17 | [OFICIAL] vendor (benchmark) | [[Benchmarks]], [[Metricas]], [[Plano-de-Benchmark]] | Latência p50/p90 Cloud vs self-hosted (ver Benchmarks); vendor | Não verificada nesta rodada (nota indica consulta em 2026-11-17) |
| 7 | https://www.index.dev/skill-vs-skill/celery-vs-dramatiq-vs-huey | não informado | index.dev | não informado | 2026-11-17 | [COMUNIDADE] não verificado | [[Benchmarks]] | Celery 1.000-5.000 t/s/worker vs Dramatiq 5.000-15.000 (alegação de snippet) | Não verificada (notas dizem que não foi aberta) |
| 8 | https://www.windmill.dev/docs/misc/benchmarks/competitors/results/conclusion | não informado | Windmill Labs | não informado | 2026-11-17 | [COMUNIDADE/vendor] benchmark de concorrente | [[Benchmarks]] | Conclusões qualitativas de benchmark do próprio Windmill (vendor concorrente) | Não verificada nesta rodada (nota indica consulta em 2026-11-17) |

## Artigos, blogs e relatos de comunidade

| # | URL | Título | Autor / organização | Publicação / atualização | Acesso | Tipo de fonte | Usada em | Afirmações sustentadas | Verificação |
|---|---|---|---|---|---|---|---|---|---|
| 9 | https://brunseba.github.io/temporal-io-tech-watch/development/fastapi-integration | não informado | brunseba (autor individual) | não informado | 2026-11-17 | [COMUNIDADE] terceiro; conteúdo não aberto | [[Temporal]] | não informado (ver notas ao lado) | Não verificada (notas dizem que não foi aberta) |
| 10 | https://python.plainenglish.io/python-celery-beat-ran-every-scheduled-job-twice-after-our-redbeat-migration-a10d31856d4e | não informado | Python in Plain English (autor não informado) | não informado | 2026-11-17 | [COMUNIDADE] relato de experiência | [[Celery]] | não informado (ver notas ao lado) | Não verificada nesta rodada (nota indica consulta em 2026-11-17) |
| 11 | https://www.theregister.com/2025/05/01/redis_returns_to_open_source/ | Redis 'returns' to open source with AGPL license | The Register | 2025-05-01 (data na URL) | 2026-11-17 | Imprensa especializada (secundária) | [[Licencas-e-Custos]] | Redis <= 7.2 BSD-3; retorno à AGPL | Acessível (amostragem 2026-11-17) |

