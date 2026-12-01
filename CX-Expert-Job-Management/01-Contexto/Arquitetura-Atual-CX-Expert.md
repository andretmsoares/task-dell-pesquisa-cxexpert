---
title: Arquitetura Atual do CX Expert
type: architecture
category: context
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - arquitetura-atual
  - evidencia-codigo
sources:
  - "[[AVALIACAO_MIGRACAO_JOBS]] (análise de somente leitura do commit 23ee842 de origin/develop do repositório do backend)"
  - "[[Instrucoes-Originais]] (seção 2, briefing)"
---

# Arquitetura Atual do CX Expert

Parte de [[Home]] · Ver [[Problema-Atual]], [[Impactos-no-Backend]], [[Avaliacao-Devin]], [[AVALIACAO_MIGRACAO_JOBS]].

> [!info] Status: evidência do código real, com ressalvas
> Esta nota foi reescrita em 2026-11-17 com base em [[AVALIACAO_MIGRACAO_JOBS]], uma análise de somente leitura do código executada pelo Devin com o [[PROMPT_DEVIN]]. As citações `arquivo:linha` vêm dessa análise e **não foram reverificadas por este vault** (o repositório não é acessível aqui). Rótulo de evidência: `[INFERENCIA]` sobre fonte primária que não consultamos diretamente. Nota anterior (hipótese do briefing) substituída.

## O que o briefing dizia e o que o código mostra

| Afirmação do briefing | Situação no código `[evidência do Devin]` |
|---|---|
| Estado dos jobs fica no próprio processo | **Refutada em parte.** Existe tabela `jobs` com `status`, `stage`, `params`, `progress`, `report`, `owner_id` e `heartbeat_at` no SQL Server (`models.py:369-387`) |
| Jobs podem se perder ao reiniciar | **Refutada em parte.** Há recuperação no startup (`recover_interrupted`, `main.py:83-92`, `jobs.py:136-191`) e retomada por checkpoint (`jobs.py:1517-1566`); heartbeat a cada 30 s, obsoleto após 300 s |
| Agendamento pode duplicar com várias réplicas | **Refutada em parte.** Índice único `(schedule_name, business_date)` e `INSERT` com tratamento de `IntegrityError` (`models.py:390-413`, `scheduler.py:303-341`) |
| Escala horizontal é difícil | **Confirmada.** `Dockerfile` com `--workers 1` e `k8s/prd/deployment.yaml:13-17` com 1 réplica |
| Controle de concorrência dentro do processo | **Confirmado.** `BoundedSemaphore` por processo (`jobs.py:122-124`, `max_concurrent_analysis_jobs`=1). Com N réplicas o limite vira N |
| Falta de cancelamento/pausa robustos | **Parcial.** Pause/resume/cancel em execução existem, de forma cooperativa e em memória (`_JobSignal`, dois `threading.Event`, `jobs.py:58-92`), mas só na instância dona |
| Retry, timeout, cancelamento sem política | **Confirmado em parte.** Retry existe no nível do dia (`scheduler.py:343-354`) e de chamadas LLM (tenacity). **Timeout por job e prioridade não foram encontrados** |

## Lacunas reais (o que de fato precisa ser resolvido)

1. **Forçado a 1 réplica / 1 worker** (limite de concorrência e sinais em memória).
2. **Cancelar job de outra instância viva** só atualiza o banco (`jobs.py:335-343`, sem checar `owner_id`): a execução continua e gera custo de LLM.
3. **Pausa e cancelamento de execução em curso** dependem de objeto em memória da instância dona.
4. **Sem timeout por job e sem prioridade**; o job agendado espera atrás do manual pelo semáforo.
5. **Sem drenagem em SIGTERM** (`main.py:120-129`; `terminationGracePeriodSeconds: 60`); o job em voo é interrompido e recuperado depois.
6. **Topic runs não retomam** (`topic_discovery/runner.py` marca `failed`), um componente paralelo fora do escopo principal.
7. **Limite de RPM do LLM é por processo** (`llm_max_requests_per_minute` 45, `config.py:165`): com mais workers o limite efetivo multiplica.
8. **Whisper local no mesmo processo** (`faster-whisper`, pod com 4 a 8 Gi): um worker separado precisa dos modelos.

Ver o impacto de cada item na decisão em [[Opcao-Endurecer-Codigo-Atual]], [[Limite-Global-de-Taxa-LLM]], [[Cancelamento-e-Pausa-Cooperativos]] e [[Workers-com-Modelos-Locais]].

## Diagrama (do código real)

```mermaid
flowchart LR
    API["POST /api/v1/analysis/jobs<br/>routes_analysis.py"] -->|create| DB[("SQL Server<br/>jobs, job_conversations")]
    API -->|BackgroundTasks| RUN["AnalysisJobRunner.run<br/>jobs.py"]
    SCH["AutoAnalysisScheduler<br/>thread, poll 30 s<br/>scheduler.py"] -->|"INSERT único<br/>schedule_name + business_date"| SAR[("scheduled_analysis_runs")]
    SCH -->|"create + Thread"| RUN
    RUN -->|"semáforo: 1 job por processo"| PIPE["_stream_pipeline<br/>4 ThreadPools + writer"]
    PIPE -->|"checkpoint + heartbeat"| DB
    BOOT["startup: recover_interrupted<br/>main.py"] -->|"relança órfãos"| RUN
    CTRL["pause / resume / cancel"] -->|"sinal em memória<br/>só instância dona"| RUN
```

## Dimensões do código (para dimensionar a migração)

| Item                                   | Valor `[evidência do Devin]`                                                                                                                                  |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Aplicação                              | 111 arquivos `.py` em `app/`                                                                                                                                  |
| Testes                                 | 70 arquivos `test_*.py`                                                                                                                                       |
| Footprint do gerenciamento de jobs (F) | 4 arquivos, 2.527 LOC: `jobs.py` (1773), `scheduler.py` (506), `persistence.py` (161), `transcription_progress.py` (87)                                       |
| Stack                                  | FastAPI, SQLAlchemy 2.0, pyodbc + ODBC 18, Alembic (27 revisões), Python 3.11, `openai`, `faster-whisper`                                                     |
| Estados                                | `queued, running, paused, recovering, cancelling, cancelled, completed, failed`                                                                               |
| Scheduler                              | Thread daemon com polling de 30 s; timezone `America/Chicago`; janela do dia com tratamento de DST e catch-up; em prd habilitado às 03:00, com prazo às 08:00 |

## Limitações desta nota

- Citações de arquivo e linha não foram reverificadas aqui.
- Volume real de jobs, duração e SLA da análise de fim do dia **não foram medidos** (`[SEM-EVIDENCIA]` no documento de origem).
- A suíte de testes não foi executada e a cobertura sobre F não foi medida.
- Infraestrutura Dell continua `[DELL-NAO-CONFIRMADO]`.
