---
title: Shortlist
type: decision
category: decision
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - shortlist
  - decisao
sources:
  - https://docs.celeryq.dev/en/stable/userguide/workers.html
  - https://docs.temporal.io/temporal-service/persistence
  - https://docs.hatchet.run/home/cron-runs
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
  - https://pypi.org/pypi/celery/json
---

# Shortlist (3 a 5 soluções)

Base: [[Matriz-Ponderada]], [[Matriz-Comparativa]], [[Criterios-de-Decisao]]. Decisão final: [[Recomendacao-Arquitetural]]. Arquitetura: [[Arquitetura-Proposta]]. Pendências Dell: [[Pendencias-Infraestrutura]].

> [!warning] Dell não confirmada
> Todos os campos "Adequação à Dell" abaixo são **Não confirmada / pendente de validação interna**, salvo menção de "Documentada publicamente" (fato público sobre o produto) ou "Possibilidade técnica de implantação" (nada contradiz, mas ninguém verificou o KOB).

## Resumo

> [!info] Atualização pós-análise do código (2026-11-17): tabela revisada
> A tabela abaixo já traz as notas **revisadas** de [[Matriz-Ponderada]] seção 7 (entre parênteses, a nota da rodada 1). A opção **S0** foi acrescentada. Os textos das soluções 1 a 5 (mais abaixo) são da rodada 1 e foram preservados; as correções estão na seção "Atualização pós-análise do código" no fim desta nota.

| # | Solução | Cenário em que ela se aplica | Nota A / B (rodada 1) | Papel |
|---|---|---|---|---|
| 0 | **S0: endurecer o código atual** (runner próprio atrás de interface `JobQueue.claim/ack/nack`, claim com lease no SQL Server) | A e B; independe de RabbitMQ/PostgreSQL/CRDs | 3,91 / 3,57 (nova) | **Recomendada como fase 1** (faseada; ver [[Recomendacao-Arquitetural]]) |
| 1 | **Celery + RabbitMQ + catálogo de jobs no SQL Server** (dispatcher + Beat único ou CronJob) | A (se RabbitMQ aprovável) e B | 3,27 / 3,54 (3,35 / 3,62) | **Evolução condicional (S1)**; era "Recomendada" na rodada 1 |
| 2 | **Fila própria sobre SQL Server + CronJob** (workers com claim `READPAST`) | A (se nenhum serviço novo for aprovado) | 3,83 / 3,49 (3,55 / 3,16) | Mesma família do S0 (S0 é o caminho incremental); piso de viabilidade; Plano C |
| 3 | **Procrastinate** (PostgreSQL) | A ou B se só houver PostgreSQL | 2,94 / 3,20 (sem mudança) | Plano B1 |
| 4 | **Temporal** (self-hosted com PostgreSQL/MySQL) | B, ou se a Dell já oferecer Temporal | 2,82 / 3,56 (3,10 / 3,89) | Evolução se workflows longos e pause nativo forem **centrais**; empate em B |
| 5 | **Hatchet** (Postgres) | B | 3,10 / 3,40 (sem mudança) | Alternativa mais leve ao Temporal; risco 0.x; rate limit global nativo |

Variante da 1: **Celery + Redis** (3,20 / 3,40; antes 3,28 / 3,48) entra como Plano B2 se só Redis estiver disponível (ver [[Celery-Redis]]). Notas = julgamento, não medição.

Nenhuma solução atende sozinha a todos os requisitos: "limite de concorrência por tipo", "pause de fila" e "catálogo/status/progresso por API" exigem **tabela de jobs no SQL Server** nas soluções 1, 2 e (parcialmente) 3. Temporal e Hatchet cobrem mais, ao custo de banco novo e operação.

## 1. Celery + RabbitMQ + catálogo no SQL Server

**Por que foi selecionada**: maturidade (Celery 5.7.0, BSD-3-Clause, confirmado no PyPI; ~29 mil estrelas `[OFICIAL, via [[Comparativo-Task-Queues]]]`), ecossistema de monitoramento (Flower, OTel), robustez à escolha de pesos (top 2 em 9 de 9 variantes na [[Matriz-Ponderada]]), pouca mudança no código existente (continua Python/FastAPI), e só **um** serviço novo (RabbitMQ). Ver [[Celery]], [[Celery-RabbitMQ]].

