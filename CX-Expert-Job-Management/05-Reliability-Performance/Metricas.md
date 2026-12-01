---
title: Métricas de Decisão (7.1 a 7.6)
type: metric
category: reliability
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - metrics
  - benchmark
sources:
  - https://temporal.io/blog/benchmarking-latency-temporal-cloud-vs-self-hosted-temporal
  - https://github.com/steventen/python_queue_benchmark
  - https://docs.temporal.io/encyclopedia/detecting-activity-failures
  - https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html
  - https://www.prefect.io/docs/v3/advanced/detect-zombie-flows
  - https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/scheduler.html
---

# Métricas de Decisão

Relacionadas: [[Benchmarks]], [[Plano-de-Benchmark]], [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Cenarios-de-Falha]], [[Matriz-Comparativa]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]], [[Recomendacao-Arquitetural]].

Legenda de benchmark: **[OFICIAL]** = publicado pelo mantenedor/vendor; **[BENCH-INDEP]** = terceiros, de qualidade variável; **[ESTIMATIVA]** / **[HIPOTESE]** = minha estimativa a validar. "Nenhum" = não encontrei benchmark publicado (ver [[Benchmarks]]). Candidatas: Celery (RabbitMQ/Redis), Dramatiq, RQ, Temporal, Prefect, Airflow, K8s Jobs/CronJobs, Argo.

Para cada métrica: o que mede, por que importa, como medir ([[Plano-de-Benchmark]] define o experimento), ferramentas, benchmarks publicados.

Fonte de dados comum para medir: timestamps gravados pela aplicação na tabela `job_event` (`submitted_at`, `enqueued_at`, `started_at`, `finished_at`, `attempt`), Prometheus (Celery exporter/Flower, `rabbitmq_prometheus`, métricas SDK do Temporal, `kube-state-metrics`, métricas do Argo controller) e logs. [INFERENCIA]

## 7.1 Performance

| Métrica | O que mede | Por que importa | Como medir | Ferramentas | Benchmark publicado |
|---|---|---|---|---|---|
| Throughput (jobs/s) | Jobs concluídos por unidade de tempo com N workers saturados | Capacidade em picos (muitas análises no fim do dia) | Enfileirar M jobs sintéticos; M / (t_fim - t_início) | Todas; em K8s Jobs/Argo limitado pela criação de Pods | Jobs triviais, 10 workers, M1 Pro, Redis: Dramatiq 1,53 s / Celery 11,68 s / RQ 51 s para 20.000 jobs [BENCH-INDEP informal, ver [[Benchmarks]] 1.1]. Temporal: sem throughput oficial comparável; relatos comunitários não verificados. Prefect, Airflow, Argo, K8s: nenhum |
| Latência de enfileiramento | Tempo da chamada de submissão (API -> broker/DB confirmado) | Impacta tempo de resposta do FastAPI | Medir `submit()` p50/p95/p99; separar com/sem publisher confirms | Todas | Enqueue 20.000 jobs: Dramatiq 3,27 s, Huey 2,40 s, RQ 4,03 s, Celery 6,34 s (total, não por job) [BENCH-INDEP informal]. Temporal StartWorkflowExecution p50/p90: 23,8/42,6 ms (self-hosted, MySQL) [OFICIAL vendor, 2024] |
| Latência submissão -> início (queue wait) | Atraso até um worker começar | Experiência do usuário e SLA | `started_at - enqueued_at` | Todas; Temporal: métrica `schedule_to_start_latency` | Temporal workflow completo (poucas etapas) p50 750 ms self-hosted [OFICIAL vendor]; demais: nenhum |
| Tempo de processamento | Duração do job | Separa custo do job do overhead da ferramenta | `finished_at - started_at` | Todas | n/a (dependente do workload) |
| Latência de recuperação após falha | Do kill do worker até o job reiniciar | Janela de indisponibilidade | Kill -9 / `kubectl delete pod --grace-period=0`; tempo até `attempt=2 started` | Todas | Nenhum publicado. Parametrizável: visibility timeout Celery+Redis 1h padrão [OFICIAL]; heartbeat Temporal; Prefect 9 min Cloud [OFICIAL] |
| Overhead da ferramenta | Tempo extra vs executar a função direto | Custo "fixo" por job | Job `noop`; comparar com função local | Todas | Temporal: ~0,4-0,9 s por workflow completo (item 1.3) [OFICIAL vendor]; K8s Jobs: startup de Pod (segundos) [HIPOTESE, nenhum benchmark] |
| CPU e memória | Consumo de workers e componentes do plano de controle | Dimensionamento/custo | `kubectl top`, cAdvisor, Prometheus (container_cpu/memory) por componente em repouso e sob carga | Todas (incluir broker, DB, scheduler) | Nenhum comparável encontrado |

