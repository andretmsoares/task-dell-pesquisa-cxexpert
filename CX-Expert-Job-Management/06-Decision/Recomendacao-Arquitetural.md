---
title: Recomendação Arquitetural
type: decision
category: decision
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - recomendacao
  - decisao
  - arquitetura
sources:
  - https://kubernetes.io/docs/concepts/workloads/controllers/job/
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
  - https://docs.temporal.io/temporal-service/persistence
  - https://docs.celeryq.dev/en/stable/userguide/workers.html
  - https://docs.hatchet.run/home/cron-runs
  - https://pypi.org/pypi/celery/json
---

# Recomendação Arquitetural

Base: [[Criterios-de-Decisao]], [[Matriz-Comparativa]], [[Matriz-Ponderada]], [[Shortlist]]. Desenho: [[Arquitetura-Proposta]]. Perguntas à Dell: [[Pendencias-Infraestrutura]]. Contexto: [[Problema-Atual]], [[Arquitetura-Atual-CX-Expert]].

> [!warning] Status: recomendação condicional
> A Dell **não foi confirmada** (nenhum acesso a KOB, DDC, Confluence). A recomendação abaixo é a melhor decisão **sob incerteza**, com plano B explícito. Não é uma decisão final: ela deve ser reavaliada quando as respostas de [[Pendencias-Infraestrutura]] chegarem.

> [!info] Atualização pós-análise do código (2026-11-17): a recomendação mudou
> O código do CX Expert foi analisado **por leitura** por outro agente ([[AVALIACAO_MIGRACAO_JOBS]]; citações não reverificadas, suíte não executada, cobertura não medida, confiança média-baixa). A seção 1 abaixo é a **recomendação da rodada 1** (catalog-first com Celery + RabbitMQ como executor) e foi preservada. **A recomendação vigente é a da seção 8**: caminho faseado que começa por endurecer o código atual (S0) atrás de uma interface `JobQueue`, com Celery + RabbitMQ (S1) e Temporal (S3) como evoluções condicionais a gatilhos explícitos. Onde as seções 1 a 7 divergirem da seção 8, vale a seção 8.

## 1. Recomendação (rodada 1, sem acesso ao código)

**Adotar uma arquitetura "catalog-first": o SQL Server passa a ser a fonte da verdade do ciclo de vida dos jobs (tabela `job` com chave de idempotência, lease, estado, progresso, flags de cancelamento/pausa), e a execução é delegada a workers fora do processo da API. O executor preferido é Celery + RabbitMQ (quorum queues), com um dispatcher que aplica prioridade e limites antes de publicar no broker, e com agendamentos feitos por Kubernetes CronJob (ou um único Beat) que apenas inserem jobs com chave de disparo única.**

Por que assim, e não "escolher um produto":
1. **Nenhuma ferramenta atende sozinha** (ver [[Matriz-Comparativa]]). Limite por tipo, pause de fila, catálogo e progresso exigem tabela própria nas soluções de fila; e SQL Server não é suportado por nenhuma ferramenta como backend (restrição central, confirmada para Temporal). Logo a tabela no SQL Server é necessária em qualquer caso e é o que torna a escolha de broker **reversível**.
2. Dá o melhor equilíbrio sob incerteza: Celery+RabbitMQ ficou no top 2 em todas as 9 variantes de pesos ([[Matriz-Ponderada]]; *afirmação da rodada 1, **retirada** na rodada 2: ver seção 8*), exige **um** serviço novo e mantém o código em Python/FastAPI, com migração incremental.
3. Não escolhe pela completude: o Temporal é o mais completo (3,89 em B), mas exige banco novo (SQL Server não suportado), 4 serviços e mudança de paradigma. Não escolhe pela popularidade: o Celery só é preferido na medida em que o catálogo corrige seus pontos fracos (cancelamento, concorrência por tipo, status).

Balanço pelos sete eixos do briefing:

