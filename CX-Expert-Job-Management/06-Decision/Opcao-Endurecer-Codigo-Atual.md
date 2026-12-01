---
title: Opção S0 - Endurecer o código atual (runner próprio)
type: decision
category: decision
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - s0
  - sql-server
  - fila-em-tabela
  - kubernetes
sources:
  - "Microsoft Learn - Table Hints (Transact-SQL), atualizado 2026-10-19 (acesso 2026-11-17): https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table"
  - "Microsoft Learn - OUTPUT clause (Transact-SQL), atualizado 2026-11-02 (acesso 2026-11-17): https://learn.microsoft.com/en-us/sql/t-sql/queries/output-clause-transact-sql"
  - "Microsoft Learn - SQL Server Service Broker, ms.date 2025-09-23 (acesso 2026-11-17): https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/sql-server-service-broker"
  - "Kubernetes - Pod Lifecycle (acesso 2026-11-17): https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/"
  - "Kubernetes - Deployments (acesso 2026-11-17): https://kubernetes.io/docs/concepts/workloads/controllers/deployment/"
  - "[[AVALIACAO_MIGRACAO_JOBS]] (dado interno, código real)"
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/pods/pod-lifecycle.md
  - https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/deployment.md
  - https://raw.githubusercontent.com/MicrosoftDocs/sql-docs/live/docs/t-sql/queries/hints-transact-sql-table.md
  - https://raw.githubusercontent.com/MicrosoftDocs/sql-docs/live/docs/t-sql/queries/output-clause-transact-sql.md
  - https://raw.githubusercontent.com/MicrosoftDocs/sql-docs/live/docs/database-engine/deprecated-database-engine-features-in-sql-server-2022.md
  - https://raw.githubusercontent.com/MicrosoftDocs/sql-docs/live/docs/database-engine/discontinued-database-engine-functionality-in-sql-server.md
---

# Opção S0 - Endurecer o código atual

Validação cruzada 2026-11-17: READPAST (incl. RCSI/READCOMMITTEDLOCK), UPDLOCK, OUTPUT (seção Queues, ordem não garantida), Recreate/RollingUpdate (25%/25%) e grace period padrão 30 s confirmados em fonte oficial; Service Broker não consta nas listas de deprecated/descontinuados (2017-2025); ordem `preStop`/SIGTERM e grace incluindo `preStop` seguem não comprovados nas páginas lidas; UPDLOCK+READPAST sob RCSI inconclusivo. Detalhes em [[Validacao-Cruzada]].

Contexto: [[AVALIACAO_MIGRACAO_JOBS]] mostrou que o CX Expert já tem tabela `jobs` (`owner_id`, `heartbeat_at`), recovery no startup, retomada por checkpoint e trava única de agendamento. O S0 é a opção "não trocar de ferramenta": manter o runner próprio e fechar os gaps. É o baseline contra o qual [[Shortlist]], [[Recomendacao-Arquitetural]] e [[Matriz-Ponderada]] devem ser lidos. Relação com a "S2" da avaliação (fila própria sobre SQL Server): o S0 é essencialmente a S2 aplicada de forma incremental, sem o desenho de módulo de fila separado. Ver [[Arquitetura-Proposta]].

## 1. Fatos verificados na documentação (SQL Server)

