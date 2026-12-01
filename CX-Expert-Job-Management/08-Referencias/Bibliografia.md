---
title: Bibliografia
type: reference
category: reference
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - referencias
  - bibliografia
sources: []
---

# Bibliografia

Índice geral das fontes da pesquisa. As tabelas completas (título, organização, datas, tipo, notas que usam cada fonte, afirmações sustentadas e verificação) estão em:

- [[Documentacoes-Oficiais]]: 152 URLs (documentação oficial, preços/licenciamento, metadados PyPI, texto-fonte de docs em raw GitHub, blog público da Dell).
- [[Repositorios-GitHub]]: 82 URLs (repositórios, API de releases, docs em blob, código-fonte e arquivos LICENSE).
- [[Artigos-Tecnicos]]: 11 URLs (benchmarks, blogs, fórum, relatos de comunidade).

Voltar: [[Home]]. Padrão: [[Padrao-de-Documentacao]] e seção 18.5 de [[Instrucoes-Originais]].

## Totais

**245 URLs únicas** extraídas dos `sources` e do corpo das notas das pastas 00 a 07 (excluídos [[Instrucoes-Originais]], [[Prompt-Agente-Dell-Interno]], [[PROMPT_DEVIN]] e as próprias notas de referência). Uma delas (`https://api.github.com/repos/`) é um prefixo truncado citado em [[Comparativo-Task-Queues]] e não aponta para recurso específico.

| Tipo | URLs | Rótulo de evidência predominante |
|---|---|---|
| Documentação oficial e afins | 152 | `[OFICIAL]` |
| Repositórios e código-fonte | 82 | `[OFICIAL]` (e terceiros, sinalizados) |
| Artigos, benchmarks, fórum, relatos | 11 | `[BENCHMARK-INDEP]` informal, `[COMUNIDADE]`, vendor |
| Fontes internas Dell | 0 | Nenhuma foi acessada (`[DELL-NAO-CONFIRMADO]`) |

## Regras de uso

- Data de acesso: 2026-11-17 em todas as fontes (conforme as notas), salvo indicação.
- Campos ausentes nas notas aparecem como "não informado"; nenhum título, data ou URL foi inventado.
- Versões e datas "2026" extraídas da API do GitHub (Temporal 1.32.2, Hatchet 0.114.2 etc.) só foram reconfirmadas para Celery 5.7.0 (PyPI), conforme [[Recomendacao-Arquitetural]] (divergência 14). Reconferir na implantação.
- Benchmarks: nenhum número entra na decisão (ver [[Benchmarks]] e [[Criterios-de-Decisao]]).

## Fontes sinalizadas (qualidade ou verificação insuficiente)

| Fonte | Problema | Onde está |
|---|---|---|
| docs.bswen.com (benchmark Celery vs Dramatiq, jun/2026) | Não verificada; HTTP 403 em [[Benchmarks]] e novamente na amostragem desta rodada | [[Artigos-Tecnicos]] |
| www.index.dev (Celery vs Dramatiq vs Huey) | Não aberta; sem metodologia visível; provável estimativa | [[Artigos-Tecnicos]] |
| dasroot.net (Celery e RQ, dez/2025) | Não aberta; ordem de grandeza discordante do teste de Steven Yue | [[Artigos-Tecnicos]] |
| community.temporal.io (throughput) | Resumo veio de snippet de busca; HTTP 403 na amostragem | [[Artigos-Tecnicos]] |
| judoscale.com | Resumo de segunda mão do teste de Steven Yue; não independente | [[Artigos-Tecnicos]] |
| windmill.dev (benchmark) | Vendor concorrente; página de conclusão sem números nem data | [[Artigos-Tecnicos]] |
| temporal.io (blog de latência) | Vendor do produto; sem variância; carga mínima | [[Artigos-Tecnicos]] |
| brunseba.github.io (FastAPI + Temporal) | Terceiro; conteúdo não aberto, apenas listado | [[Artigos-Tecnicos]] |
| python.plainenglish.io (RedBeat executou jobs em dobro) | Relato individual de comunidade | [[Artigos-Tecnicos]] |
| Dell blog público (2023) | Marketing auto-reportado e antigo; não prova que o KOB seja Tanzu | [[Documentacoes-Oficiais]] |
| Pacotes de terceiros (dramatiq-abort, taskiq-cancellation) | Mantenedores independentes; maturidade baixa | [[Repositorios-GitHub]], [[Documentacoes-Oficiais]] |
| Páginas "latest/stable/main" | Conteúdo mutável; o que foi lido em 2026-11-17 pode mudar | todas |
| Afirmações de preços/licenças | Dependem da data; política Dell sobre licenças não confirmada | [[Licencas-e-Custos]] |

Fontes Dell internas (Confluence, DDC, KOB): **nenhuma acessada**. Ver [[Pendencias-Infraestrutura]] e [[Prompt-Agente-Dell-Interno]].

## Verificação por amostragem

