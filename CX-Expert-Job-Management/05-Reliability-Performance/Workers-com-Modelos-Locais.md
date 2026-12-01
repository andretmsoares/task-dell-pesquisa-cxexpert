---
title: Workers com Modelos Locais (Whisper) e Perfis de Recurso
type: research
category: reliability
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - whisper
  - celery
  - keda
  - recursos
sources:
  - "Celery - Optimizing, acesso 2026-11-17: https://docs.celeryq.dev/en/stable/userguide/optimizing.html"
  - "Celery - Workers Guide, acesso 2026-11-17: https://docs.celeryq.dev/en/stable/userguide/workers.html"
  - "Celery - Tasks, acesso 2026-11-17: https://docs.celeryq.dev/en/stable/userguide/tasks.html"
  - "Temporal Python SDK - Worker, acesso 2026-11-17: https://python.temporal.io/temporalio.worker.Worker.html"
  - "KEDA - RabbitMQ Queue scaler (v2.16), acesso 2026-11-17: https://keda.sh/docs/2.16/scalers/rabbitmq-queue/"
  - "KEDA - Redis Lists scaler (v2.16), acesso 2026-11-17: https://keda.sh/docs/2.16/scalers/redis-lists/"
  - "KEDA - MSSQL scaler (v2.16), acesso 2026-11-17: https://keda.sh/docs/2.16/scalers/mssql/"
  - "Dramatiq - Cookbook, acesso 2026-11-17: https://dramatiq.io/cookbook.html"
  - "[[AVALIACAO_MIGRACAO_JOBS]] (dado interno)"
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/optimizing.rst
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/signals.rst
  - https://raw.githubusercontent.com/celery/celery/main/docs/userguide/configuration.rst
  - https://raw.githubusercontent.com/kedacore/keda-docs/main/content/docs/2.22/scalers/rabbitmq-queue.md
  - https://raw.githubusercontent.com/kedacore/keda-docs/main/content/docs/2.22/scalers/redis-lists.md
  - https://raw.githubusercontent.com/kedacore/keda-docs/main/content/docs/2.22/scalers/mssql.md
  - https://raw.githubusercontent.com/temporalio/sdk-python/main/temporalio/worker/_worker.py
---

# Workers com Modelos Locais

Validação cruzada 2026-11-17: confirmados `worker_max_memory_per_child` (prefork, KiB, tarefa em curso termina), `worker_prefetch_multiplier` (padrão 4; 1 + `acks_late` limita a reserva), `worker_pool_start_method` (5.7, padrão `fork`) e os parâmetros do Worker Python do Temporal; **corrigido**: `worker_process_init` não é emitido nos pools threads/gevent/eventlet; **corrigido**: o scaler RabbitMQ do KEDA tem 5 modos, não 2. Nenhuma das 3 páginas KEDA menciona Celery. Detalhes em [[Validacao-Cruzada]].

## 1. Fatos do código real
`faster-whisper` roda no mesmo processo da API; pod de 4-8 Gi (`k8s/prd/deployment.yaml:68-74`); pipeline com 4 `ThreadPoolExecutor` (LLM 100 threads, Whisper 1, transcrição, enriquecimento); `uvicorn --workers 1`; estado de progresso de transcrição em módulo com lock (`transcription_progress.py`) `[fonte: AVALIACAO_MIGRACAO_JOBS]`. O modelo é carregado em `/app/models`. Não há medição de RAM/CPU por etapa `[SEM-EVIDENCIA]`; se `stt_fallback` continua ativo é pergunta em aberto. Dell não confirmada em limites de pod/GPU `[DELL-NAO-CONFIRMADO]`.

Ideia central: o pipeline mistura trabalho **LLM-bound (I/O, threads, pouca RAM)** com **Whisper (CPU/RAM pesada, 1 thread)**. Misturar tudo num worker obriga a dimensionar o pod pelo pior caso e impede escalar cada perfil separadamente.

