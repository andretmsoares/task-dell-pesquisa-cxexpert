---
title: Avaliação de complexidade de migração do gerenciamento de jobs (código real)
type: deliverable
category: migration
status: executed
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - migracao
  - avaliacao
sources:
  - "[[PROMPT_DEVIN]]"
  - "[[Avaliacao-Devin]]"
---

# Avaliação de complexidade de migração do gerenciamento de jobs

Resultado da execução do [[PROMPT_DEVIN]] sobre o código real do backend (repositório `genesys-data-analysis`, serviço "CX Expert backend"). Documento de **somente leitura**: nenhum arquivo do repositório analisado foi alterado.

## 1. Resumo executivo

- **Commit analisado**: `23ee842b76fb99db4fb04f771a89d83f21fe5643` (`origin/develop`, 2026-11-17).
- **Premissa do briefing parcialmente refutada.** O estado dos jobs **não** vive só em memória: há tabela `jobs` com `owner_id` e `heartbeat_at`, recuperação no startup (`recover_interrupted`), retomada por checkpoint (conversas já persistidas não são reprocessadas) e trava entre instâncias no agendamento (índice único `(schedule_name, business_date)`). Evidência em §4.
- **Gaps reais confirmados**: (1) o processo é forçado a 1 réplica/1 worker (`Dockerfile` ENTRYPOINT `--workers 1`, `k8s/prd/deployment.yaml:13-17`); (2) pausa/cancelamento em execução dependem de objetos em memória (`_JobSignal`) e só funcionam na instância dona; (3) concorrência de 1 job por semáforo em processo; (4) não há timeout nem prioridade por job (não encontrado); (5) sem drenagem em SIGTERM; (6) topic runs não retomam (viram `failed`).
- **Scores de complexidade de migração** (1 = muito baixa, 5 = muito alta): **S2 = 3,40 (média)** < **S1 = 3,90 (alta)** < **S3 = 4,35 (muito alta)**. Diferenças maiores que 0,30: sem empate técnico. A ordem se mantém nos três cenários de sensibilidade.
- **Flags de veto** (C5, C6 ou C8 = 5): nenhuma.
- **Confiança: média-baixa.** C1, C2 e C3 saturam em 5 nas três soluções (pouco poder de discriminação); a cobertura de testes sobre F não foi medida `[SEM-EVIDENCIA]`; a suíte não foi executada (exige SQL Server real); infraestrutura Dell não confirmada `[DELL-NAO-CONFIRMADO]`.
- **Leitura**: complexidade de migração é uma entrada, não a decisão (ver [[Matriz-Ponderada]]). O código atual já resolve parte do que a pesquisa atribuía como dor; o ganho real de qualquer solução está em multi-réplica, cancelamento/pausa cross-instance, timeout/prioridade e observabilidade.
- **Principais bloqueios/perguntas**: SLA da análise de fim do dia, volume real, se a pausa é de fila/agendamento/execução, política Dell para RabbitMQ/PostgreSQL/Temporal, necessidade de Whisper local e modelos no worker.

## 2. Metodologia e premissas

- Data: 2026-11-17. Repositório: `C:\Users\...\Documents\Dell\genesys-data-analysis` (GitLab Dell). O clone local estava na branch `feature/chat-help-suggestions` (upstream removido), então o `git pull` apenas atualizou as refs remotas. A análise usou `git archive origin/develop` extraído em diretório temporário (fora do repositório). Working tree do clone não foi tocada.
- Busca por arquivos: leitura direta + grep. Script de fan-in do Anexo A executado com `python -I` fora do repositório.
- **Não executado**: suíte de testes (usa schema descartável em SQL Server real, ver `AGENTS.md`), qualquer job, migration ou chamada externa.
- **Não medido** (`[SEM-EVIDENCIA]`): % de cobertura de testes sobre F (o CI roda `pytest --cov`, mas o valor não foi obtido); volumes e durações reais de job; tamanho de arquivo `data/`.
- Valores marcados `[ESTIMATIVA]` derivam de analogia explicada no texto. Não há estimativa de horas.
- Escopo de F: ver §3. F fica restrita ao **job de análise** (o que o briefing chama de scheduler/fila); componentes paralelos similares estão listados à parte (§4, linha "outros").

## 3. Estrutura do repositório (passo 0)