## 7.2 Confiabilidade

| Métrica | O que mede | Por que importa | Como medir | Ferramentas | Benchmark |
|---|---|---|---|---|---|
| Taxa de jobs perdidos | Jobs aceitos pela API que nunca terminam em estado final | Requisito principal (quedas de pod) | `submitted - (done+failed+dead)` após experimento com falhas | Todas | Nenhum. Esperado [INFERENCIA]: Celery default (ack early) > 0; Celery acks_late/Dramatiq/Temporal ~ 0 em kill de worker |
| Taxa de execução duplicada | Execuções por job_id > 1 | Exige idempotência | `count(distinct attempt_id)` por `job_id` + efeito sintético em tabela `effects` com contagem | Todas | Nenhum |
| Taxa de efeito duplicado no negócio | Linhas duplicadas apesar de idempotência | Mede se a camada da aplicação funciona | Duplicatas em `effects` por `job_id` | Todas | Nenhum |
| Taxa de sucesso/falha | `done / total`, `failed / total` | SLO | Contadores por estado final | Todas | Nenhum |
| Taxa de retry | Tentativas extras / jobs | Custo e saúde de dependências | `sum(attempt-1)/n` | Todas | Nenhum |
| MTTR | Tempo médio para o job voltar a progredir | Impacto de incidente | ver recuperação | Todas | Nenhum |
| Recuperação após restart de pod | % dos jobs em voo que terminam após kill | Requisito de resiliência | Experimentos A/B/C de [[Plano-de-Benchmark]] | Todas | Nenhum |
| Indisponibilidade do broker/banco | Comportamento (rejeita, bufferiza, perde) | Cenários 3 e 4 | Chaos: bloquear tráfego (NetworkPolicy/chaos-mesh `NetworkChaos`) ao broker/DB por X s | Todas | Nenhum. Qualitativo em [[Cenarios-de-Falha]] |

## 7.3 Escalabilidade

| Métrica | O que mede | Por que importa | Como medir | Ferramentas | Benchmark |
|---|---|---|---|---|---|
| Throughput com 1/2/4/8 workers | Curva de escala | Planejamento de réplicas | Repetir throughput com N workers | Todas | Nenhum multi-N comparável. Só N=10 em [[Benchmarks]] 1.1 |
| Eficiência de escala | `T(N)/(N*T(1))` | Detecta gargalo (broker/DB) | Calculado da curva | Todas | Nenhum |
| Múltiplas filas | Isolamento de filas (ex.: sob demanda vs batch) | Evitar starvation | 2 filas com cargas distintas; medir latência da fila "quente" | Celery/Dramatiq/RQ/Temporal (task queues)/Argo (templates) | Nenhum |
| Comportamento sob aumento de carga | Latência vs taxa de chegada | Picos de fim de dia | Rampa com k6/locust no endpoint de submissão | Todas | Nenhum |
| Limite de concorrência global e por tipo | Respeita caps? | Requisito funcional (proteger SQL Server/LLM) | Submeter 100 jobs com cap 4; medir máximo de `running` simultâneo | Celery (concurrency/rate limits; por tipo exige filas dedicadas), Dramatiq (rate limiters), Temporal (maxConcurrentActivityTaskExecutions/worker; task queue), Airflow (pools), Argo (semaphores), K8s Jobs (parallelism) [INFERENCIA, não verificado em doc nesta pesquisa] | Nenhum |

## 7.4 Operação e manutenção

Métricas majoritariamente qualitativas; medir com checklist e tempo/esforço (horas-pessoa).