| Eixo | Avaliação |
|---|---|
| Requisitos | Atende com catálogo; pause de **execução em curso** não é atendido (só pause de fila/agendamento e checkpoints cooperativos) |
| Confiabilidade | `acks_late` + `reject_on_worker_lost` + quorum + reconciliador + idempotência; at-least-once com efeito único via idempotência |
| Complexidade operacional | Média-alta: broker, workers, CronJob/Beat, Flower; a mais frágil do desenho |
| Compatibilidade Dell | Depende de RabbitMQ (ou Redis) aprovado: **Não confirmada** |
| Custo | Só infra; licenças BSD-3 (Celery, confirmada) e MPL 2.0 (RabbitMQ) |
| Migração | Incremental: tabela e API primeiro, depois workers, depois cron ([[Plano-de-Migracao]]) |
| Manutenibilidade | Boa (comunidade); o catálogo/dispatcher é código próprio a manter |

## 2. Árvore de decisão conforme a Dell responder (plano B condicionado)

```mermaid
flowchart TD
    Q0["Perguntas 3, 4, 5, 7, 12 de Pendencias-Infraestrutura"] --> Q1{"RabbitMQ gerenciado ou instalavel?"}
    Q1 -- Sim --> R1["PRINCIPAL: Celery + RabbitMQ + catalogo SQL Server"]
    Q1 -- Nao --> Q2{"Redis gerenciado ou instalavel com AOF e licenca aprovada?"}
    Q2 -- Sim --> R2["PLANO B2: Celery + Redis + catalogo SQL Server"]
    Q2 -- Nao --> Q3{"PostgreSQL gerenciado ou instalavel?"}
    Q3 -- Sim --> R3["PLANO B1: Procrastinate sobre PostgreSQL + outbox"]
    Q3 -- Nao --> R4["PLANO C: fila propria sobre SQL Server + CronJob"]
    R1 --> Q4{"CRDs permitidos E Postgres E requisito de workflow duravel multi-etapa ou pause real?"}
    Q4 -- Sim --> R5["EVOLUCAO: avaliar Temporal ou Hatchet em PoC"]
    Q4 -- Nao --> R6["Manter Celery"]
    Q5{"Dell ja oferece Temporal ou orquestrador interno?"} -- Sim --> R7["Priorizar o servico interno (reavaliar tudo)"]
    Q0 --> Q5
```

Observações sobre a árvore:
- **B2 (Redis)** só se houver AOF, `maxmemory-policy noeviction` e licença aprovada (BSD ≤7.2, Valkey BSD, ou AGPL com parecer jurídico) ([[Licencas-e-Custos]], [[Celery-Redis]]). O catálogo no SQL Server mitiga a perda de mensagens: o reconciliador reenfileira o que estiver `queued` ou com lease vencido.
- **B1 (Procrastinate)** substitui o catálogo no SQL Server pelo estado no PostgreSQL; ainda é preciso um espelho mínimo para o frontend se o SQL Server for a fonte exibida. Aceitar: sem pause, sem timeout nativo, `retry_stalled_jobs` próprio.
- **C (fila própria)** é o piso de viabilidade; só se nada novo for aprovado. Aceitar o custo de manutenção.
- Se a Dell permitir CRDs e Postgres **e** os jobs forem análises multi-etapa longas que precisem retomar do ponto de falha, **Temporal** (completo, mas pesado) ou **Hatchet** (mais leve, 0.x) passam a valer uma PoC. O Temporal Cloud (SaaS) é improvável por política de dados `[HIPOTESE]`.
- Nunca recomendar Airflow, Prefect, Argo, RQ, Dramatiq como principal (justificativas em [[Shortlist]]).

## 3. Decisões que dependem de confirmação interna

| # | Decisão | Depende de (pergunta em [[Pendencias-Infraestrutura]]) | Impacto se negativo |
|---|---|---|---|
| 1 | Qual broker/banco usar | 3, 4, 5 (Redis, RabbitMQ, PostgreSQL gerenciados) e 7 (autoinstalação) | Muda de Celery+RabbitMQ para B2, B1 ou C |
| 2 | Operador RabbitMQ/CRDs | 7, 8 | Sem CRDs: RabbitMQ gerenciado ou StatefulSet manual, ou B2/B1/C |
| 3 | Licença Redis (RSAL/SSPL/AGPL) e LGPL (Dramatiq) | 11, 12 | Valkey; descartar Redis |
| 4 | CronJob e `timeZone` (K8s >= 1.27) disponíveis | Versão do K8s, política batch | Beat único em Deployment `replicas: 1` |
| 5 | Pode criar tabelas de jobs no SQL Server do CX Expert e carga de polling | Equipe do banco | Banco de jobs separado |
| 6 | Existe plataforma corporativa de jobs ou Temporal interno | 6 | Reavaliar tudo |
| 7 | SaaS externo (Temporal/Prefect Cloud) é proibido | 12 | Já assumido como proibido `[HIPOTESE]` |
| 8 | Requisito de "pause" é de fila, agendamento ou execução em curso? | Usuário/produto | Execução em curso empurra para Temporal/Argo |
| 9 | Duração e granularidade das análises; carga real; terminationGracePeriod | Código do CX Expert ([[Avaliacao-Devin]]) | Define se Celery com acks_late é suficiente ou se precisa de checkpoints |

