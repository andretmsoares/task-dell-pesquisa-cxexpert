---
title: Celery + Redis
type: technology
category: task-queue
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - task-queue
  - celery
  - redis
sources:
  - https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html
  - https://docs.celeryq.dev/en/stable/userguide/routing.html
  - https://docs.celeryq.dev/en/stable/userguide/optimizing.html
  - https://docs.celeryq.dev/en/stable/userguide/configuration.html
  - https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/index.html
  - https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/
  - https://github.com/sibson/redbeat
  - https://github.com/steventen/python_queue_benchmark
  - https://stevenyue.com/blogs/exploring-python-task-queue-libraries-with-load-test
  - https://raw.githubusercontent.com/celery/celery/main/docs/getting-started/backends-and-brokers/redis.rst
  - https://api.github.com/repos/sibson/redbeat/releases/latest
---

# Celery + Redis

Parte de [[Celery]]; contraste com [[Celery-RabbitMQ]]. Ver [[Comparativo-Task-Queues]], [[Garantias-de-Execucao]], [[Recuperacao-de-Falhas]], [[Idempotencia]], [[Retry-e-Backoff]], [[Metricas]].

## 1. Como o Celery usa o Redis

Redis é "Broker and backend" (estável, com monitoramento e remote control). [OFICIAL] https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/index.html. Mensagens são **chaves/listas comuns do Redis**; não há protocolo de ack nativo como no AMQP. O Celery (via kombu) **emula** acknowledgements com uma estrutura de mensagens "unacked" e o **visibility timeout**. Redis Pub/Sub é usado somente para fanout (ex.: `celery.pidbox`, remote control), e mensagens Pub/Sub "never stored", então workers offline perdem comandos de controle. [OFICIAL] https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html (acessado 2026-11-17).

## 2. Visibility timeout

[OFICIAL] mesma página:
- Tarefas não confirmadas são **reentregues após o timeout; padrão 1 hora**.
- Se ETA, countdown ou retry duram mais que o timeout, a tarefa "will be executed again, and again in a loop".
- Em brokers compartilhados com vários apps de configuração diferente, **vale o menor valor**.
- Após shutdown forçado, tarefas não requeued "will not be consumed again until the Visibility Timeout has passed" (atraso de recuperação = até 1 h por padrão).
- `worker_soft_shutdown_timeout` reduz o risco de tarefas ficarem "encalhadas".

Consequência para o CX Expert [INFERENCIA]: análise com `acks_late` mais longa que o visibility timeout será **executada em duplicidade** por outro worker mesmo sem falha. Defina `visibility_timeout` > maior duração esperada (ou tarefas curtas + progresso em banco), e torne a tarefa idempotente com lock. Relatos de comunidade apontam o mesmo padrão (muitos posts em dev.to, parte deles aparentemente templados; tratados como [COMUNIDADE] fraca, não abertos individualmente; a base sólida é a doc oficial). Em sentido oposto, o tempo de recuperação após queda de pod é **igual ao visibility timeout**, o que compete com o requisito de recuperação rápida. Esse dilema não existe no RabbitMQ, onde a recuperação é imediata ao fechar o canal. [INFERENCIA]

## 3. Persistência (RDB/AOF) e perda de mensagens

[OFICIAL] Celery: "whether a queued task survives a Redis restart depends entirely on how the server's persistence is configured." Padrão RDB: "you can lose tasks published since the last snapshot"; AOF reduz a janela para ~1 s. [OFICIAL] Redis: https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/:

| Modo | Perda potencial | Observação |
|---|---|---|
| Sem persistência | Tudo | Uso de cache |
| RDB (snapshots, ex.: `save 60 1000`) | "latest minutes of data" | Compacto, bom backup, `fork()` pode pausar |
| AOF `appendfsync everysec` (padrão) | ~1 segundo | Recomendado para durabilidade razoável |
| AOF `always` | Mínima | "Very very slow, very safe" |
| RDB + AOF | Redis diz ser o recomendado se se quer segurança "comparable to PostgreSQL" | AOF é usado na recuperação |

Outros riscos (Celery): **eviction** de chaves sob pressão de memória pode causar `InconsistencyError` (desabilitar eviction: `maxmemory-policy noeviction`); `FLUSHDB/FLUSHALL` apaga fila, unacked e bindings; o Redis **não replica de forma síncrona** por padrão (failover via Sentinel/replicas pode perder as últimas escritas [INFERENCIA]; a doc do Celery consultada não detalha Sentinel além de `master_name` no result backend). A doc do Celery lembra que o broker não é banco de dados e sugere schedulers baseados em banco para tarefas agendadas para o futuro distante.

