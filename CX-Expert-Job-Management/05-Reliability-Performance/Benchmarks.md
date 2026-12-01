---
title: Benchmarks Publicados
type: research
category: reliability
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - benchmark
  - performance
sources:
  - https://github.com/steventen/python_queue_benchmark
  - https://judoscale.com/blog/choose-python-task-queue
  - https://temporal.io/blog/benchmarking-latency-temporal-cloud-vs-self-hosted-temporal
  - https://www.windmill.dev/docs/misc/benchmarks/competitors/results/conclusion
  - https://community.temporal.io/t/temporal-throughput/2263
  - https://docs.bswen.com/blog/2026-06-18-celery-alternatives-2026
  - https://www.index.dev/skill-vs-skill/celery-vs-dramatiq-vs-huey
  - https://dasroot.net/posts/2025/12/building-background-workers-python-celery-rq/
---

# Benchmarks Publicados

Relacionadas: [[Metricas]], [[Plano-de-Benchmark]], [[Garantias-de-Execucao]], [[Matriz-Comparativa]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]].

**Resumo honesto**: não foi encontrado nenhum benchmark independente, rigoroso e comparável entre todas as candidatas. Os números abaixo são pontuais, de metodologias diferentes, e **não devem ser somados ou comparados entre linhas**. Para o CX Expert, o carregamento (análises longas, provavelmente dominadas por I/O/LLM/SQL) torna o overhead da ferramenta provavelmente irrelevante frente ao tempo da análise [HIPOTESE]; o que importa é a confiabilidade ([[Cenarios-de-Falha]]). Executar [[Plano-de-Benchmark]] para confirmar.

Acesso a todas as fontes: 2026-11-17.

## 1. Benchmarks que abri e li

### 1.1 steventen/python_queue_benchmark (GitHub) [BENCHMARK-INDEP, informal]

- URL: https://github.com/steventen/python_queue_benchmark (página mostra "© 2026 GitHub"; sem data de benchmark visível na página).
- Metodologia: MacBook Pro 14" M2 Pro 16 GB; 20.000 jobs triviais (imprimir a hora); 10 workers; Redis via Docker Compose (Procrastinate usa PostgreSQL); tempo medido manualmente (início antes dos workers; fim lido do último job). O autor chama de "very naive".
- Resultados (enqueue / tempo total para 20.000 jobs):

| Biblioteca | Enqueue | Configuração | Tempo total |
|---|---|---|---|
| RQ | 4,03 s | 10 workers (worker-pool) | 51,05 s |
| Celery | 6,34 s | 10 threads | 11,68 s |
| Celery | 6,34 s | 10 processos | 17,60 s |
| Huey | 2,40 s | 10 threads | 4,15 s |
| Huey | 2,40 s | 10 processos | 3,62 s |
| Dramatiq | 3,27 s | 1 proc, 10 threads | 4,12 s |
| Dramatiq | 3,27 s | 10 proc, 1 thread | 4,35 s |
| Dramatiq | 3,27 s | default (10 proc, 8 threads) | 1,53 s |

- Limitações: máquina de desenvolvedor (Apple Silicon, não Linux/K8s), job trivial (mede overhead puro), sem repetições/variância, sem falhas/retries (o autor lista como trabalho futuro), versões não confirmadas por mim, medição manual. **Não mede** latência de recuperação, perda, duplicidade.
- Observação: ARQ, Taskiq e Procrastinate também são citados no repositório, mas não extraí números.

### 1.2 Judoscale (resumo do mesmo teste) [COMUNIDADE/secundário]

- URL: https://judoscale.com/blog/choose-python-task-queue. Cita RQ 51 s vs Celery com threads 12 s para 20.000 jobs pequenos, 10 workers. A página não traz hardware, broker, versões, data; é um resumo de segunda mão do teste do item 1.1 (a página cita stevenyue.com). Não é independente do 1.1.

### 1.3 Temporal: latência Cloud vs self-hosted (blog oficial) [OFICIAL, vendor]

- URL: https://temporal.io/blog/benchmarking-latency-temporal-cloud-vs-self-hosted-temporal, publicado em 22/05/2024 (Rob Holland, Meagan Speare).
- Metodologia: framework `temporalio/benchmark-latency`, cenário Omes `throughput_stress`, **um workflow por vez**, Activities leves, sem sleeps, workers na mesma região (AWS us-west-2), self-hosted com MySQL, nenhum componente acima de 80% CPU.
- Resultados (p50 / p90): WorkflowEndToEnd 750/950 ms (self-hosted) vs 376/476 ms (Cloud); StartWorkflowExecution 23,8/42,6 ms vs 17,7/23,8 ms; SignalWorkflowExecution 17,5/23,5 vs 7,64/9,76 ms; RespondWorkflowTaskCompleted 23,9/51,5 vs 17,8/24,7 ms; RespondActivityTaskCompleted 23,9/61,7 vs 17,3/30,8 ms.
- Limitações: vendor do Cloud; sem tamanhos de instância; sem número de runs/variância; carga mínima (não é throughput); self-hosted "bem ajustado". Os valores indicam que o overhead de orquestração do Temporal é na ordem de dezenas de ms por chamada ao servidor e ~0,4 a 0,9 s para um workflow completo com várias etapas [INFERENCIA a partir do teste; não generalizar].