## 4. O que mudaria a recomendação

- Dell oferece Temporal (ou plataforma de jobs) pronto: usar o serviço interno.
- Dell libera CRDs + PostgreSQL e o produto exige retomada de análises longas multi-etapa, pause real ou fan-out de sub-tarefas: Temporal passa a liderar (3,89 em B).
- Equipe muito pequena e carga baixa: "fila própria" ou Celery enxuto; Temporal sai (sensibilidade B com O alto).
- Só existir PostgreSQL: Procrastinate sobe (~3,3 em A).
- Nada novo aprovado: fila própria (Plano C).
- Resultado do [[Plano-de-Benchmark]]/PoCs de falha (matar pod durante análise e durante o ack, rollout, cron com 3 réplicas, cancelar execução, dois workers no mesmo job) contradizer as premissas de confiabilidade.
- Hatchet atingir 1.0 e confirmar pause/timezone: sobe como alternativa ao Temporal.

## 5. Riscos principais e mitigação

| Risco | Mitigação |
|---|---|
| Duplicidade (at-least-once) | Idempotência em 4 níveis ([[Idempotencia]]): índice único na submissão, fencing por `attempt`, upsert, outbox |
| Job fantasma (linha criada, mensagem não publicada) | Reconciliador publica `queued` sem lease; publicação só pelo dispatcher |
| Job preso em `running` | Lease + heartbeat + reaper ([[Recuperacao-de-Falhas]]) |
| Rollout durante análise longa | `terminationGracePeriodSeconds` >= maior job ou etapas curtas com checkpoint; `worker_soft_shutdown_timeout` |
| Beat duplicado | CronJob com `Forbid` + chave única de disparo, ou 1 Beat `Recreate` |
| Quorum descarta tarefa "veneno" após 20 redeliveries | Dead-letter configurado; o reconciliador marca `failed` pelo catálogo |

## 6. Divergências entre agentes/notas

Formato pedido na seção 17 das Instruções. "Agente 1" = Task Queues, "2" = Orquestração, "3" = Infra Dell, "4" = Confiabilidade.