- **READPAST**: `[OFICIAL]` pula linhas bloqueadas por outras transações (locks de linha são pulados; locks de página não). A doc diz que é usado principalmente "para reduzir contenção ao implementar uma fila de trabalho em tabela SQL Server". Pode ser usado em `UPDATE`/`DELETE` e em `FROM`; em `UPDATE` só vale na leitura que identifica as linhas. Só funciona em transações `READ COMMITTED` ou `REPEATABLE READ`. `UPDATE`/`DELETE` com READPAST **podem bloquear** ao ler chaves estrangeiras, views indexadas ou ao modificar índices secundários.
- **READPAST x RCSI**: `[OFICIAL]` com `READ_COMMITTED_SNAPSHOT = ON` o hint **não pode** ser usado se o nível da sessão é `READ COMMITTED` ou se `READCOMMITTED` está no hint. Contorno oficial: remover `READCOMMITTED` e usar `READCOMMITTEDLOCK`. Portanto, com RCSI **desligado** (caso informado do banco compartilhado, `[DELL-NAO-CONFIRMADO]` quanto ao valor atual em cada ambiente) READPAST funciona direto; com RCSI ligado funciona com `READCOMMITTEDLOCK`. O risco para a S0 não é o RCSI em si, e sim lembrar do hint e testar.
- **UPDLOCK**: `[OFICIAL]` update locks mantidos até o fim da transação; quando presente, os hints `READCOMMITTED`/`READCOMMITTEDLOCK` são ignorados (cuidado ao combinar com READPAST sob RCSI: validar por teste; comportamento exato da combinação com RCSI ligado não verificado além do texto acima). Validação 2026-11-17: a doc de UPDLOCK diz textualmente que "the READCOMMITTED and READCOMMITTEDLOCK isolation level hints are ignored" quando UPDLOCK está presente; portanto o contorno `READCOMMITTEDLOCK` do READPAST pode não ter efeito junto com UPDLOCK. A doc não responde se `UPDLOCK, READPAST` é aceito com RCSI ligado e sessão em READ COMMITTED: **inconclusivo, testar em SQL Server real**. Combinado com `TABLOCK` vira lock exclusivo de tabela (evitar).
- **ROWLOCK**: `[OFICIAL]` pede locks de linha onde normalmente seriam de página/tabela. Não funciona com clustered columnstore (erro 651).
- **OUTPUT**: `[OFICIAL]` retorna as linhas afetadas de `UPDATE`/`DELETE`/`INSERT`/`MERGE`. A doc tem uma seção "Queues": `DELETE TOP(1) ... WITH (READPAST) OUTPUT DELETED.*`, e nota que "a ordem em que as linhas são processadas e retornadas não é garantida" (a ordem deve ser imposta por subquery/CTE com `ORDER BY`). `OUTPUT` sem `INTO` exige que a tabela alvo não tenha triggers habilitados para a ação. Atenção: o `OUTPUT` devolve linhas ao cliente mesmo que a instrução dê erro e faça rollback; não usar o resultado se houve erro.
- **Padrão de claim recomendado (esboço, `[INFERENCIA]` a partir das fontes acima; validar em teste de concorrência)**:

```sql
;WITH next_job AS (
  SELECT TOP (1) *
  FROM dbo.jobs WITH (UPDLOCK, READPAST, ROWLOCK)
  WHERE status = 'queued'
  ORDER BY priority DESC, created_at
)
UPDATE next_job
   SET status = 'running', owner_id = @worker, lease_until = DATEADD(second, @lease, SYSUTCDATETIME())
OUTPUT INSERTED.job_id, INSERTED.params;
```

  Um índice composto cobrindo `(status, priority, created_at)` é necessário para não varrer a tabela (`[INFERENCIA]`).
