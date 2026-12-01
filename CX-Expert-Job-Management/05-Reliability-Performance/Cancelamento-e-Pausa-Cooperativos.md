---
title: Cancelamento e Pausa Cooperativos (multi-instância)
type: research
category: reliability
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - cancelamento
  - pausa
  - idempotencia
sources:
  - "Celery - Workers Guide (revoke/terminate), acesso 2026-11-17: https://docs.celeryq.dev/en/stable/userguide/workers.html"
  - "Celery - contrib.abortable, acesso 2026-11-17: https://docs.celeryq.dev/en/stable/reference/celery.contrib.abortable.html"
  - "Temporal - Pause an Activity (via busca; página não lida na íntegra), acesso 2026-11-17: https://docs.temporal.io/activity-operations/pause"
  - "Temporal - Cancellation and Termination, acesso 2026-11-17: https://docs.temporal.io/encyclopedia/workflow/cancellation-and-termination"
  - "Hatchet - Cancellation, acesso 2026-11-17: https://docs.hatchet.run/home/cancellation"
  - "Procrastinate - Cancellation, acesso 2026-11-17: https://procrastinate.readthedocs.io/en/stable/howto/advanced/cancellation.html"
  - "Dramatiq - Cookbook (dramatiq-abort), acesso 2026-11-17: https://dramatiq.io/cookbook.html"
  - "Argo Workflows CLI - stop / terminate, acesso 2026-11-17: https://argo-workflows.readthedocs.io/en/latest/cli/argo_terminate/"
  - "Kubernetes - Jobs (suspend; página lida parcialmente), acesso 2026-11-17: https://kubernetes.io/docs/concepts/workloads/controllers/job/"
  - "[[AVALIACAO_MIGRACAO_JOBS]] (dado interno)"
  - https://raw.githubusercontent.com/celery/celery/main/celery/contrib/abortable.py
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/workers.rst
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/job.md
  - https://raw.githubusercontent.com/procrastinate-org/procrastinate/main/docs/howto/advanced/cancellation.md
  - https://raw.githubusercontent.com/temporalio/temporal/main/common/dynamicconfig/constants.go
---

# Cancelamento e Pausa Cooperativos

Validação cruzada 2026-11-17: confirmados AbortableTask (só backends de banco), terminate do Celery ("last resort", nunca programaticamente), K8s Job suspend (SIGTERM + grace honrado), Procrastinate abort (`should_abort`, `JobAborted`, polling, sem retry), Hatchet `ctx.is_cancelled`, Temporal Activity Pause (SDK Python 1.12.0+, heartbeat); **não comprovados**: versão mínima/flag do servidor self-hosted para Activity Pause e precedência de Request Cancel sobre Pause. Detalhes em [[Validacao-Cruzada]].

## 1. Situação atual (código real)
`_JobSignal` com dois `threading.Event`; `signal.check()` em pontos seguros do pipeline (`jobs.py:1193, 1263, 1271, 1274, 1287, 1680`). Funciona só na instância dona. Sem sinal local: pausa de órfão grava `paused`; cancelamento de pendente grava `cancelled` direto, mesmo que o job rode em outra instância viva (`jobs.py:335-343`, sem checar `owner_id`) `[fonte: AVALIACAO_MIGRACAO_JOBS]`. Hoje isso fica latente por 1 réplica; vira bug real ao escalar. Relacionados: [[Opcao-Endurecer-Codigo-Atual]], [[Recuperacao-de-Falhas]], [[Idempotencia]].

## 2. Quatro operações diferentes (não confundir)
| Operação | O que faz | Exemplo |
|---|---|---|
| Pausar **fila** | Para de despachar jobs novos; execuções em curso seguem | flag global de fila, `argo`-like; Celery `cancel_consumer` (não verificado aqui) |
| Pausar **worker** | Worker para de consumir; pode ou não parar o job em curso | drenagem antes de rollout |
| Suspender **workflow/job** | Congela uma execução mantendo estado para retomada | Temporal pause de Activity; K8s Job `suspend` |
| Cancelar **execução** | Encerra definitivamente a tentativa; sem retomada | `cancel_requested`, Celery revoke, Hatchet cancel |

O CX Expert precisa, pelo código atual, de **pausa/retomada de execução em curso** (já cooperativa) e **cancelar execução**; pausa de fila/agendamento ainda é pergunta em aberto.