| # | Divergência | Quem afirmou o quê | Evidência | Conclusão adotada |
|---|---|---|---|---|
| 1 | **Parâmetros de K8s Job/CronJob**: verificados ou não? | Agente 2 ([[Kubernetes-Jobs]]) os rotula `[OFICIAL]`; Agente 4 ([[Garantias-de-Execucao]]) diz "não verificado diretamente, vem de conhecimento do modelo"; Agente 3 ([[KOB]]) os marca `[INFERENCIA]` e não verificou `timeZone`, 100 perdidos e históricos | Este agente buscou a doc oficial e leu: `backoffLimit` padrão 6; atraso 10 s, 20 s, 40 s com teto de **10 min**; `activeDeadlineSeconds` prevalece sobre `backoffLimit`; `ttlSecondsAfterFinished`; `suspend` envia SIGTERM; "o mesmo programa pode ser iniciado duas vezes"; CronJob: "dois Jobs ou nenhum", >100 perdidos roda só o mais recente, `timeZone` estável desde v1.27; CronJob estável desde v1.21 | Agente 2 estava certo. Tratar como `[OFICIAL]` (re-verificado 2026-11-17). Corrigir a nota [[KOB]] e a ressalva em [[Garantias-de-Execucao]] |
| 2 | **Licença do Dramatiq** | Agente 3 ([[Licencas-e-Custos]]): Celery, Dramatiq e RQ "licenças permissivas `[INFERENCIA]`"; Agente 1 ([[Comparativo-Task-Queues]]): Dramatiq **LGPL-3.0+**, RQ BSD sem variante confirmada | LGPL é copyleft fraco, não permissiva; Celery BSD-3 confirmado no PyPI por este agente | Adotar Agente 1: Dramatiq LGPL (parecer jurídico); corrigir [[Licencas-e-Custos]] |
| 3 | **Temporal e SQL Server** | Agente 3 ([[Servicos-Gerenciados]]): "não confirmado; thread comunitária antiga"; Agente 2 ([[Temporal]]): "não consta `[OFICIAL]`" | Página oficial de persistência lida por este agente: Cassandra, PostgreSQL, MySQL, SQLite (dev) | Não suportado (confirmado em 2026-11-17) |
| 4 | **Airflow e SQL Server**: "removido no 2.9.0" vs "não testado para HA" | Agente 3 ([[Servicos-Gerenciados]]): suporte a MSSQL **removido** no 2.9.0; Agente 4 ([[Garantias-de-Execucao]], [[Recuperacao-de-Falhas]]): "SQL Server não testado para HA de scheduler" | Duas formulações diferentes (removido vs não testado); este agente **não re-verificou** | Tratar como **não suportado** (conservador); verificar se um dia o Airflow for candidato |
| 5 | **Licença do Temporal servidor** | Agente 3: "MIT segundo fontes secundárias (LICENSE não lido)"; Agente 2: MIT via GitHub | Agente 2 leu o repositório oficial | MIT `[OFICIAL via Agente 2]`; não re-verificado |
| 6 | **Garantia de execução do RQ** | Agente 1: "at-most-once efetivo `[INFERENCIA]`"; Agente 4: "falha visível no registry, sem redelivery automático documentado; `maintenance_interval` 600 s não detalhado" | Ambos sem confirmação; a doc não esclarece morte abrupta do worker | Compatíveis, mas **ambos inferência**: RQ tratado como "falha visível, sem reexecução" até PoC |
| 7 | **Prefect e runs com worker offline** | Doc oficial: timeout automático de 300 s no cancelamento; comunidade/Linen: runs presas em CANCELLING | Agente 2 adotou o oficial com ressalva `[COMUNIDADE]` | Concordo: tratar como risco, testar em PoC se Prefect voltar à lista (não está) |
| 8 | **Prioridade em quorum queues do Celery** | Doc do Celery cita `x-max-priority` (ignorado em quorum); RabbitMQ 4.3+ traz prioridade estrita em quorum | Agente 1 já marcou `[HIPOTESE a validar em PoC]` | Não usar prioridade estrita em quorum sem PoC; ou implementar prioridade no dispatcher (catálogo) |
| 9 | **Publisher confirms no Celery** | Agente 4: "por padrão não usa confirms `[HIPOTESE]`" | Não verificado por ninguém | Com catálogo + reconciliador o risco é coberto; configurar `confirm_publish` e testar |
| 10 | **Pause no Hatchet** | Agente 2: "não verificado"; busca mostra anúncio "Workflow Pause" não aberto | Este agente não abriu o anúncio | Tratar como **não verificado**; não pesa na decisão |
| 11 | **Taskiq ack padrão** | `WHEN_SAVED` no core vs `when_received` no README do aio-pika | Divergência interna do projeto | Descartado; PoC futura |
| 12 | **Metadado Python do Celery 5.7** (nova) | PyPI: `Requires-Python >=3.10`; descrição: "5.7.x roda em 3.11+" | Leitura de pypi.org/pypi/celery/json | Usar Python 3.11+ no CX Expert; confirmar versão do backend atual |
| 13 | **Benchmarks** | [[Benchmarks]] mostra Dramatiq ~3x mais rápido que Celery; outras fontes divergem em ordens de grandeza | Metodologias diferentes; no-ops em laptop | Nenhum número entra na decisão (ver [[Criterios-de-Decisao]]) |
| 14 | **Versões e datas "2026"** | Notas citam Celery 5.7.0, Temporal 1.32.2, Hatchet 0.114.2, etc. via API do GitHub | Este agente confirmou só Celery 5.7.0 (PyPI) | Demais versões `[OFICIAL, não re-verificado]`; reconferir na implantação |

