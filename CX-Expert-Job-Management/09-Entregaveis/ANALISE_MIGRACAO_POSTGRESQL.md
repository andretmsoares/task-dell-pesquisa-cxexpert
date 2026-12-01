---
title: Reanálise com migração SQL Server para PostgreSQL
type: decision
category: decision
status: partial
research_date: 2026-11-30
tags:
  - cx-expert
  - job-management
  - postgresql
  - migracao
  - reanalise
sources:
  - https://procrastinate.readthedocs.io/en/stable/
  - https://pypi.org/pypi/procrastinate/3.12.0/json
  - https://docs.dbos.dev/python/tutorials/queue-tutorial
  - https://docs.dbos.dev/architecture
  - https://docs.hatchet.run/v1/cron-runs
  - https://docs.hatchet.run/v1/pausing-workflows
  - https://docs.temporal.io/temporal-service/persistence
  - https://docs.temporal.io/self-hosted-guide/visibility/postgresql
  - https://docs.temporal.io/encyclopedia/workflow/workflow-pause
  - https://github.com/janbjorge/PgQueuer
  - https://github.com/citusdata/pg_cron
  - https://www.postgresql.org/docs/current/sql-notify.html
---

# Reanálise: o backend vai migrar de SQL Server para PostgreSQL

Premissa nova: o banco do CX Expert passa a ser **PostgreSQL**. Esta nota refaz a escolha da ferramenta de jobs sob essa premissa. Base anterior: [[RESUMO_PARA_SLIDES]], [[Matriz-Ponderada]], [[Criterios-de-Decisao]], [[Recomendacao-Arquitetural]], [[Opcao-Endurecer-Codigo-Atual]]. Pesquisa web refeita em 2026-11-30.

> [!warning] Limites
> - Notas 1 a 5 são **julgamento** `[INFERENCIA]`, não medição. Diferença menor que ~0,3 é empate técnico.
> - Nada foi executado nem testado na Dell. Versão do PostgreSQL, quem o opera (DBA ou serviço gerenciado), extensões permitidas e se um schema ou banco extra é aprovado: tudo `[DELL-NAO-CONFIRMADO]`.
> - A premissa de que o PostgreSQL novo será um **cluster operado pela Dell**, onde se pode criar um schema (ou banco) dedicado a jobs, é minha. Se for só uma instância fechada do app, as notas de V caem para as ferramentas que precisam de schema próprio.

## 1. Resposta curta

1. **A restrição que dominava a pesquisa some.** Antes, nenhuma ferramenta usava SQL Server, então quase todas pediam um banco novo. Com PostgreSQL, a maior parte das candidatas passa a usar o **mesmo banco do app**, sem serviço de estado novo.
2. **O top 5 muda.** Sobem as ferramentas que vivem dentro do PostgreSQL: **Procrastinate**, **DBOS Transact** e **PgQueuer**, além do próprio **S0**, agora sobre `FOR UPDATE SKIP LOCKED`. **Hatchet** e **Temporal** melhoram, mas continuam exigindo serviços novos. **Celery + RabbitMQ** não muda, porque o PostgreSQL não é broker suportado.
3. **S0 continua em primeiro no cenário A** (3,91), mas a vantagem sobre Procrastinate e DBOS cai de ~0,6 para ~0,26: empate técnico.
4. **No cenário B há seis opções dentro de 0,16** (3,46 a 3,62). A matriz não separa.
5. **Maior risco de sequência:** não construir o claim por lease em T-SQL (`UPDLOCK, READPAST, OUTPUT`) para depois reescrever. Escrever o claim já no dialeto PostgreSQL ou esperar a troca do banco (seção 6).

## 2. O que o PostgreSQL muda