| Item | Achado | Evidência |
|---|---|---|
| Aplicação | `app/` (111 arquivos `.py`): `api` 17, `auth` 5, `clients` 5, `db` 4, `schemas` 4, `services` 59, `topic_discovery` 13, raiz 4 | `git archive` + contagem |
| **N_app** | **111** | idem |
| Testes | `tests/` com 70 arquivos `test_*.py` (**T_tot = 70**) | contagem |
| Ponto de entrada | `app/main.py` (`FastAPI(... lifespan=lifespan)`) | `app/main.py:132-137` |
| Servidor | uvicorn, 1 worker | `Dockerfile` (ENTRYPOINT `--workers 1`) |
| Dependências | `requirements.txt` (runtime), `requirements-dev.txt`, `requirements-notebooks.txt`; Python 3.11 | `Dockerfile`, `pyproject.toml` |
| ORM / driver | SQLAlchemy 2.0.36, pyodbc 5.3.0, ODBC Driver 18 | `requirements.txt`, `Dockerfile` |
| Migrations | Alembic 1.14.1; 27 revisões em `migrations/versions/` | `migrations/` |
| Pool de conexões | `db_pool_size` 15 (padrão), prd 15 + overflow 25 | `app/config.py:286`, `k8s/prd/configmap.yaml:18-19` |
| LLM / STT | `openai`, `faster-whisper` (Whisper local no mesmo processo) | `requirements.txt` |
| CI | `.gitlab-ci.yml` (build, lint ruff, pytest `-n 8 --cov`, SonarQube, SAST, deploy dev/hml/prd) | `.gitlab-ci.yml`, `pyproject.toml` |

**F (footprint do gerenciamento de jobs de análise)** — 4 arquivos, 2.527 LOC:

```
app/services/jobs.py                    1773 LOC  runner, sinais pause/cancel, heartbeat, recuperação, pipeline
app/services/scheduler.py                506 LOC  agendamento do fim do dia (thread em processo)
app/services/persistence.py              161 LOC  escritor em lote com fila em memória
app/services/transcription_progress.py    87 LOC  progresso de transcrição em memória (lock de módulo)
```

## 4. Inventário do gerenciamento atual

| Capacidade | Existe? | Onde | Como funciona | Observações |
|---|---|---|---|---|
| Enfileirar | Sim (parcial) | `app/api/routes_analysis.py:92-93`; `app/services/jobs.py:130-134` | `runner.create` grava linha em `jobs` (status `queued`); `BackgroundTasks.add_task(runner.run, ...)` roda na mesma instância | Não há fila externa; a "fila" é o semáforo `jobs.py:122-124` e o status `queued` com `stage=waiting_for_job_slot` (`jobs.py:362-369`) |
| Consumir | Sim | `jobs.py:354-388` (`run`) | Thread da requisição/background executa `_run` e o pipeline | Pipeline com 4 `ThreadPoolExecutor` (`jobs.py:873-881`): LLM `llm_max_workers` (100), Whisper (1), transcrição, enriquecimento |
| Agendar (fim do dia, timezone) | Sim | `scheduler.py:171-210`, `83-95`, `49-54` | Thread daemon `auto-analysis-scheduler` com polling (`auto_analysis_poll_seconds`, 30 s); `America/Chicago`; janela do dia local em UTC com tratamento de DST; catch-up de N dias | `k8s/prd/configmap.yaml:42-45`: habilitado em prd, 03:00, prazo 08:00. Configuração salva em `app_settings` (`scheduler.py:213-224`, `442-491`) |
| Evitar agendamento duplicado com réplicas | Sim | `models.py:390-413`; `scheduler.py:303-341` | Índice único `(schedule_name, business_date)`; `INSERT` com `begin_nested`; `IntegrityError` = outra instância pegou o dia; retry por `UPDATE ... WHERE status AND attempts` | Já resolve o "Beat duplicado" do desenho S1 |
| Limite de concorrência global | Sim | `config.py:148` (`max_concurrent_analysis_jobs`=1); `jobs.py:122-124` | `BoundedSemaphore` **por processo** | Com N réplicas, o limite vira N; `k8s/*/configmap.yaml:36-37` = 1 |
| Limite por tipo | Não encontrado | `grep -rn "job_type\|per_type" app` sem resultado | Só existe o tipo "análise" (manual/scheduled via `params.trigger`) | — |
| Prioridade | Não encontrado | `grep -i priority app/services/jobs.py` sem resultado | — | O scheduled espera atrás do manual pelo semáforo |
| Manter estado | Sim | `models.py:369-387` (`Job`); `repository.py:3562-3585` | `status`, `stage`, `params`, `progress` (JSON), `report` (JSON), `owner_id`, `heartbeat_at`; membership em `job_conversations` (`models.py:481-502`) | Progresso é gravado com throttling (`jobs.py:495-527`, `config.py:145-146`). Estados: `queued, running, paused, recovering, cancelling, cancelled, completed, failed` |
| Pausar/retomar | Sim (cooperativo, em processo) | `jobs.py:58-92`, `244-324`; `routes_analysis.py:150-180` | `_JobSignal` (dois `threading.Event`); `signal.check()` em pontos seguros (`jobs.py:1193, 1263, 1271, 1274, 1287, 1680`) | Pausa de **execução em curso** já é requisito atendido. Sem sinal local, `pause` marca órfão como `paused` (`jobs.py:246-260`) |
| Cancelar pendente | Sim | `jobs.py:326-348` | Sem sinal local: grava `cancelled` direto | **Risco**: se o job roda em **outra** instância viva, o banco vira `cancelled` mas a execução continua (`jobs.py:335-343`, sem checar `owner_id`) |
| Cancelar em execução | Sim (cooperativo) | `jobs.py:344-346`, `98-102` | `signal.cancel()` + status `cancelling`; executores encerram com `cancel_futures` | Só na instância dona. A rota ainda faz `time.sleep(0.3)` (`routes_analysis.py:190-191`) |
| Excluir | Sim | `routes_analysis.py:195-209`; `repository.py:3585` | Bloqueia se ativo/running | — |
| Consultar/alterar estado | Sim | `routes_analysis.py:97-147`; `repository.py:3774-3816` | Lista/detalhe/summary; `progress` sem `conversation_ids` | Contrato consumido pelo frontend (`../genesys-data-analysis-frontend`) |
| Retry/backoff | Parcial | `scheduler.py:343-354` (dia); `config.py:154` (`llm_max_retries`=3, tenacity) | Retry no nível do **dia** (`auto_analysis_max_attempts`=3, `retry_minutes`=15; sem limite enquanto Genesys inalcançável e antes do prazo). Retry de chamadas LLM no cliente | Retry de **job** manual: não encontrado (usuário usa Play) |
| Timeout | Não encontrado | `grep -i timeout app/services/jobs.py` só acha timeouts de espera de semáforo/pausa/futures (`jobs.py:89, 369, 1183`) | Não há timeout por job | — |
| Restart/SIGTERM | Parcial | `main.py:120-129`; `k8s/prd/deployment.yaml:26` | `lifespan` só chama `get_auto_scheduler().stop()` e `shutdown_clients()`; threads são `daemon`; sem handler de SIGTERM (`grep SIGTERM app` sem resultado relevante) | `terminationGracePeriodSeconds: 60`; job em voo é interrompido e recuperado depois |
| Recuperação de jobs em voo | Sim | `main.py:83-92`; `jobs.py:136-191` | No startup, jobs `running/queued/recovering` sem `report` e sem dono vivo são relançados em uma thread única, com `skip_existing=False` e retomada por `_load_resume_state` (`jobs.py:480-486`, `1517-1566`) | Heartbeat a cada 30 s, obsoleto após 300 s (`config.py:45-46`, `jobs.py:225-242`). Evita a dupla execução entre instâncias (`jobs.py:197-211`) |
| Outros (fora de F, mesmo padrão) | Sim | `topic_discovery/runner.py:101-117` e `recover_interrupted` (marca `failed`, não retoma); `topic_discovery/index.py` (thread `topic-index`); `local_transcription.py:32-49`; `routes_interactions.py:45,563` (thread de mix de áudio); `genesys_datatables.py:329` (loop diário) | Todos `threading.Thread` daemon em processo | Não entram em F/A; devem entrar na decisão (ver riscos) |

