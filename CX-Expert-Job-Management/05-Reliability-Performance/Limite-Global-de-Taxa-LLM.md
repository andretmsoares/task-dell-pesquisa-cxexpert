---
title: Limite Global de Taxa do LLM (RPM)
type: research
category: reliability
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - rate-limit
  - llm
  - token-bucket
sources:
  - "Celery - Tasks (rate_limit), acesso 2026-11-17: https://docs.celeryq.dev/en/stable/userguide/tasks.html"
  - "Temporal Python SDK - Worker, acesso 2026-11-17: https://python.temporal.io/temporalio.worker.Worker.html"
  - "Hatchet - Rate Limits, acesso 2026-11-17: https://docs.hatchet.run/home/rate-limits"
  - "Dramatiq - Cookbook (rate limiters), acesso 2026-11-17: https://dramatiq.io/cookbook.html"
  - "Argo Workflows - Synchronization, acesso 2026-11-17: https://argo-workflows.readthedocs.io/en/latest/synchronization/"
  - "Kueue - Overview, acesso 2026-11-17: https://kueue.sigs.k8s.io/docs/overview/"
  - "Microsoft Learn - Table Hints, acesso 2026-11-17: https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table"
  - "[[AVALIACAO_MIGRACAO_JOBS]] (dado interno)"
  - https://raw.githubusercontent.com/temporalio/sdk-python/main/temporalio/worker/_worker.py
  - https://docs.hatchet.run/home/rate-limits
  - https://raw.githubusercontent.com/Bogdanp/dramatiq/master/dramatiq/rate_limits/__init__.py
  - https://raw.githubusercontent.com/Bogdanp/dramatiq/master/docs/source/reference.rst
---

# Limite Global de Taxa do LLM

Validação cruzada 2026-11-17: `max_activities_per_second` (por worker, não faz poll se excederia) e `max_task_queue_activities_per_second` (server-side, só vale no poll; workers com valores diferentes "thrash" com o último poller vencendo) confirmados no código do SDK Python; Hatchet: rate limit estático/dinâmico global por chave confirmado; Dramatiq: Concurrent/Bucket/Window pertencem ao core (`dramatiq.rate_limits`), backends Redis/Memcached. Detalhes em [[Validacao-Cruzada]].

## 1. Problema

Hoje `llm_max_requests_per_minute` = 45 com pacing adaptativo **por processo** (`config.py:165,171`, `llm_client.py`), e o semáforo de 1 job também é por processo. Com N réplicas/workers a taxa agregada vira até N x 45 e o gateway devolve 429 (risco "Alto" em [[AVALIACAO_MIGRACAO_JOBS]] §9). Além disso o pipeline usa até 100 threads de LLM por job: o limite precisa ser por **chamada**, não por job. Relacionados: [[Opcao-Endurecer-Codigo-Atual]], [[Retry-e-Backoff]], [[Workers-com-Modelos-Locais]].

Nota: não está confirmado se o limite de 45 RPM é da cota do provedor, do gateway Dell ou autoimposto `[DELL-NAO-CONFIRMADO]`. Também podem existir limites de TPM (tokens/min), que um limitador só de requests não cobre `[HIPOTESE]`.

## 2. O que cada ferramenta oferece

| Ferramenta | Classificação | Evidência / observação |
|---|---|---|
| Celery `rate_limit` | **Não suportado como global** | `[OFICIAL]` "this is a per worker instance rate limit, and not a global rate limit". Para global, a doc manda restringir a tarefa a uma fila (um worker dedicado). Tarefas limitadas ocupam slots de prefetch enquanto esperam, então devem ir para workers dedicados. Vale por tarefa, não por chamada LLM dentro da tarefa. |
| Temporal `max_activities_per_second` | **Configurável (por worker)** | `[OFICIAL]` doc do Python SDK: "Limits the number of activities per second that this worker will process". |
| Temporal `max_task_queue_activities_per_second` | **Configurável (global por task queue)** | `[OFICIAL]` "maximum number of activities per second the task queue will dispatch, controlled server-side". Limita despacho de Activities, não requests HTTP dentro de uma Activity; se cada Activity = 1 chamada LLM, serve. Validação 2026-11-17 (docstring do SDK Python): "Note that this only takes effect upon an activity poll request" e "If multiple workers on the same queue have different values set, they will thrash with the last poller winning" (configurar o mesmo valor em todos os workers, ou em apenas um). Precisão numérica do limite (estrita ou aproximada) segue não documentada na fonte lida; a unidade é por segundo, sem janela por minuto. |
| Hatchet rate limits | **Nativo (global por chave)** | `[OFICIAL]` chaves estáticas ou dinâmicas (CEL), `units`, `limit`, `duration` (SECOND/MINUTE/HOUR); execuções acima do limite são reenfileiradas; limites contados "across all workflow runs". Validação 2026-11-17: a página afirma que "Dynamic keys are a shared resource ... the same rendered cel on multiple tasks will be treated as one global rate limit"; limites estáticos (antes "Global Rate Limits") "can be consumed by any task run across all workflow runs"; excedeu = task run reenfileirada. Escopo global por chave **confirmado** `[OFICIAL]`; a página não detalha o mecanismo entre processos de worker (server-side por dedução). Granularidade é por task run. |
| Dramatiq | **Configurável** | `[OFICIAL]` `RateLimiter`s com backend Redis; o exemplo da cookbook usa `ConcurrentRateLimiter` (mutex distribuído). Validação 2026-11-17: `ConcurrentRateLimiter`, `BucketRateLimiter` e `WindowRateLimiter` (além de `Barrier`) são exportados por `dramatiq.rate_limits` no core, com backends `RedisBackend`/`MemcachedBackend`/`StubBackend` (reference.rst e `__init__.py`); `[OFICIAL]`. Falha de aquisição vira retry com backoff do middleware `Retries`. |
| Taskiq | **Implementação adicional** | Middlewares permitem implementar; limitador pronto não verificado. |
| Procrastinate | **Parcial** | Concorrência por worker e filas/locks (`lock`/`queueing_lock`) em PostgreSQL; limite de taxa temporal nativo não verificado. |
| Argo semaphores | **Nativo, mas de concorrência** | `[OFICIAL]` semáforo em ConfigMap (escopo de namespace/controller) ou em banco (multi-controller). Limita workflows/templates concorrentes, **não RPM**. |
| Kueue | **Não aplicável** | `[OFICIAL]` gerencia quotas de recursos e admissão de Jobs no cluster; nada indica rate limit de API externa. |
| S0 (runner próprio) | **Implementação adicional** | ver abaixo. |

