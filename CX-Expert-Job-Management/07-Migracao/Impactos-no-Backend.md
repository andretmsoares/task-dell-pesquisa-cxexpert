---
title: Impactos no Backend
type: research
category: migration
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - impactos
  - hipoteses
sources:
  - "[[Instrucoes-Originais]] (seções 2, 12 e 13)"
---

# Impactos esperados no Backend

Parte de [[Plano-de-Migracao]] · Ver [[Riscos]], [[Avaliacao-Devin]], [[Arquitetura-Atual-CX-Expert]], [[Arquitetura-Proposta]], [[Shortlist]].

> [!info] Atualização pós-análise do código (2026-11-17)
> A seção 7 no fim desta nota troca hipóteses por evidência da análise do código ([[AVALIACAO_MIGRACAO_JOBS]]; **citações não reverificadas**, suíte não executada, cobertura não medida, confiança média-baixa). As seções 1 a 6 são a rodada 1 e foram preservadas; onde divergirem, vale a seção 7.

> [!warning] Status original (rodada 1): tudo é hipótese
> O código do CX Expert **não foi acessado** na rodada 1. A estrutura em camadas (routers, services, models/repositories) é a convenção típica de FastAPI, usada só como **vocabulário**; o repositório real pode organizar de outra forma `[HIPOTESE]`. Cada item é `[HIPOTESE]` a validar pelo Devin ([[Avaliacao-Devin]]). Nenhum número de arquivos ou horas é estimado.

Soluções: **S1** Celery + RabbitMQ + catálogo no SQL Server ([[Celery]]); **S2** fila própria sobre SQL Server + CronJob; **S3** [[Temporal]]. Legenda de intensidade esperada: Nenhum, Baixo, Médio, Alto (qualitativa, `[INFERENCIA]`).

## 1. Visão geral por camada

| Camada | S1 | S2 | S3 |
|---|---|---|---|
| Routers | Médio | Médio | Médio |
| Services | Alto | Alto | Alto |
| Models/Repositories | Alto | Alto | Médio |
| Configuração | Médio | Baixo | Alto |
| Dockerfile/deployments | Alto | Médio | Alto |
| Migrations SQL Server | Médio | Médio | Baixo a Médio |
| Testes | Alto | Alto | Alto |
| CI/CD | Médio | Baixo | Médio |

## 2. Detalhe por camada

### 2.1 Routers (endpoints de jobs)

- **Comum às três** `[HIPOTESE]`: endpoints que hoje enfileiram, consultam e cancelam jobs passam a chamar uma interface de gateway em vez do motor em processo. Contrato HTTP deve ser preservado; o Devin verifica quais rotas existem, schemas de resposta e códigos de erro.
- **S1/S2**: novos endpoints/campos possíveis: `pause/resume` por tipo, `cancel` com `cancel_requested`, `Idempotency-Key`, `/metrics`, e (se o CronJob chamar a API) um endpoint interno de disparo com autenticação de serviço. Resposta de submissão pode mudar de "executando" para "enfileirado" (comportamento assíncrono já existente? Verificar).
- **S3**: rotas iniciam workflows e consultam Queries/estado; mapeamento de status Temporal para o vocabulário atual.

### 2.2 Services (regra de negócio, enfileiramento, scheduler)

- **Remoção provável** `[HIPOTESE]`: fila em processo, scheduler em processo, controle de concorrência, estado de jobs em memória, rotinas de recuperação no startup.
- **S1**: novo serviço de submissão (insert idempotente), dispatcher (limites, prioridade, pausa), reaper/reconciliador, outbox publisher, tarefas Celery (claim, checkpoint, progresso, checagem de cancelamento). A lógica de análise precisa virar invocável fora do processo da API; o acoplamento atual pode tornar isto custoso `[HIPOTESE]`.
- **S2**: tudo de S1 exceto Celery: o próprio worker em loop com claim `READPAST`, retry, timeout e backoff; cresce a base de código própria.
- **S3**: definições de Workflow e Activities; regra de determinismo (código de workflow sem I/O direto) exige separar orquestração de efeitos; versionamento de workflows; cliente Temporal na API. Maior mudança de paradigma.

### 2.3 Models/Repositories

