---
title: Cenários de Falha (12 cenários)
type: research
category: reliability
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - reliability
  - failure-scenarios
  - chaos
sources:
  - https://docs.celeryq.dev/en/stable/userguide/configuration.html
  - https://docs.celeryq.dev/en/stable/userguide/tasks.html
  - https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html
  - https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html
  - https://www.rabbitmq.com/docs/quorum-queues
  - https://www.rabbitmq.com/docs/confirms
  - https://dramatiq.io/guide.html
  - https://dramatiq.io/motivation.html
  - https://python-rq.org/docs/workers/
  - https://docs.temporal.io/encyclopedia/event-history
  - https://docs.temporal.io/activity-definition
  - https://docs.temporal.io/encyclopedia/detecting-activity-failures
  - https://docs.temporal.io/schedule
  - https://www.prefect.io/docs/v3/advanced/detect-zombie-flows
  - https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html
  - https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/scheduler.html
  - https://argo-workflows.readthedocs.io/en/latest/cron-workflows/
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
---

# Cenários de Falha

Relacionadas: [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Plano-de-Benchmark]], [[Matriz-Comparativa]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]].

Acesso às fontes: 2026-11-17. As células marcam o rótulo da evidência. Sem rótulo = [OFICIAL] das fontes acima. `[I]` = [INFERENCIA]; `[H]` = [HIPOTESE a validar no [[Plano-de-Benchmark]]]. "NV" = não verificado.

Abreviações: **E** = entrega da mensagem, **X** = execução da tarefa, **U** = efeito único no negócio. Lembrete: U é responsabilidade da aplicação em todas as ferramentas ([[Idempotencia]]).

Configuração de referência por ferramenta: Celery = RabbitMQ quorum queue (e variante Redis quando indicado), `acks_late` conforme indicado; Dramatiq = RabbitMQ; RQ = Redis; Temporal = self-hosted com PostgreSQL/MySQL; Airflow = KubernetesExecutor/CeleryExecutor; Argo/K8s = Pods.

---

## 1. O pod do worker morre durante a execução

| Ferramenta | Comportamento | Mecanismo | Limitações |
|---|---|---|---|
| Celery default | Job perdido (ack antes de executar) | ack early | At-most-once |
| Celery `acks_late` | Reentregue ao detectar queda da conexão; OOM/SIGKILL do filho pode ser acked (perda) sem `task_reject_on_worker_lost` | ack tardio; quorum queue | Duplicata possível; loop/descarte após 20 redeliveries; Redis: espera visibility timeout (1h) |
| Dramatiq | Reentregue (ack só ao fim) [OFICIAL+I] | ack tardio fixo; Retries | Duplicata; erro de tempo de detecção no broker |
| RQ | Job abandonado vai para FailedJobRegistry; sem redelivery automático documentado (NV tempo) | registries | [H] intervenção manual/`Retry` |
| Temporal | Activity retentada em outro worker após Start-To-Close/Heartbeat Timeout; workflow reconstruído por replay | event history, timeouts | At-least-once na Activity; atraso = timeout; sem heartbeat, só Start-To-Close |
| Prefect | Run fica zombie até heartbeat/automation marcar Crashed (>=3x freq.; Cloud 9 min) | heartbeat + automation | Crashed não é reexecutado por padrão (COMUNIDADE, NV) |
| Airflow | Task instance heartbeat timeout -> falha/retry | zombie detection | Janela de detecção; reexecução at-least-once |
| K8s Job | Novo Pod criado (`backoffLimit`) [NV em texto da página] | controller do Job | Pode haver >1 Pod por unidade de trabalho |
| Argo | `retryStrategy` re-executa step | controller | Eviction/pod deletado depende da `retryPolicy`/expressão |

## 2. O pod da API é reiniciado

