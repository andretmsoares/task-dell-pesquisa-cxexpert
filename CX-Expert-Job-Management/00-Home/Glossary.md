---
title: Glossário
type: reference
category: reference
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - glossario
sources: []
---

# Glossário técnico

Definições usadas no vault. Cada termo aponta para as notas que o aprofundam. Voltar: [[Home]]. Padrão de escrita: [[Padrao-de-Documentacao]]. Os termos são definições gerais da área; o comportamento específico de cada ferramenta está nas notas indicadas, com seus rótulos de evidência.

## 1. Mensageria e filas

**Broker**: serviço que recebe, guarda e entrega mensagens entre produtores e consumidores (RabbitMQ, Redis usado como fila). Sozinho ele não agenda, não pausa e não cancela jobs (esclarecimento do briefing em [[Problema-Atual]]). Ver [[Celery-RabbitMQ]], [[Celery-Redis]].

**Worker**: processo que consome tarefas e as executa. Separado da API no desenho proposto ([[Arquitetura-Proposta]]). Ver [[Celery]].

**Produtor / consumidor**: quem publica a mensagem (a API) e quem a processa (o worker).

**Fila (queue)**: estrutura ordenada de mensagens à espera de consumo. Ver [[Comparativo-Task-Queues]].

**Ack / nack**: confirmação (ack) ou rejeição (nack) de uma mensagem pelo consumidor ao broker. Ack remove a mensagem; nack/reject pode devolvê-la à fila ou descartá-la. Ver [[Garantias-de-Execucao]], [[Celery-RabbitMQ]].

**acks_late**: opção do Celery que adia o ack para depois da execução da tarefa (por padrão o ack é antes, o que dá comportamento at-most-once). Combinada com `reject_on_worker_lost`, aproxima at-least-once. Ver [[Celery]], [[Garantias-de-Execucao]].

**Prefetch**: quantas mensagens o broker entrega a um consumidor antes de receber ack. Prefetch alto concentra trabalho em um worker e prejudica a distribuição de tarefas longas. Ver [[Celery-RabbitMQ]].

**Visibility timeout**: tempo que uma mensagem não confirmada fica "invisível" antes de ser reentregue (padrão de 1 h no Celery com Redis). Tarefas mais longas que isso podem ser executadas duas vezes. Ver [[Celery-Redis]].

**Dead-letter queue (DLQ)**: fila para onde vão mensagens rejeitadas, expiradas ou que excederam tentativas, para análise posterior. Ver [[Cenarios-de-Falha]], [[Recomendacao-Arquitetural]] (quorum descarta após 20 redeliveries sem dead-letter).

**Quorum queue**: tipo de fila replicada do RabbitMQ (Raft), voltada a durabilidade e segurança de dados; tem limite de redeliveries e tratamento de prioridade diferente das classic queues. Ver [[Celery-RabbitMQ]], [[Garantias-de-Execucao]].

**Publisher confirm**: confirmação do broker ao produtor de que recebeu e persistiu a mensagem. Sem ela, há risco de perder mensagem na publicação. Ver [[Cenarios-de-Falha]], [[Recomendacao-Arquitetural]] (divergência 9).

**Persistência (AOF/RDB)**: mecanismos do Redis para gravar dados em disco. Ver [[Celery-Redis]].

**Eviction (`noeviction`)**: política de remoção de chaves do Redis sob pressão de memória; para filas deve ser `noeviction`. Ver [[Celery-Redis]].

**Beat**: agendador periódico do Celery que publica tarefas; deve existir uma única instância por agenda. **RedBeat**: Beat com agenda no Redis e lock distribuído. Ver [[Celery]], [[Celery-Redis]].

**Result backend**: onde o Celery guarda o resultado/estado de uma tarefa; o estado `PENDING` é ambíguo (desconhecido ou aguardando). Ver [[Celery]].

## 2. Garantias de entrega e execução

**At-most-once**: no máximo uma vez; pode perder, não duplica. **At-least-once**: pelo menos uma vez; não perde, mas pode duplicar. **Exactly-once**: exatamente uma vez; na prática só se obtém **efeito único** combinando at-least-once com idempotência. Ver [[Garantias-de-Execucao]], [[Idempotencia]].

**Garantia de entrega vs execução vs efeito único**: entrega é da mensagem ao consumidor; execução é da tarefa rodar; efeito único é o resultado no sistema de negócio acontecer uma só vez. Não confundir ([[Padrao-de-Documentacao]]).

**Idempotência**: executar a mesma operação várias vezes produz o mesmo efeito de uma. Técnicas: chave de idempotência com índice único, upsert, verificação de estado, fencing. Ver [[Idempotencia]].

**Chave de idempotência**: identificador estável (por exemplo `eod:{data}`) usado para recusar ou reconhecer duplicatas.