| Antes (SQL Server) | Agora (PostgreSQL) | Fonte |
|---|---|---|
| Nenhuma ferramenta suportava o banco; todas pediam banco ou broker novo | Procrastinate, PgQueuer, DBOS, Hatchet, Temporal, Prefect e Airflow usam PostgreSQL | docs de cada uma (seção 4) |
| Claim com `UPDLOCK, READPAST` exigia RCSI ligado ou `READCOMMITTEDLOCK` | `FOR UPDATE SKIP LOCKED` é o recurso documentado para tabela estilo fila com vários consumidores; o risco do RCSI deixa de existir | `[OFICIAL]` postgresql.org, sql-select |
| Procrastinate precisava de segundo banco e de **outbox** para espelhar o status no SQL Server | Job e dado de negócio podem ser gravados **na mesma transação**; o outbox some | Procrastinate e PgQueuer: "transactional enqueue" `[OFICIAL]` (PgQueuer README); Procrastinate `[INFERENCIA]` por ser PostgreSQL |
| Celery e Temporal: PostgreSQL era "banco novo" | Celery: continua precisando de broker. Temporal: usa o PostgreSQL, mas **dois bancos** e quatro serviços | `[OFICIAL]` docs.temporal.io |
| Cron só por CronJob do K8s (não testado no pipeline) ou thread da API | Opção extra: `pg_cron` agenda dentro do banco (inserir o disparo na tabela de jobs) | `[OFICIAL]` pg_cron README |
| Exclusão mútua por índice único em SQL Server | Índice único parcial e advisory locks nativos | `[OFICIAL]` postgresql.org, explicit-locking |

Limitações do PostgreSQL que continuam valendo:
- `SKIP LOCKED` dá "visão inconsistente dos dados" e só serve para tabela de fila, não para uso geral `[OFICIAL]`.
- `NOTIFY` só entrega após o commit, tem fila finita e **falha o commit se a fila encher** `[OFICIAL]`. Quem usa `LISTEN/NOTIFY` (Procrastinate, PgQueuer) precisa ter polling de reserva.
- Fila em tabela gera linhas mortas e exige autovacuum bem ajustado `[COMUNIDADE]` (Percona e a documentação do PgQue; não medido aqui).
- Advisory locks de sessão e `LISTEN` com PgBouncer em modo transaction costumam quebrar `[COMUNIDADE]`. A documentação do PostgreSQL não trata disso. **Verificar se o app usa pooler** antes de escolher uma ferramenta que dependa deles.

## 3. Critérios: o que mudou

Mesmos nove critérios e pesos de [[Criterios-de-Decisao]]. Muda a leitura de dois:

- **S (era "encaixe com SQL Server", agora "encaixe com PostgreSQL")**: 5 = usa o PostgreSQL do app sem componente novo; 4 = usa o PostgreSQL mas com banco ou schema dedicado ou serviço próprio; 3 = não usa o PostgreSQL como armazenamento de jobs (precisa de broker), mas se integra; 1 a 2 = conflito.
- **V (viabilidade Dell)**: mantidos os ajustes de [[Matriz-Ponderada]] seção 7.9 para o que não mudou (Celery V=2 em A, 3 em B; Temporal 2 em ambos). Procrastinate, PgQueuer e DBOS recebem V=4: sem serviço novo, mas com tabelas e schema novos, que dependem do DBA, e um Deployment de worker.

Pesos inalterados. Cenário A: V20 R20 F15 O12 S8 M8 B6 T7 C4. Cenário B: V8 R25 F20 O10 S5 M8 B8 T12 C4.

## 4. Ferramentas sob PostgreSQL (fatos verificados em 2026-11-30)

### 4.1 Procrastinate (v3.12.0, 2026-11-19, MIT, Python ≥3.11, PostgreSQL ≥13, psycopg 3)