```mermaid
flowchart LR
  API["POST /api/v1/analysis/jobs\n(routes_analysis.py:77)"] -->|create| DB[("SQL Server\njobs, job_conversations")]
  API -->|BackgroundTasks| RUN["AnalysisJobRunner.run\n(jobs.py:354)"]
  SCH["AutoAnalysisScheduler\nthread, poll 30s\n(scheduler.py:201)"] -->|"INSERT unico\n(schedule_name, business_date)"| SAR[("scheduled_analysis_runs")]
  SCH -->|create + Thread| RUN
  RUN -->|"semaforo 1 job/processo"| PIPE["_stream_pipeline\n4 ThreadPools + writer"]
  PIPE -->|"checkpoint + heartbeat"| DB
  BOOT["startup: recover_interrupted\n(main.py:85)"] -->|"relanca orfaos"| RUN
  CTRL["pause/resume/cancel"] -->|"sinal em memoria\n(so instancia dona)"| RUN
```

## 5. Contratos externos e dados

- **Rotas de jobs** (`app/api/routes_analysis.py`, prefixo `/api/v1/analysis`): `POST /jobs` (202), `GET /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/pause|resume|play|cancel`, `DELETE /jobs/{id}`, `GET /jobs/{id}/report` e `report/summary`, `GET|PUT /schedule`, `POST /schedule/run`. Respostas via `JobResponse` (`schemas/api.py`): `job_id, status, stage, params, progress, error, created_at, started_at, finished_at, has_report`.
- **Códigos relevantes**: 202 na criação, 409 em ação inválida/ativo, 404 inexistente, 422 em agendamento inválido.
- **Outros consumidores de job/execução**: `routes_agent_chat.py:63-64` (cria job e agenda `runner.run`), `services/agent_chat.py:844-847, 1217-1220` (cancel/pause/resume via `get_job_runner`), `routes_history.py` (lê conversas e `analysis_status`, sem escrita de job), frontend (`ScheduleSettings`, `MavenPipeline`, `src/lib/api.ts`).
- **Tabelas**: `jobs`, `job_conversations`, `scheduled_analysis_runs`, `app_settings`, `topic_runs`, `topic_segments` (`models.py:369-528`).
- **Isolamento**: o banco compartilhado está com `READ_COMMITTED_SNAPSHOT=OFF` segundo a documentação (`docs/feature-ingestion-pipeline.md:218-223`). Não há `READPAST`/`UPDLOCK` no código (`grep` em `app/` e `migrations/`). Relevante para S2.
- **Volume/duração**: não medido `[SEM-EVIDENCIA]`. Indícios: relatório de ~3,9 MB para ~6 mil conversas, "25k calls" citado em `models.py:484` e `routes_analysis.py:218`.

