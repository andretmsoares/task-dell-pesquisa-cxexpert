---
title: Idempotência em Jobs
type: research
category: reliability
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - reliability
  - idempotency
  - sql-server
  - outbox
sources:
  - https://docs.temporal.io/activity-definition
  - https://docs.celeryq.dev/en/stable/userguide/tasks.html
  - https://dramatiq.io/guide.html
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
  - https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table
  - https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html
  - https://docs.temporal.io/schedule
---

# Idempotência em Jobs

Relacionadas: [[Garantias-de-Execucao]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Cenarios-de-Falha]], [[Metricas]], [[Matriz-Comparativa]], [[Celery]], [[Dramatiq]], [[Temporal]], [[Kubernetes-Jobs]].

## 1. Por que continua necessária mesmo com persistência e recuperação

Persistir o job e recuperar após falha **aumenta** a chance de reexecução, não a elimina. A janela fundamental é: o worker executa o efeito (grava resultado, chama API externa) e morre **antes de reportar conclusão**; a plataforma só enxerga "não concluiu" e reexecuta.

- Temporal [OFICIAL]: uma Activity "may be executed multiple times and may even partially complete more than once"; o caso citado é worker que conclui e cai antes de reportar. A doc recomenda Activities idempotentes e idempotency key = **Workflow Run ID + Activity ID** (https://docs.temporal.io/activity-definition, acesso 2026-11-17).
- Celery [OFICIAL]: com `acks_late`, "the task may be executed multiple times should the worker crash in the middle of execution... Make sure your tasks are idempotent" (https://docs.celeryq.dev/en/stable/userguide/tasks.html).
- Dramatiq [OFICIAL]: "Dramatiq assumes all actors are idempotent" (https://dramatiq.io/guide.html).
- Kubernetes CronJob [OFICIAL]: pode criar 2 Jobs ou nenhum; "the Jobs that you define should be idempotent" (https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/).
- Outras causas de duplicidade: retry por timeout quando o job na verdade terminou; dois pods com a mesma tarefa (visibility timeout do Redis, ver [[Garantias-de-Execucao]]); usuário clicando duas vezes em "analisar"; cron disparado por duas réplicas; reprocessamento manual de DLQ.

[INFERENCIA] Idempotência é requisito da aplicação em todas as ferramentas; muda apenas a frequência com que será exercitada.

## 2. Níveis de idempotência necessários

1. **Idempotência de submissão** (API): a mesma intenção do usuário não cria dois jobs.
2. **Idempotência de execução** (worker): reexecutar o mesmo job não duplica efeitos.
3. **Idempotência de agendamento** (scheduler): o mesmo disparo cron (ex.: "análise de fim de dia 2026-11-17") não gera duas execuções.
4. **Idempotência de efeitos externos**: e-mail, webhooks, chamadas pagas a LLM.

## 3. Padrões (com SQL Server)

> Os trechos SQL são ilustrativos [INFERENCIA]; testar em ambiente real. T-SQL, SQL Server.

### 3.1 Idempotency key na submissão (índice único)

A chave natural de uma análise do CX Expert pode ser `(tipo_analise, escopo, janela_de_dados)`, por exemplo `daily_end_of_day:2026-11-17` ou `analysis:{cliente_id}:{hash_do_input}`.

```sql
CREATE TABLE job (
  job_id        UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID() PRIMARY KEY,
  idem_key      NVARCHAR(200) NOT NULL,
  job_type      NVARCHAR(50)  NOT NULL,
  status        NVARCHAR(20)  NOT NULL DEFAULT 'queued',
  attempt       INT NOT NULL DEFAULT 0,
  locked_by     NVARCHAR(100) NULL,
  lease_until   DATETIME2 NULL,
  created_at    DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
  CONSTRAINT UQ_job_idem UNIQUE (idem_key)
);
```
`INSERT` que viole `UQ_job_idem` (erro 2627/2601) = "já existe"; a API retorna o job existente (semântica de PUT/Stripe-style). Alternativa: `MERGE` ou `INSERT ... WHERE NOT EXISTS` sob `UPDLOCK, HOLDLOCK` para evitar race. O índice único é a defesa real contra corrida.

### 3.2 Tabela de dedupe/inbox no consumidor

Antes do efeito, na mesma transação do efeito local:
```sql
BEGIN TRAN;
INSERT INTO processed_message(message_id, processed_at) VALUES (@mid, SYSUTCDATETIME()); -- PK em message_id
-- se violar PK: já processado -> COMMIT/return
-- ... efeito no banco (gravar resultado da análise) ...
COMMIT;
```
Garante efeito único **para efeitos dentro do mesmo SQL Server**. Para efeitos externos não há transação distribuída; usar 3.4.

### 3.3 Upsert do resultado

Gravar resultado com chave determinística (`analysis_id`, `versao`) via `MERGE`/`UPDATE ... ; IF @@ROWCOUNT=0 INSERT` sob `UPDLOCK, HOLDLOCK`. Reexecução sobrescreve o mesmo resultado em vez de acrescentar linhas. Armadilha conhecida: `MERGE` no SQL Server tem histórico de bugs de concorrência [COMUNIDADE, não verificado aqui]; preferir `UPDATE`+`INSERT` com índice único.

### 3.4 Outbox (efeitos externos e eventos)

Gravar na **mesma transação** o resultado e uma linha em `outbox(event_id, payload, sent_at NULL)`. Um publicador separado envia e marca `sent_at`. Entrega ao destino é at-least-once; o destino deve deduplicar por `event_id` (ou a chamada externa aceita idempotency key). [INFERENCIA, padrão consagrado]

### 3.5 Claim/lease em tabela de jobs (SQL Server como "fila" de estado)

Para evitar dois workers pegarem o mesmo job, a Microsoft documenta que `READPAST` "is primarily used to reduce locking contention when implementing a work queue that uses a SQL Server table" (https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table, acesso 2026-11-17) [OFICIAL]. Padrão:
```sql
;WITH next AS (
  SELECT TOP (1) * FROM job WITH (UPDLOCK, READPAST, ROWLOCK)
  WHERE status='queued' ORDER BY created_at)
UPDATE next SET status='running', locked_by=@worker, lease_until=DATEADD(minute,5,SYSUTCDATETIME()), attempt=attempt+1
OUTPUT inserted.*;
```
Limitação [OFICIAL]: `READPAST` não pode ser usado com `READ_COMMITTED_SNAPSHOT ON` sob READ COMMITTED sem `READCOMMITTEDLOCK`; pular apenas locks de linha, não de página.

### 3.6 Locks e fencing

- **Lock de aplicação** `sp_getapplock` (nível sessão/transação) para "uma análise por cliente por vez" ou "um cron por vez" [HIPOTESE de uso; função não consultada na doc nesta sessão].
- **Lease + heartbeat** (colunas `lease_until`, ver [[Recuperacao-de-Falhas]]): se o lease expira, outro worker assume.
- **Fencing token**: cada claim incrementa `attempt` (ou `version`). Toda escrita do worker inclui `WHERE job_id=@id AND attempt=@my_attempt`; um worker "zumbi" que acordou depois do lease expirado tem `attempt` antigo e seu `UPDATE` afeta 0 linhas. Evita que dois workers (cenário 7 de [[Cenarios-de-Falha]]) gravem resultado em conflito. [INFERENCIA, padrão de Kleppmann sobre locks distribuídos; fonte não consultada aqui]

### 3.7 Idempotência no agendamento

- Chave de disparo determinística: `daily_analysis:{data}` com índice único (3.1): duas réplicas disparando o cron geram uma linha só.
- Celery beat: "only a single scheduler" por schedule, caso contrário duplica tarefas (https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html) [OFICIAL]. Mitigar com chave única + lock.
- K8s CronJob: `concurrencyPolicy: Forbid` evita sobreposição, mas não elimina o "dois Jobs" raro; reforçar com a chave de disparo.
- Temporal Schedules: overlap policy (`Skip` padrão) e workflow ID derivado do horário [OFICIAL para overlap; ver https://docs.temporal.io/schedule].

## 4. Exemplos para análises do CX Expert [HIPOTESE de domínio; não há acesso ao código]

| Job | Risco de duplicidade | Defesa |
|---|---|---|
| Análise de fim de dia (cron) | Duas execuções do mesmo dia; sobreposição com a de ontem | idem_key `eod:{data}`; `Forbid`/overlap Skip; upsert por `(data, cliente)` |
| Análise sob demanda de um caso/cliente | Duplo clique, retry do cliente HTTP | idem_key = hash(input) + `Idempotency-Key` do header; retornar job existente |
| Gravação de resultado em SQL Server | Reexecução após crash | upsert + fencing por `attempt` |
| Chamada a LLM/serviço pago | Custo duplicado | cache por hash do prompt/input antes de chamar; registrar "chamada concluída" antes de gravar |
| Notificação/e-mail ao usuário | E-mail duplicado | outbox + dedupe por `event_id` |
| Reprocessamento da DLQ | Reaplicar efeito parcial | execução idempotente + jobs reentrantes por etapa (checkpoints) |

## 5. Granularidade e checkpoints

Temporal recomenda Activities granulares: se uma Activity faz vários passos e um posterior falha, o retry reexecuta todos (https://docs.temporal.io/activity-definition) [OFICIAL]. Para análises longas, quebrar em etapas com estado persistido (`step`, `checkpoint`) vale para qualquer ferramenta. [INFERENCIA]

## 6. Como testar

Ver [[Plano-de-Benchmark]]: injetar `kill -9` após o efeito e antes do ack, contar execuções por `job_id` e linhas duplicadas no destino (métrica "taxa de efeito duplicado" em [[Metricas]]).

Validação cruzada 2026-11-17: as premissas de at-least-once citadas (Celery acks_late, Temporal activities, K8s Job "started twice", CronJob 0 ou 2 Jobs) conferem com a documentação oficial. Ver [[Validacao-Cruzada]].
