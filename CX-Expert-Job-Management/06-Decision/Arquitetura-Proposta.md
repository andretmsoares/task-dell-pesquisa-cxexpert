---
title: Arquitetura Proposta
type: architecture
category: decision
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - arquitetura
  - mermaid
  - sql-server
  - idempotencia
sources:
  - https://docs.celeryq.dev/en/stable/userguide/workers.html
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
  - https://kubernetes.io/docs/concepts/workloads/controllers/job/
  - https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table
---

# Arquitetura Proposta (referência)

Implementa a recomendação de [[Recomendacao-Arquitetural]]: **catalog-first**, com SQL Server como fonte da verdade, Celery + RabbitMQ como executor preferido e CronJob como gatilho. Decisão e planos B: [[Recomendacao-Arquitetural]]. Garantias: [[Garantias-de-Execucao]], [[Idempotencia]], [[Recuperacao-de-Falhas]], [[Retry-e-Backoff]], [[Cenarios-de-Falha]], [[Metricas]]. Alternativas: [[Shortlist]]. Contexto atual: [[Arquitetura-Atual-CX-Expert]].

> [!warning] Status
> **Atualização (2026-11-17)**: o código foi analisado por leitura ([[AVALIACAO_MIGRACAO_JOBS]]); a recomendação vigente é faseada (S0 primeiro) e a variante correspondente está na **seção 10**. As seções 1 a 9 descrevem a variante S1 (Celery + RabbitMQ) da rodada 1, agora uma **evolução condicional**.
>
> Desenho de referência `[INFERENCIA]`. Não há acesso à infraestrutura Dell (`[DELL-NAO-CONFIRMADO]`) e a avaliação do código tem confiança média-baixa: RabbitMQ, CronJob, tabelas novas no SQL Server e Flower/ingress são **hipóteses** a validar. Os trechos T-SQL são ilustrativos e precisam de teste. Nomes de settings do Celery marcados `[HIPOTESE]` devem ser conferidos na versão adotada.

## 1. Diagrama de componentes

```mermaid
flowchart LR
    FE["Frontend"] -->|"HTTPS"| API["FastAPI (N replicas)<br/>submit, status, cancel, pause"]
    API -->|"INSERT job, UPDATE flags"| DB[("SQL Server<br/>job, job_type, job_event, outbox")]
    CRON["K8s CronJob<br/>timeZone, Forbid"] -->|"POST fire com idem_key"| API
    DISP["Dispatcher + Reaper<br/>1 ativo via sp_getapplock"] -->|"le elegiveis, marca dispatched"| DB
    DISP -->|"publish job_id"| MQ[("RabbitMQ<br/>quorum queues + DLQ")]
    MQ -->|"consume, acks_late"| W["Celery workers (N replicas)<br/>Deployment separado"]
    W -->|"claim, lease, heartbeat, progresso, resultado"| DB
    W -->|"efeitos externos via outbox"| EXT["Servicos externos<br/>LLM, e-mail, etc."]
    OUT["Outbox publisher"] -->|"le outbox, envia"| EXT
    OUT --> DB
    API -->|"GET /metrics"| PROM["Prometheus"]
    W -->|"eventos"| FL["Flower /metrics"]
    FL --> PROM
    PROM --> GRAF["Grafana + alertas"]
    API -->|"OTel traces, logs JSON"| OBS["Logs e tracing do KOB"]
    W -->|"OTel traces, logs JSON"| OBS
```

Responsabilidades:

| Componente | Faz | Não faz |
|---|---|---|
| FastAPI | Valida, grava `job` (idempotente), expõe status/progresso, recebe cancel/pause/resume, `/metrics`, recebe disparos do CronJob | Executa análises; agenda em processo |
| SQL Server (tabelas de jobs) | Fonte da verdade do estado, prioridade, limites, flags, lease, progresso, idempotência | Transportar mensagens |
| Dispatcher | Aplica prioridade, limite global e por tipo, pause por tipo, `run_at`; publica no broker apenas o que pode rodar | Executar jobs |
| Reaper/reconciliador | Reenfileira ou falha jobs com lease vencido; republica `dispatched` sem claim; marca `failed` por `max_attempts` | Decidir regras de negócio |
| RabbitMQ | Entregar a mensagem `{job_id}` com durabilidade (quorum) | Conhecer "job", pausar, cancelar |
| Celery worker | Claim, executa por etapas com checkpoint, atualiza progresso, checa cancelamento | Ser fonte de verdade (não usar result backend para estado) |
| CronJob | Disparar horários fixos (EOD) | Executar a análise |
| Flower | Visão operacional de workers/tarefas e métricas dos workers | Ser a fonte do histórico |