## 7. Lacunas gerais
- Nenhum benchmark próprio ou PoC executado; [[Plano-de-Benchmark]] pendente.
- BullMQ não avaliado; Control-M/plataformas corporativas Dell desconhecidas.
- Hatchet: pause e timeouts; Restate: concorrência/prioridade; Prefect: métricas; Airflow: SQL Server: não verificados.
- Todo item de Dell: `[DELL-NAO-CONFIRMADO]`.

## 8. Atualização pós-análise do código (2026-11-17): recomendação vigente

Fatos de código: [[AVALIACAO_MIGRACAO_JOBS]] (dado interno; citações não reverificadas; confiança média-baixa; nada executado). Opção S0: [[Opcao-Endurecer-Codigo-Atual]]. Notas e cálculos: [[Matriz-Ponderada]] seção 7. Apoio: [[Limite-Global-de-Taxa-LLM]], [[Cancelamento-e-Pausa-Cooperativos]], [[Workers-com-Modelos-Locais]]. Desenho: [[Arquitetura-Proposta]] seção 10.

### 8.1 Manter, ajustar ou mudar? (reavaliação honesta)

**Veredito: ajustar de forma material.** A ideia *catalog-first* (SQL Server como fonte da verdade do ciclo de vida, com lease, flags de cancel/pause, idempotência) **continua válida e, na prática, já existe em boa parte no código** (`jobs`, `owner_id`, `heartbeat_at`, checkpoint, trava única). O que muda é a **ordem de adoção**: o executor deixa de ser "Celery + RabbitMQ desde já" e passa a ser "S0 primeiro, atrás de uma interface, com Celery + RabbitMQ (S1) ou Temporal (S3) como evolução condicionada a gatilhos".

Por que não manter a recomendação da rodada 1 `[INFERENCIA]`:
1. Ela foi construída sobre a premissa do briefing (estado só em processo, jobs perdidos em restart, scheduler duplicando). O código mostra o contrário em três pontos e, portanto, a **dor que justificava um broker novo é menor**.
2. O pause de execução em curso, que a rodada 1 tratava como "desejável, não atendido por S1/S2", **já existe e deve ser preservado**; S1 o preserva por flags (como S0), e o Temporal só o substitui por outro mecanismo que ainda exige checkpoint.
3. A complexidade de migração medida é menor para a família S2/S0 (3,40) do que para S1 (3,90) e S3 (4,35), com ordem estável nos cenários do Devin (confiança média-baixa).
4. RabbitMQ continua `[DELL-NAO-CONFIRMADO]`; S0 não depende dele.
5. Nenhuma ferramenta resolve sozinha os gaps reais mais difíceis (RPM global do LLM, Whisper no worker, cancel cross-instance), que exigem trabalho no código em qualquer caminho.

Por que **não** concluir "S0 e pronto" `[INFERENCIA]`:
1. S0 tem as notas mais baixas em T (2) e B (2): dívida de manutenção, bus factor, sem UI nem DLQ prontos. É o risco de "Celery incompleto".
2. Em B (liberdade de instalar) a matriz **não separa** S0, Temporal e Celery + RabbitMQ (3,57; 3,56; 3,54); com notas pessimistas para S0 ele perde.
3. Volume, SLA e o número de tipos de job **não são conhecidos**; a definição de pause **foi decidida** (pausar o job em execução e o agendamento, [[Decisao-Definicao-de-Pause]]) e não altera a recomendação faseada, mas abre subquestões de produto (catch-up ao retomar, slot de concorrência) e torna a PoC de pause no Temporal o experimento de maior valor se o cenário B se confirmar; se o roadmap trouxer vários tipos de job ou workflows longos, a conclusão muda.
4. A avaliação do código não mediu cobertura de testes sobre o código de jobs nem executou a suíte; a prova de que o claim com `READPAST` é seguro exige teste de concorrência com SQL Server real, ainda inexistente.

**Recomendação vigente (condicional, faseada)**:

