---
title: Dramatiq
type: technology
category: task-queue
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - task-queue
  - dramatiq
sources:
  - https://dramatiq.io/
  - https://dramatiq.io/guide.html
  - https://dramatiq.io/cookbook.html
  - https://dramatiq.io/reference.html
  - https://dramatiq.io/best_practices.html
  - https://api.github.com/repos/Bogdanp/dramatiq
  - https://pypi.org/pypi/dramatiq/json
  - https://github.com/Flared/dramatiq-abort
  - https://github.com/Bogdanp/dramatiq/blob/master/dramatiq/middleware/prometheus.py
  - https://github.com/Bogdanp/dramatiq/blob/master/dramatiq/brokers/redis.py
  - https://github.com/Bogdanp/dramatiq/blob/master/dramatiq/brokers/rabbitmq.py
  - https://github.com/steventen/python_queue_benchmark
  - https://raw.githubusercontent.com/Bogdanp/dramatiq/master/dramatiq/middleware/retries.py
  - https://raw.githubusercontent.com/Bogdanp/dramatiq/master/dramatiq/middleware/time_limit.py
---

# Dramatiq

Comparar com [[Celery]], [[Taskiq]], [[RQ]] em [[Comparativo-Task-Queues]]. Ver [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]].

## 1. Atividade do repositório (verificado em 2026-11-17)

| Item | Valor | Fonte |
|---|---|---|
| Versão atual | **2.2.1** (PyPI: enviado 2026-09-02; Python >= 3.10) | [OFICIAL] https://pypi.org/pypi/dramatiq/json, https://api.github.com/repos/Bogdanp/dramatiq/releases/latest |
| Última release | 2026-09-02 (v2.2.1). A página dramatiq.io ainda mostra "2.2.0": pequena divergência de documentação | idem + https://dramatiq.io/ |
| Último push | 2026-11-10 | https://api.github.com/repos/Bogdanp/dramatiq |
| Estrelas / issues abertas | ~5,3 mil / 65 (inclui PRs) | idem |
| Contribuidores | ~133 | API GitHub |
| Licença | **LGPL-3.0-or-later** (PyPI classifier; README no GitHub cita LGPL-3.0 e GPL-3.0). Implicação para uso corporativo: validar com jurídico/compliance [HIPOTESE]; LGPL em geral permite usar a biblioteca sem abrir o código da aplicação, mas a avaliação é da empresa | [OFICIAL] |

Projeto mantido essencialmente por um autor principal (Bogdanp) [INFERENCIA a partir do histórico; não quantificado].

## 2. Arquitetura

"A background task processing library for Python with a focus on simplicity, reliability and performance." Atores (`@dramatiq.actor`) são enviados como mensagens (`actor.send`) a um broker e executados por workers (processos × threads; padrão **um processo por CPU com 8 threads cada**). [OFICIAL] https://dramatiq.io/ e guide.html.

- **Brokers oficiais**: RabbitMQ e Redis (e Stub para testes). Sem broker SQL. [OFICIAL] https://dramatiq.io/ e reference.html.
- **Middleware**: pipeline de hooks (`before/after_process_message` etc.); padrão inclui Retries, TimeLimit, AgeLimit, Callbacks, Pipelines, Shutdown (lista completa na referência cortada na leitura; apenas TimeLimit, AgeLimit confirmados diretamente, demais **não verificados nesta sessão**). Prometheus é middleware opcional.
- **Resultados**: middleware `Results` + backend; TTL padrão **10 minutos**; `ResultMissing`/`ResultFailure`. [OFICIAL] cookbook.html

## 3. Funcionalidades solicitadas