## 2. Celery (`[OFICIAL]` salvo indicação)
- **Pool prefork** (padrão): processos filhos por `fork()`. A doc alerta que fork é inseguro quando o processo pai iniciou threads ou usa extensões C não seguras para fork; `worker_pool_start_method = "spawn"` (adicionado na 5.7) é a mitigação, com startup mais lento e mais memória. Para o CX Expert: o pipeline usa threads, SQLAlchemy/pyodbc e bibliotecas nativas (CTranslate2 no faster-whisper) `[INFERENCIA]`: carregar o modelo **dentro da tarefa/filho** (ou no `worker_process_init`), nunca no processo pai antes do fork. Atenção (validado em signals.rst, 2026-11-17): `worker_process_init` é emitido em cada filho do prefork e uma vez no processo principal do pool `solo`, mas **os pools threads, gevent e eventlet não o emitem**; nesses pools, carregar o modelo de forma preguiçosa (singleton) na primeira tarefa.
- **Memória por filho**: cada filho carrega sua própria cópia do modelo (sem compartilhamento garantido) `[INFERENCIA]`. `-c N` filhos = N x modelo. A doc menciona que a memória de um filho pode permanecer alta até ele terminar; `worker_max_tasks_per_child` e `worker_max_memory_per_child` (prefork apenas; este último em KiB, sem limite por padrão, e se uma tarefa estoura o limite ela termina e o filho é substituído depois) reciclam o filho, mas reciclar significa **recarregar o modelo**: custo a medir.
- **Concorrência**: para Whisper usar `-c 1` (ou poucos) por pod; para LLM-bound o pool `threads` ou `gevent` permite alta concorrência com pouca memória. `[INFERENCIA]` O pipeline já tem seu próprio ThreadPool de 100 threads; ele pode ficar **dentro** da tarefa (tarefa = job inteiro) e o pool do Celery em `solo`/1, evitando concorrência aninhada. Isso mantém a semântica atual de 1 job por processo.
- **`worker_prefetch_multiplier`**: a doc recomenda 1 para tarefas longas (padrão 4, por processo); junto com `acks_late` a reserva fica limitada a uma tarefa por processo (optimizing.rst, "disabling prefetching"). Há também `worker_disable_prefetch`, só com broker Redis. Com jobs de horas, prefetch maior prende jobs num worker ocupado.
- **`acks_late`**: reentrega se o worker morrer, mas exige idempotência (doc); se o filho é morto por sinal a mensagem ainda é confirmada, mesmo com `acks_late` (doc), então um OOM-kill pode **perder** o job sem retry automático. Isso reforça manter o reaper/heartbeat do catálogo (ver [[Opcao-Endurecer-Codigo-Atual]], [[Recuperacao-de-Falhas]]).
- **Time limits**: soft/hard no prefork e gevent; gevent não aplica hard limit a código bloqueante (Whisper nativo é bloqueante).
- **Filas separadas**: a doc sugere, para mistura de tarefas longas e curtas, nós de worker configurados separadamente. Desenho natural: fila `analysis` (orquestração + LLM, pod menor, mais réplicas), fila `transcribe` (Whisper, pod grande, 1 job por filho). Mas isso exige dividir o job em tarefas (hoje é um pipeline único com 4 pools), ou seja, refatoração, não só configuração `[INFERENCIA]`. Ver [[Celery]].

## 3. Dramatiq
`[OFICIAL]` parcial: processos + threads por worker; middleware de aborto é de terceiros; limitadores via Redis. Detalhes de pool/memória não verificados nesta pesquisa. Ver [[Dramatiq]].

## 4. Temporal (Python SDK)
- `[OFICIAL]` `Worker(...)`: `max_concurrent_activities` (teto de activity tasks dadas ao worker simultaneamente), `activity_executor` obrigatório se houver Activity síncrona (recomendado `ThreadPoolExecutor`; se usar `ProcessPoolExecutor`, as activities não-async devem ser picklable; `max_workers` deve ser >= `max_concurrent_activities`, senão há aviso), `graceful_shutdown_timeout` (tempo para activities terminarem antes de serem canceladas após shutdown), `max_cached_workflows` (padrão 1000).
- Perfil: workers com recurso pesado são **task queues separadas** com workers dedicados (`task_queue="transcribe"`) e `max_concurrent_activities=1`; o modelo deve ser carregado uma vez por processo do worker (singleton), pois Activities executam no mesmo processo. `[INFERENCIA]` baseada no modelo de execução do SDK.
- Activities longas precisam de heartbeat (ver [[Cancelamento-e-Pausa-Cooperativos]]) e de timeouts adequados. Ver [[Temporal]].