- **S1/S2**: novos modelos para `job_type`, `job`, `job_event`, `outbox`, `processed_message`, `app_setting` ([[Arquitetura-Proposta]]); repositório com operações atômicas (claim com `UPDLOCK, READPAST`, fencing por `attempt`); verificar o ORM/driver em uso (SQLAlchemy, pyodbc, async?) para hints T-SQL e `OUTPUT` `[HIPOTESE]`. Se existirem tabelas atuais de jobs/análises, decidir entre reaproveitar e migrar.
- **S3**: modelo de espelho para consulta (opcional); o estado durável não está no SQL Server.
- **Atenção**: `READPAST` não funciona com `READ_COMMITTED_SNAPSHOT` sem `READCOMMITTEDLOCK` (ver [[Idempotencia]]); checar o isolamento do banco do CX Expert.

### 2.4 Configuração

- **S1**: URLs/credenciais do RabbitMQ, vhost, exchange, filas; settings do Celery (acks_late, reject_on_worker_lost, prefetch, time limits, pool); segredos para o broker; variáveis para limites globais e por tipo. Versão do Python compatível com Celery 5.7 (3.11+ recomendado; ver divergência 12 em [[Recomendacao-Arquitetural]]).
- **S2**: poucos parâmetros (limites, lease, intervalos de polling).
- **S3**: endpoint do Temporal, namespace, task queues, TLS/mTLS se exigido, retenção; configuração do cluster à parte.
- **Comum**: configuração por ambiente (dev/homolog/prod) e flags `legacy|shadow|new`.

### 2.5 Dockerfile e deployments

- **S1**: imagem do worker (provavelmente a mesma base do backend com outro entrypoint), Deployment de workers, Beat (1 réplica) ou CronJob, Flower, RabbitMQ (gerenciado ou autohospedado); `terminationGracePeriodSeconds`, probes; **imagem base aprovada pela Dell** `[DELL-NAO-CONFIRMADO]` ([[Imagens-Aprovadas]]).
- **S2**: Deployment de workers + CronJob; sem serviço novo.
- **S3**: servidor Temporal (4 serviços + UI + PostgreSQL/MySQL), Helm, workers Python, possível Elasticsearch opcional; muitos itens `[DELL-NAO-CONFIRMADO]` ([[Pendencias-Infraestrutura]]).
- **Todas**: separar API e workers em Deployments (hoje, no mesmo processo `[HIPOTESE]`); HPA/escala por métrica de fila opcional.

### 2.6 Migrations do SQL Server

- **S1/S2**: criação das tabelas e índices (`UNIQUE (idem_key)`, índice de despacho); migrations aditivas e reversíveis; backfill opcional; revisão pelo DBA e avaliação do custo de polling em banco que também atende o produto. Verificar ferramenta de migração em uso (Alembic ou scripts) `[HIPOTESE]`.
- **S3**: pouco ou nenhum schema novo no SQL Server (espelho opcional); o Temporal exige **outro banco** (PostgreSQL/MySQL), pois o SQL Server não é suportado como persistência `[OFICIAL via Shortlist]`.

### 2.7 Testes

- **Comum**: os testes que mockam o motor em processo precisam ser reescritos contra a interface do gateway; testes de contrato da API preservados.
- **S1**: testes de integração com broker (testcontainers ou similar), testes de idempotência/claim/fencing, resiliência (matar worker, duplicar mensagem), tarefas com `task_always_eager` não provam garantias de entrega.
- **S2**: testes de concorrência no banco (múltiplos workers), mais pesados e mais frágeis.
- **S3**: ambiente de testes do Temporal (replay e time-skipping), testes de determinismo; ferramentas próprias a aprender.

### 2.8 CI/CD

- **S1**: build de imagem do worker, pipeline de deploy do broker (se autohospedado), migrações no pipeline, testes de integração com serviços auxiliares no CI.
- **S2**: pouco além de imagem e migrations.
- **S3**: Helm/charts do Temporal, pipelines para workers e para o servidor, gestão de versão de workflows (deploy compatível).
- **Todas**: scans de segurança/licença da Dell nas novas imagens `[DELL-NAO-CONFIRMADO]`.

## 3. Itens que provavelmente podem ser removidos (a confirmar)