| Fase | O que fazer | Gatilho para a próxima |
|---|---|---|
| 0. Fundamentos (antes de escalar) | Corrigir o bug latente de cancel cross-instance (`cancel` hoje grava `cancelled` sem checar `owner_id`); testes de caracterização do ciclo de vida; medir cobertura, volume e duração reais; obter SLA da análise de fim do dia; tratar as subquestões da definição de pause ([[Decisao-Definicao-de-Pause]]) | Evidência de volume e SLA |
| 1. S0 atrás de `JobQueue.claim/ack/nack` | Claim com lease no SQL Server; `cancel_requested`/`pause_requested` lidos nos `signal.check()`; `deadline_at` (timeout); prioridade; drenagem em SIGTERM; limitador de RPM global dentro do cliente LLM; API e worker em Deployments separados; perfil `transcribe` se Whisper local permanecer | Teste de concorrência e de falha (matar pod, rollout) passando |
| 2. Operar e medir | 2 a 3 workers; métricas por tipo/estado ([[Metricas]]); revisão periódica dos gatilhos | Gatilhos abaixo |
| 3a. S1 (Celery + RabbitMQ) | Se surgirem vários tipos de tarefa curta, autoscaling por fila, retry/ETA/rate limit prontos, ou dor de manutenção do runner; `claim` vira `task.delay(job_id)`; catálogo, flags e reaper permanecem | RabbitMQ aprovado pela Dell |
| 3b. S3 (Temporal) ou Hatchet | Se workflows longos multi-etapa, timers duráveis, signals/queries e histórico auditável forem **centrais** (não apenas desejáveis) e a Dell puder operar o servidor | PoC de pause equivalente ao atual e aprovação de PostgreSQL/CRDs |

```mermaid
flowchart TD
    P0["Fase 0: medir cobertura, volume, SLA; corrigir cancel cross-instance"] --> P1["Fase 1: S0 atras de JobQueue claim ack nack"]
    P1 --> P2["Fase 2: operar 2 a 3 workers e medir"]
    P2 --> G{"Gatilhos de evolucao observados?"}
    G -- "Nao, dor sob controle" --> K["Manter S0 e revisar a cada trimestre"]
    G -- "Varios tipos de job, autoscaling por fila, dor de manutencao do runner" --> D1{"RabbitMQ gerenciado ou instalavel na Dell?"}
    D1 -- Sim --> S1["S1: Celery + RabbitMQ; claim vira task.delay"]
    D1 -- Nao --> D2{"Redis aprovado com AOF e licenca?"}
    D2 -- Sim --> S1R["B2: Celery + Redis"]
    D2 -- Nao --> D3{"PostgreSQL disponivel?"}
    D3 -- Sim --> PR["B1: Procrastinate"]
    D3 -- Nao --> K
    G -- "Workflows longos multi-etapa e pause nativo centrais" --> D4{"Dell opera Temporal ou libera PostgreSQL e CRDs?"}
    D4 -- Sim --> T["S3: PoC de Temporal ou Hatchet"]
    D4 -- Nao --> K
    P0 -.-> D5{"Dell ja oferece orquestrador interno?"}
    D5 -- Sim --> I["Priorizar o servico interno e reavaliar tudo"]
    D5 -- Nao --> P1
```

### 8.2 Plano B por resposta da Dell (atualizado)

| Resposta da Dell `[DELL-NAO-CONFIRMADO]` | Efeito sobre o plano |
|---|---|
| RabbitMQ gerenciado ou instalável | Fase 3a (S1) fica viável como evolução; S0 continua sendo a fase 1 |
| Só Redis (licença e AOF aprovados) | Evolução vira B2 (Celery + Redis), com o catálogo mitigando perda de mensagens |
| Só PostgreSQL | Procrastinate (B1) é a evolução; custo de segundo banco e outbox; ou permanecer em S0 |
| Nada novo aprovado | **S0 permanece** (antes "Plano C"; agora é o caminho principal) |
| DBA recusa colunas novas, polling ou índice dedicado | Tabelas de fila em banco/schema separado, ou evolução mais cedo para B1/S1 |
| RCSI ligado no banco de jobs | Claim com `READCOMMITTEDLOCK`; testar a combinação com `UPDLOCK` (comportamento não verificado) ([[Opcao-Endurecer-Codigo-Atual]]) |
| Dell já tem Temporal ou plataforma de jobs | Reavaliar tudo; priorizar o serviço interno |
| Limites de pod, memória ou GPU para workers com Whisper | Define os perfis de worker ([[Workers-com-Modelos-Locais]]) |
| SaaS externo proibido | Temporal Cloud descartado (já assumido) |
| CronJob (`batch/v1`) liberado | Opcional: trocar a thread de agendamento por CronJob; não é necessário para S0 |