**Requisitos bem atendidos** (Nativo/Configurável): fila e distribuição entre múltiplos workers e réplicas; retry com backoff e jitter; time limit hard/soft; prioridade (classic queues com `x-max-priority`); execução sob demanda; separação API/workers; Flower + Prometheus (via Flower).

**Exigem implementação adicional** (com o catálogo no SQL Server):
- Limite global e **por tipo**: dispatcher que só publica no broker jobs até o limite do tipo (Celery não tem; `rate_limit` é por worker, confirmado).
- Pause/resume de **fila** (dispatcher para de despachar). Pause de **execução em curso**: não suportado (só pontos de checagem cooperativos).
- Cancelar em execução: flag no catálogo verificada pela tarefa; `revoke(terminate=True)` mata o processo filho e a lista de revogados é em memória (confirmado), então serve só como último recurso.
- Cron sem duplicar: um Beat com `replicas: 1` ou CronJob K8s + chave de disparo única (`eod:{data}`).
- Status/progresso consultável e excluir job: tabela `job` (o `PENDING` do result backend é ambíguo).
- Idempotência de efeitos ([[Idempotencia]]): obrigatória; `acks_late` + `reject_on_worker_lost` torna a execução at-least-once.

**Riscos**: padrões do Celery são at-most-once (ack antes de executar) `[OFICIAL]`; quorum queues descartam após 20 redeliveries `[OFICIAL]`; muitos settings com interação entre pool, broker e feature; metadado de Python inconsistente na 5.7 (>=3.10 vs 3.11+) a checar; RabbitMQ com licença MPL 2.0 mas edição comercial à parte `[OFICIAL via [[Licencas-e-Custos]]]`; Beat é ponto único.

**Infraestrutura**: RabbitMQ (quorum queues, vhost dedicado; gerenciado ou autohospedado, o Cluster Operator exige CRDs), Deployments de API, worker, Beat (1 réplica) e Flower; SQL Server já existente. Sem banco novo.

**Complexidade de adoção**: média-alta `[INFERENCIA]`; o grosso do trabalho é o catálogo + dispatcher + reconciliador, não o Celery.

**Vantagens**: mais pessoas conhecem; migração incremental (strangler); broker substituível porque o catálogo é a fonte da verdade. **Desvantagens**: 4-5 componentes; cancelamento bruto; código próprio de catálogo.

**Adequação à Dell**: RabbitMQ gerenciado: Não confirmada. RabbitMQ autohospedado no KOB: Possibilidade técnica de implantação (operador com CRDs; Não confirmada). Imagem aprovada: Não confirmada ([[Imagens-Aprovadas]]). Licença MPL: Documentada publicamente; política Dell Não confirmada.

## 2. Fila própria sobre SQL Server + CronJob

**Por que foi selecionada**: é a **única opção sem serviço de estado novo**, portanto é o piso de viabilidade se a Dell só aprovar o SQL Server já usado. Também é o resultado melhor da matriz no cenário A base (3,55), embora em empate técnico com a solução 1. Não é um produto; é um desenho.

**Como funciona**: API insere linha `job` (idempotência por índice único); workers em Deployment próprio fazem claim (`UPDLOCK, READPAST`), lease + heartbeat, fencing por `attempt`, reaper; CronJob K8s (`concurrencyPolicy: Forbid`, `timeZone` estável desde 1.27, ambos confirmados) insere os disparos periódicos. Detalhes em [[Arquitetura-Proposta]] e [[Recuperacao-de-Falhas]].

**Atende bem**: tudo é possível porque a tabela é sua: prioridade, limite global/por tipo (contagem sob lock), pause de fila, cancelar (flag), excluir, status, progresso, integração FastAPI, sem broker.

**Exige implementação adicional**: praticamente tudo (retry/backoff, timeout, dispatch, métricas, UI/consulta). É código de infraestrutura a manter, justamente o problema descrito em [[Problema-Atual]], só que fora do processo da API.