**Outbox / inbox**: padrão em que o evento/mensagem é gravado na mesma transação do dado de negócio (outbox) e publicado depois por um processo separado; o inbox registra mensagens já processadas para deduplicar. Resolve o problema de duas gravações (banco + broker) sem transação distribuída. Ver [[Idempotencia]], [[Arquitetura-Proposta]], [[Recomendacao-Arquitetural]] (Procrastinate + outbox).

**Dual write**: gravar em dois sistemas (SQL Server e broker) sem atomicidade; gera "job fantasma" ou mensagem sem linha. Ver [[Cenarios-de-Falha]].

**Reconciliador**: rotina que compara o catálogo de jobs com o broker e reenfileira ou marca falhas. Ver [[Recuperacao-de-Falhas]], [[Recomendacao-Arquitetural]].

## 3. Recuperação e coordenação

**Lease**: reserva temporal de um job por um worker; expira se o worker não renová-la. **Heartbeat**: sinal periódico que renova a lease ou prova que o worker está vivo. **Reaper**: processo que recolhe jobs com lease vencida. Ver [[Recuperacao-de-Falhas]].

**Fencing (token / `attempt`)**: número crescente associado a cada tentativa; escritas de tentativas antigas ("zumbis") são rejeitadas. Ver [[Idempotencia]], [[Arquitetura-Proposta]].

**Claim com `READPAST`/`UPDLOCK`**: no SQL Server, técnica para workers reservarem linhas sem bloquear uns aos outros; atenção a `READ_COMMITTED_SNAPSHOT`. Ver [[Idempotencia]].

**Job preso em running / zumbi**: job cujo worker morreu sem atualizar o estado. Ver [[Cenarios-de-Falha]], [[Recuperacao-de-Falhas]].

**Rollout / graceful shutdown**: troca de pods durante a qual o worker recebe SIGTERM; define-se `terminationGracePeriodSeconds` e, no Celery, `worker_soft_shutdown_timeout`. Ver [[Cenarios-de-Falha]].

**Poison message ("tarefa veneno")**: mensagem que sempre falha e fica reentrando. Ver [[Recomendacao-Arquitetural]].

## 4. Retry e tolerância a falhas

**Retry**: nova tentativa após falha. **Backoff exponencial**: intervalos crescentes entre tentativas. **Jitter**: aleatoriedade somada ao intervalo para evitar rajadas sincronizadas (thundering herd). Ver [[Retry-e-Backoff]].

**Timeout (soft/hard)**: limite de tempo; o soft levanta exceção tratável, o hard encerra o processo. Ver [[Celery]], [[Retry-e-Backoff]].

**Circuit breaker**: interrompe chamadas a uma dependência que falha repetidamente. **Rate limit**: limite de taxa (no Celery, por worker, não global). Ver [[Comparativo-Task-Queues]].

**Backpressure**: mecanismo para o consumidor limitar a entrada quando saturado.

**Starvation**: tarefas de baixa prioridade nunca executam. Ver [[Procrastinate]].

## 5. Controle do ciclo de vida (operações diferentes)

**Pausar uma fila**: parar de despachar/consumir novas mensagens de uma fila; o que já executa continua. **Pausar um worker**: o processo para de pegar tarefas (ex.: `cancel_consumer`). **Suspender um workflow**: congelar uma execução durável (Workflow Pause no Temporal 1.30+; `suspend` em Job do Kubernetes envia SIGTERM). **Cancelar uma execução**: pedir (cancel, cooperativo) ou forçar (terminate/kill) o fim de uma execução em curso. Ver [[Requisitos-Funcionais]], [[Comparativo-Orchestrators]], [[Comparativo-Task-Queues]].

**Cancel vs terminate**: no Temporal, cancel é um pedido gracioso que o código trata (activity precisa de heartbeat para perceber); terminate mata sem cleanup. No Celery, `revoke(terminate=True)` mata o processo filho. Ver [[Temporal]], [[Celery]].

**Cancelamento cooperativo**: o código da tarefa verifica uma flag/sinal e encerra por conta própria. Ver [[Procrastinate]], [[Hatchet]].

**Overlap policy / `concurrencyPolicy`**: o que fazer quando a próxima execução agendada chega com a anterior ainda rodando (Skip, Forbid, Replace, Allow). Ver [[Temporal]], [[Kubernetes-Jobs]].

**Catchup / `startingDeadlineSeconds`**: janela em que execuções perdidas ainda são recuperadas. Ver [[Temporal]], [[Kubernetes-Jobs]].

## 6. Orquestração

**Task queue (fila de tarefas)**: biblioteca/serviço para executar funções de forma assíncrona (Celery, RQ, Dramatiq). **Orquestrador de workflows**: coordena várias etapas com estado, dependências e recuperação (Temporal, Airflow, Argo). Ver [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]].