| Ferramenta | Comportamento | Mecanismo | Limitações |
|---|---|---|---|
| Todas as filas/orquestradores externos | Jobs já enfileirados/em execução seguem, pois API != worker | desacoplamento API/worker | Requisição de submissão em voo: pode ou não ter gravado; precisa de idempotency key na API (cliente reenvia) [I] |
| Scheduler embutido atual (CX Expert) | Perde fila em memória e agendamentos | Contexto das Instruções | Motivação do projeto |
| Celery beat embutido/com a API | Beat deve ser instância única; reinício pode perder `last_run` (arquivo local `celerybeat-schedule` perdido recria entradas) | docs periodic-tasks | Rodar beat como Deployment `replicas: 1` com volume ou scheduler em DB |
| Temporal/Argo/K8s CronJob | Agendamentos vivem no servidor/controller, não na API | Schedules / CronWorkflow / CronJob | Nenhuma ligada à API |

## 3. O broker fica indisponível temporariamente

| Ferramenta | Comportamento | Mecanismo | Limitações |
|---|---|---|---|
| Celery + RabbitMQ | Publicação falha (`OperationalError`) se não houver retry; workers tentam reconectar (`broker_connection_retry`, máx. 100 por padrão no startup) | kombu retry; quorum queue sobrevive a perda minoritária de nós | Perda de jobs em voo sem publisher confirms [H sobre confirms]; API precisa tratar erro de publicação (outbox/DB-first) |
| Celery + Redis | Redis sem AOF perde mensagens desde o último snapshot; flush/evicção perde filas | RDB/AOF | Perda silenciosa possível |
| Dramatiq | Erros de conexão no worker: não retenta no startup (sai código 3) | wrapper | Precisa de supervisor/K8s restart |
| RQ | Dependente do Redis; sem Redis, nada roda | n/a | Idem Redis |
| Temporal | "Broker" é o próprio servidor+DB; indisponibilidade bloqueia novos workflows e progresso; workers reconectam; estado já persistido é preservado | persistência | Server é ponto único lógico; precisa HA |
| Prefect/Airflow | Server/API fora: flows em execução podem continuar, mas estado não é reportado/agendamento para [I] | n/a | Comportamento exato NV |
| K8s Jobs/Argo | Control plane indisponível: Pods existentes continuam; novos não são criados | etcd/controller | n/a |

## 4. O banco de persistência fica indisponível

| Ferramenta | Comportamento | Mecanismo | Limitações |
|---|---|---|---|
| Celery (result backend/SQL Server do CX Expert) | A tarefa executa mas não grava resultado; se o erro propaga, retry; fila segue funcionando | retry da task | Efeito parcial; precisa idempotência |
| Dramatiq/RQ | Idem; RQ guarda resultado no Redis | n/a | n/a |
| Temporal | Persistência fora = serviço parado (não aceita transições); retoma ao voltar | n/a | Depende da HA do DB do Temporal |
| Airflow | Scheduler e execução dependem do metadata DB; sem ele, para | row-level locking; SQL Server não testado para HA | n/a |
| Prefect | Server depende do PostgreSQL | n/a | NV detalhes |
| Banco de negócio (SQL Server) fora | Tarefas falham como transitórias; backoff evita martelar | [[Retry-e-Backoff]] | Circuit breaker recomendado [I] |

## 5. O worker recebe um job e morre antes de iniciar o processamento

| Ferramenta | Comportamento | Limitações |
|---|---|---|
| Celery default | Job perdido (já acked ao receber, antes da execução) | Pior caso |
| Celery acks_late | Reentregue | prefetch (padrão 4) faz o worker segurar mensagens extras que ficam "em limbo" até redelivery; usar `worker_prefetch_multiplier=1` [I; doc diz 4 por padrão] |
| Dramatiq | Reentregue (não acked) | idem prefetch [H] |
| RQ | Job pego pelo worker já foi movido para StartedJobRegistry; ver cenário 1 | NV |
| Temporal | Task fica no task queue até timeout Schedule-To-Start/Start-To-Close; outro worker pega | Schedule-To-Start não retenta |
| K8s/Argo | Pod falha antes do start -> retentado | n/a |

## 6. O worker morre após executar a análise, mas antes de confirmar a conclusão

O cenário que separa **X** de **U**. Todas as ferramentas com recuperação **vão reexecutar** (at-least-once), exceto as que usam ack early (Celery default: não reexecuta e o resultado do efeito já ocorreu, mas o estado do job fica sem conclusão).