Dispatcher, reaper e outbox publisher podem rodar como um único Deployment `replicas: 2` com eleição via `sp_getapplock` (um ativo), ou como CronJobs de 1 minuto. Isto é código próprio e é o principal custo de manutenção desta arquitetura.

## 2. Modelo de dados (T-SQL ilustrativo)

```sql
CREATE TABLE job_type (
  job_type        NVARCHAR(50) PRIMARY KEY,
  max_concurrency INT NOT NULL,            -- limite por tipo
  paused          BIT NOT NULL DEFAULT 0,  -- pausa da "fila" do tipo
  max_attempts    INT NOT NULL DEFAULT 3,
  timeout_sec     INT NOT NULL DEFAULT 3600
);

CREATE TABLE job (
  job_id            UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID() PRIMARY KEY,
  idem_key          NVARCHAR(200) NOT NULL,
  job_type          NVARCHAR(50)  NOT NULL REFERENCES job_type(job_type),
  payload           NVARCHAR(MAX) NULL,
  priority          INT NOT NULL DEFAULT 0,
  status            NVARCHAR(20) NOT NULL DEFAULT 'queued',
     -- queued | paused | dispatched | running | succeeded | failed | canceled
  run_at            DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),  -- data/hora especifica ou backoff
  attempt           INT NOT NULL DEFAULT 0,
  max_attempts      INT NOT NULL DEFAULT 3,
  locked_by         NVARCHAR(100) NULL,
  lease_until       DATETIME2 NULL,
  dispatched_at     DATETIME2 NULL,
  cancel_requested  BIT NOT NULL DEFAULT 0,
  cancel_deadline   DATETIME2 NULL,
  progress_pct      TINYINT NULL,
  progress_msg      NVARCHAR(400) NULL,
  checkpoint        NVARCHAR(MAX) NULL,
  error             NVARCHAR(MAX) NULL,
  created_at        DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
  updated_at        DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
  CONSTRAINT UQ_job_idem UNIQUE (idem_key)
);
CREATE INDEX IX_job_dispatch ON job(status, run_at, priority DESC, created_at) INCLUDE (job_type);
```

Tabelas auxiliares: `job_event` (histórico de transições), `outbox(event_id, job_id, payload, sent_at NULL)`, `processed_message` (inbox, PK no `message_id`), `app_setting` (limite global, flag global de pausa). Colunas `lease_until`/`attempt` seguem [[Idempotencia]] seção 3.5 e [[Recuperacao-de-Falhas]] seção 3.

## 3. Idempotência no SQL Server

Quatro níveis (ver [[Idempotencia]]):

1. **Submissão**: `idem_key` com índice único. Chave natural do domínio (`daily_end_of_day:2026-11-17`, `analysis:{cliente}:{hash_input}`) ou header `Idempotency-Key`. A API faz `INSERT`; em violação (erro 2627/2601) devolve o job existente com 200/409 conforme contrato, nunca cria outro. O índice único é a defesa real contra a corrida.
2. **Execução**: claim atômico com fencing por `attempt`:

```sql
-- no inicio da tarefa Celery (job_id vem da mensagem)
UPDATE job
SET status='running', locked_by=@worker, attempt=attempt+1,
    lease_until=DATEADD(second,@lease_sec,SYSUTCDATETIME()), updated_at=SYSUTCDATETIME()
OUTPUT inserted.attempt, inserted.payload, inserted.checkpoint, inserted.cancel_requested
WHERE job_id=@job_id AND cancel_requested=0
  AND (status='dispatched' OR (status='running' AND lease_until < SYSUTCDATETIME()));
-- 0 linhas: mensagem duplicada, job cancelado ou ja em execucao: o worker apenas faz ack e sai
```

   Toda escrita posterior do worker inclui `WHERE job_id=@id AND attempt=@meu_attempt`. Um worker "zumbi" cujo lease expirou tem `attempt` antigo e afeta 0 linhas (cobre o cenário "dois workers no mesmo job" de [[Cenarios-de-Falha]]).