| Requisito | Status | Observação |
|---|---|---|
| Cron com timezone | Nativo | `App.periodic()`, 5 ou 6 campos, timezone via `tzinfo`, padrão UTC. **Quem agenda são os workers**: sem worker rodando, não agenda |
| Prioridade | Nativo | Inteiro, maior = mais prioritário; fila muito ocupada pode atrasar os de baixa prioridade (não há aging) |
| Cancelar | Parcial | Pendente: `cancel_job_by_id`. Em execução: `abort=True`, cooperativo; tarefa sync precisa consultar `should_abort()` |
| Lock e queueing lock | Nativo | `lock` impede execução simultânea na mesma chave; `queueing_lock` impede enfileirar duplicado (`AlreadyEnqueued`) |
| Retry | Nativo | `RetryStrategy` com espera linear ou exponencial |
| Concorrência | Parcial | Só por worker (`--concurrency`). **Sem limite global nem por tipo de tarefa**; contorna-se com filas dedicadas e réplicas fixas |
| Pause de fila | Não encontrado | Só por truque com job sentinela em um lock |
| Timeout de job | Não encontrado nas páginas lidas | Referência de API não lida |
| Shutdown | Só gracioso | Não há kill forçado; job preso é tratado por "retry stalled jobs" |
| FastAPI | Parcial | "Fácil com ASGI", sem página própria; sync e async existem |

### 4.2 DBOS Transact, Python (v3.7.0, 2026-11-24, MIT, Python ≥3.10, "Production/Stable")

- Biblioteca, **sem servidor de orquestração**: "no separate orchestration server and no infrastructure required besides Postgres" `[OFICIAL]`. Estado num "system database" do PostgreSQL (pode ser o mesmo servidor).
- Filas: `worker_concurrency`, `global_concurrency`, **rate limit global entre processos** (`limiter`), prioridade (menor número = mais prioritário), partições, deduplicação, timeout, enfileirar com atraso.
- Cron com timezone IANA (`cron_timezone`), execução **exatamente uma vez por disparo**, `backfill` de disparos perdidos, pause e resume **do agendamento**.
- Cancelar execução: **cooperativo**, "no início do próximo passo". Passo síncrono roda até o fim. `resume` e `fork` existem.
- **Pausar workflow em execução: não há API no pacote aberto**; a pausa aparece como recurso do painel Conductor `[a verificar]`.
- **Recuperação após queda:** em nó único é automática no startup; em cluster exige "Conductor ou manualmente" (procedimento em `/production/workflow-recovery`, **não lido**). Conductor está no pacote `dbos[enterprise]`; licença e preço **não verificados**.
- Exige workflow **determinístico** e passos idempotentes. Garantia: passo executado "pelo menos uma vez", nunca reexecutado depois de concluído.
- Versão mínima do PostgreSQL: não encontrada.

### 4.3 Hatchet (SDK Python 1.46.0, MIT; engine ainda numerado 0.10x; PostgreSQL obrigatório, RabbitMQ opcional)

- Concorrência por chave (CEL), 5 estratégias (`GROUP_ROUND_ROBIN`, `CANCEL_IN_PROGRESS`...), **rate limits dinâmico e estático**, retries com backoff, timeouts (agendamento e execução), cancelamento cooperativo.
- **Pause de workflow existe** (para de iniciar novas execuções; cron e agendados podem ficar em `QUEUE` ou `DROP`). Isso resolve o item "não verificado" da rodada anterior. Pausa de execução em curso, de fila ou de worker: não confirmada.
- Prioridade: só 1, 2 ou 3, e **só dentro do mesmo workflow**.
- **Cron: "Cron schedules are UTC"**, sem timezone. Para o job das 08:00 America/Chicago isso exige disparo calculado pela aplicação por causa do horário de verão.
- Ainda é um serviço (engine) a mais. Versão mínima do PostgreSQL: não encontrada. Exemplo FastAPI: não encontrado.

### 4.4 Temporal (SDK `temporalio` 1.37.0, MIT; server ≥1.30 para Workflow Pause)