| Ferramenta | Comportamento | U (efeito único) |
|---|---|---|
| Celery acks_late / Dramatiq | Reexecuta | Só com [[Idempotencia]] |
| Temporal | Activity reexecutada ("may even partially complete more than once") | Só com idempotency key (Run ID + Activity ID) |
| Airflow/Prefect/Argo/K8s | Retry reexecuta | Só com idempotência |
| RQ | Job em Failed; reexecução manual | Idem |

Mitigação: gravar o resultado em SQL Server **e** a transição de estado na mesma transação (padrão inbox); o job só é "concluído" na ferramenta depois. [I]

## 7. Dois workers tentam executar o mesmo job

| Ferramenta | Como ocorre | Defesa nativa | Defesa adicional |
|---|---|---|---|
| Celery + Redis | Visibility timeout expira com job longo/ETA | Aumentar visibility timeout | Lock/fencing por `job_id` (ver [[Idempotencia]] 3.6) |
| Celery/Dramatiq + RabbitMQ | Redelivery após falsa detecção de queda (rede) | Ack timeout | Idem |
| Temporal | Activity retry após timeout enquanto o worker antigo ainda roda (zumbi) | Heartbeat falha para o antigo; cancelamento só via heartbeat | Idem; chave idempotente |
| K8s Job/CronJob | CronJob "two Jobs might be created"; `Forbid` não é garantia absoluta | `concurrencyPolicy` | Chave de disparo única |
| Airflow | Scheduler HA com row-level locks evita duplo enfileiramento | Locks no DB | SQL Server NV para HA |
| RQ | Redis atômico entrega cada job a um worker | Pop atômico [I] | n/a |

## 8. Um usuário cancela um job que está em execução

Distinguir: **pausar fila** (parar consumo), **pausar worker**, **suspender workflow/Job**, **cancelar execução**.

| Ferramenta | Cancelar pendente | Cancelar em execução | Observação |
|---|---|---|---|
| Celery | `revoke(id)` (best-effort; depende dos workers receberem broadcast) | `revoke(terminate=True)` mata o processo [I/NV nesta pesquisa] | Pausa de fila: `cancel_consumer` [NV]; revoke não é persistido sem `--statedb` [NV] |
| Dramatiq | Sem API nativa de cancelamento por id (middleware/abort externo) [NV] | Middleware de abort (extensão) [NV] | Implementação adicional |
| RQ | `job.cancel()` | `send_stop_job_command` (worker para o job; `on_stopped` roda) [OFICIAL parcial] | Cooperativo/SIGTERM |
| Temporal | Cancel workflow | Cancel é cooperativo; Activity só recebe cancelamento via **heartbeat**; `terminate` é forçado | Nativo; Pause de Schedule não afeta execuções já iniciadas |
| Prefect | Cancelar flow run | Cancelar | NV detalhes |
| Airflow | Marcar failed/clear | Marcar task como failed; SIGTERM->SIGKILL | NV detalhes |
| Argo | `argo stop/terminate` | Pod deletado | NV |
| K8s Job | Deletar Job / `suspend: true` (deleta Pods ativos) | Deletar Pod | `suspend` != cancel: retomar recria Pods [NV na página] |

Em todos: o job deve tratar SIGTERM e ser reentrante; cancelar pode deixar **efeitos parciais**; U exige compensação/idempotência. [I]

## 9. Análise automática agendada é disparada enquanto a anterior ainda executa

| Ferramenta | Comportamento padrão | Controle |
|---|---|---|
| Celery beat | Pode sobrepor ("tasks may overlap"); exige lock | Locking próprio; uma instância de beat |
| Dramatiq (APScheduler/Periodiq) | Sobrepõe a menos que haja lock | Lock/rate limiter |
| RQ (rq-scheduler/cron) | Idem | Lock próprio |
| Temporal Schedules | Overlap **Skip** padrão | `BufferOne/BufferAll/CancelOther/TerminateOther/AllowAll`, Catchup Window (padrão 1 ano) |
| K8s CronJob | `Allow` padrão | `Forbid`/`Replace`; `startingDeadlineSeconds`; >100 perdidos: só o último |
| Argo CronWorkflow | `Allow` padrão | `Forbid`/`Replace`; `startingDeadlineSeconds` padrão 0; DST pode duplicar/pular |
| Airflow | `max_active_runs` do DAG (NV nesta pesquisa) | idem |
| Prefect | Concurrency limits (NV) | idem |