## 3. Padrões e suporte por ferramenta

### 3.1 Flag no banco + polling nos checkpoints (S0 e base de qualquer ferramenta)
- Colunas `cancel_requested`/`pause_requested` (ou `desired_state`) na tabela `jobs`; o worker dono lê nos mesmos pontos de `signal.check()` (com cache de poucos segundos para não martelar o banco). `[INFERENCIA]`
- API: `UPDATE jobs SET cancel_requested=1 WHERE id=@id` retorna imediatamente; status vira `cancelling` até o dono confirmar. Se o dono está morto (heartbeat vencido), o reaper conclui o cancelamento.
- Latência = tempo até o próximo checkpoint (depende do tamanho do lote de conversas/chamada LLM em voo). Sem risco de matar no meio de uma escrita. Risco: checkpoints raros em etapas longas (ex.: transcrição Whisper) atrasam a reação.

### 3.2 Celery
- `revoke`: `[OFICIAL]` tarefa ainda não iniciada é ignorada; tarefa em execução só é interrompida com `terminate=True`, que envia sinal (TERM por padrão) ao processo filho; suportado em prefork, eventlet e gevent. A doc chama terminate "último recurso para administradores" e diz que não deve ser chamado programaticamente, pois o processo pode já ter iniciado outra tarefa. Lista de revogados fica em memória do worker (some em restart, a menos que `--statedb`); depende de remote control (RabbitMQ e Redis). Desde 5.6 o status `REVOKED` é gravado no backend imediatamente.
- `AbortableTask`: `[OFICIAL]` cooperativo; produtor chama `abort()` e o estado vira `ABORTED`; a tarefa checa `self.is_aborted()` (consulta o backend); "não garante quando (ou se)" aborta; funciona só com backends de banco (database backends): **confirmado** no docstring de `celery/contrib/abortable.py` ("this class will only work with the database backends"); Redis/RabbitMQ (rpc) como result backend não servem.
- Time limits: `[OFICIAL]` soft (`SoftTimeLimitExceeded`, capturável) e hard (mata o processo filho); prefork e gevent (gevent sem soft limit e sem efeito em código bloqueante).
- Pause: não há pausa de tarefa em execução; apenas cancelar consumidores de fila. Pausa cooperativa = padrão 3.1.

### 3.3 Temporal
- Cancelamento: `[OFICIAL]` entregue à Activity **via heartbeat**; Activity sem heartbeat não recebe cancel. Interrupções são best-effort.
- Pause de Activity: `[OFICIAL]` (via busca; página `activity-operations/pause`) o servidor para de agendar novas tentativas; com heartbeat, a Activity em curso é interrompida no próximo heartbeat e o SDK levanta erro específico (Python v1.12.0+ expõe `cancellation_details().paused` em `asyncio.CancelledError`); sem heartbeat a execução corrente segue até o Start-To-Close. Unpause retoma; o contador de tentativas não zera. Request Cancel tem precedência sobre Pause. Pause de Workflow é separado e não interrompe Activity em curso. Pause é recurso relativamente novo. Validação 2026-11-17 (docs.temporal.io/activity-operations/pause): "Activities with Heartbeat are interrupted on their next Heartbeat"; sem heartbeat seguem até o fim; SDKs mínimos: Python 1.12.0, Go 1.34.0, Java 1.29.0, TypeScript 1.12.3, .NET 1.7.0; CLI `temporal activity pause --workflow-id ... --activity-id ... --reason ...`. A página **não** informa versão mínima do servidor, flags self-hosted nem a precedência de Request Cancel sobre Pause (essa precedência, afirmada acima "via busca", **não foi confirmada** na página; tratar como não verificada). Em `common/dynamicconfig/constants.go` (main) só há flag para Workflow Pause (`frontend.WorkflowPauseEnabled`); não foi achada flag dedicada de Activity Pause.
- Consequência: a pausa interrompe a Activity (precisa de checkpoint próprio para retomar do ponto), não a "congela".

### 3.4 Hatchet
- `[OFICIAL]` cancela enviando sinal ao task em execução, cooperativo (Python: `ctx.is_cancelled`, confirmado em docs.hatchet.run/home/cancellation, "mostly useful for cancelling sync tasks without needing to forcibly kill the thread"), disparado por término gracioso do worker ou estratégia de concorrência `CANCEL_IN_PROGRESS`; há cancelamento em massa por IDs/filtros. Pause: existe pausa **de workflow** (docs.hatchet.run/v1/pausing-workflows, ver [[Validacao-Cruzada]] item 46), não de run em curso.

