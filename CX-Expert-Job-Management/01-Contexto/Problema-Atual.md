---
title: Problema Atual
type: research
category: context
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - contexto
sources:
  - "[[Instrucoes-Originais]] (briefing da task, fonte interna do usuário)"
---

# Problema Atual

Parte de [[Home]] · Relacionadas: [[Requisitos-Funcionais]], [[Requisitos-Nao-Funcionais]], [[Arquitetura-Atual-CX-Expert]], [[Plano-de-Migracao]].

## Situação

O backend do CX Expert (FastAPI + SQL Server, hospedado no **KOB**) executa dentro do próprio processo da aplicação:

- enfileiramento de análises;
- agendamento de análises automáticas (ex.: a de fim do dia);
- controle de concorrência;
- gerenciamento do estado dos jobs;
- controle do ciclo de vida das tarefas em execução.

## Limitações identificadas

| # | Limitação | Consequência |
|---|---|---|
| 1 | Difícil escalar horizontalmente (várias réplicas) | Cada réplica teria seu próprio scheduler e sua própria fila em memória: risco de execução duplicada ou de concorrência não limitada globalmente |
| 2 | Jobs podem se perder em reinício/queda de pod | Estado em memória ou sem recuperação formal |
| 3 | Difícil controlar e monitorar tarefas distribuídas | Sem visão centralizada |
| 4 | Sem mecanismo centralizado e robusto de gerenciamento | Lógica própria difícil de manter |
| 5 | Retry, timeout e cancelamento sem política consistente | Comportamento imprevisível em falhas |
| 6 | Acoplamento entre API e execução das análises | Escalar a API implica escalar a execução e vice-versa |

## Objetivo

Identificar uma solução que assuma o gerenciamento e a execução dos jobs, deixando a API FastAPI como interface de comunicação e controle. Esclarecimento do briefing: o RabbitMQ sozinho é apenas um broker de mensagens; ele não agenda, não pausa e não cancela jobs. Ele só aparece como peça de soluções como Celery ou Dramatiq (ver [[Celery-RabbitMQ]]).

> [!warning] Limitação da rodada 1 (preservada)
> Na rodada 1 o código do CX Expert não tinha sido analisado: tudo o que está acima vem do briefing. Ver a correção de premissas abaixo.

## Atualização pós-análise do código (2026-11-17): correção de premissas (briefing x código)

Fonte: [[AVALIACAO_MIGRACAO_JOBS]] (feita por outro agente, **por leitura**; citações de arquivo e linha **não reverificadas** neste vault; suíte não executada; cobertura não medida; confiança média-baixa). Descrição do estado atual: [[Arquitetura-Atual-CX-Expert]]. Decisão: [[Recomendacao-Arquitetural]] seção 8; opção nova: [[Opcao-Endurecer-Codigo-Atual]].

| # | Limitação do briefing | O que o código mostra `[fonte: AVALIACAO_MIGRACAO_JOBS]` | Veredito |
|---|---|---|---|
| 1 | Difícil escalar horizontalmente; cada réplica teria scheduler e fila em memória | O processo é forçado a 1 réplica/1 worker (`Dockerfile` ENTRYPOINT `--workers 1`; `Recreate`). O agendamento **já evita duplicar** entre réplicas (índice único `(schedule_name, business_date)`); mas o semáforo de 1 job é **por processo** (com N réplicas o limite vira N) e o limite de RPM do LLM (45) também | **Parcialmente confirmada**: a duplicação de agendamento já está tratada; o limite global de concorrência e de RPM não |
| 2 | Jobs podem se perder em reinício/queda de pod; estado em memória | Tabela `jobs` com `status`, `stage`, `progress`, `owner_id`, `heartbeat_at`; `recover_interrupted` no startup relança órfãos; retomada por checkpoint (conversas já persistidas não são reprocessadas); heartbeat 30 s, obsoleto em 300 s | **Parcialmente refutada**: o estado é durável e há recuperação; o que existe é interrupção do job em voo (sem drenagem em SIGTERM; grace 60 s) com retomada posterior. Topic runs **não** retomam (viram `failed`) |
| 3 | Difícil controlar e monitorar tarefas distribuídas | Rotas de listar, detalhar, pausar, retomar, cancelar, excluir e relatório; progresso gravado com throttling; sem UI de filas nem métricas prontas | **Parcialmente refutada**: há consulta e controle por API; falta observabilidade operacional |
| 4 | Sem mecanismo centralizado e robusto; lógica própria difícil de manter | `jobs.py` com 1.773 LOC concentra runner, sinais, heartbeat, recuperação e pipeline; 4 arquivos, 2.527 LOC no total | **Confirmada** (manutenibilidade): código próprio extenso |
| 5 | Retry, timeout e cancelamento sem política consistente | Retry só no nível do dia (3 tentativas) e nas chamadas LLM (`llm_max_retries`=3); **sem timeout por job**; pause/cancel **de execução em curso existem** (cooperativos, em memória) mas só na instância dona; cancel de job de outra instância só muda o banco | **Parcialmente confirmada**: timeout e cancel cross-instance são lacunas; pause e cancel de execução são pontos fortes a **preservar** |
| 6 | Acoplamento API x execução | A execução roda por `BackgroundTasks` na instância da requisição; a análise não usa a sessão da requisição (`session_scope()`), mas depende de singletons de processo (`dependencies.py`), `main.py` e `transcription_progress.py` | **Confirmada**: ≥ 4 arquivos a desacoplar para um worker separado |
| 7 (nova) | Não constava no briefing | Whisper local (`faster-whisper`) no mesmo processo (pod de 4-8 Gi); pipeline com 4 pools (LLM 100 threads); SQL Server com RCSI desligado segundo a documentação do repositório | **Lacuna nova**: perfis de worker e `READPAST` ([[Workers-com-Modelos-Locais]], [[Opcao-Endurecer-Codigo-Atual]]) |

Lacunas reais (resumo): 1 réplica/1 worker forçado; cancel/pause cross-instance; ausência de timeout e de prioridade; sem drenagem em SIGTERM; limite de RPM do LLM por processo ([[Limite-Global-de-Taxa-LLM]]); Whisper no mesmo processo; RCSI desligado. Detalhes de cancelamento: [[Cancelamento-e-Pausa-Cooperativos]].

**Ainda em aberto**: volume e duração reais; SLA da análise de fim do dia; tipos de job em produção; se "pause" deve ser de fila, de agendamento ou de execução (o código mostra execução e provavelmente deve ser preservada; **pedir confirmação ao produto**); política Dell; cobertura de testes sobre o código de jobs; reverificação das citações.