## 6. Funcionalidades: preservar, remover do backend, reimplementar

| Capacidade | Classificação (S1 / S2 / S3) | Nota |
|---|---|---|
| Rotas HTTP e `JobResponse` | Preservar / Preservar / Preservar | Camada de compatibilidade obrigatória |
| Semântica de status (`queued…failed`) | Preservar / Preservar / Reimplementar (espelho do Temporal no SQL Server) | S3 precisa mapear `recovering`, `cancelling`, `paused` |
| Pipeline de análise (regras de negócio) | Preservar | Extrair de `jobs.py:_run/_stream_pipeline` sem alterar regras |
| Horário/timezone do fim do dia, DST, catch-up | Preservar regras; **remover** a thread (S1: CronJob; S2: CronJob; S3: Schedule) | A lógica de `day_window`/`due_business_dates` precisa de dono |
| Auditoria e logs | Preservar | — |
| Tabela `scheduled_analysis_runs` e trava única | S1/S2: preservar (insere chave de disparo) / S3: substituível por Schedule id + espelho | — |
| Fila/semaforo em processo (`jobs.py:122-124`) | Remover / Reimplementar (claim no banco) / Remover (task queue) | Limite global exige contador compartilhado em S1 e S2 |
| `_JobSignal` pause/cancel em memória | Reimplementar via flags no catálogo (S1/S2) / via signals do workflow (S3) | Pausa de execução em curso continua cooperativa |
| Heartbeat + `recover_interrupted` | S1: reaper/reconciliador / S2: reaper / S3: remover (heartbeat de Activity) | Já existe lógica reaproveitável |
| Retry/backoff/timeout | S1: Celery + código / S2: código próprio / S3: nativo | Hoje só existe retry de dia e de LLM |
| Escritor em lote (`persistence.py`) | Preservar (interno ao worker) | Fila em memória é por job, não precisa migrar |
| `transcription_progress.py` | Reimplementar (estado compartilhado via banco) | Lock de módulo vira inválido com processo separado |
| Distinção de semânticas | Pausar **fila** ≠ pausar **worker** ≠ suspender **workflow** ≠ cancelar **execução**; entrega ≠ execução ≠ efeito único | Hoje: pausar = cooperativo em execução; efeito único depende de `skip_existing`/upsert por conversa |

## 7. Avaliação por solução

### Premissas comuns à lista M/C/D

- **Acoplamento análise ↔ API**: a análise **não** usa a sessão da requisição (usa `session_scope()`), mas depende de singletons do processo criados em `api/dependencies.py:25-47` (`lru_cache`: `GenesysClient`, `LLMClient`, `LocalTranscriber`, `AnalysisJobRunner`), de contadores process-wide (`jobs.py:490` `genesys.api_calls`; pacing/RPM do LLM, `config.py:165`), de estado inicializado em `main.py:54-117` (`init_product_map`, sync de data tables) e de `transcription_progress` (lock de módulo). Em um worker separado, **≥ 4 arquivos** precisam mudar para desacoplar: `dependencies.py`, `jobs.py`, `main.py`, `transcription_progress.py` (+1 em C4).
- **Pontos de uso do runner**: `routes_analysis.py:81,153,163,173,186,198`; `routes_agent_chat.py:54,64`; `agent_chat.py:844-846,1217-1219`; `main.py:86-88`.
- O worker precisará de Whisper/modelos (`/app/models`, 8 Gi no pod atual `k8s/prd/deployment.yaml:68-74`) se `stt_fallback` continuar ativo `[DELL-NAO-CONFIRMADO]` quanto a limites.

### S1. Celery + RabbitMQ + catálogo no SQL Server