Conclusão da tabela: apenas **Hatchet** traz limite global por janela pronto; **Temporal** traz teto de dispatch por task queue; **Celery** e o resto exigem limitador externo.

## 3. Padrões de implementação (independentes da ferramenta)

### 3.1 Token bucket / GCRA em Redis com Lua
- `[INFERENCIA]` (padrão conhecido; fonte oficial do Redis não consultada nesta pesquisa, "não verificado"): script Lua atômico mantém `tokens` e `last_refill` por chave; o cliente chama `EVALSHA` antes de cada chamada LLM e dorme o tempo devolvido. Atomicidade vem de o Redis executar o script sem intercalação.
- Prós: baixa latência, adequado para 100 threads. Contras: exige Redis (hoje `[DELL-NAO-CONFIRMADO]`), failover/perda de estado do Redis reinicia o bucket (aceitável: pior caso é rajada).

### 3.2 Tabela no SQL Server com UPDLOCK
- Tabela `rate_limiter(key, tokens, refill_per_sec, capacity, updated_at)`. A aquisição é um `UPDATE ... WITH (UPDLOCK, ROWLOCK)` curto que calcula o refill por `DATEDIFF` e debita tokens, retornando via `OUTPUT` quanto esperar. `[OFICIAL]` apenas nos hints (UPDLOCK segura update lock até o fim da transação; ROWLOCK força lock de linha); o desenho do bucket é `[INFERENCIA]`.
- Prós: zero infraestrutura nova (alinha com [[Opcao-Endurecer-Codigo-Atual]]). Contras: linha quente única serializa todas as threads (45 RPM = <1 req/s, então carga trivial no DB); acrescenta uma ida ao banco por chamada; deve ser feito fora de transação longa.
- Alternativa mais leve: **lotes de permissões** (cada worker pega "50 permissões por 1 minuto" do banco e distribui localmente entre threads), reduzindo idas ao banco.

### 3.3 Dividir o limite estaticamente
- Cada worker usa `45 / N` RPM (configuração). Simples, sem coordenação; desperdiça capacidade quando workers estão ociosos e quebra com autoscaling. Serve como mitigação provisória.

### 3.4 Worker único por tipo (fila dedicada)
- Fila `llm` com concorrência controlada de pods = 1 mantém o pacing atual. Perde escala horizontal para o trecho LLM-bound, que é justamente o trecho de 100 threads.

### 3.5 Adaptativo com sinal de 429
- Manter o pacing adaptativo atual como camada local (reage a 429/`Retry-After`) **sobre** um limite global; o global evita o 429, o adaptativo cobre variações de cota. `[INFERENCIA]`

## 4. Recomendação por solução (crítica)

| Cenário | Como resolver |
|---|---|
| S0 (runner próprio) | 3.2 (tabela) ou 3.2 com lotes; alternativa temporária 3.3 |
| S1 Celery (+RabbitMQ) | `rate_limit` do Celery não serve; usar limitador Redis/SQL dentro do cliente LLM compartilhado, ou fila `llm` dedicada com 1 worker |
| S3 Temporal | `max_task_queue_activities_per_second` se o LLM call for 1 Activity; para RPM exato, ainda limitar no cliente |
| Hatchet | rate limits nativos, a validar escopo multi-worker |

Em todos: o limitador deve ficar **dentro do cliente LLM** (uma camada única), e não no orquestrador, porque as 100 threads por job fazem muitas chamadas por tarefa. Isso torna o limite portável entre S0/S1/S3.

## 5. Não verificado
- Precisão numérica de `max_task_queue_activities_per_second` (semântica de escopo e thrash já verificadas; precisão exata não).
- Mecanismo interno do Hatchet entre processos (escopo global já verificado).
- Limitadores do Taskiq e Procrastinate (Bucket/Window do Dramatiq já verificados).
- Documentação oficial de scripts Lua em Redis.
- Se o gateway LLM impõe TPM além de RPM.

Ver também [[Idempotencia]], [[Metricas]], [[Garantias-de-Execucao]], [[Recomendacao-Arquitetural]].