### 8.2b Evidência de infraestrutura do repositório (respostas parciais)

Fonte: [[Pendencias-Infraestrutura]] (tiradas do repositório do backend por outro agente, citações não reverificadas; é evidência do que o CX Expert **usa**, não política Dell; instalar algo novo segue `[DELL-NAO-CONFIRMADO]`). Resumo: base Python aprovada; imagem nova exige "New DevOps Image"; **sem** Redis, RabbitMQ, PostgreSQL ou Temporal no projeto; admin do namespace (não do cluster); o pipeline aplica só `secret, configmap, deployment, service`; StatefulSet, CronJob, PVC e CRD não testados (CRD/operador: bloqueio provável); **StorageClass não confirmada**; `automountServiceAccountToken: false`; Recreate, 1 réplica, grace 60 s, sem PDB; produção exige RFC com aprovação manual; PyPI novo é viável; SaaS novo tratado como proibido até confirmação.

Efeitos: S0/S2 são as únicas opções que usam só o que já está provado no namespace (um segundo Deployment da mesma imagem; o gatilho de agenda atual é thread, sem CronJob). S1 depende de RabbitMQ (imagem nova, StatefulSet/PVC sem StorageClass, aprovações): **risco alto**. S3 depende de PostgreSQL novo, vários serviços e armazenamento: **a mais exposta**. Logo o **cenário A é muito mais plausível que o B** `[INFERENCIA]`, o que entra na ponderação ([[Matriz-Ponderada]] 7.9: S0 3,84 contra Celery + RabbitMQ 3,15 e Temporal 2,95 numa mistura ilustrativa 80/20, julgamento). Na árvore da seção 8.1, o ramo "RabbitMQ gerenciado ou instalável" deve ser lido com as condições: imagem aprovada, StorageClass e StatefulSet liberados no namespace, aprovação de segurança e RFC. Plano B adicional: se StorageClass/StatefulSet não forem liberados, S1 e S3 ficam inviáveis e só restam S0 (ou B1/B2 gerenciados fora do namespace, se existirem).

### 8.3 O que mudaria esta recomendação

- Volume ou SLA que exijam mais de 2 a 3 workers, ou vários tipos de job de curta duração: sobe S1.
- Requisito confirmado de workflow longo multi-etapa, pause "congelável" ou histórico auditável, mais Dell operando Temporal: sobe S3 (a matriz já o empata em B; vence se R e F dominam).
- Teste de concorrência do claim com `READPAST` mostrar deadlock, starvation ou claim duplicado que não se resolva com índice dedicado: S0 perde força; avaliar S1/B1.
- Cobertura de testes sobre o código de jobs muito baixa (não medida): custo de S0 e de qualquer migração sobe; escrever testes de caracterização antes.
- Citações da avaliação do código não procederem na reverificação: a recomendação inteira deve ser refeita.

### 8.4 Divergências novas entre agentes/notas (continuação da seção 6)