### 1.4 Windmill: comparação de orquestradores [BENCHMARK-INDEP? Não: do vendor Windmill]

- URL: https://www.windmill.dev/docs/misc/benchmarks/competitors/results/conclusion
- Compara Airflow, Prefect, Temporal, Hatchet, Kestra e Windmill em cenários single/multi-worker (Python/JS/Go), tarefas longas (CPU) e leves de alta frequência.
- A página de conclusão consultada **não traz números, hardware nem data**; só conclusões qualitativas: Airflow pior em tarefas leves/alta concorrência; Prefect melhor que Airflow em tarefas longas mas com latência de orquestração em escala; Temporal e Windmill melhores em alta frequência; Temporal com maior throughput em Go multi-worker.
- Limitações: o autor é um dos concorrentes (Windmill) e se declara o melhor; metodologia e números estão em páginas que não abri; autor lista variância, centenas de workers e perda de pacote como trabalho futuro. **Usar apenas como indício, não como evidência.** Classificar [COMUNIDADE/vendor].

### 1.5 Temporal: capacidade em fórum oficial [OFICIAL-COMUNIDADE, informal]

- URL: https://community.temporal.io/t/temporal-throughput/2263 (resultado da busca; **a página não foi aberta por mim**, o resumo vem do snippet de busca). Dado: resposta de funcionário diz que throughput se mede em *state transitions*; regra grosseira de ~60 transições/s por vCPU de Cassandra e ~150/s por vCPU do cluster Temporal. Relatos de usuário: 20 execuções/s com helm default, 50/s após ajuste; outro relato de ~1000/s tunado. **Não verificado diretamente**; tratar como [COMUNIDADE, não verificado] e anedótico.

## 2. Benchmarks que encontrei só via resultado de busca (não abri; tratar com muita cautela)

| Fonte | Alegação | Status |
|---|---|---|
| bswen (https://docs.bswen.com/blog/2026-06-18-celery-alternatives-2026), jun/2026 | Celery 5.6.3 vs Dramatiq 2.1.0 em RabbitMQ 4.3; para CPU-bound a diferença quase some | **Não verificado**: HTTP 403 ao tentar abrir |
| index.dev (https://www.index.dev/skill-vs-skill/celery-vs-dramatiq-vs-huey) | Celery 1.000-5.000 tasks/s/worker, Dramatiq 5.000-15.000 | **Não verificado**: não abri; sem metodologia visível no snippet; provável estimativa |
| dasroot.net (https://dasroot.net/posts/2025/12/building-background-workers-python-celery-rq/), dez/2025 | Celery ~10.000 t/s no RabbitMQ, RQ ~12.500 no Redis 7 | **Não verificado**; metodologia não vista; ordem de grandeza discordante de 1.1 |
| markaicode (várias páginas) | Dramatiq 3.200 vs Celery 1.900 t/s com 8 workers; páginas de benchmark com placeholders | **Não verificado**; o próprio resultado de busca indica placeholders não preenchidos e viés declarado dos mantenedores do Dramatiq |

Há discordância forte entre fontes (1.1 mostra Dramatiq cerca de 3x mais rápido que Celery em jobs triviais; outras fontes citam ordens de grandeza distintas). Divergência de metodologia é a explicação mais provável [INFERENCIA]; por isso nenhum desses números deve entrar na [[Matriz-Comparativa]] como fato.

## 3. O que NÃO foi encontrado

- Benchmark independente de **Prefect, Airflow, Argo Workflows, Kubernetes Jobs** com throughput/latência comparáveis a Celery/Temporal: não encontrado.
- Benchmarks de **recuperação após falha** (MTTR), **perda de jobs** e **duplicidade** para qualquer ferramenta: não encontrados.
- Consumo de CPU/memória por worker publicado e comparável: não encontrado.
- Benchmarks sobre **SQL Server** como backend de fila/metadata (Procrastinate/Airflow/Prefect/Hatchet): não encontrados; Airflow declara SQL Server não testado para HA.
- Benchmark de overhead de Argo/K8s Jobs: o custo dominante é o *startup de Pod* (segundos), mas não encontrei número publicado [HIPOTESE]; medir no [[Plano-de-Benchmark]].
- [DELL-NAO-CONFIRMADO]: nenhum benchmark do ambiente Dell/KOB.

## 4. Como usar

1. Aceitar apenas ordem de grandeza: filas Python (Redis/RabbitMQ) têm overhead de milissegundos por job; orquestradores com persistência por passo (Temporal/Airflow/Prefect/Argo) têm overhead de dezenas a milhares de ms por passo. [INFERENCIA; sustentada parcialmente por 1.1 e 1.3]
2. Decidir por confiabilidade/operabilidade e validar com [[Plano-de-Benchmark]] em hardware do KOB.

Validação cruzada 2026-11-17: nenhum benchmark independente foi reexecutado; o repositório de Steven Yue e artigos citados não foram reabertos nesta validação. Ver [[Validacao-Cruzada]].