- PostgreSQL testado nas versões 13 a 16 (persistência); visibilidade avançada em PostgreSQL ≥12 `[OFICIAL]`.
- **Dois bancos** no script de referência (`temporal` e `temporal_visibility`), no mesmo endpoint. Que possam dividir o servidor com o banco do app **não está documentado**.
- Quatro serviços (frontend, history, matching, worker). Recomendação oficial de Elasticsearch ou OpenSearch para visibilidade em produção de alto volume; no PostgreSQL os índices de visibilidade podem inchar.
- **Workflow Pause ainda "Pre-release"**, exige flag `frontend.WorkflowPauseEnabled`.

### 4.5 PgQueuer (v2.2.0, MIT, Python ≥3.11, PostgreSQL ≥14)

`SKIP LOCKED`, limite de concorrência **por entrypoint**, `LISTEN/NOTIFY` com polling de reserva, cron e `execute_after`, enfileirar na mesma transação, retries com backoff, métricas Prometheus e dashboard. **Prioridade só parcialmente confirmada; cancelar, timeout e timezone do cron não verificados.** Comunidade menor que a do Procrastinate.

### 4.6 O que continua igual

- **Celery + RabbitMQ ou Redis:** PostgreSQL não é broker suportado. O transporte SQLAlchemy do kombu é descrito como experimental, sem mantenedor dedicado, sem eventos e propenso a execução duplicada com mais de poucos workers `[OFICIAL, docs 3.1 do Celery; ausente da tabela atual]`. Continua precisando de RabbitMQ ou Redis. O PostgreSQL só entra como catálogo (e como result backend, que a doc lista).
- **Dramatiq, RQ, Argo, K8s Jobs + Kueue:** sem mudança (não dependiam do banco).
- **Prefect e Airflow:** o conflito com SQL Server some, mas continuam pesados e voltados a pipelines de dados. Sobem um pouco e continuam no fim.
- **pgmq:** fila SQL (extensão ou só SQL), com visibility timeout e sem backoff configurável. É primitiva, não resolve cron, prioridade nem limites. Não pontuada.
- **pg_cron:** agendador **dentro do banco**, não executa Python. Serve para inserir o disparo na tabela de jobs, no lugar do CronJob. Instala em um único banco do cluster, exige `shared_preload_libraries` e reinício, fuso padrão GMT (há `cron.timezone`), suportado por Azure, RDS e Google Cloud. Depende de o PostgreSQL da Dell ser gerenciado e permitir a extensão `[DELL-NAO-CONFIRMADO]`.

## 5. Matriz ponderada (PostgreSQL)

Critérios na ordem V R F O S M B T C. Contas feitas por script e conferidas com a soma manual. As linhas de Celery batem com [[Matriz-Ponderada]] seção 7.9.

| Alternativa | V | R | F | O | S | M | B | T | C | **A** | **B** |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **S0 sobre PostgreSQL** (endurecer o código atual) | 5 | 4 | 3 | 4 | 5 | 4 | 2 | 2 | 5 | **3,91** | **3,57** |
| **Procrastinate** | 4 | 3 | 4 | 4 | 5 | 3 | 2 | 3 | 5 | **3,65** | **3,48** |
| **DBOS Transact** | 4 | 4 | 3 | 4 | 5 | 2 | 3 | 3 | 4 | **3,64** | **3,49** |
| **Hatchet** | 3 | 4 | 4 | 3 | 4 | 3 | 4 | 3 | 4 | **3,53** | **3,62** |
| **PgQueuer** | 4 | 3 | 3 | 4 | 5 | 3 | 3 | 2 | 5 | **3,49** | **3,24** |
| **Temporal** | 2 | 4 | 5 | 1 | 4 | 1 | 4 | 5 | 3 | **3,18** | **3,58** |
| Celery + RabbitMQ (V=2 em A, 3 em B) | 2 | 3 | 4 | 2 | 3 | 3 | 4 | 5 | 4 | 3,07 | 3,46 |
| Prefect | 2 | 3 | 3 | 3 | 4 | 3 | 4 | 4 | 3 | 3,01 | 3,17 |
| Celery + Redis (V=2 em A, 3 em B) | 2 | 3 | 3 | 3 | 3 | 3 | 4 | 5 | 3 | 3,00 | 3,32 |
| Airflow | 2 | 2 | 4 | 1 | 4 | 2 | 4 | 5 | 4 | 2,75 | 3,00 |