- **Service Broker**: `[OFICIAL]` a página lista "Applies to: SQL Server, Azure SQL Managed Instance"; **não** lista Azure SQL Database. Oferece filas nativas (`SEND`/`RECEIVE`, activation procedures, poison message handling). A página consultada não declara descontinuação. `[OFICIAL]` (verificado em 2026-11-17, fonte bruta MicrosoftDocs/sql-docs): "Service Broker" **não aparece** nas páginas oficiais de recursos deprecated do SQL Server 2017, 2019, 2022 e 2025 (todas ms.date 18/11/2025) nem na de funcionalidades descontinuadas; a página do Service Broker se aplica a "SQL Server, Azure SQL Managed Instance". Ou seja, não consta como deprecated nessas listas (ausência em lista não é garantia de roadmap). Limitação relevante: modelo de conversações/dialogs com curva de aprendizado e ecossistema Python praticamente inexistente `[INFERENCIA]`; para este caso (dezenas de jobs/dia, jobs longos) não traz ganho sobre tabela + READPAST.
- **Kubernetes** (`[OFICIAL]`, ver ressalva abaixo): término de Pod = deletion timestamp, `preStop` (se definido), SIGTERM ao processo principal, espera até `terminationGracePeriodSeconds` (padrão 30 s) e SIGKILL; o período de graça inclui o tempo do `preStop`. `Deployment` tem `Recreate` (derruba os Pods antigos antes de criar novos) e `RollingUpdate` (padrão, `maxSurge`/`maxUnavailable`). Verificação 2026-11-17 no fonte bruto (kubernetes/website): `Recreate` = "All existing Pods are killed before new ones are created"; `RollingUpdate` é o padrão, com `maxUnavailable` e `maxSurge` padrão 25% (confirmado). Pod lifecycle: SIGTERM ao processo principal de cada container, com grace period; expirado, KILL; padrão "30 seconds" (confirmado). **Pendente**: a página pod-lifecycle.md não descreve a ordem `preStop` -> SIGTERM nem diz que o grace period inclui o tempo do `preStop` (essas duas afirmações seguem `[INFERENCIA]`/conhecimento geral; a página só diz que o hook roda antes de o container entrar em `Terminated`; a referência de `terminationGracePeriodSeconds` está na página de Pods/API, não lida).

## 2. O que o S0 consiste em

| Item | Implementação | Estado hoje (código real) |
|---|---|---|
| Claim por lease | `UPDATE ... OUTPUT` com UPDLOCK/READPAST/ROWLOCK + `lease_until` renovado pelo heartbeat | Já há `owner_id` + `heartbeat_at` (30 s / stale 300 s); falta claim atômico e fila real |
| Cancel/pause multi-instância | colunas `cancel_requested` / `pause_requested`, lidas pelo dono nos `signal.check()` existentes | Só `threading.Event` em memória; cancel de job de outra instância só muda o banco |
| Timeout por job | `deadline_at` + checagem nos checkpoints + watchdog que seta `cancel_requested` | Inexistente |
| Drenagem em SIGTERM | handler seta flag de pausa-por-shutdown, grava checkpoint, libera lease, sai; `terminationGracePeriodSeconds` maior | Grace 60 s, sem handler; recovery cobre |
| API x worker separados | 2 Deployments (mesma imagem, comandos diferentes); API só grava `queued` | `BackgroundTasks` na mesma instância |
| Multi-réplica de worker | N pods consumindo via claim | 1 réplica/1 worker forçado |
| Limite global de concorrência | contagem de `running` no banco dentro do claim (ou tabela de slots) | Semáforo por processo |
| Prioridade | coluna `priority` + `ORDER BY` no claim | Inexistente |

## 3. O que o S0 resolve

- Cancel/pause cross-instance (por flag + polling), com latência = intervalo entre checkpoints (ver [[Cancelamento-e-Pausa-Cooperativos]]).
- Multi-réplica e limite global de **jobs** simultâneos, com poucas linhas de SQL e sem infraestrutura nova (sem broker, sem PostgreSQL), o que é decisivo se RabbitMQ/Temporal forem `[DELL-NAO-CONFIRMADO]` ([[Pendencias-Infraestrutura]]).
- Timeout, prioridade, rollout sem perda de trabalho (drenagem), separação de perfis de recurso ([[Workers-com-Modelos-Locais]]).
- Reuso máximo do que já existe: heartbeat, `recover_interrupted`, checkpoint por conversa, trava única `(schedule_name, business_date)`, estados e contrato da API.

## 4. O que o S0 NÃO resolve (ou resolve mal)