**Durable execution (execução durável)**: o estado da execução é persistido (histórico de eventos) e retomado do ponto de falha após queda do processo. Ver [[Temporal]], [[Restate]].

**Event history / replay / determinismo**: o Temporal reexecuta o código do workflow sobre o histórico, o que exige código determinístico e versionamento. Ver [[Temporal]].

**Workflow, Activity, Signal, Query, Update (Temporal)**: workflow é a orquestração durável; activity é a unidade com efeito colateral (at-least-once); signal envia dado ao workflow; query lê estado; update é uma mensagem com resposta. Ver [[Temporal]].

**Schedule**: agendamento do Temporal com timezone e overlap policy. **CronJob**: recurso do Kubernetes que cria Jobs por cron. Ver [[Temporal]], [[Kubernetes-Jobs]].

**DAG**: grafo acíclico dirigido de tarefas (Airflow). Ver [[Airflow]].

**Work pool / worker pool (Prefect)**: agrupamento de workers que executam flows. Ver [[Prefect]].

**Catálogo de jobs ("catalog-first")**: tabela no SQL Server que é a fonte da verdade do ciclo de vida do job, independente do broker. Ver [[Recomendacao-Arquitetural]], [[Arquitetura-Proposta]].

**Dispatcher**: componente que lê o catálogo e publica no broker respeitando prioridade e limites. Ver [[Arquitetura-Proposta]].

**Strangler**: estratégia de migração incremental, substituindo partes do sistema antigo aos poucos. Ver [[Plano-de-Migracao]].

## 7. Kubernetes e infraestrutura

**Job (K8s)**: recurso que roda pods até a conclusão; `backoffLimit`, `activeDeadlineSeconds`, `ttlSecondsAfterFinished`. **CronJob**: Job periódico. Ver [[Kubernetes-Jobs]].

**CRD (CustomResourceDefinition)**: extensão da API do Kubernetes; é cluster-scoped e normalmente exige aprovação do time do cluster. **Operador**: controlador que gerencia um software por meio de CRDs (RabbitMQ Cluster Operator, Argo, Kueue). Ver [[KOB]], [[Argo-Workflows]], [[Licencas-e-Custos]].

**Kueue**: sistema de filas de jobs em lote para o Kubernetes (admissão, quotas, prioridade); depende de CRDs. Ver [[Kubernetes-Jobs]], [[KOB]].

**Helm chart**: pacote de manifests do Kubernetes. **StatefulSet / PVC / StorageClass**: recursos de estado e armazenamento. **PodDisruptionBudget (PDB)**: limite de interrupções voluntárias de pods.

**KOB**: o Kubernetes onde o CX Expert roda (detalhes da Dell não confirmados). **DDC (Dell Digital Cloud)**: catálogo de serviços gerenciados da Dell (não confirmado). Ver [[KOB]], [[DDC]], [[Servicos-Gerenciados]], [[Imagens-Aprovadas]], [[Pendencias-Infraestrutura]].

**Chargeback / FinOps**: cobrança interna por uso de recursos. Ver [[Licencas-e-Custos]].

## 8. Licenças

**BSD-3, MIT, Apache-2.0, MPL 2.0**: licenças permissivas ou de copyleft fraco por arquivo. **LGPL**: copyleft fraco (Dramatiq). **AGPL, SSPL, RSAL, BUSL**: licenças com restrições de rede/uso comercial (Redis recentes, Restate BUSL 1.1). Ver [[Licencas-e-Custos]], [[Dramatiq]], [[Restate]].

## 9. Observabilidade e desempenho

**Métrica**: medida numérica (latência, throughput, profundidade de fila). **SLI/SLO**: indicador e meta de nível de serviço. **Prometheus / Grafana / OpenTelemetry**: coleta de métricas, dashboards e tracing. **Flower**: UI e métricas do Celery. Ver [[Metricas]], [[Celery]].

**Throughput / latência (p50, p90)**: vazão e percentis de tempo. **No-op benchmark**: benchmark com tarefas triviais, que mede overhead e não reflete o comportamento sob carga real. Ver [[Benchmarks]], [[Plano-de-Benchmark]].

**MTTR**: tempo médio de recuperação. **PoC**: prova de conceito. Ver [[Plano-de-Benchmark]], [[Pendencias-Infraestrutura]].

## 10. Rótulos usados nas notas

`[OFICIAL]`, `[BENCHMARK-INDEP]`, `[COMUNIDADE]`, `[INFERENCIA]`, `[HIPOTESE]`, `[DELL-NAO-CONFIRMADO]` e a classificação Nativo / Configurável / Implementação adicional / Parcial / Não suportado estão definidos em [[Padrao-de-Documentacao]]. Resumo da metodologia: [[Research-Overview]].