## 4. Prioridades

[OFICIAL] routing.html: "Redis itself has no notion of priorities"; Celery emula com listas separadas por prioridade; 0 = maior, 9 = menor (inverso do RabbitMQ); `queue_order_strategy='priority'` em `broker_transport_options`; os 10 níveis são consolidados em **4** por padrão (`priority_steps`, `sep`); a doc admite "approximate at best". Prefetch também distorce.

## 5. Comparação de garantias vs RabbitMQ

| Aspecto | Redis | RabbitMQ |
|---|---|---|
| Ack | Emulado (unacked + visibility timeout) | Nativo (AMQP ack/nack, redelivery imediata ao fechar canal) |
| Recuperação de worker morto | Após visibility timeout (padrão 1 h) | Imediata (conexão/canal fecha) |
| Durabilidade | Depende de RDB/AOF; janela de perda | Fila durável/quorum + confirms |
| Prioridade | Emulada, 4 degraus por padrão | Classic até 255 (recomendado 2-4); quorum 0-31 estrito em 4.3+ |
| Fanout/remote control | Pub/Sub volátil | Exchanges nativas |
| Replicação | Réplicas/Sentinel/Cluster (assíncrona) | Quorum queues (Raft, síncrona em quórum) |
| Recurso exclusivo Celery | `worker_disable_prefetch` (só Redis): busca nova tarefa só quando há slot livre; útil para tarefas que não podem usar ack tardio | n/d |
| Complexidade operacional | Menor (um nó simples) | Maior (cluster, políticas) [INFERENCIA] |

Fontes: Celery optimizing.html (`worker_disable_prefetch`), redis.html, quorum-queues.

## 6. Performance (benchmark independente, com ressalvas)

20.000 no-ops, 10 workers, Redis, MacBook M2 Pro: Celery threads 11,68 s; processos 17,60 s. [BENCHMARK-INDEP] https://github.com/steventen/python_queue_benchmark (acessado 2026-11-17). O autor não informou versões, usa jobs no-op e reconhece limitação. Para o CX Expert (análises demoradas), o overhead do broker é provavelmente irrelevante frente ao tempo da análise [HIPOTESE]; o que pesa é correção (duplicação, perda) e operação. Benchmarks comparando Redis×RabbitMQ para Celery: **não encontrados/verificados**; ver [[Metricas]] para um plano de medição.

## 7. Beat com Redis

RedBeat (Apache-2.0; 1,1 mil estrelas, ~701 commits na página; release mais recente não identificado na página) guarda agenda e metadados no Redis (também Valkey) e usa lock distribuído contra múltiplos Beats; não descreve failover. [OFICIAL] https://github.com/sibson/redbeat e https://redbeat.readthedocs.io/en/latest/intro.html. Resolve a perda do arquivo `celerybeat-schedule` em pod efêmero, mas aumenta o acoplamento ao Redis. Ainda assim, **execuções sobrepostas** continuam sendo problema da tarefa.

## 8. Pause/resume, cancelamento, concorrência

Idêntico ao RabbitMQ (ver [[Celery-RabbitMQ]] seção 6) porque é recurso do Celery, não do broker: `cancel_consumer`/`add_consumer`, `revoke(terminate=True)` (revoked em memória; `--statedb`), sem suspender execução, sem apagar por ID. Remote control funciona no Redis ("Remote Control: Yes").

## 9. Pontos negativos

1. Garantia de execução mais fraca e recuperação lenta (visibility timeout).
2. Perda de mensagens em crash/failover conforme persistência; eviction pode corromper o broker.
3. Prioridade aproximada.
4. Resultado e fila no mesmo Redis competem por memória; `result_expires` (1 dia) precisa ser ajustado.
5. Um Redis único é ponto único de falha, mais do que de armazenamento: se o Redis cai, API não publica e workers não consomem (comportamento exato de reconexão: `broker_connection_retry_on_startup`, não detalhado aqui).

## 10. Disponibilidade na Dell

Redis gerenciado ou instalável no KOB: [DELL-NAO-CONFIRMADO]. Possibilidade técnica de implantação existe se a infraestrutura permitir StatefulSet/volume persistente (necessário para AOF): **Não confirmada / pendente de validação interna**.

Validação cruzada 2026-11-17: confirmados visibility_timeout padrão de 1 h, reentrega em loop se ETA/retry exceder, prioridade Redis 0 = maior reduzida a 4 níveis por padrão e "approximate at best". RedBeat: release mais recente identificada = v2.4.2 (2026-07-27), ~1,06 mil estrelas, Apache-2.0 (completa o item "não identificado" da seção 7). Ver [[Validacao-Cruzada]].