| Tema | Achado | Rótulo / fonte |
|---|---|---|
| Retry/backoff | `max_retries` padrão **20**; backoff exponencial entre `min_backoff` (padrão 15 s; a tabela da doc diz "ms", inconsistente com "15 seconds": divergência interna da doc) e `max_backoff` (padrão 7 dias). Falhas finais vão para a **dead letter queue** (guardada por até 7 dias, requeue manual) | [OFICIAL] guide.html |
| Timeout | Padrão **10 min** por ator; `TimeLimitExceeded`. Implementado com exceção assíncrona injetada na thread: "best-effort", não interrompe chamadas de sistema nem código que não segura a GIL | [OFICIAL] guide.html + código `middleware/time_limit.py` |
| Prioridade | Padrão 0; **menor número = maior prioridade** (dentro do worker). Docs dizem que a prioridade só vale depois de consumida (prefetch) e, para RabbitMQ, há `max_priority`/`broker_priority` (RabbitMQ usa maior = mais prioritário: inversão entre as duas escalas) | [OFICIAL] guide.html e reference.html |
| Concorrência global | processos × threads por worker; `--processes`/`--threads` | [OFICIAL] guide.html |
| Concorrência por tipo | `ConcurrentRateLimiter(limit=N)` distribuído (o backend de armazenamento do limiter não foi verificado) usado em atores; com `limit=1` vira mutex. Quando não adquire, a mensagem é re-enfileirada com backoff pelo Retries | [OFICIAL] cookbook.html |
| Agendamento | `send_with_options(delay=ms)` (aviso: broker não é banco; agendadas devem ser pequena fração). Cron: **APScheduler "is the recommended scheduler"**. Redis broker: delays < 7 dias | [OFICIAL] guide.html, cookbook.html, reference.html |
| Pause/resume | Não encontrado na documentação lida | Não suportado (não verificado em código) |
| Cancelamento | Não nativo. Pacote de terceiros **dramatiq-abort** (Flared; v1.2.1 de 2024-11-25; último push 2025-07-10; 44 estrelas; LGPL-3.0; só backend Redis) aborta por `message_id` | [OFICIAL/terceiros] https://github.com/Flared/dramatiq-abort. Mecanismo exato de abortar execução em curso não verificado |
| Persistência/recuperação | RabbitMQ: ack/requeue do AMQP; Redis: implementação própria com Lua e heartbeat (`heartbeat_timeout` padrão 60 s; manutenção probabilística para requeue de mensagens de workers mortos). `confirm_delivery` do publicador é **opcional (padrão False)** no RabbitMQ | [OFICIAL] código `brokers/redis.py` e `brokers/rabbitmq.py` |
| Garantia | Ao menos uma vez: "Dramatiq actors may receive the same message multiple times in the event of a worker failure"; atores devem ser idempotentes | [OFICIAL] https://dramatiq.io/best_practices.html |
| Status/progresso | Somente resultado via middleware; progresso customizado não nativo (não encontrado) | Implementação adicional |
| FastAPI | Sem integração oficial documentada nas páginas lidas (cookbook cobre frameworks, FastAPI não confirmado). Biblioteca é síncrona (suporta atores asyncio via middleware); `send` bloqueia → usar threadpool em endpoints async [INFERENCIA] | |
| Dashboard | Sem UI oficial (nas páginas lidas). Existem projetos de terceiros (não avaliados) | Não verificado |
| Prometheus | Middleware oficial `Prometheus` com métricas `dramatiq_messages_total`, `dramatiq_message_errors_total`, `dramatiq_message_retries_total`, `dramatiq_message_rejects_total`, `dramatiq_messages_inprogress`, `dramatiq_delayed_messages_inprogress`, `dramatiq_message_duration_milliseconds`; expõe HTTP em porta padrão 9191 | [OFICIAL] código `middleware/prometheus.py` |
| OpenTelemetry | Não há instrumentação no repositório contrib do OpenTelemetry (lista de `instrumentation/` só inclui celery entre as filas pesquisadas); pacote de terceiros não verificado | [OFICIAL] lista do repositório opentelemetry-python-contrib |

## 4. Benchmark independente

20.000 no-ops, 10 workers, Redis: Dramatiq 4,12 s (1 processo/10 threads), 4,35 s (10 processos/1 thread), **1,53 s** na configuração padrão (10 processos × 8 threads); enfileiramento 3,27 s. [BENCHMARK-INDEP] https://github.com/steventen/python_queue_benchmark (MacBook M2 Pro; versões não informadas; jobs no-op). Ver ressalvas em [[Celery]] seção 8.

## 5. Limitações frente ao Celery

1. Sem Beat próprio: cron exige APScheduler (e, com várias réplicas, cuidar de duplicação; ver [[APScheduler]]).
2. Sem pause/resume, sem revoke/terminate nativos, sem UI oficial.
3. Só RabbitMQ e Redis (sem SQS, sem SQL).
4. Prioridade limitada ao worker/prefetch (Redis) ou `max_priority` (RabbitMQ).
5. Ecossistema e comunidade menores que o Celery; licença LGPL.
6. Retry padrão agressivo (20 tentativas, até 7 dias) pode surpreender para análises caras.
7. Time limit best-effort por exceção em thread.

## 6. Pontos fortes

Defaults mais seguros que o Celery quanto a retry, time limit e dead letter (ligados por padrão segundo a doc; o momento do ack não foi verificado nesta sessão), API pequena, Prometheus embutido, bom desempenho no benchmark de overhead.

## 7. Disponibilidade na Dell

Dependência de RabbitMQ ou Redis: [DELL-NAO-CONFIRMADO]. Possibilidade técnica de implantação no KOB: sim, como Deployments Python; **pendente de validação interna**, incluindo política para licença LGPL.

Validação cruzada 2026-11-17: versão 2.2.1 e licença LGPL-3.0+ confirmadas (PyPI/GitHub); defaults `max_retries=20`, `min_backoff` 15 s, `max_backoff` 7 dias e time limit de 10 min confirmados no código-fonte; motivation.rst confirma "tasks are only ever acked when they're done" (seção da doc "last updated in 2019"). Ver [[Validacao-Cruzada]].