3. **Efeito único no banco**: resultado gravado por upsert com chave determinística `(job_id)` ou `(analise_id, versao)`, na **mesma transação** que muda `status='succeeded'` e insere em `outbox`. Reexecução sobrescreve o mesmo resultado. Preferir `UPDATE` + `INSERT` com índice único a `MERGE` (histórico de bugs de concorrência `[COMUNIDADE, não verificado]`).
4. **Efeitos externos** (e-mail, chamada paga ao LLM): outbox + `event_id` como chave de idempotência no destino; antes de chamar o LLM, consultar cache por hash do input; registrar "chamada concluída" antes de gravar o resultado final. At-least-once na entrega, dedupe no consumidor.
5. **Agendamento**: o disparo cron usa `idem_key = eod:{data_local}`. Duas réplicas ou duas execuções do CronJob (o próprio Kubernetes admite 0 ou 2 Jobs por agendamento, confirmado) geram **uma** linha.

Garantia resultante: entrega at-least-once, execução at-least-once, efeito único via os mecanismos acima. Nenhuma ferramenta entrega efeito único sozinha ([[Garantias-de-Execucao]]).

## 4. Como cobrir o que a ferramenta não suporta

| Requisito | Suporte do Celery+RabbitMQ | Como é coberto |
|---|---|---|
| **Limite global** | Parcial (soma de concorrência dos workers) | Dispatcher publica só `global_max - (dispatched + running)` jobs; `app_setting.global_max` |
| **Limite por tipo** | Implementação adicional | Dispatcher usa `ROW_NUMBER() OVER (PARTITION BY job_type ...)` contra `job_type.max_concurrency - em_execucao` (SQL abaixo) |
| **Prioridade** | Configurável (quorum estrita só RabbitMQ 4.3+; divergência) | Ordem do dispatcher (`priority DESC, created_at`); no broker, uma fila simples. Evita depender de prioridade AMQP em quorum |
| **Pausar fila** | Parcial (`cancel_consumer`, mensagens ficam no broker) | `job_type.paused=1` ou flag global: o dispatcher não publica; mensagens já no broker são poucas (apenas admitidas) |
| **Pausar job pendente** | Não suportado | `status='paused'`; o dispatcher ignora; `resume` volta a `queued` |
| **Pausar execução em curso** | Não suportado | **Não coberto**, exceto com checkpoint cooperativo (o job salva `checkpoint`, vira `paused` e libera o slot). Exige que a análise seja divisível em etapas. Se for requisito inegociável, ver [[Temporal]] |
| **Cancelar pendente** | Parcial (`revoke` em memória) | `UPDATE ... SET status='canceled' WHERE status IN ('queued','paused','dispatched')`; se a mensagem chegar ao worker, o claim afeta 0 linhas e ele descarta |
| **Cancelar em execução** | Parcial (`terminate` mata o processo filho) | Cooperativo: API põe `cancel_requested=1` e `cancel_deadline`; o worker verifica o flag em cada checkpoint ou por thread de heartbeat e encerra. Após `cancel_deadline`, o reaper chama `revoke(terminate=True)` (último recurso, confirmado que mata o filho) e marca `canceled` |
| **Excluir job** | Implementação adicional | Exclusão lógica (`deleted_at`) apenas em estados finais; purge por retenção |
| **Status e progresso** | Configurável, `PENDING` ambíguo | `job.status`, `progress_pct`, `progress_msg` no SQL Server; result backend desativado (`ignore_result`) |
| **Cron sem duplicar** | Beat único / RedBeat | CronJob com `concurrencyPolicy: Forbid`, `timeZone` (K8s >= 1.27) e `idem_key`; análise "EOD" com `max_concurrency=1` impede sobreposição com a do dia anterior |
| **Data/hora específica** | Configurável (ETA) | `run_at` no catálogo (sem ETA no broker, que no Redis conflita com visibility timeout) |
| **Retry/backoff** | Nativo | Duas camadas: erro transitório dentro da tarefa (`autoretry_for`, backoff com jitter) ou retry no catálogo (`attempt`, `run_at = agora + backoff`) para sobreviver a restart. Preferir a do catálogo para limites persistentes |
| **Timeout** | Nativo (hard/soft; não vale em pool solo/threads) | `soft_time_limit` + `timeout_sec` do tipo; reaper falha jobs com lease vencido |
| **Job preso** | Configurável | Heartbeat atualiza `lease_until`; reaper volta a `queued` ou `failed` conforme `max_attempts` |