- **M (11)**: `app/services/jobs.py` (separa casca de enfileiramento do pipeline), `app/services/scheduler.py` (vira inserção idempotente), `app/api/routes_analysis.py`, `app/api/routes_agent_chat.py`, `app/services/agent_chat.py`, `app/api/dependencies.py`, `app/main.py` (remove recovery/scheduler), `app/config.py`, `app/db/models.py`, `app/db/repository.py`, `app/services/transcription_progress.py`.
- **C (7 + migration)**: gateway de jobs (`legacy|shadow|new` por tipo), dispatcher, reaper/reconciliador, `celery_app.py` (entrypoint do worker), `tasks.py`, trigger do CronJob, health/métricas do worker; migration Alembic do catálogo. Outbox opcional.
- **D (0)**: nenhum arquivo removido; parte de `jobs.py`/`scheduler.py` é removida por dentro (usos externos em C3).
- **A_app = 18** (11 M + 7 C).

| Critério | Peso | Medida bruta | Comando/evidência | Nota | Ponderada | Observações |
|---|---|---|---|---|---|---|
| C1 Arquivos | 10 | r = 18/111 = 16,2% → banda 4; críticos: `main`, `dependencies`, `jobs`, `scheduler`, `routes_analysis`, `routes_agent_chat`, `agent_chat` = 7/18 = 39% ≥ 30% → +1 | §3, §5; `jobs.py` fan-in 8 | 5 | 0,50 | `[ESTIMATIVA]` do conjunto C por analogia ao inventário de componentes necessários |
| C2 Componentes | 10 | K = 10: routers, serviço de jobs, scheduler, models/repository, configuração, startup, DI, serviço do chat, progresso, entrypoint do worker | listas M/C | 5 | 0,50 | ≥ 10 |
| C3 Código removido | 5 | S_ext = 25 usos fora de F de símbolos removidos (`routes_analysis` 11, `main` 5, `routes_agent_chat` 3, `agent_chat` 4, `dependencies` 2); LOC removidas: `[SEM-EVIDENCIA]` (remoção parcial de `jobs.py`/`scheduler.py`) | `grep get_job_runner\|get_auto_scheduler\|AnalysisJobRunner` | 5 | 0,25 | Uma fachada compatível reduz o risco real, mas a banda mede usos. D tem testes (sem +1) |
| C4 Código novo | 15 | N_novo = 12 (gateway, modelo/repo do catálogo, dispatcher, reaper, outbox, entrypoint, tasks, trigger, métricas/health, config + broker + SDK Celery); +1 por desacoplamento em > 3 arquivos | Premissas comuns | 5 | 0,75 | LOC apenas `[ESTIMATIVA]` |
| C5 Infra | 15 | I = 8: worker 1 + dispatcher/reaper 1 + CronJob 1 + RabbitMQ 3 + deploy/pipeline 1 + segredo 1 | `k8s/*`, `.gitlab-ci.yml` (deploys por `DEPLOYMENT_NAME`) | 3 | 0,45 | Operator/CRD de RabbitMQ não contado `[DELL-NAO-CONFIRMADO]` |
| C6 Banco | 10 | B = 5: tabela `job` 1 + `job_attempt` 1 + outbox 1 + 4 índices 2 | `models.py`, `migrations/` | 2 | 0,20 | `jobs` legada é mantida como espelho de contrato |
| C7 Testes | 10 | T_afet/T_tot = 9/70 = 12,9% → banda 3; categoria nova (integração com broker, concorrência/falha em multiprocesso) → +1 | `tests/` | 4 | 0,40 | Arquivos: `test_agent_chat, test_all_calls, test_jobs_parallelism, test_jobs_recovery, test_jobs_skip_existing, test_knowledge_base, test_local_transcription, test_persistence_batch, test_scheduler` |
| C8 Regressão | 15 | (a) fan-in 13 (script, inclui 8 testes) → 3; (b) contratos incompatíveis 0 → 1; (c) cobertura não medida → 5 `[SEM-EVIDENCIA]`; média 3,0; sem +1 (estado é durável) | Anexo A | 3 | 0,45 | Fan-in só de produção = 5 |
| C9 Operação | 10 | O = 3,5 (worker 1, dispatcher/reaper 1, RabbitMQ 1, CronJob 0,5) → 3; +1 (RabbitMQ sem oferta gerenciada confirmada) | `[DELL-NAO-CONFIRMADO]` | 4 | 0,40 | — |
| **Score** | | | | | **3,90** | **Alta** |

### S2. Fila própria sobre SQL Server + CronJob

- **M (11)**: os mesmos de S1.
- **C (5 + migration)**: módulo de fila (claim com lease/heartbeat, backoff, timeout), reaper, entrypoint do worker, trigger do CronJob, health/métricas; migration do catálogo.
- **D (0)**.
- **A_app = 16**.