### 3.5 Procrastinate
- `[OFICIAL]` `cancel_job_by_id(abort=True)`: job não pego = cancelamento normal; job em execução = marcado para abortar, a tarefa decide; workers recebem notificação Postgres e fazem polling no `fetch_job_polling_interval`; sync tasks usam `context.should_abort()` e `JobAborted`; async usa cancelamento asyncio; job abortado que falha não é reentregue por retry. Pause: não verificado.

### 3.6 Dramatiq
- `[OFICIAL]` pacote de terceiros `dramatiq-abort` (middleware `Abortable`, backend Redis, abort por `message_id`). Não faz parte do núcleo.

### 3.7 Argo Workflows
- `[OFICIAL]` `argo terminate`: para imediatamente, sem executar exit handlers; `argo stop`: para mas executa exit handlers; `suspend/resume` não verificados na documentação lida (comportamento conhecido de `suspend` pausar nós de suspensão: não confirmado aqui). Granularidade é de pod/etapa, não de lote interno ao job.

### 3.8 Kubernetes Job
- `.spec.suspend`: `[OFICIAL]` suspender "deleta os Pods ativos até o Job ser retomado" (frase confirmada). Validação 2026-11-17 no job.md bruto: "any running Pods that don't have a status of Completed will be terminated with a SIGTERM signal", "The Pod's graceful termination period will be honored", "Pods terminated this way will not count towards the Job's completions count"; na retomada `.status.startTime` é reiniciado (zera o timer de `activeDeadlineSeconds`) e os Pods são recriados. Confirmado; "reinicia do zero" é consequência (Pods novos), sem estado preservado. Não é pausa cooperativa: mata o Pod e recomeça, dependendo do checkpoint da aplicação.

## 4. Comparação

| Mecanismo | Reação a cancel | Pausa de execução | Risco de estado inconsistente | Exige idempotência/checkpoint |
|---|---|---|---|---|
| Flag + polling (S0) | até próximo checkpoint (segundos a minutos) | Sim (cooperativa) | Baixo (para em ponto seguro) | Checkpoint já existe |
| Celery revoke(terminate) | imediato (SIGTERM ao filho) | Não | Alto (efeitos parciais) | Sim, forte |
| Celery AbortableTask | até próxima checagem | Não nativa | Baixo | Médio |
| Temporal cancel/pause | até próximo heartbeat | Interrompe e retoma por retry | Baixo a médio | Sim (Activity reexecuta) |
| Hatchet cancel | cooperativo | Não verificado | Baixo | Médio |
| Procrastinate abort | até polling/checagem | Não verificado | Baixo | Médio |
| Argo terminate/stop | imediato (pod) | suspend: não verificado | Alto em terminate | Sim |
| K8s Job suspend | grace period do Pod | Reinício do Pod | Médio | Sim |

## 5. Recomendação
- O padrão **flag no banco + checkpoints** é o denominador comum: é o único que preserva a semântica de pausa que o produto já tem e funciona igual em S0, S1 e como camada sobre S3. Ferramentas mudam apenas quem entrega a mensagem; o worker ainda precisa de pontos seguros.
- Corrigir já o bug latente: `cancel` deve checar `owner_id` e gravar `cancel_requested` quando houver dono vivo, em vez de `cancelled` direto.
- Terminar à força (revoke terminate, hard time limit) só como rede de segurança após timeout de cancelamento cooperativo; com idempotência por conversa o efeito parcial é recuperável (ver [[Idempotencia]]).
- Em S3, pause nativo de Activity não substitui o checkpoint: valida-se com PoC ([[Plano-de-Benchmark]]).
- Ver [[Temporal]], [[Celery]], [[Argo-Workflows]], [[Kubernetes-Jobs]], [[Garantias-de-Execucao]].

## 6. Não verificado
Pause em Procrastinate (nenhuma pausa encontrada em cancellation.md); `argo suspend`; disponibilidade e versão mínima de Temporal Activity Pause em servidor self-hosted (não documentadas na página lida); efeito do `terminate` do Celery sobre threads/conexões abertas do pipeline (inferência: perda de conexões de DB do processo filho).
