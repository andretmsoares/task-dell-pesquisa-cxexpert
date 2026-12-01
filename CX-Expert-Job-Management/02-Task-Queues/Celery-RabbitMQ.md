---
title: Celery + RabbitMQ
type: technology
category: task-queue
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - task-queue
  - celery
  - rabbitmq
sources:
  - https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/rabbitmq.html
  - https://docs.celeryq.dev/en/stable/userguide/optimizing.html
  - https://docs.celeryq.dev/en/stable/userguide/routing.html
  - https://docs.celeryq.dev/en/stable/userguide/workers.html
  - https://docs.celeryq.dev/en/stable/userguide/tasks.html
  - https://docs.celeryq.dev/en/stable/userguide/configuration.html
  - https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html
  - https://www.rabbitmq.com/docs/quorum-queues
  - https://www.rabbitmq.com/docs/confirms
  - https://www.rabbitmq.com/docs/consumer-prefetch
  - https://www.rabbitmq.com/docs/consumers
  - https://www.rabbitmq.com/docs/priority
  - https://fastapi.tiangolo.com/tutorial/background-tasks/
  - https://raw.githubusercontent.com/rabbitmq/rabbitmq-website/main/docs/quorum-queues/index.md
  - https://raw.githubusercontent.com/rabbitmq/rabbitmq-website/main/docs/consumers.md
  - https://raw.githubusercontent.com/rabbitmq/rabbitmq-website/main/docs/priority.md
  - https://raw.githubusercontent.com/celery/celery/main/docs/getting-started/backends-and-brokers/rabbitmq.rst
---

# Celery + RabbitMQ

Parte de [[Celery]]. Comparar com [[Celery-Redis]] e [[Comparativo-Task-Queues]]. Garantias em [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]].

## 1. Papéis (RabbitMQ não é gerenciador de jobs)

- **RabbitMQ**: broker AMQP. Guarda mensagens em filas (duráveis), roteia por exchange, faz ack/nack/redelivery, replica filas quorum. Não conhece "job", status, cron, cancelamento por ID nem progresso.
- **Celery worker**: consome, executa, confirma. **Beat**: publica tarefas agendadas. **Result backend** (Redis/SQL): estado. **Flower**: UI. Ver [[Celery]] seção 3.
- Ou seja: "fila + prioridade + redelivery" vêm do RabbitMQ; "retry, time limit, estados, rate limit, cron" vêm do Celery; "catálogo de jobs consultável" não vem de ninguém e deve ser construído (ex.: tabela de jobs no SQL Server) [INFERENCIA].

RabbitMQ é o broker padrão do Celery: só informar `amqp://user:password@host:5672/vhost`. [OFICIAL] https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/rabbitmq.html (acessado 2026-11-17).

## 2. Acknowledgements, acks_late, prefetch

**RabbitMQ (entrega)** [OFICIAL] https://www.rabbitmq.com/docs/confirms:
- Ack manual (`basic.ack`) vs automático ("unsafe"). Mensagem não confirmada é **reenfileirada quando o canal/conexão fecha**; reentrega vem com `redelivered=true` e "consumers should be idempotent".
- Publisher confirms são necessários para garantir que a mensagem persistida chegou: sem eles, falha do broker pode perder mensagem que o publicador achava enviada. Para filas quorum o confirm sai após replicação em quórum.
- Timeout de ack de entrega: padrão **30 minutos** (`consumer_timeout`); ao expirar a mensagem volta à fila e, em AMQP 0-9-1, o consumer é cancelado ou o canal fechado com `PRECONDITION_FAILED`. Configurável por nó, por política (`consumer-timeout`) ou argumento da fila. A partir do RabbitMQ 4.3 só filas quorum suportam esse timeout. [OFICIAL] https://www.rabbitmq.com/docs/consumers. **Implicação**: com `acks_late`, análises que durem mais que o timeout derrubam o canal e geram redelivery [INFERENCIA, combinação das duas fontes oficiais]; aumentar `consumer_timeout`.

**Celery (consumo)** [OFICIAL] https://docs.celeryq.dev/en/stable/userguide/optimizing.html e tasks.html:
- Padrão: **ack antecipado** (antes de executar). Se o pod morrer durante a execução a mensagem é perdida: comportamento **at-most-once** da execução.
- `task_acks_late=True`: ack após terminar → **at-least-once**; a tarefa pode rodar de novo após kill/queda, logo "must be idempotent".
- Mesmo com `acks_late`, se o processo filho é morto por `sys.exit()` ou sinal, a mensagem **é confirmada**; para redeliver é preciso `task_reject_on_worker_lost` ("can cause message loops") ou, em 5.7, `task_retry_on_worker_lost` (limitado por `max_retries`, padrão 3; não cobre queda do worker inteiro).
- `worker_prefetch_multiplier` padrão 4 (×concorrência). Para tarefas longas usar 1. Com prefetch alto, tarefas ficam "reservadas" a um worker ocupado e a ordem de prioridade se distorce.