| Critério | Peso | Medida bruta | Comando/evidência | Nota | Ponderada | Observações |
|---|---|---|---|---|---|---|
| C1 | 10 | r = 16/111 = 14,4% → 4; críticos 6/16 = 37,5% → +1 | idem S1 | 5 | 0,50 | — |
| C2 | 10 | K = 10 | idem | 5 | 0,50 | — |
| C3 | 5 | S_ext = 25 | idem | 5 | 0,25 | — |
| C4 | 15 | N_novo = 9 (gateway, catálogo, claim/queue, retry/backoff/timeout, reaper, entrypoint, trigger, métricas, config; sem integração externa nova) → 3; +1 por desacoplamento | Premissas comuns | 4 | 0,60 | Retry/timeout/prioridade/limite global são código próprio |
| C5 | 15 | I = 4: worker 1 + CronJob 1 + deploy/pipeline 1 + config 1 | `k8s/*` | 2 | 0,30 | Sem estado novo |
| C6 | 10 | B = 3,5: tabela `job` 1 + `job_attempt` 1 + 3 índices 1,5 | `models.py` | 2 | 0,20 | Exige `READPAST`; RCSI desligado (`docs/feature-ingestion-pipeline.md:218`) |
| C7 | 10 | 9/70 = 12,9% → 3; +1 (concorrência de claim no banco) | `tests/` | 4 | 0,40 | — |
| C8 | 15 | (a) 3; (b) 1; (c) 5 `[SEM-EVIDENCIA]` → 3,0 | Anexo A | 3 | 0,45 | — |
| C9 | 10 | O = 1,5 (worker 1 + CronJob 0,5) → 2; sem estado novo | `k8s/*` | 2 | 0,20 | — |
| **Score** | | | | | **3,40** | **Média** (limite superior da faixa) |

### S3. Temporal self-hosted

- **M (11)**: os mesmos de S1 (com `scheduler.py` majoritariamente substituído por Schedules; mantém o read-model para a UI).
- **C (7 + migration do espelho)**: cliente Temporal, `workflows.py`, `activities.py`, entrypoint do worker, bootstrap de Schedules, espelho de status no SQL Server, health/métricas.
- **D (0)**.
- **A_app = 18**.

| Critério | Peso | Medida bruta | Comando/evidência | Nota | Ponderada | Observações |
|---|---|---|---|---|---|---|
| C1 | 10 | r = 16,2% → 4; críticos ≥ 30% → +1 | idem | 5 | 0,50 | — |
| C2 | 10 | K = 12 (os 10 de S1 + workflows + activities) | idem | 5 | 0,50 | — |
| C3 | 5 | S_ext = 25 | idem | 5 | 0,25 | — |
| C4 | 15 | N_novo = 11 (cliente, workflows, activities, entrypoint, bootstrap de schedules, espelho, métricas, config + servidor Temporal + PostgreSQL + SDK); +1 por desacoplamento | Premissas comuns | 5 | 0,75 | Determinismo exige reescrever o pipeline em Activities com heartbeat |
| C5 | 15 | I = 12: serviços Temporal 3 + PostgreSQL 3 + worker 1 + job de bootstrap 1 + UI 1 + deploy 1 + 2 segredos | `k8s/*` | 4 | 0,60 | CRD/operator opcional não contado |
| C6 | 10 | B = 6 (novo motor 5 + espelho 1) → 3; novo motor força mínimo 4 | — | 4 | 0,40 | PostgreSQL novo `[DELL-NAO-CONFIRMADO]` |
| C7 | 10 | 12,9% → 3; +1 (replay/determinismo, integração com Temporal) | `tests/` | 4 | 0,40 | — |
| C8 | 15 | (a) 3; (b) 2 (pausa de Activity em curso e semântica `recovering/cancelling` precisam de adaptação); (c) 5 `[SEM-EVIDENCIA]` → 3,3 → 3 | Anexo A | 3 | 0,45 | — |
| C9 | 10 | O = 6 (4 serviços Temporal + PostgreSQL + worker) → 4; +1 (estado novo sem oferta gerenciada confirmada) | `[DELL-NAO-CONFIRMADO]` | 5 | 0,50 | — |
| **Score** | | | | | **4,35** | **Muito alta** |

### Estratégia incremental (comum)

Gateway de jobs com flag `legacy|shadow|new` por tipo de job (hoje só "análise manual" e "análise agendada"), dual-write para o catálogo, drenagem pelo `Recreate` já existente, reconciliação por chave de idempotência (`eod:{business_date}` casa com o índice único de `scheduled_analysis_runs`; no job manual, chave por `job_id`).

## 8. Comparativo