Dispatcher (ilustrativo), executado em transação sob `sp_getapplock` exclusivo de transação (um dispatcher ativo por vez) `[HIPOTESE de uso do applock, não consultado na doc]`:

```sql
DECLARE @global_free INT =
  (SELECT CAST(value AS INT) FROM app_setting WHERE name='global_max')
  - (SELECT COUNT(*) FROM job WHERE status IN ('dispatched','running'));

;WITH cand AS (
  SELECT j.job_id, j.job_type, j.priority, j.created_at,
         ROW_NUMBER() OVER (PARTITION BY j.job_type
                            ORDER BY j.priority DESC, j.created_at) AS rn
  FROM job j JOIN job_type t ON t.job_type = j.job_type
  WHERE j.status='queued' AND j.run_at <= SYSUTCDATETIME()
    AND j.cancel_requested=0 AND t.paused=0
), room AS (
  SELECT t.job_type,
         t.max_concurrency - (SELECT COUNT(*) FROM job r
                              WHERE r.job_type=t.job_type
                                AND r.status IN ('dispatched','running')) AS free_slots
  FROM job_type t
)
SELECT TOP (@global_free) c.job_id
FROM cand c JOIN room ON room.job_type = c.job_type
WHERE c.rn <= room.free_slots
ORDER BY c.priority DESC, c.created_at;
-- para cada job_id: UPDATE job SET status='dispatched', dispatched_at=SYSUTCDATETIME() WHERE job_id=@id AND status='queued';
-- COMMIT; depois publicar no RabbitMQ (publisher confirms habilitados [HIPOTESE])
```

Se a publicação falhar depois do COMMIT, o job fica `dispatched` sem claim; o reaper o republica após `N` segundos (job fantasma coberto). Duplicatas de mensagem são inofensivas pelo claim.

Configuração do Celery relevante `[OFICIAL]` ([[Celery]], [[Garantias-de-Execucao]]): `task_acks_late=True`, `task_reject_on_worker_lost=True` (cuidado com loops: limitar por `attempt` no catálogo), `worker_prefetch_multiplier=1`, quorum queues com DLQ (descarte após 20 redeliveries por padrão no RabbitMQ 4.0+), `worker_soft_shutdown_timeout`, `terminationGracePeriodSeconds` >= maior etapa. Nome do setting que cria quorum queues e `confirm_publish`: `[HIPOTESE]`, conferir na versão adotada.

## 5. API de status/progresso para o frontend

| Endpoint | Função |
|---|---|
| `POST /jobs` (header `Idempotency-Key`) | Cria job; 202 + `job_id`; reenvio devolve o mesmo job |
| `GET /jobs/{id}` | Status, progresso, tentativa, erro, timestamps |
| `GET /jobs?status=&type=&cursor=` | Listagem (pendentes, em execução, concluídos, com falha) |
| `POST /jobs/{id}/cancel` | Cancela (imediato se pendente, cooperativo se rodando) |
| `POST /jobs/{id}/pause` e `/resume` | Pausa job pendente |
| `PUT /job-types/{tipo}` | `paused`, `max_concurrency`, restrito a administradores |
| `POST /internal/schedules/{nome}/fire` | Só para o CronJob, autenticado; usa `idem_key` determinística |
| `GET /metrics` | Gauges do catálogo (ver seção 6) |