**Riscos**: bugs de concorrência (o SQL Server tem histórico de armadilhas com `MERGE` `[COMUNIDADE, não verificado]`); `READPAST` não funciona com `READ_COMMITTED_SNAPSHOT` sem `READCOMMITTEDLOCK` `[OFICIAL via [[Idempotencia]]]`; polling carrega o SQL Server de negócio; sem UI; baixa manutenibilidade a longo prazo.

**Infraestrutura**: nenhuma nova além de Deployments e CronJob. **Complexidade de adoção**: média (esforço de código alto, operação baixa). **Vantagens**: zero dependência nova; controle total. **Desvantagens**: reinventar fila; só vale a pena se nada puder ser aprovado.

**Adequação à Dell**: Possibilidade técnica de implantação (usa só SQL Server existente, imagem Python do backend e CronJob); `batch/v1` liberado no KOB: Não confirmada; carga extra no SQL Server precisa de aprovação do DBA: Não confirmada.

## 3. Procrastinate (PostgreSQL)

**Por que foi selecionada**: resolve nativamente os pontos mais difíceis do Celery: cron sem duplicar com várias réplicas (o banco garante 1x por período), `lock`/`queueing_lock`, cancelamento cooperativo (`abort=True`), retry exponencial, estado em SQL consultável, sem broker. MIT, 3.11.0 `[OFICIAL via [[Procrastinate]]]`.

**Atende bem**: prioridade (com risco de starvation), cron + timezone, cancelar pendente e em execução (cooperativo), excluir, retry, durabilidade.

**Exige implementação adicional**: pause/resume (não encontrado), timeout (não encontrado), recuperação de jobs travados (tarefa periódica `retry_stalled_jobs` própria; não é automática `[OFICIAL]`), limite global por tipo (só via filas e locks), UI e métricas, progresso.

**Riscos**: **PostgreSQL obrigatório** (restrição central: um segundo banco, sem transação com o SQL Server, exige outbox); comunidade pequena (~90 contribuidores); cron só roda com worker ativo e atraso >10 min não é recuperado por padrão; sem guia FastAPI.

**Infraestrutura**: PostgreSQL 13+ (gerenciado ou autohospedado) + workers. **Complexidade**: média. **Adequação à Dell**: PostgreSQL gerenciado: Não confirmada; autohospedado: Possibilidade técnica de implantação; licenças MIT/PostgreSQL: Documentada publicamente.

## 4. Temporal

**Por que foi selecionada**: melhor cobertura nativa: durable execution, schedules com timezone e overlap policy, cancel gracioso, Workflow Pause (1.30+), Query para progresso, retry/timeouts, UI. Líder em B (3,89). Servidor v1.32.2 MIT `[OFICIAL via [[Temporal]]]`. Ver também [[Comparativo-Orchestrators]].

**Exigem implementação adicional**: limite por tipo (Task Queues separadas ou semáforo; Parcial), idempotência das Activities (at-least-once), heartbeat para cancelar activity em execução, guia FastAPI (não há oficial), exclusão (não verificada).

**Riscos**: **SQL Server não é suportado** (confirmado: Cassandra, PostgreSQL, MySQL, SQLite dev) então banco novo; 4 serviços + banco para operar; curva (determinismo e versionamento de workflows); Workflow Pause recente e pré-release/convite no Cloud `[OFICIAL]`; **Temporal Cloud é SaaS externo** (provável bloqueio de segurança `[HIPOTESE]`).

**Infraestrutura**: frontend, history, matching, worker + UI + PostgreSQL/MySQL (+ ES opcional), Helm, workers Python. **Complexidade**: alta. **Adequação à Dell**: Temporal interno: Não confirmada; self-hosted no KOB: Possibilidade técnica de implantação; MIT: Documentada publicamente.

**Veredito**: excessivo se o problema for "fila com limites e cron"; justificado se aparecerem análises multi-etapa longas que precisem retomar do ponto de falha, pause de execução real ou um Temporal já operado pela Dell.

## 5. Hatchet

**Por que foi selecionada**: o melhor equilíbrio "fila + concorrência por tipo + cron + UI + Prometheus" com **apenas Postgres**: chave CEL com `max_runs`, retries, cancelamento cooperativo, OTel. MIT, v0.114.2 `[OFICIAL via [[Hatchet]]]`.