- **Limite global de RPM do LLM**: continua por processo; precisa de componente adicional ([[Limite-Global-de-Taxa-LLM]]).
- **Observabilidade e UI**: sem dashboard de filas, sem histórico de tentativas padronizado, sem métricas prontas (Flower, UI do Temporal/Hatchet). Tudo é código próprio sobre a tabela e Prometheus/logs.
- **Cron robusto**: a thread de agendamento em processo continua, mesmo que o disparo seja idempotente. Pode virar CronJob do Kubernetes, mas isso é troca de gatilho, não "endurecimento".
- **Pausa nativa de fila/worker**: só pausa cooperativa de execução (e pausa de fila por flag própria).
- **Retry/backoff/dead-letter genéricos**: precisam ser escritos (hoje há retry só de dia e de chamadas LLM).
- **Garantias formais**: lease + heartbeat dá at-least-once; efeito único continua dependendo de idempotência por conversa ([[Garantias-de-Execucao]], [[Idempotencia]]).
- **Polling no banco**: carga contínua no SQL Server compartilhado (já há polling de 30 s do scheduler); LISTEN/NOTIFY equivalente não existe (Service Broker seria o análogo, com custo alto).

## 5. Riscos de reinventar a roda

1. Bugs sutis de concorrência no claim (deadlock, starvation, claim duplicado) que brokers maduros já resolveram; exige teste de concorrência com SQL Server real.
2. Lease/fencing: worker "zumbi" que perde o lease mas continua escrevendo; precisa de `attempt`/token de fencing nas escritas.
3. Manutenção permanente por uma equipe pequena; conhecimento concentrado (bus factor). `[INFERENCIA]`
4. Crescimento de escopo: prioridade, retry, DLQ, agendamento, métricas, UI acabam recriando um Celery incompleto.
5. Contenção: `READPAST` pode bloquear em índices secundários/FKs (doc oficial), então desenhar a tabela de fila enxuta e com índice dedicado.
6. Dependência do isolamento do banco compartilhado (RCSI) e de DBA `[DELL-NAO-CONFIRMADO]`.

## 6. Quando o S0 basta e quando migrar

**S0 basta se** (hipóteses a validar com a Dell, `[HIPOTESE]`): volume de jobs baixo/moderado (jobs longos, poucos por dia), poucas réplicas (2 a 3 workers), um único tipo relevante de job, equipe aceita manter o runner, e a infraestrutura nova (broker/PostgreSQL/Temporal) é inviável ou lenta de aprovar.

**Migrar para Celery (S1) se**: surgirem vários tipos de tarefa curta, necessidade de filas por perfil com autoscaling por fila, retry/ETA/rate_limit prontos, ou dor real de manutenção do runner próprio. **Migrar para Temporal (S3) se**: workflows de longa duração com muitas etapas, signals/queries/pause nativos, timers duráveis e histórico auditável forem requisitos centrais, e a Dell puder operar o servidor. Ver [[Celery]], [[Temporal]], [[Comparativo-Task-Queues]].

## 7. Evolução S0 para S1 sem retrabalho

- Manter a **tabela de catálogo** (`jobs`) como fonte de verdade e o contrato da API; o claim por SQL é substituído por `task.delay()` com o `job_id` como argumento, o `lease`/`owner_id` vira metadado e o reaper continua útil (reconciliação).
- Flags `cancel_requested`/`pause_requested` e `signal.check()` permanecem: são o mecanismo cooperativo em qualquer ferramenta.
- Separação API/worker e `Deployments` por perfil já alinhados ao desenho do Celery com filas separadas.
- Idempotência por conversa e checkpoint não mudam.
- Descartável na evolução: apenas o módulo de claim e o laço de polling. Custo baixo se o claim ficar atrás de uma interface (`JobQueue.claim/ack/nack`) desde o início `[INFERENCIA]`.

## 8. Avaliação crítica

O S0 é provavelmente a opção de menor risco e menor custo **para o conjunto de gaps hoje confirmados** (multi-réplica, cancel cross-instance, timeout, prioridade, drenagem), e nada impede de fazê-lo antes de decidir S1/S3. O risco é a falsa economia: se o roadmap prevê mais tipos de job, UI operacional e retry sofisticado, o S0 vira dívida. Recomendação de método: implementar S0 atrás de uma interface estreita, medir (ver [[Plano-de-Benchmark]], [[Metricas]]) e só migrar com evidência de dor. Isso não substitui a decisão em [[Recomendacao-Arquitetural]]; é um insumo a ela. Ver também [[Recuperacao-de-Falhas]] e [[Matriz-Comparativa]].
