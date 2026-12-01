---
title: Airflow
type: technology
category: workflow-orchestration
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - orchestration
  - airflow
sources:
  - https://github.com/apache/airflow
  - https://api.github.com/repos/apache/airflow/releases/latest
  - https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/executor/index.html
  - https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/pools.html
  - https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dag-run.html
  - https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html
  - https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/scheduler.html
  - https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/logging-monitoring/metrics.html
  - https://airflow.apache.org/docs/apache-airflow/stable/release_notes.html
  - https://raw.githubusercontent.com/apache/airflow/main/airflow-core/docs/administration-and-deployment/scheduler.rst
---

# Airflow

Parte de [[Comparativo-Orchestrators]]. Ver [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]]. Comparar com [[Prefect]] e [[Argo-Workflows]].

## Resumo

Plataforma Apache para **pipelines agendados** definidos como DAGs em Python. É a mais madura e documentada do grupo, mas o modelo central (DAG Run com data lógica, scheduler que varre o banco de metadados) é pensado para **batch agendado**, não para uma fila de jobs operacionais sob demanda com cancelamento em execução e prioridade por job.

- Versão verificada: **3.4.0**, publicada em 2026-11-06 `[OFICIAL]` (https://api.github.com/repos/apache/airflow/releases/latest, acesso 2026-11-17). O README lista 3.4.0 como "Maintenance"; testada com Python 3.11 a 3.14 `[OFICIAL]` (https://github.com/apache/airflow).
- Licença: **Apache-2.0**, ~47,5 mil estrelas (mesma fonte). Sem histórico de relicenciamento encontrado (não verificado em profundidade).
- Novidades da 3.4.0 relevantes: estado "Draining" de DAGs (para novos runs agendados, deixa os ativos terminarem e pausa o DAG), loops de tarefas, psycopg3 padrão; Python 3.10 removido `[OFICIAL]` (https://airflow.apache.org/docs/apache-airflow/stable/release_notes.html).

## Modelo de execução

- DAG = grafo de tasks; **scheduler** cria DagRuns e enfileira task instances; **executor** decide onde a task roda; **workers** executam.
- Executores `[OFICIAL]` (https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/executor/index.html): Local (padrão; roda dentro do scheduler), CeleryExecutor/Batch/Edge (workers persistentes consumindo uma fila central), KubernetesExecutor/EcsExecutor (um pod/contêiner por task: isolamento, mas latência de partida e custo para tasks curtas). Desde a 2.10 é possível **vários executores**; executores híbridos (ex.: CeleryKubernetes) foram removidos na 3.0.0.
- Celery exige broker (Redis/RabbitMQ) `[INFERENCIA]`; ver [[Celery]] e [[Celery-RabbitMQ]] para o lado fila.

## Persistência e HA

- Estado em **banco de metadados**: PostgreSQL 12+ e MySQL 8.0+ totalmente suportados; **SQL Server não testado em HA**; SQLite só para desenvolvimento ("não usar em produção") `[OFICIAL]` (https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/scheduler.html).
- Vários schedulers desde a 2.0 usando apenas o banco (lock de linha `SELECT ... FOR UPDATE` na tabela de pools); escala quase linear até o banco virar gargalo; PgBouncer recomendado (mesma fonte).

## Recuperação, retry e timeout

- Task instances "undead/zombie" (worker morto, OOM, liveness): o scheduler detecta e marca como failed ou retenta se houver retries `[OFICIAL]` (https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html).
- `retries`, `retry_delay`, `retry_exponential_backoff`, `max_retry_delay`; `execution_timeout` levanta `AirflowTaskTimeout` com SIGTERM e depois SIGKILL; `AirflowFailException` falha sem retries (mesma fonte). Detalhe do cálculo do backoff não explicado na página. Ver [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]].
- Garantia efetiva: **at-least-once por task** `[INFERENCIA]`; tasks devem ser idempotentes ([[Idempotencia]]).

## Agendamento e sob demanda

- Cron via timetables (`CronTriggerTimetable` por padrão com strings cron/presets; `CronDataIntervalTimetable` para janelas de dados) `[OFICIAL]` (https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dag-run.html). Timezone: suportado pelo Airflow (aware datetimes), não detalhado nas páginas abertas.
- Catchup padrão `False`: perde runs perdidos, cria uma run para o tick mais recente.
- Disparo externo: CLI `airflow dags trigger --conf`, UI, **REST API**, `TriggerDagRunOperator` (mesma fonte). Endpoints e autenticação da API REST não foram verificados (a página de referência aberta estava vazia).
- Evitar duplicidade: `max_active_runs` limita runs simultâneas do DAG `[INFERENCIA]` (a página aberta não o explica fora de backfills).
- Cada disparo sob demanda cria uma DagRun com "conf" JSON; milhares de runs por dia pesam o banco de metadados `[INFERENCIA]`.

## Concorrência e prioridade

- **Pools**: número de slots por pool; `pool_slots` por task; `priority_weight` ordena a fila; `default_pool` com 128 slots `[OFICIAL]` (https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/pools.html). Pool por tipo de job = concorrência por tipo (**Nativo**).
- Concorrência global: `core.parallelism`, `max_active_tasks_per_dag` (nome citado; descrição na página do scheduler não verificada) `[INFERENCIA]`.

## Cancelamento e pausa

- Pausar DAG impede novos runs agendados (conceito básico, página não aberta aqui); 3.4 adiciona "Draining".
- Cancelar uma run em execução: marcar a run/task como failed na UI/API; a documentação aberta **não** descreve cancelamento limpo de DagRun inteira (só marcar task instances) `[OFICIAL, lacuna]` (dag-run page). A task em execução recebe SIGTERM ao ser marcada como failed `[INFERENCIA]`.
- Distinções: pausar **DAG** (impede novos runs) ≠ pausar **pool** (não existe como pausa; zerar slots `[INFERENCIA]`) ≠ cancelar run.
- Excluir: DagRun/DAG podem ser removidos pela API/UI `[INFERENCIA]`.

## Status, progresso, UI, métricas

- UI web madura (grid, graph, logs por task). Progresso customizado: XCom/logs; sem barra de progresso nativa `[INFERENCIA]`.
- Métricas via **StatsD** ou **OpenTelemetry**; Prometheus via `statsd_exporter` ou coletor OTel (histogramas exponenciais exigem Collector contrib 0.115+) `[OFICIAL]` (https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/logging-monitoring/metrics.html). Exemplos: `pool.open_slots`, `ti_failures`, `dagrun.schedule_delay`.

## Integração Python/FastAPI

DAGs em Python; a API REST do Airflow permite ao FastAPI disparar runs (via HTTP). Workers não compartilham código com a API do CX Expert a menos que se empacote a análise como task/Operator ou KubernetesPodOperator `[INFERENCIA]`.

## Infraestrutura

Scheduler(s), API server/webserver, DAG processor, triggerer, banco Postgres/MySQL, executor (Celery + broker, ou Kubernetes) e armazenamento de DAGs/logs. É o stack mais pesado em número de componentes. Dell: [DELL-NAO-CONFIRMADO].

## Adequação ao CX Expert

`[INFERENCIA]`: **mais indicado para pipelines de dados agendados** do que para jobs operacionais sob demanda. Pontos: latência de agendamento (o scheduler faz loop sobre o banco), sobrecarga por DagRun, cancelamento fraco, ausência de fila com prioridade por job arbitrário (apenas `priority_weight` dentro de pool), e SQL Server não suportado como metadados. Não recomendado para shortlist, exceto se a Dell já oferecer Airflow gerenciado ([DELL-NAO-CONFIRMADO]).

## Limitações e pontos negativos

- Peso operacional (muitos componentes), latência, banco de metadados como gargalo.
- Semântica de data lógica confunde para jobs sob demanda.
- Cancelamento e pausa granular limitados.
- Quebras entre versões (3.0 removeu executores híbridos; 3.4 remove Python 3.10 e alguns aliases).

## Classificação resumida

| Requisito | Classe | Observação |
|---|---|---|
| Persistência | Nativo | Metadata DB Postgres/MySQL |
| Prioridade | Configurável | `priority_weight` em pools |
| Concorrência por tipo | Nativo | Pools |
| Cron | Nativo | Timetables |
| Sob demanda | Parcial | REST/CLI, mas overhead por DagRun |
| Cancelamento em execução | Parcial | Marcar failed; sem semântica limpa documentada |
| Pausa | Parcial | Pausa de DAG; sem pausa de run |
| UI/métricas | Nativo/Configurável | StatsD/OTel |

Validação cruzada 2026-11-17: Airflow 3.4.0 (2026-11-06) e Apache-2.0 confirmados; scheduler.rst confirma multi-scheduler via row-level locking, PostgreSQL 12+/MySQL 8.0+ plenamente suportados e SQL Server "has not been tested with HA". Ver [[Validacao-Cruzada]].