Receita recomendada pela própria documentação para tarefas longas: `acks_late=True` + `worker_prefetch_multiplier=1` + tarefas idempotentes + filas separadas para tarefas curtas/longas. [OFICIAL] optimizing.html.

## 3. Quorum queues (Celery 5.5+)

[OFICIAL] Celery: https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/rabbitmq.html; RabbitMQ: https://www.rabbitmq.com/docs/quorum-queues.

- Habilitar: `x-queue-type: quorum` em `queue_arguments` ou `task_default_queue_type='quorum'`; recomenda-se `broker_transport_options={"confirm_publish": True}`. `worker_detect_quorum_queues` deve ficar ligado.
- Raft: líder + seguidores, grupo padrão de 3 nós; sempre duráveis (gravam em disco independentemente de `delivery_mode`); fila segue disponível enquanto a maioria estiver viva.
- **Global QoS é desabilitado**: autoscale do Celery não funciona; `worker_enable_prefetch_count_reduction` sem efeito; ETA/countdown bloqueariam o worker, então o Celery liga **Native Delayed Delivery** automaticamente (filas quorum por padrão, configurável com `broker_native_delayed_delivery_queue_type`).
- **Delivery limit**: RabbitMQ 4.0+ padrão **20** redeliveries; ao exceder a mensagem é descartada (ou vai ao DLX se configurado). A doc do Celery alerta que quedas do processo-pool/worker contam e que a tarefa descartada fica `PENDING`/`STARTED` **sem log**. Mitigação: configurar DLX, `x-delivery-limit`/policy `delivery-limit`.
- Custos: ~32 bytes de índice em memória por mensagem; WAL padrão 512 MiB (alocar >= 3-4x); latência maior que classic (consenso); desaconselhado para filas temporárias/alta rotatividade, backlog de 5 milhões+ ou mais de ~5.000 filas quorum. Recomendado até 5-7 nós.
- Migração de filas classic espelhadas: apenas link para a doc do RabbitMQ (não detalhado).

## 4. Prioridades

| Tipo de fila | Comportamento | Fonte |
|---|---|---|
| Classic | `x-max-priority` (1-255), RabbitMQ recomenda 2 a 4 níveis; mais níveis = mais CPU/memória (sub-fila por prioridade). Maior número = maior prioridade. | [OFICIAL] https://www.rabbitmq.com/docs/priority |
| Quorum, RabbitMQ < 4.3 | Apenas dois buckets (normal/alta) com despacho 2:1 | [OFICIAL] quorum-queues |
| Quorum, RabbitMQ >= 4.3 | Prioridade estrita 0-31 (não definida = 4); `x-max-priority` é ignorado | [OFICIAL] quorum-queues e priority |

Celery: `task_queue_max_priority`, `task_default_priority`, `apply_async(priority=...)`; maior número = maior prioridade no RabbitMQ (inverso do Redis). A doc do Celery trata a ordem como do broker, "not a strict guarantee about worker processing order", e tarefas submetidas juntas podem executar fora de ordem por causa do prefetch; sugere `worker_prefetch_multiplier=1`. RabbitMQ também exige prefetch limitado para priorizar (sem prefetch, consumidor conectado a fila vazia recebe mensagens antes de priorizar). [OFICIAL] routing.html e priority.

**Divergência/incerteza**: a doc do Celery fala em `x-max-priority`, que o RabbitMQ diz ser ignorado em filas quorum; prioridade estrita em quorum exige RabbitMQ 4.3+. Se o CX Expert usar quorum queues, é preciso testar como o Celery mapeia `priority` para a prioridade AMQP (0-31) [HIPOTESE a validar em PoC].

## 5. Concorrência

- Global: soma de `--concurrency` de todos os workers (Celery não impõe teto global). Autoscale não funciona com quorum.
- Por tipo de job: use **filas dedicadas** (`task_routes`) e **Deployments de workers dedicados** com `--concurrency=N` e `-Q fila`; assim N é o teto por tipo (por réplica; multiplicar pelo nº de réplicas). Teto verdadeiramente global por tipo, independente de réplicas: **Implementação adicional** (semáforo distribuído) [INFERENCIA]. `rate_limit` é por instância de worker. [OFICIAL] tasks.html

## 6. Revoke, terminate, pause/resume