### 5.1 Notas que mudaram em relação à matriz anterior, e por quê

| Alternativa | Critério | Antes | Agora | Motivo |
|---|---|---|---|---|
| Procrastinate | S | 2 | 5 | Usa o PostgreSQL do app; sem segundo banco nem outbox |
| Procrastinate | V | 2 | 4 | Não há banco novo, só schema e worker |
| Procrastinate | R | 4 | **3** | As páginas lidas mostram que **não há limite global nem por tipo, pause, nem timeout**. A nota 4 da rodada 1 era otimista |
| Procrastinate | F, O | 3, 3 | 4, 4 | Enfileiramento transacional, locks no banco, sem broker `[INFERENCIA]` |
| DBOS Transact | (nova) | n/a | ver tabela | Não existia na pesquisa |
| PgQueuer | (nova) | n/a | ver tabela | Não existia na pesquisa |
| Hatchet | S | 2 | 4 | PostgreSQL passa a ser o do app (ainda com schema e engine dedicados) |
| Hatchet | R | 4 | 4 | Pause e timeouts agora **verificados**; cron só UTC e prioridade limitada seguram a nota |
| Hatchet | T | 2 | 3 | SDK 1.46 e MIT; a numeração do engine em 0.x segue sem explicação, por isso só +1 |
| Temporal | S | 2 | 4 | PostgreSQL suportado, mas em **dois bancos** e com risco de inchaço na visibilidade |
| Temporal | V | 1 (A) | 2 | Banco existente, mas continua com quatro serviços |
| Prefect, Airflow | S | 2, 1 | 4, 4 | PostgreSQL suportado; R e O não mudam |
| S0 | (todas) | | iguais | Claim em PostgreSQL é mais simples, mas a nota de M já assumia mudança de banco como risco menor. Mantida por prudência |

### 5.2 Sensibilidade

Top 6 de cada variante (pesos normalizados para soma 100).

| Variante | Pesos (V R F O S M B T C) | Top |
|---|---|---|
| A base | 20 20 15 12 8 8 6 7 4 | S0 3,91; Procrastinate 3,65; DBOS 3,64; Hatchet 3,53; PgQueuer 3,49; Temporal 3,18 |
| A, pesos iguais | 11 em cada | S0 3,78; Procrastinate 3,67; DBOS = Hatchet = PgQueuer 3,56; Celery + RabbitMQ 3,33 |
| A, requisitos e confiabilidade dominantes | 8 30 25 8 4 6 6 9 4 | **Temporal 3,72**; Hatchet 3,69; S0 3,61; DBOS 3,52; Procrastinate 3,51 |
| A, maturidade alta | 10 15 15 10 5 8 7 20 10 | Procrastinate 3,58; S0 3,56; Hatchet = Celery + RabbitMQ 3,52; Temporal 3,51 |
| B base | 8 25 20 10 5 8 8 12 4 | **Hatchet 3,62**; Temporal 3,58; S0 3,57; DBOS 3,49; Procrastinate 3,48; Celery + RabbitMQ 3,46 |
| B, simplicidade operacional alta | 8 18 15 25 5 8 6 11 4 | S0 3,68; Procrastinate 3,60; DBOS 3,57; Hatchet 3,48; PgQueuer 3,40 |
| B, requisitos e confiabilidade dominantes | 5 30 25 8 4 6 8 10 4 | **Temporal 3,79**; Hatchet 3,71; S0 3,52; DBOS = Celery + RabbitMQ 3,49 |

Testes de nota pessimista ou otimista, em A / B:

| Teste | A | B |
|---|---|---|
| Hatchet com R=3 e T=2 (cron UTC pesa e a numeração 0.x preocupa) | 3,26 | 3,25 |
| DBOS com F=2 e R=3 (recuperação em cluster só com Conductor pago) | 3,29 | 3,04 |
| DBOS com F=4 (recuperação manual aceitável) | 3,79 | 3,69 |
| Procrastinate com R=4 (depois de construir pause, timeout e limite global) | 3,85 | 3,73 |
| S0 pessimista (R=3, O=3, M=3) | 3,51 | 3,14 |
| Temporal com R=5 (pause provado em PoC) | 3,38 | 3,83 |

Leituras:
1. **S0 lidera em A em todas as variantes**, exceto quando requisitos e confiabilidade dominam. Isso continua sendo efeito de "não adicionar componente", como na análise anterior.
2. **Procrastinate e DBOS são os dois que mais sobem**, e dependem de coisas que a pesquisa não fechou: Procrastinate precisa de limite global, pause e timeout construídos por cima (com isso chega a 3,85 em A); DBOS depende de como a recuperação em cluster funciona sem Conductor.
3. **Em B não há vencedor.** Hatchet, Temporal, S0, DBOS, Procrastinate e Celery + RabbitMQ ficam entre 3,46 e 3,62. A escolha em B depende de requisitos (pause de execução, workflows multi-etapa), não da nota.
4. **Celery sai do pelotão da frente.** Em A cai para a sétima posição, porque o PostgreSQL deu a seus concorrentes o que o RabbitMQ dava (fila durável sem serviço extra).

## 6. Top 5 para o cenário PostgreSQL

| # | Combinação | Nota A / B | Papel |
|---|---|---|---|
| 1 | **S0 sobre PostgreSQL**: claim por `FOR UPDATE SKIP LOCKED` com lease e heartbeat, `pg_cron` ou CronJob, pause e cancel por flag | 3,91 / 3,57 | Fase 1 continua recomendada |
| 2 | **Procrastinate** (+ camada própria de pause, timeout e limite global) | 3,65 / 3,48 | **Substitui o claim próprio do S0**: reaproveita fila, locks, cron, prioridade, retry e abort cooperativo prontos |
| 3 | **DBOS Transact** | 3,64 / 3,49 | Se workflows multi-etapa e rate limit global do LLM forem centrais |
| 4 | **Hatchet** | 3,53 / 3,62 | Se aceitarem um engine a mais; cron UTC é ponto de atenção |
| 5 | **Temporal** (PostgreSQL) | 3,18 / 3,58 | Só se workflows longos e pause nativo se tornarem requisito; pause ainda em pré-lançamento |

Fora do top 5: **PgQueuer** (3,49 / 3,24) fica abaixo do Procrastinate por ter menos verificado e comunidade menor; vale como alternativa se o limite por entrypoint pesar. **Celery + RabbitMQ** (3,07 / 3,46) só faz sentido se a Dell já operar RabbitMQ.

### Como cada um atende ao requisito mais delicado

| Requisito | S0-PG | Procrastinate | DBOS | Hatchet | Temporal |
|---|---|---|---|---|---|
| Pause do agendado e do job (decisão em [[Decisao-Definicao-de-Pause]]) | Flag no catálogo, já existe | A construir (flag + sentinela) | Pause do agendamento sim; da execução só no Conductor | Pause de workflow sim; execução em curso não confirmada | Pre-release |
| Limite global de RPM do LLM | Contador no banco (a construir) | A construir | **Nativo** (`limiter`, global) | **Nativo** (rate limit) | A construir |
| Limite global e por tipo de job | Contagem sob lock | Só por worker; filas dedicadas | Nativo (global e por fila) | Nativo (por chave) | Task queues |
| Cron às 08:00 America/Chicago | CronJob com `timeZone` ou `pg_cron` com `cron.timezone` | `tzinfo` | `cron_timezone` | **Só UTC** | Schedules com timezone |
| Cancelar em execução | Cooperativo (já existe) | Cooperativo | Cooperativo, no próximo passo | Cooperativo | Cooperativo (heartbeat) |
| Job agendado à frente do manual, sem preempção | Ordem no claim | Prioridade, mas sem aging | Prioridade (FIFO no mesmo nível) | Prioridade só no mesmo workflow | Depende do desenho |