Hipóteses para o inventário: fila em memória; scheduler em processo (análise do fim do dia); semáforos/pools de concorrência; dicionários/tabelas de estado de job mantidos pelo processo; rotinas de "retomar jobs no startup"; threads/asyncio tasks de execução dentro da API. **Verificar** cada um antes de remover; a lista exata é uma saída do Devin.

## 4. Itens a preservar (a confirmar)

Contratos HTTP e DB que o frontend usa; formato e semântica de status; regras de negócio da análise; permissões e auditoria; logs e correlação existentes; configurações de horário do fim do dia. Ver [[Avaliacao-Devin]] seção "Funcionalidades a preservar".

## 5. Impactos transversais

- **Observabilidade**: novas métricas (fila, tempo de espera, falhas, retries) e propagação de `job_id` nos logs ([[Metricas]]).
- **Segurança**: credenciais do broker/Temporal, mTLS, autenticação do CronJob na API.
- **Carga no SQL Server**: polling e heartbeats (S1/S2); medir.
- **Fuso horário**: horário do "fim do dia" definido em qual timezone? Verificar no código.

## 6. Perguntas abertas para validação

1. Estrutura real do repositório e onde residem fila/scheduler.
2. ORM, driver e nível de isolamento usados.
3. Existem tabelas de jobs/análises e migrations atuais?
4. Há testes automatizados do ciclo de vida? Quantos e de que tipo?
5. Quantas réplicas do backend rodam hoje e como o scheduler evita duplicar (se evita)?

Todas as respostas devem vir com evidência `arquivo:linha` conforme [[Avaliacao-Devin]].

## 7. Atualização pós-análise do código (2026-11-17)

Fonte: [[AVALIACAO_MIGRACAO_JOBS]] (dado interno; **citações de arquivo e linha não reverificadas neste vault**; rótulo: `[fonte: AVALIACAO_MIGRACAO_JOBS]`). Plano: [[Plano-de-Migracao]] seção 9. Opção S0: [[Opcao-Endurecer-Codigo-Atual]].

### 7.1 Respostas às perguntas abertas da seção 6

| # | Pergunta | Resposta (evidência de leitura do código) |
|---|---|---|
| 1 | Estrutura real do repositório | Repositório `genesys-data-analysis`; `app/` com 111 `.py` (`api` 17, `auth` 5, `clients` 5, `db` 4, `schemas` 4, `services` 59, `topic_discovery` 13, raiz 4); 70 arquivos de teste; ponto de entrada `app/main.py` com `lifespan`. Footprint do gerenciamento de jobs (F): `jobs.py` (1.773 LOC), `scheduler.py` (506), `persistence.py` (161), `transcription_progress.py` (87) = 2.527 LOC |
| 2 | ORM, driver, isolamento | SQLAlchemy 2.0.36, pyodbc 5.3.0, ODBC Driver 18, Alembic 1.14.1 (27 revisões); pool 15 (prd 15 + overflow 25); banco compartilhado com `READ_COMMITTED_SNAPSHOT=OFF` segundo a documentação do repositório (não verificado no banco); sem `READPAST`/`UPDLOCK` no código |
| 3 | Tabelas de jobs/análises e migrations | Sim: `jobs` (`status`, `stage`, `params`, `progress`, `report`, `owner_id`, `heartbeat_at`), `job_conversations`, `scheduled_analysis_runs` (índice único `(schedule_name, business_date)`), `app_settings`, `topic_runs`, `topic_segments` |
| 4 | Testes do ciclo de vida | 9 de 70 arquivos tocam o código de jobs (`test_agent_chat`, `test_all_calls`, `test_jobs_parallelism`, `test_jobs_recovery`, `test_jobs_skip_existing`, `test_knowledge_base`, `test_local_transcription`, `test_persistence_batch`, `test_scheduler`); CI roda `pytest -n 8 --cov`; **cobertura não medida; suíte não executada** (usa SQL Server real) |
| 5 | Réplicas e scheduler | 1 réplica/1 worker forçado (`Dockerfile` ENTRYPOINT `--workers 1`; `deployment.yaml`, estratégia `Recreate`); o agendamento evita duplicar por índice único, mas o semáforo de concorrência (1 job) é **por processo** |

### 7.2 Impacto por camada: hipótese (rodada 1) x evidência