## 5. Hatchet / Procrastinate
Não verificados nesta pesquisa quanto a pools, memória e modelos. Procrastinate roda `concurrency` por worker (asyncio) e filas nomeadas; Hatchet tem slots por worker. As duas afirmações são conhecimento geral, "não verificado". Ver [[Hatchet]], [[Procrastinate]].

## 6. Autoscaling por tamanho de fila
- **KEDA RabbitMQ scaler** `[OFICIAL]`: parâmetros `queueName`, `mode` e `value` (alvo por instância). **Correção 2026-11-17** (scaler na doc KEDA 2.22): modos suportados são `QueueLength`, `MessageRate`, `DeliverGetRate`, `PublishedToDeliveredRatio` e `ExpectedQueueConsumptionTime`; todos exceto `QueueLength` exigem protocolo `http`; `queueLength` isolado é deprecated (padrão 20). A página **não menciona Celery**; o uso com Celery+RabbitMQ é uma aplicação comum, mas não documentada nessa página.
- **KEDA Redis Lists scaler** `[OFICIAL]`: `listName`, `listLength` (padrão "5") e `activationListLength` (padrão 0); sem menção a Celery (confirmado por busca no texto-fonte da 2.22). Para Celery+Redis a lista é a fila do broker, mas o formato das mensagens/prioridades por sub-lista não foi verificado.
- **KEDA MSSQL scaler** `[OFICIAL]`: escala a partir de uma query T-SQL que devolve um número (`query`, `targetValue`, `activationTargetValue`, conexão direta ou `TriggerAuthentication`). Isso permite autoscaling do S0 contando `jobs` em `queued` sem broker (`[INFERENCIA]` de aplicabilidade).
- **Limitação crítica** `[INFERENCIA]`: HPA/KEDA por fila escala pelo **backlog**, mas um pod com job longo em andamento não deve ser encerrado no scale-down; é preciso `terminationGracePeriodSeconds` alto + drenagem em SIGTERM + `acks_late`, senão o job é reiniciado (cai no recovery). Scale-to-zero + cold start de modelo (carregar Whisper) é custo a medir.
- Com 1 job por vez e pouco volume (volumes reais não medidos `[SEM-EVIDENCIA]`), autoscaling pode ser desnecessário; réplicas fixas por perfil resolvem.

## 7. Impacto no desenho (resumo)
1. Se Whisper local permanecer: manter um **perfil "transcribe"** com pod de 4-8 Gi e concorrência 1; o perfil LLM-bound pode ser leve.
2. Se o worker separado carregar tudo (pipeline inteiro) a RAM por réplica continua 4-8 Gi: N réplicas = N x memória e N x modelo carregado. Custo e quota Dell `[DELL-NAO-CONFIRMADO]`.
3. `transcription_progress.py` (estado em módulo) precisa ir para o banco quando API e worker forem processos distintos (já apontado na avaliação).
4. Limite global de RPM é necessário assim que houver mais de um processo de LLM ([[Limite-Global-de-Taxa-LLM]]).
5. Medir antes: tempo de carga do modelo, pico de RAM por job, tempo por etapa ([[Plano-de-Benchmark]], [[Metricas]]).

## 8. Não verificado
Número de filhos/threads ótimo; consumo real de RAM do faster-whisper no hardware Dell; compartilhamento de memória do modelo entre filhos (copy-on-write): hipótese a testar; uso de GPU; comportamento de Hatchet/Procrastinate/Taskiq com modelos pesados; documentação oficial KEDA específica para Celery.

Ver também [[Comparativo-Task-Queues]], [[Cenarios-de-Falha]], [[Arquitetura-Proposta]].