## 7. Recomendação revisada

1. **Mantém o caminho faseado**, agora sobre PostgreSQL. A fase 1 continua sendo tirar o runner da API, com claim atômico, lease, flags de pause e cancel, timeout, prioridade com aging e limite global do LLM.
2. **Antes de escrever o claim próprio, prototipar o Procrastinate** (PoC pequena de uma a duas semanas, no banco de homologação já em PostgreSQL). Se ele cobrir fila, locks, cron, prioridade, retry e abort cooperativo, o código próprio fica reduzido a **pause, timeout, limite global e aging**. Se faltar, o S0 segue como estava. A interface `JobQueue.claim/ack/nack` continua valendo, e a escolha entre as duas vira detalhe de implementação atrás dela.
3. **Sequência com a migração de banco.** O código atual usa SQLAlchemy 2.0.36 com pyodbc (`AVALIACAO_MIGRACAO_JOBS`). Quando o driver trocar, o SQL específico de SQL Server (`UPDLOCK`, `READPAST`, `OUTPUT`, `SYSUTCDATETIME`, `DATEADD`) será reescrito de qualquer forma. Recomendo:
   - **não** investir em um claim em T-SQL;
   - tratar a fase 1 como parte ou **logo depois** da migração para PostgreSQL;
   - se precisar vir antes, escrever o claim por SQLAlchemy `with_for_update(skip_locked=True)` e testar nos dois bancos `[HIPOTESE: a compilação do SKIP LOCKED no dialeto mssql não foi verificada]`.
4. **Gatilhos de evolução:**
   - Rate limit global do LLM e passos duráveis virarem requisito central: **DBOS**.
   - Aceitarem um serviço a mais para ter UI, concorrência por chave e rate limit prontos: **Hatchet** (resolver o cron em UTC).
   - Análises multi-etapa longas que precisam retomar do ponto de falha, ou pause nativo: **Temporal**.
5. **Remover do plano** o outbox para o SQL Server, o Plano B "Procrastinate com segundo banco" e o risco de RCSI.

## 8. O que mudou nas pendências

Novas perguntas para o time e para a Dell (acrescentar a [[Pendencias-Infraestrutura]]):

1. **Quando** a migração para PostgreSQL acontece e em que ordem em relação a esta entrega?
2. **Quem opera** o PostgreSQL: DBA Dell ou serviço gerenciado? Qual versão?
3. É permitido **schema ou banco dedicado a jobs** no mesmo cluster? Extensões (`pg_cron`, `pgmq`) são permitidas?
4. O app usa **PgBouncer ou outro pooler em modo transaction**? (afeta `LISTEN/NOTIFY` e advisory locks)
5. Quanto de **carga adicional** o DBA tolera: polling da fila, autovacuum nas tabelas de jobs?
6. O volume real de jobs e a duração do job de fim do dia (pendência antiga, ainda aberta).

Verificações técnicas que ficaram em aberto nesta rodada:
- Procrastinate: timeout de job e referência de API (não lidos).
- DBOS: procedimento de recuperação em cluster sem Conductor, licença e preço do Conductor, versão mínima do PostgreSQL.
- Hatchet: versão mínima do PostgreSQL, pausa de execução em curso, explicação da numeração 0.x do engine.
- Temporal: se o servidor PostgreSQL pode ser compartilhado com o banco do app; versão atual do server.
- PgQueuer: cancelamento, timeout, timezone do cron e prioridade.
- Nenhuma PoC foi executada. [[Plano-de-Benchmark]] continua válido e ganha um caso: Procrastinate com 3 réplicas, cron sem duplicar, matar o pod durante a análise.