O frontend faz polling (ou SSE) lendo o catálogo, sem depender de worker vivo. A API nunca importa o código dos workers (usa só o catálogo; o dispatcher é quem fala com o broker).

## 6. Observabilidade

| Necessidade | Solução | Nota |
|---|---|---|
| Dashboard | Flower (workers/tarefas), consultas e Grafana sobre o catálogo | Flower depende de eventos e não é fonte durável |
| Métricas | Flower `/metrics` (via Celery, não nativo) + gauges do catálogo (`jobs_by_status`, `oldest_queued_age_seconds`, `running_expired_lease`, `dispatched_unclaimed`) expostos pela API | Prometheus/Grafana do KOB: Não confirmada |
| Logs | JSON estruturado com `job_id`, `attempt`, `correlation_id` | Coleta de logs do KOB: Não confirmada |
| Tracing | OpenTelemetry (instrumentação Celery contrib + FastAPI) propagando o `job_id` | `[OFICIAL via [[Celery]]]` |
| Alertas | Fila envelhecida, jobs com lease vencido, taxa de falha, DLQ não vazia, dispatcher parado | Métricas em [[Metricas]] |

## 7. Ciclo de vida de um job

```mermaid
sequenceDiagram
    autonumber
    participant FE as Frontend
    participant API as FastAPI
    participant DB as SQL Server
    participant DS as Dispatcher
    participant MQ as RabbitMQ
    participant WK as Worker
    FE->>API: POST /jobs com Idempotency-Key
    API->>DB: INSERT job (idem_key unico)
    DB-->>API: ok ou violacao (devolve existente)
    API-->>FE: 202 job_id
    DS->>DB: seleciona elegiveis (prioridade, limite global e por tipo)
    DS->>DB: status = dispatched
    DS->>MQ: publish job_id
    MQ->>WK: entrega (acks_late)
    WK->>DB: claim, attempt+1, lease
    alt claim afeta 0 linhas
        WK->>MQ: ack e descarta (duplicada ou cancelada)
    else claim ok
        loop a cada etapa
            WK->>DB: heartbeat, progresso, checa cancel_requested
        end
        alt usuario cancela durante a execucao
            FE->>API: POST /jobs/id/cancel
            API->>DB: cancel_requested = 1, cancel_deadline
            WK->>DB: ve a flag no checkpoint
            WK->>DB: status = canceled (cleanup)
            WK->>MQ: ack
        else worker morre no meio
            Note over WK,DB: lease expira
            DS->>DB: reaper acha lease vencido
            alt attempt menor que max_attempts
                DS->>DB: status = queued, run_at = backoff
            else esgotou tentativas
                DS->>DB: status = failed
            end
        else erro transitorio
            WK->>DB: attempt registrado, status = queued, run_at = backoff
            WK->>MQ: ack
        else sucesso
            WK->>DB: TRAN: upsert resultado + status succeeded + outbox
            WK->>MQ: ack
        end
    end
    FE->>API: GET /jobs/id
    API->>DB: SELECT status e progresso
    API-->>FE: estado atual
```

Observação: se o worker morrer **depois** de gravar o resultado e **antes** do `ack`, a mensagem é reentregue; o claim vê `status='succeeded'` e afeta 0 linhas, então o efeito não se repete (cenário 6 de [[Cenarios-de-Falha]]).

## 8. Cenários de falha cobertos (resumo)

| Cenário | Comportamento |
|---|---|
| Pod do worker morre durante a execução | Lease expira, reaper reenfileira com backoff; fencing impede dupla gravação |
| Pod da API reinicia | Nada se perde: estado está no SQL Server; API é stateless |
| RabbitMQ fora | API continua aceitando jobs no catálogo; dispatcher acumula e republica quando voltar |
| SQL Server fora | API devolve 503; workers em execução perdem heartbeat; ao voltar, reaper reconcilia. Ponto único de falha aceito `[INFERENCIA]` |
| Dois workers no mesmo job | Claim atômico + fencing por `attempt` |
| Cron dispara com execução anterior ativa | `idem_key` + `max_concurrency=1` do tipo |
| Rollout dos Deployments | Warm shutdown, `terminationGracePeriodSeconds`, checkpoints; job interrompido volta por lease |
| Timeout | `soft_time_limit` + lease; reaper marca falha |