| Critério (peso) | S1 | S2 | S3 |
|---|---|---|---|
| C1 (10) | 5 | 5 | 5 |
| C2 (10) | 5 | 5 | 5 |
| C3 (5) | 5 | 5 | 5 |
| C4 (15) | 5 | 4 | 5 |
| C5 (15) | 3 | 2 | 4 |
| C6 (10) | 2 | 2 | 4 |
| C7 (10) | 4 | 4 | 4 |
| C8 (15) | 3 | 3 | 3 |
| C9 (10) | 4 | 2 | 5 |
| **Score** | **3,90 (alta)** | **3,40 (média)** | **4,35 (muito alta)** |
| Flags de veto | nenhuma | nenhuma | nenhuma |
| Condicionantes `[DELL-NAO-CONFIRMADO]` | RabbitMQ (imagem/gerenciado), CRD | `READPAST` com RCSI desligado (DBA) | PostgreSQL, imagens Temporal, quem opera |
| Confiança | média-baixa | média-baixa | média-baixa |

**Sensibilidade**:

| Cenário | S1 | S2 | S3 | Ordem (menor complexidade primeiro) |
|---|---|---|---|---|
| Padrão | 3,90 | 3,40 | 4,35 | S2, S1, S3 |
| Pesos uniformes | 4,00 | 3,56 | 4,44 | S2, S1, S3 |
| Foco em código (C1, C2, C4, C7 dobrados) | 4,17 | 3,72 | 4,48 | S2, S1, S3 |
| Foco em operação (C5, C8, C9 dobrados) | 3,71 | 3,11 | 4,21 | S2, S1, S3 |

A ordem **não muda**. Se a cobertura sobre F estivesse entre 60% e 79% (C8c = 2), o C8 cairia para 2 em S1/S2 (-0,15 cada) e S3 permaneceria em 3 ou 2 conforme (b); a ordem se manteria.

Por que a confiança é média-baixa: C1, C2 e C3 saturam em 5 para todas as soluções; C4 a C6 dependem de listas hipotéticas M/C/D; C8(c) não foi medido; nada foi executado; a Dell é desconhecida. Os critérios diferenciadores reais são C4, C5, C6 e C9.

## 9. Riscos

| Risco | Evidência | Probabilidade | Impacto | Solução afetada | Mitigação sugerida |
|---|---|---|---|---|---|
| Cancelar job de outra instância viva só atualiza o banco | `jobs.py:335-343` (sem checar `owner_id`) | Alta ao ir para multi-réplica | Alto (job continua rodando, custo de LLM) | Todas (já hoje, com `Recreate` fica latente) | Flag `cancel_requested` lida pelo worker dono (S1/S2) ou cancel nativo (S3) |
| Jobs duplicados / at-least-once | Pipeline faz upsert por conversa e `skip_existing` (`jobs.py:419`) | Média | Médio | S1, S3 | Idempotência por conversa + fencing por tentativa; já parcialmente existente |
| Efeito externo duplicado (LLM/Genesys) | Retomada reprocessa só não persistidos (`jobs.py:1517-1566`) | Média | Médio (custo) | S1, S2 | Checkpoint por conversa; limite global de RPM compartilhado |
| Limites de RPM do LLM por processo | `llm_max_requests_per_minute` 45, pacing adaptativo (`config.py:165,171`; `llm_client.py`) | Alta com N workers | Alto (429 do gateway) | S1, S2, S3 | Limite global (token bucket no banco/broker) ou worker único por tipo |
| Pausa de execução em curso | `_JobSignal` e `signal.check()` (`jobs.py:58-92`) | Alta | Médio | S3 (sem pause nativo de Activity); S1/S2 cooperativa | Flag no catálogo lida nos mesmos checkpoints |
| Acoplamento com singletons e estado de processo | `dependencies.py:25-47`, `main.py:54-117`, `transcription_progress.py:11` | Alta | Alto | Todas | Fábrica de contexto do worker; mover progresso para o banco |
| Whisper local e modelos no worker | `stt_local.py`, `requirements.txt` (`faster-whisper`), pod 4-8 Gi | Média | Médio | Todas | Separar fila de transcrição ou manter STT no mesmo worker |
| Isolamento incompatível com `READPAST` | `docs/feature-ingestion-pipeline.md:218-223` (RCSI OFF) | Média | Médio | S2 | Habilitar RCSI (DBA) ou claim com `UPDLOCK` + `READPAST` testado |
| Carga de polling no SQL Server | Scheduler já faz polling a cada 30 s (`config.py:63`); pool 15+25 (`k8s/prd/configmap.yaml`) | Média | Médio | S2 | Intervalos adaptativos; índice de claim |
| Contratos externos | Rotas e `JobResponse` consumidos pelo frontend | Baixa (com compatibilidade) | Alto | S3 (mapeamento de estados) | Gateway preserva estados e rotas |
| Ausência/limite de testes | 9/70 arquivos tocam F; cobertura não medida | Média | Médio | Todas | Testes de concorrência e resiliência antes da troca |
| Fuso horário e DST | `scheduler.py:49-54`, `83-95` | Baixa (já tratado) | Médio | S1, S2 (CronJob `timeZone`), S3 (Schedule) | Reaproveitar `day_window`; testar dias de 23/25 h |
| CronJob dispara 0 ou 2 vezes / Beat duplicado | Trava única já existe (`models.py:397-398`) | Baixa | Médio | S1, S2 | Inserir com chave `eod:{data}` e catch-up por `due_business_dates` |
| Rollout derrubando job longo | `Recreate` + grace 60 s (`deployment.yaml:16-26`); sem drenagem em SIGTERM | Alta hoje | Médio | Todas (hoje) | Recuperação existente cobre; worker deve tratar SIGTERM com checkpoint |
| Topic runs não retomam | `topic_discovery/runner.py` `recover_interrupted` marca `failed` | Média | Baixo | Escopo à parte | Decidir se entram na migração |
| Vendor lock-in e licenças | Temporal self-hosted; RabbitMQ | Baixa | Médio | S1, S3 | Ver [[Licencas-e-Custos]] |
| Dependências Dell não confirmadas | [[Pendencias-Infraestrutura]] | Alta | Alto | S1, S3 | Responder as pendências antes de decidir |
| Segredo no código | Nenhum valor exposto encontrado nos arquivos lidos | Baixa | — | — | `[SEM-EVIDENCIA]` de varredura completa (não realizada) |