**Exigem implementação adicional**: timezone (cron só UTC, confirmado), pause/resume (não verificado), prioridade (3 níveis, só no mesmo workflow), timeouts (não verificados).

**Riscos**: **0.x** (API pode mudar), comunidade bem menor, ticks de cron perdidos com engine fora não são repostos (confirmado), sem benchmark independente, Postgres novo.

**Infraestrutura**: engine + API + dashboard + Postgres (+ RabbitMQ opcional); Helm. **Complexidade**: média. **Adequação à Dell**: Não confirmada; self-hosted no KOB: Possibilidade técnica de implantação.

## Descartadas, e por quê

| Alternativa | Motivo do descarte | Evidência |
|---|---|---|
| Dramatiq + RabbitMQ | Cron, cancelar e UI dependem de pacotes de terceiros; LGPL-3.0+ exige parecer jurídico; comunidade menor; ganho sobre Celery (defaults de retry/ack) não compensa R=2. Pode voltar como substituto de worker se Celery incomodar | [[Dramatiq]], [[Comparativo-Task-Queues]] |
| RQ | Job abandonado vai para Failed sem reexecução; pausa só global; agendamento por fila com failover; v3.0 recente com breaking changes | [[RQ]] |
| Celery + Redis como principal | Mesma API, garantias mais fracas (visibility timeout 1 h, RDB/AOF, eviction); licença do Redis variável. Mantido apenas como Plano B2 | [[Celery-Redis]] |
| Taskiq | 0.x; scheduler único; sem cancelamento; ack padrão incerto (divergência core vs aio-pika). Melhor FastAPI async, vale PoC futura | [[Taskiq]] |
| Huey | At-most-once explícito, sem acks; cancelamento só antes de iniciar | [[Huey]] |
| SAQ | Pré-1.0, evidência de garantias baixa; benchmarks do próprio projeto inconsistentes | [[SAQ]] |
| APScheduler | Não é fila; 3.x sem coordenação multi-réplica; 4.x alfa. Só como gatilho auxiliar | [[APScheduler]] |
| Prefect | Sem durabilidade intra-flow, cancelamento depende do worker (relatos de CANCELLING presa), funcionalidades corporativas atrás do Cloud pago; banco novo | [[Prefect]] |
| Airflow | Voltado a pipelines batch; MSSQL removido no 2.9.0 (não re-verificado); pesado; cancelamento fraco | [[Airflow]] |
| Argo Workflows | Exige CRDs cluster-scoped (aprovação Dell), pod por job, controller único, integração FastAPI por REST; bom só se o KOB já o oferecer | [[Argo-Workflows]] |
| Restate | BUSL 1.1; cron sem suporte Python nativo; concorrência/prioridade não verificadas | [[Restate]] |
| K8s Jobs/CronJobs puros | Sem fila, prioridade, limite global, status de negócio; exigiria camada de controle + Kueue (CRDs). **Reaproveitado** só como gatilho de cron nas soluções 1 e 2 | [[Kubernetes-Jobs]] |
| BullMQ | Não é Python e **não foi avaliado** por nenhum agente (nenhuma nota existe); sem justificativa arquitetural identificada. Lacuna registrada | [[Instrucoes-Originais]] seção 5 |

## Atualização pós-análise do código (2026-11-17)

Base: [[AVALIACAO_MIGRACAO_JOBS]] (dado interno; citações não reverificadas; confiança média-baixa), [[Opcao-Endurecer-Codigo-Atual]], [[Matriz-Ponderada]] seção 7.

### Correções ao texto da rodada 1