## 9. Implantação no KOB (hipóteses)

| Deployment | Réplicas | Observações |
|---|---|---|
| `api` | N | Sem scheduler em processo |
| `worker` | N | Mesma imagem Python, comando diferente; `terminationGracePeriodSeconds` ajustado; HPA por profundidade de fila `[HIPOTESE]` |
| `dispatcher` | 2 (1 ativo via applock) | Ou CronJob de 1 min |
| `flower` | 1 | Exposição sob SSO: Não confirmada |
| `CronJob` | 1 por agenda | `Forbid`, `startingDeadlineSeconds`, `timeZone` |
| RabbitMQ | 3 nós (quorum) | Gerenciado ou operador: Não confirmada |

Variantes: com Redis (B2) troque RabbitMQ por Redis (AOF, `noeviction`) e mantenha o resto; com PostgreSQL apenas (B1), Procrastinate substitui dispatcher e broker (sem pause nativo); sem nada novo (C), o worker faz claim direto na tabela (o dispatcher vira o próprio `SELECT` com `READPAST`, [[Idempotencia]] 3.5). Árvore em [[Recomendacao-Arquitetural]]. Migração incremental: [[Plano-de-Migracao]].

## 10. Atualização pós-análise do código (2026-11-17): variante S0 faseada

Fatos de código: [[AVALIACAO_MIGRACAO_JOBS]] (dado interno; citações não reverificadas). Opção e T-SQL do claim: [[Opcao-Endurecer-Codigo-Atual]]. Decisão: [[Recomendacao-Arquitetural]] seção 8.

### 10.1 Princípio

Não trocar de ferramenta agora: **reaproveitar** o que o código já tem (tabela `jobs` com `owner_id` e `heartbeat_at`, `recover_interrupted`, checkpoint por conversa, trava única `(schedule_name, business_date)`, estados e rotas) e **fechar os gaps confirmados**. Tudo atrás de uma interface estreita `JobQueue` (`claim`, `ack`, `nack`; nome ilustrativo) para que o claim por SQL possa ser trocado por `task.delay(job_id)` (S1) sem tocar no pipeline, nas flags ou na API.

### 10.2 Diagrama de componentes (variante S0)

```mermaid
flowchart LR
    FE["Frontend"] -->|"HTTPS"| API["API FastAPI, N replicas<br/>so grava queued e flags"]
    API -->|"INSERT queued, UPDATE cancel_requested e pause_requested"| DB[("SQL Server<br/>jobs, job_conversations,<br/>scheduled_analysis_runs,<br/>rate_limiter")]
    SCH["Gatilho de agenda<br/>thread atual ou CronJob"] -->|"INSERT unico por schedule_name e business_date"| DB
    subgraph WK["Deployment worker, N replicas, mesma imagem"]
        CLAIM["JobQueue claim ack nack<br/>UPDATE com OUTPUT, UPDLOCK READPAST ROWLOCK"]
        RUN["Pipeline de analise<br/>4 pools de threads"]
        CKPT["signal.check nos checkpoints<br/>le cancel_requested e pause_requested"]
        RL["Cliente LLM com limitador global de RPM"]
        DRAIN["Handler de SIGTERM<br/>sinaliza, grava checkpoint, libera lease"]
        CLAIM --> RUN
        RUN --> CKPT
        RUN --> RL
        DRAIN -.-> CKPT
    end
    CLAIM -->|"claim com lease_until"| DB
    RUN -->|"heartbeat, progresso, checkpoint por conversa"| DB
    CKPT -->|"le flags com cache curto"| DB
    RL -->|"adquire permissoes do bucket"| DB
    RL --> LLM["Gateway LLM"]
    REAP["Reaper<br/>lease vencido volta a queued ou failed"] --> DB
    TR["Perfil transcribe opcional<br/>Whisper, pod 4-8 Gi, concorrencia 1"] -.-> DB
```

### 10.3 Responsabilidades e mudanças em relação ao código atual