Rodada de 2026-11-17 com WebFetch em 14 URLs críticas (de 245; as demais não foram verificadas uma a uma). Além disso, as fontes listadas em `sources` de [[Validacao-Cruzada]] foram lidas pelo agente validador (marcadas nas tabelas como "Lida pelo validador").

| # | URL | Resultado | Observação |
|---|---|---|---|
| 1 | https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/ | Acessível | Título "CronJob"; cita timeZone |
| 2 | https://docs.celeryq.dev/en/stable/userguide/workers.html | Acessível | "Workers Guide" |
| 3 | https://docs.temporal.io/temporal-service/persistence | Acessível | Cassandra, PostgreSQL, MySQL; SQLite só dev (confirma ausência de SQL Server) |
| 4 | https://docs.hatchet.run/home/cron-runs | Acessível | "Recurring Runs with Cron" |
| 5 | https://pypi.org/pypi/celery/json | Acessível | Versão 5.7.0, licença BSD-3-Clause |
| 6 | https://www.rabbitmq.com/docs/quorum-queues | Acessível | "Quorum Queues" |
| 7 | https://www.dell.com/en-us/blog/dell-digital-transforms-and-protects-the-developer-experience/ | Acessível | Autora Blanca Garcia |
| 8 | https://stevenyue.com/blogs/exploring-python-task-queue-libraries-with-load-test | Acessível | "Exploring Python Task Queue Libraries with Load Test" |
| 9 | https://github.com/steventen/python_queue_benchmark | Acessível | Repositório existe |
| 10 | https://pypi.org/project/taskiq-cancellation/ | Acessível | taskiq-cancellation 0.0.1 |
| 11 | https://www.theregister.com/2025/05/01/redis_returns_to_open_source/ | Acessível | Manchete confirma retorno à AGPL |
| 12 | https://argo-workflows.readthedocs.io/en/latest/installation/ | Acessível | "Installation" |
| 13 | https://docs.bswen.com/blog/2026-06-18-celery-alternatives-2026 | **Falhou** | HTTP 403 (mesmo resultado de [[Benchmarks]]) |
| 14 | https://community.temporal.io/t/temporal-throughput/2263 | **Falhou** | HTTP 403; permanece não verificada |

Resumo: 12 acessíveis, 2 falharam, 0 divergências de conteúdo nas amostras abertas. A verificação confirmou apenas título/tema e os pontos indicados, não cada afirmação das notas. As 231 URLs restantes estão "não verificadas nesta rodada" (ou "lidas pelo validador").

## Fontes por nota (quantidade de URLs distintas citadas)

Notas com mais fontes: [[Validacao-Cruzada]] (42), [[Celery]] (25), [[Garantias-de-Execucao]] (22), [[Comparativo-Task-Queues]] (20), [[Temporal]] (20), [[Procrastinate]] (19), [[Cenarios-de-Falha]] (18).

| Pasta | Nota: nº de URLs |
|---|---|
| 02-Task-Queues | [[Celery]] 25; [[Celery-RabbitMQ]] 17; [[Celery-Redis]] 12; [[Dramatiq]] 15; [[RQ]] 17; [[Taskiq]] 16; [[Procrastinate]] 19; [[Huey]] 6; [[SAQ]] 9; [[APScheduler]] 7; [[Comparativo-Task-Queues]] 20 |
| 03-Workflow-Orchestration | [[Temporal]] 20; [[Prefect]] 10; [[Airflow]] 10; [[Argo-Workflows]] 16; [[Kubernetes-Jobs]] 12; [[Hatchet]] 11; [[Restate]] 9; [[Comparativo-Orchestrators]] 14 |
| 04-Infraestrutura-Dell | [[KOB]] 8; [[DDC]] 1; [[Imagens-Aprovadas]] 3; [[Servicos-Gerenciados]] 3; [[Licencas-e-Custos]] 14; [[Pendencias-Infraestrutura]] 3 |
| 05-Reliability-Performance | [[Garantias-de-Execucao]] 22; [[Retry-e-Backoff]] 17; [[Recuperacao-de-Falhas]] 12; [[Cenarios-de-Falha]] 18; [[Idempotencia]] 7; [[Metricas]] 6; [[Benchmarks]] 8; [[Plano-de-Benchmark]] 4 |
| 06-Decision | [[Criterios-de-Decisao]] 6; [[Matriz-Comparativa]] 6; [[Matriz-Ponderada]] 4; [[Shortlist]] 5; [[Recomendacao-Arquitetural]] 6; [[Arquitetura-Proposta]] 4 |
| 07-Migracao | [[Plano-de-Migracao]] 2; [[Impactos-no-Backend]] 0; [[Riscos]] 0; [[Avaliacao-Devin]] 0 |
| 01-Contexto | Sem URLs (baseado no briefing) |

Notas sem URLs próprias não significam falta de evidência: elas remetem às notas de tecnologia e de confiabilidade (ver [[Home]]).