## 10. Múltiplas réplicas da API e dos workers

| Ferramenta | Comportamento | Risco |
|---|---|---|
| Celery/Dramatiq/RQ | Workers competem pela fila; API stateless | Agendador (beat) deve ser único; prefetch cria desbalanceamento |
| Temporal | Workers por task queue; escala horizontal | n/a |
| Airflow | Multi-scheduler com locks; SQL Server NV | Teste |
| K8s/Argo | Cada Job um Pod; controller único com leader election [I] | n/a |
| Scheduler atual | Cada réplica dispararia o cron => duplicidade | Motivação do projeto |

## 11. Atualização/rollout dos deployments

| Ferramenta | Comportamento | Mitigação |
|---|---|---|
| Celery | SIGTERM: warm shutdown (espera tarefas); cold = reentrega; Redis cold pode atrasar até visibility timeout; `worker_soft_shutdown_timeout` | `terminationGracePeriodSeconds` > job; acks_late |
| Dramatiq | Shutdown gracioso [NV detalhes]; jobs interrompidos reentregues | idem |
| RQ | SIGTERM: espera job atual; segundo sinal SIGKILL [OFICIAL] | grace period alto |
| Temporal | Worker drena; workflows precisam de versionamento (patching/Worker Versioning) para código determinístico [OFICIAL conceitual; NV nesta pesquisa] | Estratégia de versionamento |
| Argo/K8s Jobs | Jobs em execução não são afetados por rollout de Deployments; atualização de imagem aplica ao próximo Job | n/a |
| Airflow | Mudança de DAG/versão durante run (Airflow 3 DAG versioning, NV) | NV |

## 12. Job ultrapassa o timeout

| Ferramenta | Soft | Hard | Retry após timeout? |
|---|---|---|---|
| Celery | `SoftTimeLimitExceeded` | `task_time_limit`: mata o processo filho; com `acks_on_failure_or_timeout` padrão (acks_late) a mensagem é acked => **não** reenfileira | Só se `retry()` |
| Dramatiq | n/a | `time_limit` 10 min padrão, best-effort (não interrompe C/sem GIL) | Via Retries |
| RQ | n/a | `job_timeout`: interrompe e marca failed | `Retry` |
| Temporal | Heartbeat Timeout | Start-To-Close/Schedule-To-Close; falha da Activity | Sim, conforme RetryPolicy |
| Prefect | n/a | `timeout_seconds` (NV) | Retry |
| Airflow | n/a | `execution_timeout` (SIGTERM -> SIGKILL) | `retries` |
| K8s Job | n/a | `activeDeadlineSeconds` (NV) | Não (Job falha por `DeadlineExceeded`) |
| Argo | n/a | `activeDeadlineSeconds` (NV) | `retryStrategy` |

Timeout não cancela efeitos já realizados; o job continua precisando de idempotência.

---

## Síntese: E vs X vs U

- **E**: forte onde há persistência replicada e confirmada (RabbitMQ quorum + confirms, Temporal, etcd); fraco em Redis sem AOF.
- **X**: at-most-once (Celery default) ou at-least-once; nenhuma ferramenta entrega "exatamente uma execução" sob falha.
- **U**: sempre da aplicação.

Experimentos concretos para validar cada linha: [[Plano-de-Benchmark]] (A a F).

Validação cruzada 2026-11-17: comportamentos de Celery (acks_late, reject_on_worker_lost, delivery limit 20, visibility_timeout 1 h), K8s Jobs/CronJobs e Temporal citados aqui conferem com a documentação oficial. Ver [[Validacao-Cruzada]].