[OFICIAL] https://docs.celeryq.dev/en/stable/userguide/workers.html:
- `revoke(id)`: tarefas revogadas são **puladas quando chegam ao worker**; a tarefa em execução só para com `terminate=True`, que mata o **processo filho** (sinal padrão TERM; `signal='SIGKILL'` opcional); terminate só funciona em prefork/eventlet/gevent. "It's not for terminating the task, it's for terminating the process that's executing the task" e "you must never call this programmatically" (último recurso de administrador).
- A lista de revogados é **em memória** (50.000 IDs por padrão); se todos os workers reiniciam, ela some, a menos que `--statedb`. Não persiste entre restarts: risco de tarefa cancelada voltar a rodar após rollout [INFERENCIA a partir da doc].
- **Pausar fila**: `app.control.cancel_consumer('fila')` faz workers pararem de consumir; `add_consumer` retoma. Mensagens ficam no RabbitMQ. É pausa de *consumo*, não da fila no broker.
- **Pausar worker**: o mesmo mecanismo (por destino) ou warm shutdown (TERM). 
- **Suspender execução em curso / suspender workflow**: não existe no Celery. Canvas (chains/chords) não tem "suspend".
- **Cancelar execução**: `revoke(terminate=True)` ou cooperação da tarefa (flag em banco/Redis consultada pela tarefa) [INFERENCIA].
- **Excluir job**: não há remoção de mensagem por ID; `purge` limpa a fila inteira.

## 7. Beat e risco de duplicação com várias réplicas

Ver [[Celery]] seção 6. Resumo: um único Beat por schedule (`replicas: 1`, sem HPA, `strategy: Recreate` para evitar dois pods simultâneos durante rollout [INFERENCIA]); `PersistentScheduler` guarda `celerybeat-schedule` em arquivo local, que se perde com o pod (a doc diz que, se as entradas não carregam, o Beat recria a partir de `beat_schedule` e **perde os last-run times**) → agendas "diárias" podem disparar de novo ou pular após reinício. Alternativas: RedBeat (lock no Redis) ou `django-celery-beat` (só Django). Timezone: `timezone` do app; UTC por padrão; usar `crontab` para horário local fixo, porque `timedelta(days=1)` é 24 h e muda com DST. [OFICIAL] periodic-tasks.html. Um scheduler baseado em SQLAlchemy/SQL Server não é documentado pelo Celery ("custom stores can also be used"); existência de pacote de terceiros não verificada.

## 8. Integração com FastAPI

- Sem integração oficial. Padrão: FastAPI importa um `Celery("app", broker=...)` leve e usa `send_task("nome", args=[...], queue=..., priority=...)`; retorna o `task.id` (ou ID do job de negócio) para o front; `GET /jobs/{id}` lê estado. Workers rodam em Deployment separado com a mesma imagem e outro comando [INFERENCIA, prática comum; não há doc oficial lida].
- `apply_async` é síncrono (bloqueia o event loop do FastAPI se a conexão ao broker estiver lenta): chamar via `run_in_threadpool` em endpoints async [INFERENCIA].
- Estado de negócio (SQL Server) deve ser gravado pela API **antes** de publicar (padrão outbox ou "job row + publish") para evitar job fantasma; o workers atualiza progresso na mesma tabela [INFERENCIA]. Ver [[Idempotencia]].
- A doc do FastAPI cita Celery como a opção "maior" para tarefas pesadas. [OFICIAL] https://fastapi.tiangolo.com/tutorial/background-tasks/

## 9. Resumo de garantias

| Camada | Garantia | Condição |
|---|---|---|
| Entrega da mensagem | At-least-once | Publisher confirms + fila durável/quorum + ack manual |
| Execução da tarefa | At-most-once (padrão) ou at-least-once | `acks_late=True` (+ `reject_on_worker_lost`/`retry_on_worker_lost`) |
| Efeito único no negócio | Não garantido | Exige idempotência/chave de deduplicação ([[Idempotencia]]) |

## 10. Pontos negativos

- Muitas variáveis de configuração; defaults inseguros (early ack).
- `acks_late` + tarefas muito longas + `consumer_timeout` de 30 min exigem ajuste.
- Cancelamento e exclusão frágeis; estado de job não é de primeira classe.
- Quorum queues limitam autoscale e adicionam custo de recurso.
- Operar RabbitMQ (cluster, políticas, disco) é um serviço a mais; disponibilidade no ambiente: [DELL-NAO-CONFIRMADO].

Validação cruzada 2026-11-17: confirmados delivery limit 20 (4.0+; em 4.3 baseado em delivery-count, sem contar devoluções por nack), prioridade estrita 0-31 em quorum só a partir do 4.3 (`x-max-priority` ignorado), consumer_timeout de 30 min (desde 4.3 só quorum), classic 1-255 com 2 a 4 níveis recomendados, ~32 bytes/mensagem, WAL de 512 MiB, ~5000 quorum queues, `task_retry_on_worker_lost` (5.7, não conta no delivery limit), autoscale incompatível com quorum (global QoS). A versão atual do RabbitMQ no GitHub é v4.4.1 (2026-11-16); a nota cita comportamentos de 4.0 a 4.3, nenhum contradito. Ver [[Validacao-Cruzada]].