| Afirmação da rodada 1 | Estado agora |
|---|---|
| Solução 1: "Cron sem duplicar: um Beat `replicas: 1`..." e "idempotência por índice único" como trabalho novo | **Parcialmente obsoleto**: o código já tem índice único `(schedule_name, business_date)` e `INSERT` com `IntegrityError`; a trava de agendamento já existe |
| Solução 1: "Status/progresso e exclusão: tabela `job`" como construção nova | **Parcialmente obsoleto**: a tabela `jobs` (`status`, `stage`, `progress`, `owner_id`, `heartbeat_at`) e as rotas de listar, detalhar e excluir já existem; o catálogo seria uma **evolução** dela, não uma criação |
| Solução 1: "Pausar execução em curso: não suportado" como limitação aceitável | **Requisito real**: o código já pausa/retoma execução em curso (cooperativo). Qualquer opção precisa **preservar** isso (flag no catálogo lida nos mesmos checkpoints) |
| Solução 2: "reintroduz a dívida do problema atual" e "recria o que o backend já faz" | **Meia-verdade**: o backend já faz persistência, heartbeat, recovery e trava única; o que falta é pequeno e específico (claim com lease, cancel cross-instance, timeout, prioridade, drenagem, RPM global). A dívida de manutenção do runner próprio continua um risco real |
| Solução 4: pause nativo como vantagem decisiva | **Atenuada**: o pause de Activity do Temporal interrompe no próximo heartbeat e exige checkpoint ([[Cancelamento-e-Pausa-Cooperativos]]); não "congela". O pause atual do código é cooperativo equivalente |
| Soluções 1, 4 e 2: limite de concorrência global | **Falta cobrir RPM do LLM** (45 por processo): nenhuma solução entrega sozinha, exceto Hatchet (rate limit global nativo, escopo multi-worker não confirmado) ([[Limite-Global-de-Taxa-LLM]]) |
| Soluções 1, 4: workers "mesma imagem" | **Whisper local e modelos** no mesmo processo (pod de 4-8 Gi): perfis de worker precisam ser desenhados ([[Workers-com-Modelos-Locais]]) |

### S0 na shortlist: o que é e quando basta

- **O que é**: manter o runner próprio e fechar os gaps confirmados: claim atômico com lease (`UPDLOCK, READPAST, ROWLOCK` + `OUTPUT`), `cancel_requested`/`pause_requested` lidos nos `signal.check()` existentes, `deadline_at`, prioridade, drenagem em SIGTERM, limitador de RPM global, API e worker em Deployments separados. Detalhe, fontes e limitações: [[Opcao-Endurecer-Codigo-Atual]].
- **Vantagens**: nenhum componente novo (viabilidade Dell não depende de RabbitMQ, PostgreSQL ou CRDs, apenas do DBA); menor complexidade de migração medida (a família S2 = 3,40); reuso de heartbeat, recovery, checkpoint e contrato da API; evolução para Celery sem retrabalho se o claim ficar atrás de `JobQueue`.
- **Desvantagens**: código de infraestrutura próprio a manter (bus factor); sem UI de filas, retry/DLQ genéricos ou métricas prontas; polling no SQL Server compartilhado; claim exige teste de concorrência com SQL Server real (a suíte atual exige SQL Server e **não foi executada**); RCSI desligado hoje (`READPAST` funciona direto, mas com RCSI ligado exige `READCOMMITTEDLOCK`).
- **Basta se** `[HIPOTESE]`: poucos tipos de job, volume baixo a moderado (jobs longos, poucos por dia), 2 a 3 workers, equipe aceita manter o runner, infra nova inviável ou lenta de aprovar.
- **Migrar para S1 (Celery + RabbitMQ) se**: surgirem vários tipos de tarefa curta, necessidade de filas por perfil com autoscaling por fila, ETA/rate limit/retry prontos, ou dor de manutenção do runner. **Migrar para Temporal se**: workflows longos multi-etapa, timers duráveis, signals/queries e histórico auditável forem requisitos centrais e a Dell puder operar o servidor.

### Resultado da reavaliação

Em A, S0/S2 lideram; em B há empate de três vias (S0 3,57; Temporal 3,56; Celery + RabbitMQ 3,54). **A shortlist de 5 + S0 não escolhe por popularidade nem por completude**: a mudança de papel do Celery + RabbitMQ (de "Recomendada" para "evolução condicional") decorre de duas evidências de código (dor menor do que o briefing e pause de execução já existente) e da complexidade de migração medida (S1 = 3,90 contra S2 = 3,40), com as ressalvas de que as notas são julgamento e a avaliação do código tem confiança média-baixa. Plano faseado e árvore de decisão: [[Recomendacao-Arquitetural]].