## 10. Perguntas em aberto e itens não medidos

**Perguntas**: volumes e picos reais (conversas/dia, duração do job de fim do dia, `~25k` citado em comentários); SLA da análise de fim do dia (hoje: prazo 08:00 America/Chicago, `k8s/prd/configmap.yaml:45`); tipos de job em produção além de manual e agendado; a pausa é de fila, de agendamento ou de execução (hoje existe em execução); política Dell para RabbitMQ, PostgreSQL, CRDs e imagens; é aceitável habilitar RCSI no banco compartilhado; o uso de Whisper local continuará.

**Não medido `[SEM-EVIDENCIA]`**: cobertura de testes sobre F (C8c); LOC removidas por solução (C3); resultado da suíte; duração/volume real de jobs; varredura completa de segredos.

## 11. Anexos

### A. Listas M/C/D completas

Ver §7 (M: 11 arquivos; C: 7 arquivos + migration em S1/S3, 5 + migration em S2; D: 0 arquivos nas três).

### B. footprint.txt

```
app/services/jobs.py
app/services/scheduler.py
app/services/persistence.py
app/services/transcription_progress.py
```

### C. Saída do script de fan-in (Anexo A do prompt)

```
modulos de F com importadores externos: 4
importadores externos distintos (fan-in total): 13
8 app.services.jobs ['app/api/dependencies.py', 'app/api/routes_agent_chat.py', 'app/api/routes_analysis.py', 'tests/test_all_calls.py', 'tests/test_jobs_parallelism.py', 'tests/test_jobs_recovery.py', 'tests/test_jobs_skip_existing.py', 'tests/test_knowledge_base.py']
3 app.services.scheduler ['app/api/routes_analysis.py', 'app/main.py', 'tests/test_scheduler.py']
2 app.services.transcription_progress ['app/services/local_transcription.py', 'tests/test_local_transcription.py']
1 app.services.persistence ['tests/test_persistence_batch.py']
```

Nota: o script percorre também `tests/`; o fan-in apenas de produção é 5 (`dependencies`, `routes_agent_chat`, `routes_analysis`, `main`, `local_transcription`). `agent_chat.py` usa o runner indiretamente por `get_job_runner` (`agent_chat.py:844, 1217`).

### D. Comandos relevantes (resumo)

- `git archive --format=zip origin/develop app tests migrations k8s docs scripts Dockerfile requirements*.txt setup.py AGENTS.md`
- Contagem: `Get-ChildItem app -Recurse -Filter *.py` (111); `Get-ChildItem tests -Recurse -Filter test_*.py` (70).
- `grep` de threads/executores/BackgroundTasks em `app/` (69 ocorrências) e de `get_job_runner|get_auto_scheduler|AnalysisJobRunner` (72 ocorrências).
- T_afet: arquivos de teste que referenciam símbolos de F: 9 (`test_agent_chat`, `test_all_calls`, `test_jobs_parallelism`, `test_jobs_recovery`, `test_jobs_skip_existing`, `test_knowledge_base`, `test_local_transcription`, `test_persistence_batch`, `test_scheduler`).

### E. Observações sobre a execução

- O documento foi gravado no vault de notas (não em `docs/` do repositório Dell) para não alterar o código analisado; o prompt previa `docs/avaliacao-migracao-jobs.md` no repositório analisado.