| Componente | Faz | Hoje (código real) | Mudança em S0 |
|---|---|---|---|
| API | Valida, grava `queued`, grava flags `cancel_requested`/`pause_requested`, consulta estado | `BackgroundTasks.add_task(runner.run)` na mesma instância; cancel de job alheio só grava `cancelled` | API **não executa**; `cancel` checa `owner_id` e grava a flag quando há dono vivo |
| Claim com lease | Pega 1 job por transação, com `lease_until` renovado pelo heartbeat | Semáforo por processo; `owner_id` + `heartbeat_at` (30 s; obsoleto após 300 s) | `UPDATE ... OUTPUT` com `UPDLOCK, READPAST, ROWLOCK`; índice `(status, priority, created_at)`; fencing por `attempt` nas escritas |
| Flags de cancel/pause | Lidas pelo dono nos checkpoints | `_JobSignal` (dois `threading.Event`), só na instância dona | O `signal.check()` existente passa a ler a flag do banco (com cache de poucos segundos); latência = intervalo entre checkpoints ([[Cancelamento-e-Pausa-Cooperativos]]) |
| Timeout | `deadline_at` checado nos checkpoints; watchdog seta `cancel_requested` | Não encontrado | Novo |
| Limitador de RPM global | Bucket no SQL Server (linha única com `UPDLOCK, ROWLOCK`) ou lotes de permissões por worker, dentro do cliente LLM | `llm_max_requests_per_minute`=45, pacing adaptativo por processo | Novo; mantém o pacing adaptativo local sobre o limite global ([[Limite-Global-de-Taxa-LLM]]) |
| SIGTERM | Sinaliza pausa-por-shutdown, grava checkpoint, libera lease, sai; `terminationGracePeriodSeconds` maior | Grace 60 s, sem handler; recovery cobre, interrompendo o job em voo | Novo |
| Reaper | Lease vencido volta a `queued` ou `failed` por `max_attempts` | `recover_interrupted` só no startup | Periódico, além do startup |
| Agenda | Insere job com chave única; thread atual mantida ou CronJob | Thread `auto-analysis-scheduler`, polling 30 s, índice único | **Opcional**: CronJob é troca de gatilho, não endurecimento |
| Perfis de worker | `analysis` (leve, LLM-bound) e `transcribe` (Whisper) se o STT local permanecer | Whisper no mesmo processo; pod 4-8 Gi | Opcional; exige dividir o pipeline ([[Workers-com-Modelos-Locais]]) |
| Estado de progresso de transcrição | Estado no banco | `transcription_progress.py` com lock de módulo | Mover para o banco quando API e worker forem processos distintos |

### 10.4 Fluxo do cancelamento cross-instance e da drenagem

```mermaid
sequenceDiagram
    autonumber
    participant FE as Frontend
    participant API as API em qualquer replica
    participant DB as SQL Server
    participant WK as Worker dono do job
    participant K8S as Kubernetes
    FE->>API: POST cancel do job
    API->>DB: cancel_requested = 1, status = cancelling
    API-->>FE: 202 cancelando
    loop a cada checkpoint do pipeline
        WK->>DB: heartbeat e leitura das flags com cache curto
    end
    WK->>DB: ve cancel_requested, encerra executores, status = cancelled
    Note over WK,DB: se o dono morreu, o reaper conclui o cancelamento
    K8S->>WK: SIGTERM durante um rollout
    Note over WK: handler sinaliza pausa por shutdown
    WK->>DB: grava checkpoint, libera lease, status = queued
    Note over DB: outro worker faz claim e retoma por checkpoint
```

### 10.5 O que esta variante não cobre

Observabilidade rica (UI, histórico padronizado de tentativas), retry/DLQ genéricos e cron robusto fora do processo continuam sendo código próprio ou ficam para S1; polling carrega o SQL Server compartilhado (já há polling de 30 s); garantias continuam at-least-once com efeito único dependendo da idempotência por conversa ([[Garantias-de-Execucao]], [[Idempotencia]]); `READPAST` com RCSI ligado exige `READCOMMITTEDLOCK` e teste da combinação com `UPDLOCK` (não verificado). Os T-SQL e os nomes acima são **ilustrativos** `[INFERENCIA]` e precisam de teste de concorrência com SQL Server real.