| # | Divergência | Quem afirmou o quê | Evidência | Conclusão adotada |
|---|---|---|---|---|
| 15 | **Briefing x código** | Briefing e rodada 1: estado dos jobs em processo, jobs perdidos em restart, scheduler que duplicaria. Avaliação do código: `jobs` persistida, `recover_interrupted`, checkpoint, índice único de agendamento | [[AVALIACAO_MIGRACAO_JOBS]] §4 (leitura, citações não reverificadas) | Premissas do briefing **parcialmente refutadas** (ver [[Problema-Atual]]); lacunas reais: 1 réplica, cancel cross-instance, sem timeout/prioridade/drenagem, RPM por processo. Reverificar as citações |
| 16 | **Viés de completude (rodada 1) e risco de correção excessiva (agora)** | A rodada 1 favoreceu ferramentas completas em R/F sem ver o código; esta rodada eleva S0, que é a opção mais "descoberta" | Notas alteradas listadas em [[Matriz-Ponderada]] 7.2; sensibilidade com S0 pessimista perde em B | Aceitar a mudança de ênfase, mas manter Celery/Temporal como evolução com gatilhos explícitos; o mesmo agente atribui notas e pesos (limitação declarada) |
| 17 | **S0 x S2: duas opções ou uma?** | [[Opcao-Endurecer-Codigo-Atual]]: S0 é essencialmente S2 incremental; matriz de rodada 1 tinha "fila própria" como linha separada | Mesmos 11 arquivos modificados no plano do Devin para S2 | Tratar como **mesma família**; nunca contar como duas opiniões. S0 = caminho; S2 = estado final se criar módulo de fila separado |
| 18 | **Pause nativo do Temporal: vantagem ou equivalente?** | Rodada 1: R=5 pelo Workflow Pause. [[Cancelamento-e-Pausa-Cooperativos]]: pause de Activity interrompe no heartbeat, exige checkpoint, é recurso recente | Doc do Temporal lida via busca (página `activity-operations/pause` não lida na íntegra) | R de Temporal 5→4 (julgamento sensível); restaurar a 5 se uma PoC provar equivalência (nesse caso lidera em B e em A com requisitos dominantes) |
| 19 | **Score de complexidade do Devin x matriz** | Devin: S2 3,40 < S1 3,90 < S3 4,35. Matriz de rodada 1: M de S1 = 4, M de S3 = 2 | Substituir M por (6 − score) inverte a liderança em B para Temporal (3,61) | A escala do Devin é comprimida e mede esforço, não reuso; usar como entrada e desempate, não como decisão ([[Matriz-Ponderada]] 7.7) |
| 20 | **RCSI desligado: bloqueio ou condicionante?** | Avaliação do código: risco "READPAST com RCSI desligado" para S2; [[Opcao-Endurecer-Codigo-Atual]]: com RCSI desligado READPAST funciona; com RCSI ligado exige `READCOMMITTEDLOCK` | Doc Microsoft (table hints) lida pelo outro agente | Não é bloqueio em nenhum dos dois estados; é **condicionante de teste** (e de pedido ao DBA se RCSI for ligado). O risco real é esquecer o hint |
| 21 | **Limite global de RPM** | Rodada 1 não tratou; Celery `rate_limit` é por worker; Hatchet tem rate limit global; Temporal limita despacho por task queue, não RPM | [[Limite-Global-de-Taxa-LLM]] (parte não verificada) | Limitador dentro do cliente LLM, portável entre S0/S1/S3; Hatchet sobe levemente em R numa segunda rodada |
| 22 | **Notas de pesquisa novas em validação** | Quatro notas escritas nesta rodada estão sob revisão de um validador cruzado em paralelo | Releitura ao fim da tarefa | Correções do validador prevalecem sobre estas referências |

### 8.5 Pendências (o que continua em aberto)

1. **Definição de "pause"**: o código mostra que a pausa de **execução em curso já existe hoje** e provavelmente deve ser **preservada**; falta o produto **confirmar** e dizer se também querem pausa de fila ou de agendamento.
2. **SLA da análise de fim do dia** (hoje: habilitada em prd às 03:00, prazo 08:00 America/Chicago, segundo o configmap lido) e **volume/duração reais** (não medidos; "~25k calls" só em comentários).
3. **Respostas da Dell** ([[Pendencias-Infraestrutura]]): RabbitMQ, Redis, PostgreSQL, CRDs, `batch/v1`, imagens aprovadas, DBA (colunas, polling, RCSI), limites de pod para Whisper, Temporal interno.
4. **Reverificar as citações de código** da avaliação, medir **cobertura de testes** sobre o código de jobs e **executar a suíte** (exige SQL Server real).
5. **Escopo**: topic runs (`failed` em vez de retomar), thread `topic-index`, mix de áudio e loop de data tables entram na migração?
6. **Whisper local** continuará (`stt_fallback`)? Define perfis de worker.
7. **Limite de 45 RPM**: é da cota do provedor, do gateway ou autoimposto? Há TPM?
8. PoCs de falha e concorrência ([[Plano-de-Benchmark]], [[Cenarios-de-Falha]]) ainda não executadas.