| Métrica | O que mede | Como medir | Observação / evidência |
|---|---|---|---|
| Complexidade de implantação | Passos para subir em K8s | Contar manifestos/Helm values; tempo até "hello job" | Sem benchmark. Temporal e Airflow tendem a exigir mais serviços [INFERENCIA]; K8s Jobs menos |
| Nº de componentes/serviços | Broker, DB, scheduler, UI, workers... | Inventário | Celery+RabbitMQ: broker + worker (+beat, +result backend); Temporal: frontend/history/matching/worker + persistência (+ Elasticsearch/visibility opcional); Airflow: scheduler, webserver/API, workers, metadata DB; [INFERENCIA]. Ver notas de cada ferramenta |
| Complexidade de configuração | Nº de parâmetros críticos para ficar seguro | Contar defaults perigosos | Ex.: Celery: `acks_late`, `reject_on_worker_lost`, visibility timeout, prefetch (padrão 4), delivery-limit 20 [OFICIAL] |
| Facilidade de atualização | Risco/tempo de upgrade | Simular upgrade minor/major em staging | Airflow: upgrades de DB; Temporal: schema + versionamento de workflow [INFERENCIA] |
| Intervenção manual | Eventos que exigem operador | Contar nos experimentos de falha (DLQ, zombie, requeue) | RQ failed registry, Prefect crashed sem automação, DLQ Dramatiq [OFICIAL parcial] |
| Troubleshooting | Tempo para diagnosticar job travado | Cenário "job preso" cronometrado | Temporal UI com event history é ponto forte [INFERENCIA]; Flower/Celery; Argo UI/logs |
| Maturidade da comunidade | Atividade, releases, adoção | Estrelas, commits, issues abertas (GitHub), releases | Não coletado por este agente; ver [[Matriz-Comparativa]] |
| Qualidade da documentação | Cobertura de garantias e falhas | Checklist: doc responde "o que acontece se o worker morrer?" | Observação deste estudo: Celery, Temporal, Airflow documentam; RQ e Dramatiq deixam lacunas sobre redelivery; Prefect docs redirecionam (docs.prefect.io -> www.prefect.io/docs) |

## 7.5 Experiência de desenvolvimento

| Métrica | Como medir | Observação |
|---|---|---|
| Integração com FastAPI | Linhas e tempo para endpoint de submissão + status; suporte async | Celery/Dramatiq/RQ: broker + `.delay()/.send()`; Dramatiq e RQ são sync (async parcial); Temporal client é async; K8s Jobs exige API do cluster (cliente Python `kubernetes`). [INFERENCIA, não verificado em docs] |
| Curva de aprendizado | Horas até o primeiro job com retry+timeout | Temporal exige conceitos de determinismo/replay [OFICIAL na event-history] |
| Complexidade de implementação | LOC e conceitos para o workload sintético | Medir no [[Plano-de-Benchmark]] |
| Facilidade de testes | Rodar o job em teste unitário sem infra | Dramatiq: broker em memória (stub) [OFICIAL: motivation]; Celery `task_always_eager`; Temporal: test environment [HIPOTESE não verificado] |
| Novas funcionalidades | Esforço para adicionar prioridade/cancelamento/pausa | Ver [[Matriz-Comparativa]] |
| SDKs/bibliotecas | Linguagens, versão do SDK Python | Não coletado aqui |

## 7.6 Custo

| Métrica | Como medir | Observação |
|---|---|---|
| Infraestrutura | vCPU/GB por componente em repouso e sob carga (7.1 CPU/mem) x preço | [DELL-NAO-CONFIRMADO] Preços e cotas no KOB/DDC |
| Recursos estimados | Soma de requests/limits dos manifestos | K8s Jobs: zero custo em repouso (Pods efêmeros) [INFERENCIA] |
| Licenciamento | Licença do projeto e restrições | Ver notas por ferramenta (não pesquisado aqui) |
| Serviços gerenciados | Custo de Temporal Cloud/Prefect Cloud/Astronomer; Temporal Cloud cobra por ação (docs mencionam "Actions") | [OFICIAL parcial: docs do Temporal descrevem limites em Actions/s; preços não verificados] |
| Custo operacional | Horas/mês de manutenção x custo/hora | Estimar a partir de 7.4 [HIPOTESE] |

## Painel mínimo recomendado (Prometheus/Grafana) [INFERENCIA]

`jobs_submitted_total`, `jobs_started_total`, `jobs_finished_total{status}`, `job_queue_wait_seconds`, `job_run_seconds`, `job_attempts`, `jobs_running`, `jobs_stuck_total` (lease expirado), `dlq_size`, `oldest_queued_age_seconds`. Emitir da aplicação (neutro à ferramenta) para comparar de forma justa.

## Observações

- Duplicidade e perda só podem ser medidas de forma neutra com um **efeito sintético no SQL Server** (tabela `effects` com `job_id`, `attempt`), nunca confiando no estado da própria ferramenta.
- Interpretar número de benchmark sem workload similar é enganoso; ver limitações em [[Benchmarks]].

Validação cruzada 2026-11-17: nomes de métricas do Flower/Temporal/K8s não foram reabertos individualmente; pendente verificação no PoC. Ver [[Validacao-Cruzada]].