| Camada | Evidência `[fonte: AVALIACAO_MIGRACAO_JOBS]` | Ajuste |
|---|---|---|
| Routers | `routes_analysis.py` (`POST /jobs` 202, `GET /jobs`, `GET /jobs/{id}`, `pause|resume|play|cancel`, `DELETE`, `report`, `schedule`, `schedule/run`) e `routes_agent_chat.py` usam o runner; 409/404/422 como códigos relevantes | Contrato é do frontend (`ScheduleSettings`, `MavenPipeline`, `src/lib/api.ts`): preservar. A rota de cancel tem `time.sleep(0.3)` |
| Services | `jobs.py` concentra runner, sinais, heartbeat, recuperação e pipeline (4 `ThreadPoolExecutor`: LLM 100, Whisper 1, transcrição, enriquecimento); `agent_chat.py` cancela/pausa/retoma via `get_job_runner` | Alto em S1/S3; **Baixo a Médio em S0** (flags, claim, timeout) |
| Models/Repositories | `Job`, `job_conversations`, `scheduled_analysis_runs` já existem | **Evolução aditiva** em vez de criação: colunas de lease/flags/prioridade/deadline e índice |
| Configuração | `max_concurrent_analysis_jobs`=1, `llm_max_workers`=100, `llm_max_requests_per_minute`=45, heartbeat 30 s/300 s, agenda em `k8s/prd/configmap.yaml` | Acrescentar chaves (lease, timeout, limite global de RPM); S1/S3 acrescentam broker/Temporal |
| Dockerfile/deployments | Imagem única; Deployment com `Recreate`, grace 60 s, pod 4-8 Gi (Whisper) | Dois Deployments da mesma imagem (API e worker); grace maior e handler de SIGTERM; perfil `transcribe` se Whisper local permanecer |
| Migrations | Alembic em uso | Aditivas; revisão do DBA; checar RCSI |
| Testes | Base existente, mas sem testes de claim concorrente nem de multi-instância | Categoria nova (concorrência no banco) em S0/S2; broker em S1; replay/determinismo em S3 |
| CI/CD | `.gitlab-ci.yml` (build, ruff, pytest `-n 8 --cov`, SonarQube, SAST, deploy dev/hml/prd) | Baixo em S0 |

### 7.3 Itens removíveis e itens a preservar (evidência substitui a hipótese)

- **Removíveis/substituíveis**: semáforo por processo (`BoundedSemaphore`, `jobs.py:122-124`), execução via `BackgroundTasks` na instância da requisição, thread de agendamento (se virar CronJob), `_JobSignal` apenas como **cache local** da flag do banco.
- **Preservar**: rotas e `JobResponse`; vocabulário de status (inclui `recovering`, `cancelling`, `paused`); regras de negócio do pipeline; `day_window`, `due_business_dates`, DST e catch-up; `skip_existing` e upsert por conversa; heartbeat e `recover_interrupted`; **pause/resume/cancel de execução em curso**; escrita em lote (`persistence.py`).
- **Fora de F mas com o mesmo padrão** (decidir escopo): `topic_discovery/runner.py` (`recover_interrupted` marca `failed`, não retoma), thread `topic-index`, `local_transcription.py`, thread de mix de áudio em `routes_interactions.py`, loop diário de `genesys_datatables.py`.

### 7.4 Acoplamento e novos pontos de atenção

- Para separar API e worker, **≥ 4 arquivos** precisam mudar: `dependencies.py` (singletons `lru_cache` de `GenesysClient`, `LLMClient`, `LocalTranscriber`, `AnalysisJobRunner`), `jobs.py`, `main.py` (`init_product_map`, sync de data tables, recovery) e `transcription_progress.py` (lock de módulo vira inválido em processos separados).
- Contadores e pacing do LLM são process-wide: exigem limitador global ([[Limite-Global-de-Taxa-LLM]]).
- Whisper local e modelos em `/app/models`: perfis de worker ([[Workers-com-Modelos-Locais]]).
- Cancel/pause multi-instância: [[Cancelamento-e-Pausa-Cooperativos]].
- Complexidade (Devin): S2 3,40 < S1 3,90 < S3 4,35; 25 usos externos de símbolos removidos (C3 = 5 nas três); `[ESTIMATIVA]` do conjunto C por analogia; sem horas.
