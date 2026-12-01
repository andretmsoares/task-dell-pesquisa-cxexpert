---
title: Análise de Gerenciamento de Jobs do CX Expert (documento consolidado)
type: decision
category: decision
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - consolidado
  - entregavel
sources:
  - https://docs.celeryq.dev/en/stable/
  - https://docs.temporal.io/
  - https://kubernetes.io/docs/concepts/workloads/controllers/job/
  - https://docs.bullmq.io/
---

# Análise de Gerenciamento de Jobs do CX Expert

Documento principal consolidado da pesquisa multi-agente. Data de referência da pesquisa e do acesso às fontes: **2026-11-17**. Escrito para leitura isolada: as seções trazem o conteúdo essencial e apontam, quando útil, para as notas complementares do Vault (links relativos). Os rótulos de evidência seguem o [Padrão de Documentação](../00-Home/Padrao-de-Documentacao.md): `[OFICIAL]`, `[BENCHMARK-INDEP]`, `[COMUNIDADE]`, `[INFERENCIA]`, `[HIPOTESE]`, `[DELL-NAO-CONFIRMADO]`.

## Limitações da pesquisa (ler antes de tudo)

> [!warning] O que esta pesquisa NÃO é
> Esta é, na origem, uma pesquisa de documentação e fontes públicas. Ela **não** é uma validação no ambiente Dell. **Atualização (2026-11-17):** o código do CX Expert foi analisado depois, **por leitura**, por outro agente (resultado em [Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md)); essa análise tem **confiança média-baixa** e não substitui testes (itens 2 e 3 abaixo).

1. **Sem acesso a Confluence, DDC ou KOB.** Nenhum agente acessou fontes internas da Dell (o MCP do Atlassian existe no ambiente, mas não foi autenticado). **Nada foi confirmado internamente.** Toda afirmação sobre Redis, RabbitMQ, PostgreSQL, Temporal, imagens aprovadas, CRDs, `batch/v1`, quotas, custos ou políticas da Dell é `[DELL-NAO-CONFIRMADO]`. Ver [KOB](../04-Infraestrutura-Dell/KOB.md), [DDC](../04-Infraestrutura-Dell/DDC.md).
2. **O código do CX Expert foi analisado apenas por leitura (rodada 2), com ressalvas.** Na rodada 1 o estado atual vinha só do briefing; a avaliação posterior ([Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md), seções 17 e 18 abaixo) corrigiu premissas (ver seção 2). Ressalvas declaradas pela própria avaliação: **confiança média-baixa**; C1, C2 e C3 saturam em 5 nas três soluções (pouco poder de discriminação); **cobertura de testes sobre o código de jobs não medida**; **suíte não executada** (exige SQL Server real); **citações de arquivo e linha não reverificadas** neste vault; listas de arquivos a modificar/criar/remover são hipotéticas; infraestrutura Dell não confirmada. Não há estimativa de horas.
3. **Nenhuma PoC nem benchmark foi executado.** O [Plano de Benchmark](../05-Reliability-Performance/Plano-de-Benchmark.md) é só um plano. Todo comportamento descrito vem de documentação oficial e código-fonte lidos, não de teste. Isso inclui o claim com `READPAST`, o limitador de RPM e a drenagem em SIGTERM propostos para a opção S0.
4. **Benchmarks públicos fracos.** Os únicos números comparáveis são informais (20.000 jobs no-op em um laptop M2 Pro, sem repetições, sem falhas) e um estudo de latência do Temporal feito pelo próprio fabricante. Medem overhead, não confiabilidade. Nenhum número entra na decisão. Ver seção 9 e [Benchmarks](../05-Reliability-Performance/Benchmarks.md).
5. **Itens inconclusivos da validação cruzada** ([Validação Cruzada](../00-Home/Validacao-Cruzada.md)): suporte do Celery a `db+mssql://` como result backend; benchmark independente Celery+Redis vs Celery+RabbitMQ (não existe); `podReplacementPolicy` e versão mínima do Kubernetes para o Kueue; pausa de Task Queue e Workflow ID reuse policy do Temporal; recuperação do RQ após morte abrupta do worker; ack padrão do Taskiq com aio-pika; mapeamento da prioridade do Celery para quorum queues; preços de Temporal/Prefect/Hatchet Cloud, heartbeat do Prefect, endpoints REST de Airflow/Argo e métricas Prometheus (não reverificados).
6. **Pesos e notas da matriz ponderada são julgamento, não medição.** As notas 1 a 5 e os pesos dos cenários A e B são `[INFERENCIA]` do agente de decisão (que também as revisou na rodada 2, com risco de viés: seção 13.4). Diferenças menores que ~0,3 devem ser lidas como empate técnico (seção 13).
7. **Decisão do usuário (2026-11-17) sobre "pause": a pausa deve pausar o job em execução e o agendamento** (nota: [Decisão sobre a definição de pause](../06-Decision/Decisao-Definicao-de-Pause.md)). Pausar o agendamento é simples em qualquer opção; pausar a execução em curso só é nativo em Temporal e Argo, e o código atual já a tem de forma cooperativa em memória (só na instância dona), então o requisito é preservá-la e torná-la multi-instância. **Respostas adicionais do usuário (2026-11-17):** os dias perdidos durante a pausa do agendamento são **descartados** (o catch-up por falha continua, o catch-up por pausa é suprimido) e um job pausado **deve liberar o slot** de concorrência para evitar starvation, o que torna a pausa "checkpoint, parar e liberar" e a retomada "reenfileirar e retomar do checkpoint". O volume de conversas é **relativo** e deve ser tratado como distribuição por dia de negócio no fuso americano. **Decidido também: um comando pausa o job e o agendamento** (exige atomicidade, comando idempotente e decisão de contrato da API). **Escopo decidido: o agendamento só é pausado quando o job pausado é o agendado (o do fim do dia); pausar um job manual não mexe no agendamento** (retomar restaura o estado anterior do agendamento, em vez de reativá-lo cegamente). **Restam subquestões de produto**: tratamento de `POST /schedule/run` e contrato da API. **Decidido:** pausar o agendamento é possível **sem job em execução**; no horário combinado nada roda, e o alvo do comando passa a ser a análise agendada (não um `job_id`), com pausa distinta de desabilitar. **Política de ordem ao retomar decidida (2026-11-17):** o job retomado mantém o horário original de entrada na fila, sem preempção; o **job agendado tem prioridade sobre o manual** (regra **nova**: o código atual não tem prioridade, só a ordem de chegada ao semáforo de 1 job), **sem interromper** um job em execução (decisão explícita do usuário) e o **aging é configurável** para evitar starvation. Prioridade é funcionalidade nova no catálogo. Valor do limite de alerta T e do passo do aging seguem pendentes. Também pendente (risco de starvation do job retomado), reinício durante a pausa, prazo e alerta.
8. **BullMQ não foi avaliado por nenhum dos agentes de pesquisa** (nenhuma nota no Vault). Para fechar a lacuna, este documento traz uma consulta rápida à documentação oficial feita pelo agente de redação (seção 6.8), que é superficial e não substitui avaliação.
9. As versões e datas "2026" vêm das APIs do GitHub/PyPI no dia 2026-11-17 e devem ser reconferidas na implantação.

## As 3 soluções que mais merecem investigação

São as mesmas três usadas na metodologia de avaliação de complexidade com Devin (seções 17 e 18). **Atualização (2026-11-17):** a quarta opção, **S0 (endurecer o código atual)**, entrou depois da análise do código e passou a ser a **fase 1 recomendada**; as três abaixo ficam como S1, S2 (mesma família do S0) e, na seção 13, Temporal como S3. Ver seção 14.7.

| # | Solução | Por que merece investigação | Condição principal |
|---|---|---|---|
| 1 | **Celery + RabbitMQ + catálogo de jobs no SQL Server** (dispatcher, reaper, CronJob ou Beat único) | Exige só **um** serviço novo; mantém Python/FastAPI; migração incremental; broker substituível. *(A afirmação da rodada 1 "top 2 em todas as 9 variantes de pesos" foi **retirada** na rodada 2: com S0 na matriz, o Celery + RabbitMQ fica em 3º ou 4º no cenário A e em empate técnico no B; ver seção 14.7.)* | RabbitMQ (ou Redis) aprovável na Dell `[DELL-NAO-CONFIRMADO]`; pela evidência indireta do repositório (nenhuma referência a RabbitMQ/Redis, StatefulSet/PVC não testados, StorageClass não confirmada), o risco de infraestrutura é **alto** |
| 2 | **Temporal** (self-hosted) | Maior cobertura nativa de requisitos (schedules com overlap, cancelamento gracioso, pausa de workflow, Query de progresso, retomada por replay); líder no cenário B | Banco PostgreSQL/MySQL novo (SQL Server não é suportado), 4 serviços, curva de aprendizado; vale se houver workflows duráveis multi-etapa ou pausa real |
| 3 | **Fila própria sobre SQL Server + CronJob do Kubernetes** (Plano C) | Única opção sem serviço de estado novo; melhor nota no cenário A base (empate técnico com a 1) | Custo de manutenção de código próprio; é "piso de viabilidade" se a Dell não aprovar nada novo |

Alternativas condicionais, fora das três: **Procrastinate** (se só houver PostgreSQL) e **Hatchet** (0.x, só Postgres). Detalhes na seção 13.

---

## 1. Resumo executivo

**Problema.** O backend do CX Expert (FastAPI + SQL Server, hospedado no KOB) enfileira, agenda, limita concorrência e controla o ciclo de vida dos jobs dentro do próprio processo da API. Isso impede escalar para várias réplicas, perde jobs em reinício de pod, dificulta monitorar e aplicar retry, timeout e cancelamento de forma consistente, e acopla a API à execução.

**Achados principais.**

1. **Nenhuma ferramenta atende sozinha a todos os requisitos.** Limite de concorrência por tipo, pausa de fila e catálogo de jobs com status/progresso exigem, nas soluções de fila, uma **tabela de jobs própria**. Só Temporal (e, com ressalvas, Hatchet e Argo) cobre a maioria nativamente.
2. **SQL Server não é backend oficial de nenhuma candidata** (confirmado para Temporal; Airflow, Hatchet, Prefect, Procrastinate usam PostgreSQL/MySQL; Celery/Dramatiq/RQ usam RabbitMQ/Redis). Portanto o SQL Server só pode ser o **catálogo de jobs escrito pela aplicação**, e quase toda solução implica **um serviço de estado novo** (broker ou banco). Esse é o fator de maior peso.
3. **Os padrões do Celery são at-most-once** (ack antes de executar). Para não perder job em queda de pod é preciso `acks_late` + `reject_on_worker_lost` + broker durável (quorum queues) + idempotência. **Nenhuma ferramenta entrega efeito único no negócio**; idempotência é obrigatória em todas.
4. **Cancelar execução em curso** é cooperativo na maioria; no Celery `revoke(terminate=True)` mata o processo filho e é "último recurso". **Pausar execução em curso** só é nativo em Temporal (recente, atrás de flag) e Argo.
5. **Cron sem duplicar com várias réplicas** é nativo em Temporal, Prefect, Argo e Procrastinate; no Celery exige Beat único ou RedBeat; o próprio CronJob do Kubernetes admite 0 ou 2 Jobs por disparo, portanto também exige chave de disparo única.
6. **Benchmarks públicos não sustentam decisão** e não há PoC; a decisão se apoia em documentação, não em medição.

**Recomendação da rodada 1 (preservada, superada pela atualização abaixo).** Arquitetura *catalog-first*: SQL Server como fonte da verdade do ciclo de vida dos jobs; execução em workers fora da API; executor preferido **Celery + RabbitMQ (quorum queues)** com dispatcher que aplica prioridade e limites; agendamento por **CronJob do Kubernetes** (ou um único Beat) que apenas insere jobs com chave única. O plano B variava conforme o que a Dell oferecesse (RabbitMQ → Redis → PostgreSQL/Procrastinate → fila própria).

### Atualização pós-análise do código (2026-11-17)

**O que mudou.** O código do CX Expert foi analisado por leitura por outro agente ([Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md); **citações não reverificadas, suíte não executada, cobertura não medida, confiança média-baixa**, Dell não confirmada). Ela **refuta parcialmente o briefing**: a tabela `jobs` (`owner_id`, `heartbeat_at`) persiste o estado no SQL Server; há recuperação no startup, retomada por checkpoint, índice único contra agendamento duplicado e **pause/resume/cancel de execução em curso cooperativos em memória** (só na instância dona). Lacunas reais: 1 réplica/1 worker forçado; cancel cross-instance só muda o banco; sem timeout nem prioridade; sem drenagem em SIGTERM; limite de RPM do LLM por processo (45); Whisper local no mesmo processo (pod 4-8 Gi); RCSI desligado no SQL Server. Complexidade de migração (1 = muito baixa, 5 = muito alta): **S2 3,40 < S1 3,90 < S3 4,35**, ordem estável, sem veto, mas C1-C3 saturados.

**Recomendação vigente (condicional, faseada).** A ideia *catalog-first* se mantém (e já existe em parte), mas a ordem de adoção muda: **fase 1 = S0, endurecer o código atual** atrás de uma interface `JobQueue.claim/ack/nack` (claim com lease no SQL Server, `cancel_requested`/`pause_requested` lidos nos checkpoints, timeout, prioridade, drenagem em SIGTERM, limitador global de RPM, API e worker separados); **evolução para Celery + RabbitMQ (S1)** se surgirem vários tipos de job, autoscaling por fila ou dor de manutenção do runner; **Temporal (S3) ou Hatchet** se workflows longos e pause nativo forem **centrais** e a Dell puder operar o servidor. Matriz revisada (notas = julgamento): cenário A, S0 3,91 e S2 3,83 contra Celery + RabbitMQ 3,27; cenário B, **empate de três vias** (S0 3,57; Temporal 3,56; Celery + RabbitMQ 3,54). Seção 14.7.

**Próximos passos.** (1) Enviar as perguntas da seção 19 à Dell; (2) pedir ao produto a **confirmação do significado de "pause"** (o código mostra execução em curso) e o SLA/volume; (3) ~~executar a avaliação com Devin~~ **feito**; resta reverificar citações, medir cobertura e executar a suíte (seção 17.6); (4) rodar as PoCs de falha da seção 10 (incluindo claim concorrente, cancel cross-instance, RPM global e SIGTERM) antes de fixar a escolha.

---

## 2. Contextualização do problema

Fonte: briefing da tarefa (fonte interna do usuário). **Atualização (2026-11-17):** o código foi analisado por leitura e corrigiu parte das premissas (tabela abaixo). Notas: [Problema Atual](../01-Contexto/Problema-Atual.md), [Arquitetura Atual](../01-Contexto/Arquitetura-Atual-CX-Expert.md), [Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md) (citações não reverificadas; confiança média-baixa).

O processo da aplicação é hoje responsável por: enfileirar análises; agendar análises automáticas (por exemplo a de fim do dia); controlar concorrência; gerenciar o estado dos jobs; controlar o ciclo de vida das tarefas em execução.

| # | Limitação | Consequência |
|---|---|---|
| 1 | Difícil escalar horizontalmente | Cada réplica teria seu scheduler e sua fila em memória: execução duplicada ou concorrência não limitada globalmente |
| 2 | Jobs podem se perder em reinício/queda de pod | Estado em memória ou sem recuperação formal |
| 3 | Difícil controlar e monitorar tarefas distribuídas | Sem visão centralizada |
| 4 | Sem mecanismo centralizado e robusto | Lógica própria difícil de manter |
| 5 | Retry, timeout e cancelamento sem política consistente | Comportamento imprevisível em falhas |
| 6 | Acoplamento API x execução | Escalar a API implica escalar a execução e vice-versa |

**Objetivo.** Uma solução que assuma o gerenciamento e a execução dos jobs, deixando a API FastAPI como interface de comunicação e controle. Esclarecimento do briefing: o **RabbitMQ sozinho é só um broker**; não agenda, não pausa e não cancela jobs. Ele aparece como peça de soluções como Celery ou Dramatiq.

```mermaid
flowchart LR
    FE[Frontend] -->|HTTP| API
    subgraph Pod_KOB["Pod(s) no KOB: processo unico (hipotetico)"]
        API[FastAPI]
        Q[Fila em processo]
        S[Scheduler em processo<br/>analise de fim do dia]
        C[Controle de concorrencia]
        ST[Estado dos jobs]
        API --- Q --- C --- ST
        S --> Q
    end
    ST --> DB[(SQL Server)]
```

O diagrama é a **hipótese do briefing (rodada 1)**; a leitura do código mostra que o estado **também** é persistido no SQL Server.

**Correção de premissas (briefing x código)** `[fonte: AVALIACAO_MIGRACAO_JOBS; leitura, citações não reverificadas]`:

| # | Limitação do briefing | O que o código mostra | Veredito |
|---|---|---|---|
| 1 | Difícil escalar horizontalmente | Forçado a 1 réplica/1 worker (`Dockerfile --workers 1`, `Recreate`); agendamento já evita duplicar (índice único `(schedule_name, business_date)`); semáforo de 1 job e limite de RPM do LLM (45) são **por processo** | Parcialmente confirmada |
| 2 | Jobs se perdem em reinício | `jobs` com `owner_id`/`heartbeat_at`; `recover_interrupted` no startup; retomada por checkpoint; sem drenagem em SIGTERM (grace 60 s); topic runs viram `failed` | Parcialmente refutada |
| 3 | Difícil monitorar | Rotas de listar, detalhar, pausar, retomar, cancelar, excluir; sem UI de filas nem métricas prontas | Parcialmente refutada |
| 4 | Lógica própria difícil de manter | 4 arquivos, 2.527 LOC (`jobs.py` 1.773) | Confirmada |
| 5 | Retry/timeout/cancelamento sem política | Retry só do dia (3) e das chamadas LLM (3); **sem timeout**; pause/cancel de execução **existem** (cooperativos, em memória, só na instância dona); cancel de job de outra instância só muda o banco | Parcialmente confirmada |
| 6 | Acoplamento API x execução | `BackgroundTasks` na instância da requisição; singletons de processo (`dependencies.py`), `main.py`, `transcription_progress.py`: ≥ 4 arquivos a desacoplar | Confirmada |
| 7 (nova) | n/a | Whisper local no mesmo processo (pod 4-8 Gi); RCSI desligado segundo a documentação do repositório | Lacuna nova |

Em aberto: volume e duração reais, SLA da análise de fim do dia, tipos de job, definição de "pause", política Dell.

---

## 3. Requisitos técnicos

Fontes: seção 3 das instruções; notas [Requisitos Funcionais](../01-Contexto/Requisitos-Funcionais.md) e [Requisitos Não Funcionais](../01-Contexto/Requisitos-Nao-Funcionais.md).

**Funcionais**

- *Filas*: enfileiramento; prioridades; limite de concorrência global e por tipo de job; múltiplos workers e réplicas; distribuição de tarefas.
- *Agendamento*: sob demanda; cron; data/hora específica; timezone; garantia de que agendamentos não rodem em duplicidade.
- *Ciclo de vida*: pause/resume; cancelar pendente e em execução; excluir; consultar e alterar estado; comportamento quando o worker é interrompido.
- *API/integração*: Python/FastAPI; API de submissão e gestão; status e progresso (para o frontend); SQL Server quando relevante; API separada dos workers.
- *Observabilidade (funcional)*: visão de pendentes, em execução, concluídos e com falha; progresso.

**Não funcionais**

- *Confiabilidade*: persistência do estado; recuperação após reinício/queda; retry com backoff exponencial; timeout; prevenção de perda; garantias at-most/at-least/exactly-once; idempotência; recuperação de jobs presos em "running".
- *Infraestrutura*: KOB (Kubernetes) e/ou serviços do DDC; Docker; facilidade de implantação; dependências (Redis, RabbitMQ, PostgreSQL); custo; licenciamento.
- *Observabilidade*: UI/dashboard; logs estruturados; métricas; Prometheus/Grafana; tracing distribuído; alertas.

**Distinção obrigatória** (nunca tratar como equivalentes): **pausar fila** (parar de despachar; mensagens ficam guardadas), **pausar worker** (um worker para de pegar trabalho), **suspender workflow/Job** (congelar uma execução específica) e **cancelar execução** (pedir parada ou matar).

**Requisitos inegociáveis vs desejáveis** `[HIPOTESE]` (a validar com o produto; fonte: [Critérios de Decisão](../06-Decision/Criterios-de-Decisao.md)):

| Tipo                               | Requisitos                                                                                                                                                             |
| ---------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Inegociáveis (filtro eliminatório) | Não perder jobs em restart de pod; cron sem duplicar com N réplicas; cancelar job pendente; limite de concorrência global; status consultável pela API; Python/FastAPI |
| Alta prioridade                    | Cancelar em execução (cooperativo é aceitável?); limite por tipo; retry/backoff/timeout; prioridade                                                                    |
| Desejáveis                         | Pause/resume **real de execução em curso**; UI própria; tracing                                                                                                        |

---

## 4. Conceitos fundamentais

Para quem ainda não conhece as ferramentas. Notas: [Garantias de Execução](../05-Reliability-Performance/Garantias-de-Execucao.md), [Idempotência](../05-Reliability-Performance/Idempotencia.md), [Retry e Backoff](../05-Reliability-Performance/Retry-e-Backoff.md), [Recuperação de Falhas](../05-Reliability-Performance/Recuperacao-de-Falhas.md).

**Famílias de ferramenta**

| Família                          | Exemplos                                               | Característica                                                     | Implicação                                                                |
| -------------------------------- | ------------------------------------------------------ | ------------------------------------------------------------------ | ------------------------------------------------------------------------- |
| Fila de tarefas                  | Celery, Dramatiq, RQ, Taskiq, Huey, SAQ, Procrastinate | Biblioteca de workers + mensagens; broker transporta               | Estado de negócio, limites por tipo e catálogo precisam de código próprio |
| Orquestrador de execução durável | Temporal, Restate, Hatchet (durable tasks)             | Código retomado do ponto de falha a partir de histórico persistido | Melhor para jobs longos multi-etapa; paradigma novo                       |
| Orquestrador de runs/pipelines   | Prefect, Airflow, Argo Workflows                       | Estado por run/passo; recuperação por retry                        | Bom para batch; overhead por run                                          |
| Primitivas de cluster            | Kubernetes Jobs/CronJobs (+ Kueue)                     | Executar até concluir; sem API de jobs de negócio                  | Exige camada de controle própria                                          |
| Agendador                        | APScheduler                                            | Gatilho, não fila distribuída                                      | Só como gatilho auxiliar                                                  |

**Papéis num sistema de filas.** *Broker* (RabbitMQ, Redis): transporta e guarda mensagens, faz ack e reentrega; não conhece "job". *Worker*: executa. *Scheduler* (Celery Beat, CronJob): dispara no horário; não executa. *Result backend*: guarda estado/resultado (não é catálogo de negócio). *UI* (Flower, Temporal UI): visão operacional.

**Três garantias que NÃO são a mesma coisa**

| Camada                      | Pergunta                                                                                       | Quem responde                                                                     |
| --------------------------- | ---------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| **Entrega da mensagem**     | A mensagem do job chegou ao broker/banco e chegará a algum consumidor?                         | Broker/store (RabbitMQ quorum + confirms, Redis com AOF, Postgres, event history) |
| **Execução da tarefa**      | O código rodou e quantas vezes? Foi reexecutado após crash?                                    | Runtime do worker + política de ack + recuperação                                 |
| **Efeito único no negócio** | O resultado visível (linha gravada, e-mail, chamada paga ao LLM) aconteceu exatamente uma vez? | **A aplicação** (idempotência, dedupe, transações)                                |

Semânticas: **at-most-once** (no máximo uma execução, pode perder; ocorre com ack *antes* de executar, padrão do Celery); **at-least-once** (ao menos uma, pode duplicar; ack *depois* ou estado concluído só após persistência confirmada); **exactly-once** na prática é "at-least-once + efeito idempotente" `[INFERENCIA]`. Nenhuma fonte oficial consultada promete exactly-once de execução para código arbitrário com efeitos externos; a documentação do Temporal diz que uma Activity "may be executed multiple times and may even partially complete more than once".

**Operações de ciclo de vida**

| Operação               | Significado                                   | Exemplos                                                                                                                                                      |
| ---------------------- | --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Pausar fila            | Parar de despachar; mensagens ficam guardadas | Celery `cancel_consumer` (pausa o *consumo*, não a fila no broker); RQ `rq suspend` (global); Prefect work queue PAUSED; Hatchet `pause()` (workflow inteiro) |
| Pausar worker          | Um worker para de pegar trabalho              | SIGTERM/warm shutdown; Celery remote control                                                                                                                  |
| Suspender workflow/Job | Congelar uma execução                         | Temporal Workflow Pause (1.30+), Argo suspend, Restate pause, K8s `suspend`                                                                                   |
| Cancelar execução      | Pedir parada (gracioso) ou matar              | Temporal cancel vs terminate; Argo stop vs terminate; Celery `revoke(terminate=True)`; Procrastinate abort cooperativo                                        |
| Pausar agendamento     | Desligar o gatilho                            | Schedule pause (Temporal), `suspend` do CronJob, APScheduler `pause_job`                                                                                      |

**Por que idempotência continua necessária.** Persistir e recuperar o job *aumenta* a chance de reexecução. A janela clássica: o worker grava o efeito e morre **antes de reportar conclusão**; a plataforma só vê "não concluiu" e reexecuta. Outras causas: retry por timeout quando o job terminou; dois pods com a mesma tarefa (visibility timeout do Redis); duplo clique do usuário; cron disparado por duas réplicas; reprocessamento de DLQ. Quatro níveis: submissão (índice único `idem_key`), execução (claim com fencing por `attempt`, upsert), agendamento (chave `eod:{data}`) e efeitos externos (outbox + dedupe no destino).

**Padrões recorrentes**: *lease + heartbeat + reaper* (job em "running" com lease vencido volta à fila), *fencing token* (worker zumbi com `attempt` antigo não consegue gravar), *outbox* (resultado e evento na mesma transação), *DLQ* (destino inspecionável para mensagens "veneno"), *backoff exponencial com jitter* e teto.

---

## 5. Análise individual de cada ferramenta

Cada subseção resume a nota da ferramenta (todas verificadas em 2026-11-17; a validação cruzada reconferiu versões e licenças). Status das funcionalidades usa a classificação **Nativo / Configurável / Implementação adicional / Parcial / Não suportado**. A matriz completa está na seção 8.

### 5.1 Celery + RabbitMQ

Notas: [Celery](../02-Task-Queues/Celery.md), [Celery + RabbitMQ](../02-Task-Queues/Celery-RabbitMQ.md). Celery 5.7.0 (2026-11-05), BSD-3-Clause (PyPI), ~29,2 mil estrelas, Flower 2.2.0. RabbitMQ MPL 2.0 (Broadcom; edição comercial à parte); versão atual do RabbitMQ 4.4.1 (2026-11-16).

**Responsabilidade de cada componente.** O RabbitMQ é broker AMQP (filas duráveis, ack, redelivery, quorum queues): não conhece "job", status, cron, cancelamento por ID nem progresso. O Celery define tarefas, consome, aplica retry, time limits, rate limit por worker e estados. O **Beat** (processo separado) publica tarefas agendadas e **deve haver só um por schedule**. O **Flower** é UI/monitoramento baseado em eventos (não é fonte durável). O result backend guarda estado/resultado (id desconhecido devolve `PENDING`). O **catálogo de jobs consultável não vem de ninguém** e deve ser construído.

**Pontos fortes** `[OFICIAL]`: maturidade e ecossistema; retry com backoff e jitter (`autoretry_for`, `retry_backoff`, teto 600 s); time limit hard/soft; progresso via `update_state`; Flower + métricas Prometheus (via Flower); OpenTelemetry (instrumentação contrib); quorum queues com replicação Raft e delivery limit; `acks_late`; Native Delayed Delivery para ETA em quorum.

**Limitações**
- Defaults inseguros: ack antecipado (at-most-once).
- Muitos settings que interagem (pool, broker, feature). Autoscale não funciona com quorum queues (QoS global desligado).
- `revoke` é em memória (50.000 IDs; `--statedb` persiste); `terminate` só em prefork/eventlet/gevent, mata o processo filho e a doc diz "never programmatically".
- Sem limite de concorrência global ou por tipo; `rate_limit` é por worker. Não há exclusão por ID (`purge` esvazia a fila).
- Beat é ponto único; execuções podem se sobrepor.
- Quorum queues descartam a mensagem após **20 redeliveries** (padrão RabbitMQ 4.0+); a tarefa "veneno" pode sumir sem log.
- `consumer_timeout` de 30 min: com `acks_late`, análises mais longas derrubam o canal e geram redelivery `[INFERENCIA]`.
- Prioridade em quorum: a doc do Celery fala em `x-max-priority` (ignorado em quorum); prioridade estrita 0-31 só no RabbitMQ 4.3+ (`[HIPOTESE]` a validar em PoC).
- Sem integração oficial com FastAPI; `apply_async` é síncrono (usar threadpool em endpoints async). Sem broker para SQL Server.
- Metadado inconsistente de Python no 5.7 (`>=3.10` vs "roda em 3.11+"): usar 3.11+.

**Garantias.** Entrega: at-least-once com publisher confirms (opt-in: `confirm_publish=True`) + filas quorum + ack manual. Execução: at-most-once por padrão; at-least-once com `acks_late` (+ `task_reject_on_worker_lost`, que "pode causar loops", ou `task_retry_on_worker_lost` no 5.7, limitado por `max_retries`). Efeito único: **implementação adicional**.

**Status**: fila/distribuição Nativo; sob demanda Nativo; retry/timeout Nativo; prioridade Configurável; cron Configurável (Beat único); concorrência global Parcial; por tipo Implementação adicional; pausar fila Parcial; pausar/suspender execução Não suportado; cancelar em execução Parcial; excluir Implementação adicional; status/progresso Configurável; UI/Prometheus Configurável.

**Fontes principais:** [Celery: tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html), [workers](https://docs.celeryq.dev/en/stable/userguide/workers.html), [periodic-tasks](https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html), [broker RabbitMQ](https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/rabbitmq.html); [RabbitMQ quorum queues](https://www.rabbitmq.com/docs/quorum-queues), [confirms](https://www.rabbitmq.com/docs/confirms).

### 5.2 Celery + Redis

Nota: [Celery + Redis](../02-Task-Queues/Celery-Redis.md). Mesma API do Celery; o que muda é o broker.

**Pontos fortes**: operação mais simples (um nó); `worker_disable_prefetch` (exclusivo do Redis); RedBeat (Apache-2.0, v2.4.2 de 2026-07-27) guarda a agenda no Redis com lock distribuído.

**Limitações** `[OFICIAL]`: o ack é **emulado** (unacked + visibility timeout). Recuperação de worker morto só após o `visibility_timeout` (**1 h** por padrão); tarefas com ETA/countdown/retry maiores que o timeout são reentregues "again and again in a loop". Durabilidade depende de RDB/AOF (RDB padrão pode perder tarefas desde o último snapshot; AOF `everysec` ~1 s); eviction pode causar `InconsistencyError` (usar `noeviction`); `FLUSHDB` apaga fila. Prioridade emulada, 4 degraus, "approximate at best" (0 = maior, inverso do RabbitMQ). Pub/Sub volátil para remote control. Licença do Redis varia: BSD-3 até 7.2; RSALv2/SSPLv1 em 7.4+; 8.x RSALv2/SSPLv1/AGPLv3 à escolha; Valkey BSD-3 (fork). Parecer jurídico Dell necessário.

**Garantias**: execução at-most-once (padrão) ou at-least-once com `acks_late`, mais fraca que no RabbitMQ; entrega fraca/dependente de RDB/AOF.

**Status**: igual ao Celery + RabbitMQ, exceto Persistência Parcial, Prioridade Parcial e Recuperação Parcial. **Benchmark independente Redis vs RabbitMQ para Celery: não encontrado.**

**Fontes principais:** [Celery: broker Redis](https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html), [Redis: persistência](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/), [RedBeat](https://github.com/sibson/redbeat).

### 5.3 Dramatiq

Nota: [Dramatiq](../02-Task-Queues/Dramatiq.md). v2.2.1 (2026-09-02), **LGPL-3.0-or-later** (copyleft fraco, não permissiva; parecer jurídico), ~5,3 mil estrelas, mantido essencialmente por um autor `[INFERENCIA]`.

**Pontos fortes**: defaults seguros (ack só ao fim, `max_retries=20`, backoff exponencial 15 s a 7 dias, time limit 10 min, DLQ por 7 dias); API pequena; middleware Prometheus oficial; `ConcurrentRateLimiter` distribuído (limite por tipo, mutex com `limit=1`); broker em memória para testes.

**Limitações**: sem Beat (cron exige APScheduler, com cuidado de duplicação em réplicas); sem pause/resume, revoke ou UI oficiais; cancelamento só via pacote de terceiros (`dramatiq-abort`, só Redis); só RabbitMQ e Redis; prioridade limitada (por worker/prefetch ou `max_priority` do RabbitMQ, escalas inversas); retry padrão agressivo (20 tentativas, até 7 dias) pode surpreender em análises caras; time limit best-effort (exceção em thread); sync (envio bloqueia; threadpool no FastAPI); `confirm_delivery` opcional (padrão False); sem OTel oficial; doc inconsistente ("30 dias" vs 7 dias; o código manda: 7 dias).

**Garantias**: at-least-once por padrão ("tasks are only ever acked when they're done"); "Dramatiq assumes all actors are idempotent"; no Redis, `heartbeat_timeout` de 60 s para reentrega. Efeito único: implementação adicional.

**Status**: retry/timeout Nativo; concorrência por tipo Configurável; cron Implementação adicional; cancelar em execução Configurável (terceiros); pause Não suportado; UI Não suportado; Prometheus Nativo.

**Fontes principais:** [guia](https://dramatiq.io/guide.html), [cookbook](https://dramatiq.io/cookbook.html), [motivation](https://dramatiq.io/motivation.html), [repositório](https://github.com/Bogdanp/dramatiq).

### 5.4 RQ (Redis Queue)

Nota: [RQ](../02-Task-Queues/RQ.md). **v3.0 (2026-10-28)**, **BSD-2-Clause** (PyPI; corrigido na validação cruzada), ~10,7 mil estrelas; exige Redis >= 5 ou Valkey >= 7.2; **breaking changes recentes** (CronScheduler passou de UTC para fuso local; `READY_TO_ENQUEUE`).

**Pontos fortes**: simplicidade; cancelamento de job em execução (`send_stop_job_command`); `job.meta` para progresso; `job.delete()`; **RateLimit novo na v3.0**, global entre workers (não documentado o que ocorre com o slot se o worker morre); dashboard separado (`rq-dashboard`).

**Limitações**: só Redis (durabilidade depende de RDB/AOF); um worker executa um job por vez com fork por job (overhead; o mais lento no benchmark informal); **job abandonado (worker morto) vai para `FailedJobRegistry` e não é reexecutado**; manutenção a cada 600 s; pausa só global (`rq suspend`); prioridade só pela ordem das filas; agendamento por fila com failover lento (15 min); `rq-scheduler` estagnado; backoff exponencial não nativo; Linux/fork; serializer pickle (README alerta); Windows só com SimpleWorker.

**Garantias**: não declaradas; efetivamente **at-most-once com falha visível** `[INFERENCIA]`. A morte abrupta do worker segue **não verificada** (PoC).

**Fontes principais:** [docs RQ](https://python-rq.org/docs/), [workers](https://python-rq.org/docs/workers/), [exceptions](https://python-rq.org/docs/exceptions/), [repositório](https://github.com/rq/rq).

### 5.5 Temporal

Nota: [Temporal](../03-Workflow-Orchestration/Temporal.md). Servidor v1.32.2 (2026-11-02), SDK Python 1.36.1, **MIT**, ~24,5 mil estrelas.

**Modelo.** *Workflow* é função determinística cujo histórico de eventos persistido permite replay após falha; *Activity* é a unidade com efeitos (I/O, LLM, SQL Server), retentada pelo servidor; *Worker* nosso, escala horizontalmente; *Task Queue*; *Schedule* para cron. Para o CX Expert `[INFERENCIA]`: cada análise = um Workflow (Workflow ID = ID de negócio), etapas pesadas = Activities, análise de fim do dia = Schedule.

**Pontos fortes** `[OFICIAL]`: persistência (Postgres/MySQL/Cassandra) e recuperação por replay; Schedules com timezone, overlap policy (`Skip` padrão, `BufferOne`, `CancelOther`, etc.) e Catchup Window; retry com backoff por Activity (1 s, coef. 2, máx 100 s, tentativas ilimitadas) e quatro timeouts; cancelamento gracioso vs `terminate`; **Workflow Pause** (servidor 1.30+, flag `frontend.WorkflowPauseEnabled`, CLI 1.6.0+, UI 2.47.2+; no Cloud só por convite; activities em curso não são interrompidas; Queries e Updates rejeitados com o workflow pausado); Signals/Queries/Updates (Query serve para progresso); UI nativa; métricas Prometheus; parâmetros Python de concorrência (`max_concurrent_activities`, `max_activities_per_second` etc.).

**Limitações**
- **SQL Server não é suportado** como persistência: banco PostgreSQL/MySQL novo, mais 4 serviços (frontend, history, matching, worker) + UI (Elasticsearch opcional).
- Curva: determinismo, versionamento de workflows, sandbox.
- Concorrência por tipo Parcial (Task Queues separadas ou semáforo); prioridade/fairness "best-effort".
- Cancelar Activity em execução exige **heartbeat**.
- Pausa de Task Queue não verificada; Workflow Pause é recente.
- Sem guia oficial de FastAPI (exemplos de terceiros: cliente no `lifespan`).
- Limites de histórico (aviso a 10 MB/10.240 eventos; erro a 50 MB/51.200) e de payload (2 MB): resultados grandes vão ao SQL Server.
- Temporal Cloud é SaaS externo (pagamento por Actions; dados saem da Dell: provável bloqueio `[HIPOTESE]`).
- Exclusão de jobs não verificada.

**Garantias.** Entrega forte (persistida no servidor). Workflow: lógico exactly-once; **Activity: at-least-once**; o servidor não detecta crash do worker (usa Start-To-Close e Heartbeat Timeout). Efeito único: Parcial (idempotência das Activities, chave Workflow Run ID + Activity ID).

**Status**: persistência/retry/timeout/cron/cancelamento/status/progresso Nativo; prioridade e concorrência global Configurável; por tipo Parcial; pause Nativo (recente); UI Nativo; Prometheus Configurável.

**Fontes principais:** [persistência](https://docs.temporal.io/temporal-service/persistence), [schedules](https://docs.temporal.io/evaluate/development-production-features/schedules), [workflow pause](https://docs.temporal.io/encyclopedia/workflow/workflow-pause), [cancelamento (Python)](https://docs.temporal.io/develop/python/workflows/cancellation), [detecção de falhas de activity](https://docs.temporal.io/encyclopedia/detecting-activity-failures), [definição de activity](https://docs.temporal.io/activity-definition), [limites](https://docs.temporal.io/self-hosted-guide/defaults).

### 5.6 Prefect

Nota: [Prefect](../03-Workflow-Orchestration/Prefect.md). 3.9.3 (2026-11-13), Apache-2.0, ~24,2 mil estrelas.

**Modelo.** Flows e tasks Python; *deployment* liga o flow a um *work pool*; workers lançam cada run em infraestrutura (processo, Docker, job Kubernetes). Não é durable execution: se o processo do flow morre, a run vira `Crashed` e a recuperação é por retry, não replay.

**Pontos fortes** `[OFICIAL]`: schedules Cron (com timezone e DST documentado), Interval e RRule; work queues com prioridade e limite próprio; limites de concorrência globais nomeados e por tag; retries com `exponential_backoff` e jitter; UI; cancelamento (`CANCELLING` com grace period de 30 s).

**Limitações**: servidor + **PostgreSQL** (SQL Server não) + **Redis** para multi-worker; overhead por run (job Kubernetes por run: cold start); recuperação = crash + retry sem replay; cancelamento depende de worker vivo e infra compatível (relatos `[COMUNIDADE]` de runs presas em `CANCELLING`; a doc oficial contrapõe com timeout automático de 300 s); suspender/pausar flow em execução não verificado; **SSO, RBAC, SCIM e SLA só no plano Enterprise do Cloud**; métricas Prometheus do servidor e parâmetro de timeout não verificados; progresso customizado sem campo nativo.

**Garantias.** Estado persistido no banco; crash de infraestrutura = at-most-once por padrão, at-least-once com retries/automations `[INFERENCIA]`; zombie runs detectadas por heartbeat/automation.

**Status**: persistência/cron/retry/UI Nativo; prioridade (por work queue) e concorrência Configurável; pause Parcial; cancelamento Nativo (com ressalvas); recuperação Parcial.

**Fontes principais:** [work pools](https://www.prefect.io/docs/v3/concepts/work-pools), [cancelamento](https://www.prefect.io/docs/v3/advanced/cancel-workflows), [schedules](https://www.prefect.io/docs/v3/concepts/schedules), [zombie flows](https://www.prefect.io/docs/v3/advanced/detect-zombie-flows), [preços](https://www.prefect.io/pricing).

### 5.7 Apache Airflow

Nota: [Airflow](../03-Workflow-Orchestration/Airflow.md). 3.4.0 (2026-11-06), Apache-2.0, ~47,5 mil estrelas.

**Modelo.** DAGs em Python; *scheduler* cria DagRuns e enfileira task instances; *executor* decide onde roda (Local, Celery, Kubernetes); *workers* executam. Pensado para **pipelines agendados** com data lógica, não para fila de jobs operacionais sob demanda.

**Pontos fortes** `[OFICIAL]`: maturidade e documentação; vários schedulers HA via row-level locking; pools (`pool_slots`, `priority_weight`) dão concorrência por tipo e prioridade; retries com backoff exponencial; `execution_timeout`; detecção de zombies; UI madura; StatsD/OTel.

**Limitações**: stack pesado (scheduler, API server, DAG processor, triggerer, banco, executor); PostgreSQL 12+/MySQL 8+ (**SQL Server "has not been tested with HA"**; outra nota informa MSSQL removido no 2.9.0, divergência registrada na seção 14.6); cada disparo sob demanda cria uma DagRun (overhead no metadata DB); cancelamento limitado a marcar task/run como failed, sem semântica limpa; pausa só de DAG; sem barra de progresso nativa; quebras entre versões (3.0 removeu executores híbridos; 3.4 removeu Python 3.10); Helm chart 1.22.0 exige K8s >= 1.30.13.

**Garantias.** At-least-once por task via retries/zombies `[INFERENCIA]`; tasks devem ser idempotentes.

**Status**: persistência/cron/retry/timeout/UI Nativo; prioridade Configurável; concorrência por tipo Nativo (pools); sob demanda Parcial; pause Parcial; cancelamento Parcial. **Veredito**: mais indicado para pipelines de dados agendados; fora da shortlist.

**Fontes principais:** [scheduler](https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/scheduler.html), [pools](https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/pools.html), [tasks](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html), [executors](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/executor/index.html).

### 5.8 Kubernetes Jobs e CronJobs

Nota: [Kubernetes Jobs](../03-Workflow-Orchestration/Kubernetes-Jobs.md). Todos os parâmetros abaixo foram **verificados na documentação oficial** na validação cruzada (último Kubernetes estável: v1.37.2).

**Jobs**: `backoffLimit` padrão 6 (backoff 10 s, 20 s, 40 s... **teto 10 min**); `activeDeadlineSeconds` precede `backoffLimit` (timer reinicia ao retomar de suspensão); `ttlSecondsAfterFinished` (estável 1.23; sem ele o Job não é limpo); `suspend` (estável 1.24; envia SIGTERM); `podFailurePolicy` (estável 1.31; exige `restartPolicy: Never`); `backoffLimitPerIndex` (estável 1.33); `managedBy` (estável 1.35). **At-least-once explícito**: "o mesmo programa pode às vezes ser iniciado duas vezes". Job `Failed` não reinicia sozinho.

**CronJobs**: `concurrencyPolicy` Allow (padrão), Forbid, Replace; `startingDeadlineSeconds`; `suspend` (não afeta Jobs em curso); **`timeZone` estável desde 1.27** (`CRON_TZ`/`TZ` no schedule não suportados); mais de 100 agendamentos perdidos: só o mais recente roda (`TooManyMissedTimes`); histórico 3/1; "dois Jobs ou nenhum" podem ser criados, Jobs devem ser idempotentes. Disparo manual: `kubectl create job --from=cronjob/...`.

**Kueue** (v0.20.6, 2026-11-12, Apache-2.0, série 0.x): filas, quotas, prioridade (`WorkloadPriorityClass`), `StrictFIFO`/`BestEffortFIFO`; exige CRDs e controlador (aprovação `[DELL-NAO-CONFIRMADO]`); versões mínimas do Kubernetes não verificadas. Limites são em recursos, não em número de jobs.

**Limitações**: sem fila, prioridade, limite global/por tipo (sem Kueue), status/progresso de negócio, pausa de fila, UI, exclusão com compensação; pressão sobre API server/etcd com muitos Jobs curtos; latência de start do pod; logs somem com o pod.

**Suficiente?** `[INFERENCIA]` Não, sozinho. Exige serviço de controle (FastAPI criando Jobs e guardando estado no SQL Server) e provavelmente Kueue, o que recria parte do gerenciador atual. Para **só a análise de fim do dia**, um CronJob com `Forbid`, `activeDeadlineSeconds` e `backoffLimit` é solução simples e válida, e é **reaproveitado como gatilho** nas soluções 1 e 3 da shortlist.

**Fontes principais:** [Job](https://kubernetes.io/docs/concepts/workloads/controllers/job/), [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/), [Kueue](https://kueue.sigs.k8s.io/docs/overview/).

### 5.9 Argo Workflows

Nota: [Argo Workflows](../03-Workflow-Orchestration/Argo-Workflows.md). v4.1.6 (2026-10-22), Apache-2.0, ~17,1 mil estrelas, projeto graduado da CNCF.

**Modelo.** Motor nativo do Kubernetes implementado como CRD: cada passo é um pod; o `Workflow` guarda a definição e o estado (etcd). `WorkflowTemplate` reutilizável; `CronWorkflow` para agenda. Sem SDK Python obrigatório: o FastAPI chamaria a REST do Argo Server.

**Pontos fortes** `[OFICIAL]`: semáforos e mutex (limite por tipo) com fila de espera ordenada por prioridade; `parallelism`/`namespaceParallelism`; CronWorkflow com `timezone`, `concurrencyPolicy` e `startingDeadlineSeconds`; `retryStrategy` (`retryPolicy` padrão OnFailure, `expression`, `backoff`); `suspend`/`resume`, `stop` (com exit handlers) vs `terminate` (sem); UI; métricas Prometheus do controller na porta 9090; TTL/podGC.

**Limitações**: exige **CRDs cluster-scoped e permissões** (aprovação no KOB `[DELL-NAO-CONFIRMADO]`); controller **não escala horizontalmente** (só hot-standby); pod por passo = latência e custo por job; integração FastAPI por REST/YAML; DST pode executar "once, twice, or not at all"; `startingDeadlineSeconds` padrão 0; só uma instância perdida é recuperada; archive só Postgres/MySQL (SQL Server não); sem pausa de fila; progresso fino exige desenho próprio.

**Garantias.** At-least-once por passo com `retryStrategy` `[INFERENCIA]`; estado sobrevive à queda do controller (CRD) `[INFERENCIA]`.

**Status**: persistência, prioridade, concorrência global/por tipo, cron, retry, pause/suspend, cancelamento, UI, Prometheus Nativo; integração FastAPI Implementação adicional; timeout Configurável (`activeDeadlineSeconds`, não verificado na página de retry). **Veredito**: shortlist condicional apenas se o KOB já oferecer Argo ou permitir CRDs.

**Fontes principais:** [cron-workflows](https://argo-workflows.readthedocs.io/en/latest/cron-workflows/), [synchronization](https://argo-workflows.readthedocs.io/en/latest/synchronization/), [retries](https://argo-workflows.readthedocs.io/en/latest/retries/), [scaling](https://argo-workflows.readthedocs.io/en/latest/scaling/), [workflow-archive](https://argo-workflows.readthedocs.io/en/latest/workflow-archive/).

---

## 6. Alternativas adicionais

Notas: [Taskiq](../02-Task-Queues/Taskiq.md), [Procrastinate](../02-Task-Queues/Procrastinate.md), [Huey](../02-Task-Queues/Huey.md), [APScheduler](../02-Task-Queues/APScheduler.md), [SAQ](../02-Task-Queues/SAQ.md), [Hatchet](../03-Workflow-Orchestration/Hatchet.md), [Restate](../03-Workflow-Orchestration/Restate.md). Comparativo: [Comparativo Task Queues](../02-Task-Queues/Comparativo-Task-Queues.md), [Comparativo Orchestrators](../03-Workflow-Orchestration/Comparativo-Orchestrators.md). Formato: o que é, problema que resolve, integração Python/FastAPI, infraestrutura, funcionalidades, limitações, e por que entra ou não na shortlist.

### 6.1 Taskiq

- **O que é / problema**: "asyncio Celery": fila de tarefas totalmente assíncrona. v0.13.0 (2026-09-26), MIT, ~2,4 mil estrelas, pré-1.0.
- **Python/FastAPI**: melhor encaixe async: pacote oficial `taskiq-fastapi` (`TaskiqDepends` reaproveita dependências do FastAPI; broker iniciado no `lifespan`). Só é possível *enviar* tarefas de forma assíncrona.
- **Infra**: brokers RabbitMQ (aio-pika), Redis, NATS, SQS, Kafka; PostgreSQL de terceiros. Sem SQL Server. No `taskiq-redis`, PubSub e ListQueue **não suportam acks** (perdem mensagem); só Stream suporta.
- **Funcionalidades**: retry (`SmartRetryMiddleware`: jitter, backoff exponencial), prioridade (só aio-pika), `ProgressTracker` (no-op sem backend adequado), Prometheus e OpenTelemetry oficiais, agendamento por labels ou `ListRedisScheduleSource`.
- **Limitações**: scheduler único ("always run only one instance"); sem cancelamento (pacote de terceiros 0.0.1) nem pause; timeout pouco documentado; ack padrão `WHEN_SAVED` no core, mas o README do aio-pika diz `when_received` (divergência inconclusiva, PoC).
- **Shortlist?** Não; "acompanhar / PoC opcional". Pré-1.0, scheduler único, sem cancelamento.

### 6.2 Procrastinate

- **O que é / problema**: fila de tarefas sobre **PostgreSQL 13+** (jobs são linhas; `LISTEN/NOTIFY` + polling, `FOR UPDATE SKIP LOCKED` confirmado em `schema.sql`). v3.11.0 (2026-11-10), MIT, ~1,46 mil estrelas, ~90 contribuidores.
- **Python/FastAPI**: async-first (`await task.defer_async()`); sem guia oficial de FastAPI.
- **Infra**: PostgreSQL (segundo banco ao lado do SQL Server: sem transação conjunta, exige outbox). Sem broker.
- **Funcionalidades**: cron com `tzinfo` e **período deferido uma única vez mesmo com vários workers** (o banco garante); `lock`/`queueing_lock`; cancelamento pendente e cooperativo em execução (`abort=True`, job abortado não é retentado); retry exponencial (`exponential_wait`); prioridade inteira (risco de starvation, "months"); estado consultável por SQL.
- **Limitações**: sem pause/resume; sem timeout por tarefa (nenhum parâmetro em `tasks.py`/`app.py`; ausência não é prova absoluta); jobs travados só se recuperam com tarefa periódica `retry_stalled_jobs` própria (heartbeat 10 s); retry sem `max_attempts` é indefinido; cron só roda com worker ativo e atraso >10 min não é recuperado; sem UI (portal "not yet") nem métricas; PostgreSQL no benchmark informal: 27,46 s para 20.000 no-ops.
- **Shortlist?** Plano B1, **condicional** à disponibilidade de PostgreSQL e à ausência de Redis/RabbitMQ.

### 6.3 Huey

- **O que é / problema**: fila leve (v3.5.4, 2026-11-01, MIT, mantenedor único). Redis, PostgreSQL, SQLite, arquivos, memória.
- **Python/FastAPI**: API síncrona, sem integração.
- **Funcionalidades**: retry com `retry_backoff`; timeout (duro só em processos/greenlets; threads só cooperativo); prioridade (precisa `PriorityRedisHuey`); cron com granularidade de 1 minuto, timezone não documentado; revoke de tipo de tarefa.
- **Limitações decisivas**: *"Huey does not guarantee at-least-once delivery ... and does not do acknowledgement of completed tasks"*: tarefa em execução é **perdida** se o consumer morrer (at-most-once explícito). Cancelamento só antes de iniciar; só um consumer deve enfileirar periódicas (`-n` nos demais), sem salvaguarda.
- **Shortlist?** Não. Descartado para o caso principal.

### 6.4 APScheduler

- **O que é / problema**: biblioteca de **agendamento** (gatilhos cron/intervalo/data), não fila distribuída. 3.11.3 (2026-06-28, estável); 4.x só alfa (4.0.0a6; README: "do NOT use this release in production"). MIT.
- **Python/FastAPI**: `AsyncIOScheduler` no `lifespan`; é o equivalente mais próximo do scheduler em processo atual `[INFERENCIA]`.
- **Infra**: job store em memória (volátil), SQLAlchemy, MongoDB; SQL Server não verificado. "Job stores must never be shared between schedulers": com N réplicas o cron dispara N vezes sem lock externo. A 4.x tem leases para múltiplos schedulers (alfa).
- **Funcionalidades**: `misfire_grace_time`, `coalesce`, `max_instances`, pause/resume de agendamento.
- **Limitações**: sem retry, prioridade, cancelamento em execução, fila ou UI.
- **Shortlist?** Não. Só como gatilho auxiliar de uma fila (recomendado na doc do Dramatiq).

### 6.5 SAQ

- **O que é / problema**: fila assíncrona sobre Redis ou PostgreSQL. 0.26.5 (tag; sem releases no GitHub), MIT, ~902 estrelas, pré-1.0.
- **Python/FastAPI**: async nativo; **Web UI embutida montável no FastAPI/Starlette**.
- **Funcionalidades**: `Status` (new, queued, active, aborting, aborted, failed, complete), `progress` e `meta`; abort; retry com backoff e jitter; `CronJob(unique=True)`; heartbeat + sweep; `group_key` e prioridade só no PostgreSQL.
- **Limitações**: pré-1.0, evidência fraca de garantias (at-least-once vs at-most-once não verificado); timeout padrão 10 s e retries=1 (configurar para análises longas); async-only; sem pause; sem Prometheus/OTel documentados; benchmarks do próprio projeto divergem entre arquivos.
- **Shortlist?** Não; reserva / PoC secundária.

### 6.6 Hatchet

- **O que é / problema**: orquestrador de tarefas e workflows duráveis com **Postgres** como camada de durabilidade (RabbitMQ opcional). v0.114.2 (2026-10-26), MIT, ~8,3 mil estrelas, **0.x**.
- **Python/FastAPI**: SDK Python assíncrono; FastAPI dispara runs via cliente `[INFERENCIA]`.
- **Infra**: engine + API + dashboard + Postgres; Helm; Hatchet Lite para dev.
- **Funcionalidades**: concorrência por chave CEL com `max_runs` (limite global e por tipo, nativo); retries com `backoff_factor`; `execution_timeout` (60 s) e `schedule_timeout` (5 min) padrões; cancelamento cooperativo; UI, Prometheus e OTel; cron dinâmico por API; pausa de workflow (`pause()`/`unpause()`, afeta o workflow inteiro, runs em curso continuam: **Parcial**).
- **Limitações**: cron **somente UTC** (sem timezone nativo; ocorrências perdidas com o engine fora **não** são repostas); prioridade só 3 níveis e só dentro do mesmo workflow; 0.x e comunidade pequena; sem benchmark independente; Postgres novo.
- **Shortlist?** Sim, como alternativa mais leve ao Temporal (posição 5), cenário B; risco 0.x.

### 6.7 Restate

- **O que é / problema**: runtime de durable execution leve (journal próprio, RocksDB); o servidor *chama* os serviços por HTTP (push). v1.8.1 (2026-10-21), ~4,7 mil estrelas. **Licença BUSL 1.1** (não é open source; produção e uso interno permitidos; proíbido oferecer "Public Restate Platform Service"; converte a Apache 2.0 após 4 anos por versão).
- **Python/FastAPI**: SDK Python (3.11+); `restate.app([...])` é ASGI; integração com FastAPI não verificada.
- **Infra**: StatefulSet com volume persistente (operador exige CRDs); cluster exige snapshots em S3; sem banco relacional.
- **Funcionalidades**: cancel (gracioso) / kill / pause / resume / purge, o conjunto de operações mais bem distinguido junto com Temporal; `Idempotency-Key` no ingress (24 h); sob demanda call/send/delay.
- **Limitações**: **sem cron nativo** (padrão de guia só em TS/Java/Go, não Python); concorrência/prioridade não verificadas (página retornou 404); jovem, comunidade menor; versionamento de deployments cuidadoso.
- **Shortlist?** Não (BUSL, cron e concorrência).

### 6.8 BullMQ (lacuna registrada)

> [!warning] Lacuna de pesquisa
> **Nenhum agente do Vault avaliou o BullMQ em profundidade** (não há nota). A instrução original pedia considerá-lo só se houvesse vantagem arquitetural que justificasse. O agente de redação fez uma **consulta rápida e superficial** à página inicial da documentação oficial em 2026-11-17 ([docs.bullmq.io](https://docs.bullmq.io/)). O que segue é só o que essa página afirma; o restante é **não verificado**.

- **O que é**: "fast and robust distributed job and message queue". Licença MIT.
- **Backend**: Redis 6.2+ (ou Valkey/Dragonfly) **ou PostgreSQL 13+** (a página lista ambos; o suporte a PostgreSQL é recente nessa documentação e não foi aprofundado).
- **Linguagens**: Node.js/TypeScript e Bun; SDKs de **Python**, Elixir, Rust, .NET e PHP (PHP só producer); a página diz que todos os SDKs compartilham os mesmos scripts e interoperam. Nível de maturidade do SDK Python e adequação a FastAPI: **não verificados**.
- **Funcionalidades citadas**: prioridades; delayed jobs; *job schedulers* para jobs repetíveis (cron ou intervalo); retries com backoff; rate limiting e concorrência global por fila; flows (pai-filho); sandboxed processors; job cancellation; Prometheus metrics. Guia de "Pausing queues" existe, mas seu conteúdo não foi lido.
- **Garantias (página oficial)**: at-least-once ("a job can run again if a worker crashes or loses its lock, so processors should be idempotent"); transições de estado atômicas (scripts Lua no Redis; funções SQL transacionais no PostgreSQL).
- **Infra e limitações para o CX Expert** `[INFERENCIA]`: SQL Server não é backend; exigiria Redis ou PostgreSQL (mesma dependência das soluções Redis/Procrastinate); o ecossistema é Node.js, com SDK Python como cidadão secundário; timezone, dashboard, metadados de job no SQL Server e semântica exata de cancelamento não verificados.
- **Shortlist?** Não incluído: nenhuma vantagem arquitetural identificada sobre Celery/Procrastinate para um backend Python, e a avaliação não é suficiente. Se a Dell tiver Redis aprovado e houver interesse em Node, vale uma avaliação formal posterior.

---

## 7. Disponibilidade no ambiente Dell

> [!danger] Estado real: NADA foi confirmado internamente
> Nenhum agente teve acesso ao Confluence, ao DDC, ao KOB, a catálogos de serviços ou a registries de imagens da Dell. **Não existe, nesta pesquisa, nenhum item na categoria "Confirmada na Dell".** O que aparece abaixo é público, possibilidade técnica ou pendente. Notas: [KOB](../04-Infraestrutura-Dell/KOB.md), [DDC](../04-Infraestrutura-Dell/DDC.md), [Imagens Aprovadas](../04-Infraestrutura-Dell/Imagens-Aprovadas.md), [Serviços Gerenciados](../04-Infraestrutura-Dell/Servicos-Gerenciados.md), [Licenças e Custos](../04-Infraestrutura-Dell/Licencas-e-Custos.md), [Pendências](../04-Infraestrutura-Dell/Pendencias-Infraestrutura.md).

Acessos tentados: MCP do Atlassian/Confluence (disponível, **não autenticado**); Chrome com sessão Dell (não usado, exigiria autorização); busca local nas notas do usuário (nenhuma documentação de infraestrutura Dell encontrada). Fontes públicas sobre a Dell: um blog da Dell Digital de 2023-01-10 dizendo que a TI interna escolheu VMware Tanzu Kubernetes (marketing, auto-reportado, não prova que o KOB seja Tanzu); a expressão "Dell Digital Cloud" como catálogo self-service veio só de um snippet de busca e o blog citado retornou 404, portanto **não verificada**. Busca pública por "KOB" Dell não retornou nada.

### 7.1 Confirmada na Dell

**Nenhum item.** (Vazio por falta de acesso a fonte interna.)

### 7.2 Documentada publicamente (sobre os produtos, não sobre a Dell)

| Fato | Fonte | Rótulo |
|---|---|---|
| CronJob/Job/`timeZone`/`suspend`/Kueue existem em Kubernetes conforme | docs do Kubernetes e Kueue | `[OFICIAL]` |
| Temporal, Airflow, Hatchet, Procrastinate, Argo: requisitos de banco (PostgreSQL/MySQL), SQL Server não suportado | docs oficiais de cada projeto | `[OFICIAL]` |
| Licenças: Redis (BSD-3 até 7.2; RSALv2/SSPLv1; 8.x AGPLv3 opcional), RabbitMQ MPL 2.0, Dramatiq LGPL-3.0+, Restate BUSL 1.1, Temporal MIT, etc. | LICENSE/PyPI/API do GitHub | `[OFICIAL]` |
| Airflow Helm chart 1.22.0 exige Kubernetes >= 1.30.13 | doc do chart | `[OFICIAL]` |
| Argo Workflows instala CRDs cluster-scoped (ou por namespace) | doc de instalação | `[OFICIAL]` |
| Dell Digital declarou publicamente ter escolhido VMware Tanzu Kubernetes (2023) | blog Dell | marketing, confiança baixa |

### 7.3 Possibilidade técnica de implantação

Nada contradiz a implantação, mas **ninguém verificou o KOB** `[INFERENCIA]`:

- Deployments de API, workers, dispatcher e Flower; CronJob (`batch/v1`) e `timeZone` (K8s >= 1.27).
- RabbitMQ, Redis ou PostgreSQL autohospedados (StatefulSet/Helm/operador; o RabbitMQ Cluster Operator exige CRDs).
- Temporal self-hosted via Helm (4 serviços + banco); Hatchet via Helm; Argo e Kueue (CRDs).
- Fila própria sobre SQL Server + CronJob: usa só o SQL Server existente, imagem Python e CronJob.

### 7.4 Não confirmada / pendente de validação interna

| Item da seção 6 das instruções | Estado |
|---|---|
| 1. Imagens Docker aprovadas por ferramenta | Pendente (nomes de imagens públicas listados só como origem para pedir aprovação) |
| 2. Quais estão como serviço gerenciado no DDC | Pendente |
| 3. Redis gerenciado | Pendente |
| 4. RabbitMQ gerenciado | Pendente |
| 5. PostgreSQL gerenciado | Pendente |
| 6. Temporal ou orquestrador/plataforma de jobs interna | Pendente |
| 7. Instalar direto no KOB | Pendente (tecnicamente possível) |
| 8. Permissões e aprovações | Pendente |
| 9. Restrições de rede, armazenamento, persistência | Pendente |
| 10. Custos associados (chargeback) | Pendente (preços públicos de Cloud existem; ver seção 12) |
| 11. Licenças comerciais necessárias | Pendente |
| 12. Limitações de uso corporativo (AGPL/SSPL/RSAL/BUSL, SaaS externo) | Pendente; SaaS externo (Temporal/Prefect Cloud) assumido como proibido `[HIPOTESE]` |

O SQL Server é a única peça provavelmente existente (o CX Expert o usa) `[INFERENCIA]`, mas pode-se hospedar tabelas de jobs e suportar a carga de polling nele só com aprovação do DBA (também pendente). As perguntas objetivas estão na seção 19.

### 7.5 Atualização pós-análise do código (2026-11-17)

Nada mudou na confirmação interna: **continua não havendo item "Confirmada na Dell"**. O que a leitura do código acrescenta `[fonte: AVALIACAO_MIGRACAO_JOBS; citações não reverificadas]`: o backend já roda em pod com 4-8 Gi (`k8s/prd/deployment.yaml`, por causa do Whisper local), com `Recreate`, grace de 60 s, `--workers 1`, CI no GitLab (`.gitlab-ci.yml`, deploy dev/hml/prd por `DEPLOYMENT_NAME`) e banco com `READ_COMMITTED_SNAPSHOT=OFF` segundo a documentação do repositório; tudo isso descreve o ambiente do **código**, não confirma nada sobre KOB/DDC (`[DELL-NAO-CONFIRMADO]`). Efeito na viabilidade: a opção **S0** (endurecer o código atual) só depende do DBA (colunas novas, índice, carga de polling, RCSI) e não de RabbitMQ, PostgreSQL ou CRDs, o que a torna a menos dependente da Dell. Limites de pod/memória/GPU para workers com Whisper e política de RCSI passam a ser perguntas prioritárias (seção 19).

**Respostas parciais de infraestrutura (evidência indireta)** `[fonte: Pendências de Infraestrutura, tiradas do repositório do backend por outro agente; citações não reverificadas]`: o que o CX Expert **usa hoje** na Dell, não a política do que se pode instalar de novo. Base Python aprovada em `harbor.dell.com/devops-images` (imagem nova exige o processo "New DevOps Image" no DevOps360); **nenhuma referência** a Redis, RabbitMQ, PostgreSQL ou Temporal no projeto; SQL Server compartilhado, Vault, Artifactory, F5 NGINX ingress e Dynatrace OneAgent (sem Prometheus/`/metrics`); a equipe é admin do **namespace**, não do cluster; NetworkPolicy bloqueada para a conta; o pipeline (`devops-k8s-cli`) aplica só `secret, configmap, deployment, service` (StatefulSet, CronJob, PVC e CRD não testados; CRDs/operadores com bloqueio provável); **StorageClass não confirmada** (hoje `emptyDir`, PVC comentado); `automountServiceAccountToken: false`; `Recreate`, 1 réplica, grace 60 s, sem PDB; produção exige RFC ServiceNow com aprovação manual; pacotes PyPI novos são viáveis (SCA/Xray); SaaS novo tratado como proibido até confirmação. **Efeito**: S0/S2 são as únicas opções que usam só o que já está provado no namespace; S1 depende de RabbitMQ (imagem, StatefulSet/PVC sem StorageClass, aprovações): risco alto; S3 depende de PostgreSQL novo, Temporal e armazenamento: a mais exposta. Isso torna o **cenário A muito mais plausível que o B**; com V ajustado, A: S0 3,91, Celery + RabbitMQ 3,07; B: S0 3,57, Temporal 3,48, Celery + RabbitMQ 3,46 (seção 13.4; [Matriz Ponderada](../06-Decision/Matriz-Ponderada.md) 7.9). O que a Dell permite instalar de novo continua `[DELL-NAO-CONFIRMADO]`.

---

## 8. Matriz comparativa completa

Fonte: [Matriz Comparativa](../06-Decision/Matriz-Comparativa.md) (consolidação independente de Comparativo Task Queues, Comparativo Orchestrators, Garantias, Recuperação, Retry, Idempotência e Serviços Gerenciados). Classificação: **N** = Nativo (oferecido diretamente), **C** = Configurável (configuração ou componente adicional), **I** = Implementação adicional (código próprio), **P** = Parcial, **X** = Não suportado, **?** = não verificado em fonte oficial (isso **não prova ausência**). Cada célula traz a classe e a observação que a justifica. Só foram reverificados pelo agente de decisão: Celery revoke/statedb/cancel_consumer, versão e licença do Celery, SQL Server ausente no Temporal, cron UTC do Hatchet e parâmetros de K8s Job/CronJob; o restante mantém o rótulo original. **Nada aqui é confirmado na Dell.**

Correções aplicadas nesta cópia, conforme a validação cruzada: licença do RQ é BSD-2-Clause; pausa do Hatchet é Parcial; timeouts do Hatchet são Nativo; teto de backoff do Job é 10 min.

| Critério | Celery + RabbitMQ | Celery + Redis | Dramatiq | RQ | Temporal | Prefect | Airflow | K8s Jobs/CronJobs | Argo Workflows |
|---|---|---|---|---|---|---|---|---|---|
| Integração Python | N: biblioteca Python | N | N | N | N: SDK oficial | N | N: DAGs em Python | I: cliente `kubernetes` | I: REST/YAML; SDK Python de terceiros não avaliado |
| Integração FastAPI | C: sem integração oficial; API publica com `send_task`, workers em Deployment próprio | C: idem | P: sync, roda em threadpool | P: sync | C: cliente no lifespan; sem guia oficial | C: cliente Python | C: via REST API | I: API do K8s | I: REST do Argo Server (não verificado) |
| Persistência de jobs | C: durável com quorum + mensagens duráveis + confirms; catálogo consultável não existe | P: depende de RDB/AOF; eviction pode corromper | C: broker durável; DLQ por 7 dias | P: Redis; registries com TTL | N: event history em Postgres/MySQL/Cassandra | N: Postgres (SQLite dev) | N: Postgres/MySQL | P: objeto no etcd até o TTL | N: CRD no etcd; archive opcional |
| Prioridade | C: `x-max-priority`; estrita em quorum só no RabbitMQ 4.3+ (divergência) | P: emulada, poucos níveis, aproximada | P: por worker; só entre mensagens já consumidas | P: ordem das filas | C: priority keys, best-effort | C: por work queue | C: `priority_weight` | C: só com Kueue (CRDs) | P: prioridade na fila de sincronização/lock; sem fila global |
| Concorrência global | P: soma dos `--concurrency`; sem teto central | P: idem | P: soma de threads/processos | P: nº de workers | C: slots por worker; soma na Task Queue | N: limite do work pool | N: `parallelism`/pools | C: quota do Kueue; sem Kueue, I | N: `parallelism` do controller |
| Concorrência por tipo | I: filas dedicadas ou semáforo próprio; `rate_limit` é por worker (confirmado) | I: idem | C: `ConcurrentRateLimiter` | C: RateLimit novo na v3.0, não re-verificado | P: Task Queues separadas ou semáforo no código | C: limites nomeados/tags | N: pools | C: ClusterQueue por tipo (Kueue); quota é em recursos | N: semáforos/mutex |
| Agendamento cron | C: Beat (processo único) + `timezone` | C: Beat/RedBeat | I: precisa de APScheduler | P: CronScheduler novo; `rq-scheduler` estagnado | N: Schedules com timezone e overlap policy | N: cron/interval/RRule | N: timetables | N: CronJob (`timeZone` estável desde 1.27, confirmado) | N: CronWorkflow com `timezone` |
| Execução sob demanda | N: `delay`/`apply_async` | N | N | N | N: `start_workflow` | N: `run_deployment` | P: REST/CLI; overhead de DagRun | I: criar Job via API | N: criar Workflow |
| Retry/backoff | N: `autoretry_for`, `retry_backoff`, jitter | N | N: 20 tentativas padrão, backoff exponencial | P: lista de intervalos; exige scheduler | N: retry policy por activity | N | N | N: `backoffLimit` padrão 6, atraso 10 s dobrando, teto 10 min (confirmado); só nível de pod | N: `retryStrategy` |
| Timeout | N: hard/soft time limit (não vale em pool solo/threads) | N | N: 10 min padrão, best-effort | N: `job_timeout` | N: 4 tipos | N (parâmetro exato não verificado) | N: `execution_timeout` | N: `activeDeadlineSeconds` (precedência sobre backoffLimit, confirmado) | C: `activeDeadlineSeconds` (não verificado na página de retry) |
| Pause/resume | P: só `cancel_consumer` nos workers (fila segue no broker); sem pause de execução | P: idem | X: nada oficial | P: `rq suspend` global | N: Workflow Pause (1.30+, flag; Cloud só por convite), pause de Schedule e de Activity | P: pausa de work queue e schedule; run não verificado | P: pausa de DAG | P: `suspend` do Job (SIGTERM aos pods, confirmado) e do CronJob | N: suspend/resume |
| Cancelamento em execução | P: `revoke(terminate=True)` mata o processo filho (confirmado); doc o chama de último recurso | P: idem | C: `dramatiq-abort` de terceiros | N: `send_stop_job_command` | N: cancel gracioso exige heartbeat; terminate | N: depende de worker/infra compatível; relatos de runs presas em CANCELLING `[COMUNIDADE]` | P: marca failed/kill de task | P: delete/suspend, sem compensação | N: stop/terminate |
| Exclusão de jobs | I: não há remoção por ID no broker; `purge` esvazia a fila | I: idem | P: DLQ/requeue | N: `job.delete()` | P: retenção do namespace/batch (não verificado) | ? | N: UI/API `[INFERENCIA]` | N: delete + TTL | N: delete + TTL |
| Consulta de status | C: result backend; `PENDING` é ambíguo (id desconhecido) | C: idem | P: middleware Results | N | N: `describe` | N | N | P: só contagens do Job | N |
| Progresso customizado | C: `update_state` com meta | C: idem | I: sem progresso nativo | N: `job.meta` | N: Query (rejeitada se pausado) | I | I: XCom/logs | I: o pod grava em banco | I |
| Recuperação após falhas | C: `acks_late` + `reject_on_worker_lost` + quorum; tarefa "veneno" pode sumir após 20 redeliveries | P: visibility timeout 1 h por padrão; reentrega espúria | N: ack só no fim; reentrega pelo broker | P: abandonado vai para Failed, sem reexecução automática documentada | N: replay do histórico; activity at-least-once | P: runs zombie detectadas por heartbeat/automação | N: zombies retentadas | P: novo pod até `backoffLimit`; Job `Failed` não reinicia | N: retry por passo; controller reconcilia |
| Escalabilidade horizontal | N: workers; Beat único | N | N | N: scheduler por fila | N: workers e servidor escaláveis | C: Postgres + Redis | N | N: depende do cluster; pressão no etcd com muitos Jobs | P: controller único (hot-standby) |
| UI/Dashboard | C: Flower (componente à parte) | C: Flower | X: sem UI oficial | C: `rq-dashboard` separado | N | N | N | X: só dashboards do cluster | N |
| Prometheus/Grafana | C: via Flower (não nativo) | C: idem | N: middleware Prometheus | I: exporter não verificado | C: métricas + dashboards comunitários | ? | C: StatsD/OTel | C: kube-state-metrics `[INFERENCIA]` | N: porta de métricas do controller |
| Logs e tracing | C: eventos + instrumentação OTel contrib | C | ? | ? | C | N: logs/UI | N: logs por task | C: logs de pods; coleta externa | C: artifacts/logs de pods |
| Compatibilidade Kubernetes | N: Deployments (API, worker, Beat, Flower); possibilidade técnica, Dell não confirmada | N: idem | N | N | N: Helm; 4 serviços + banco | N: worker K8s | N: Helm; chart exige K8s >= 1.30.13 `[OFICIAL via nota Imagens Aprovadas]` | N: nativo | N: nativo; CRDs cluster-scoped |
| Dependências externas | RabbitMQ (+ result backend + Beat + Flower) | Redis (+ Beat/RedBeat + Flower) | RabbitMQ ou Redis (+ APScheduler) | Redis | PostgreSQL/MySQL (+ ES opcional); 4 serviços | Postgres (+ Redis p/ escala) | Postgres/MySQL (+ broker p/ Celery) | Nenhuma; Kueue = CRDs | Opcional Postgres/MySQL; CRDs |
| Complexidade operacional | Alta `[INFERENCIA]` | Média-alta | Média | Baixa-média | Alta | Média | Alta | Baixa (nativo) / média (+Kueue) | Média-alta |
| Licenciamento | BSD-3-Clause (Celery, PyPI confirmado) + RabbitMQ MPL 2.0 (Broadcom; edição comercial à parte) | BSD-3 (Celery) + Redis: BSD até 7.2; RSAL/SSPL em 7.4+; AGPLv3 como opção no 8+; Valkey BSD. Parecer jurídico Dell necessário | **LGPL-3.0+** (copyleft fraco, não permissivo; divergência resolvida na seção 14.6) | BSD-2-Clause (PyPI, confirmado na validação cruzada) | MIT (servidor); Cloud pago | Apache-2.0; RBAC/SSO só no Cloud Enterprise | Apache-2.0 | Apache-2.0 | Apache-2.0 (CNCF graduado) |
| **Extra**: cron sem duplicar entre réplicas | I: um Beat (`replicas: 1`) ou RedBeat; chave de disparo única no catálogo | C: RedBeat com lock | I | P: 1 scheduler por fila, failover ~15 min | N: Schedule único + overlap policy | N | C: `max_active_runs`; scheduler HA por locks de linha | P: `Forbid`, mas doc admite 0 ou 2 Jobs (confirmado) | N: `concurrencyPolicy`; DST pode executar 0/1/2 vezes |
| **Extra**: SQL Server oficial | X (broker); catálogo na aplicação | X | X | X | X (confirmado) | X | X (removido no 2.9.0, não re-verificado) | n/a (sem banco) | X (archive) |

### 8.1 Alternativas adicionais (colunas extras)

Mesma legenda; menos evidência e várias são 0.x.

| Critério | Taskiq | Procrastinate | Hatchet | Restate | Huey | SAQ | APScheduler |
|---|---|---|---|---|---|---|---|
| Backend | RabbitMQ, Redis, NATS, SQS, Kafka | **PostgreSQL 13+ obrigatório** | **Postgres** (+RabbitMQ opcional) | Journal próprio (+S3 em cluster) | Redis, PG, SQLite | Redis, PG | Memória/SQL/Mongo |
| Persistência | C: depende do broker e do ack_type (divergência `when_saved` vs `when_received`) | N: linhas no Postgres | N | N: journal | X: sem ack, perde tarefa | P: heartbeat + sweep, semântica não verificada | P: job store; 3.x sem coordenação |
| Prioridade | C: só aio-pika | N: inteiro; risco de starvation | P: 3 níveis, só no mesmo workflow | ? | C: precisa PriorityRedisHuey | P: só Postgres | X |
| Concorrência global | P | P: `--concurrency` por worker | N: slots + chave constante | ? | P | P | P |
| Concorrência por tipo | I | C: `lock`/`queueing_lock`/filas | N: chave CEL + `max_runs` | ? | P: lock por tarefa | P: `group_key` (PG) | P: `max_instances` só no processo |
| Cron | C | N: `tzinfo`; banco garante 1x por período | P: só UTC (confirmado); ticks perdidos com o engine fora não são repostos (confirmado) | I | P: sem timezone documentado | P | N (3.x) |
| Retry/backoff | C | N: `exponential_wait` | N | N (detalhes ?) | N | N | X |
| Timeout | P | ? (não encontrado) | N: execution_timeout 60 s, schedule_timeout 5 min (validação cruzada) | ? | P | N | X |
| Pause/resume | X | X | P: pausa do workflow inteiro (novas runs), não de uma run (validação cruzada) | N | P: revoke por tipo | X | P: pausar job/scheduler |
| Cancelar em execução | I: pacote 0.0.1 | N: cooperativo (`abort=True`) | N: cooperativo | N: cancel/kill | X | N: abort | X |
| Status/progresso | C: `ProgressTracker` | P: tabelas/eventos; sem progresso nativo | N status; progresso I | N | P | N | X |
| FastAPI | N: `taskiq-fastapi` | C: async-first, sem guia oficial | C | ? | P: sync | N-ish: UI montável | C: lifespan |
| UI/Prometheus | P / N | P (shell; portal "not yet") / I | N / N | N / ? | X | N / ? | X / I |
| Licença | MIT | MIT | MIT | **BUSL 1.1** | MIT | MIT | MIT |
| Maturidade | 0.13 | 3.11, comunidade pequena (~90 contrib.) | 0.114 (0.x) | 1.8 | 3.5 | 0.26 (0.x) | 3.11 (4.x alfa) |

"Backend", "Persistência" etc. das colunas extras vêm de [Taskiq](../02-Task-Queues/Taskiq.md), [Procrastinate](../02-Task-Queues/Procrastinate.md), [Hatchet](../03-Workflow-Orchestration/Hatchet.md), [Restate](../03-Workflow-Orchestration/Restate.md), [Huey](../02-Task-Queues/Huey.md), [SAQ](../02-Task-Queues/SAQ.md), [APScheduler](../02-Task-Queues/APScheduler.md). Pontos ainda sem fonte: timeout do Procrastinate, prioridade e concorrência do Restate. BullMQ: **não avaliado** (seção 6.8).

### 8.2 Leitura crítica

1. Nenhuma coluna é "Nativo" em tudo. As combinações críticas para o CX Expert (limite por tipo + cancelar em execução + cron sem duplicar + sobreviver a restart) só ficam todas Nativas em Temporal (exceto limite por tipo, Parcial) e, com ressalvas, em Hatchet e Argo.
2. A linha "Pause/resume" mistura só o que cada ferramenta chama de pausa; a distinção fila x worker x workflow x execução está na seção 4.
3. **SQL Server**: coluna a coluna, ninguém o suporta como backend (Temporal confirmado; Airflow removido no 2.9.0 ou "não testado em HA", ver seção 14.6).
4. Células "?" não foram verificadas na documentação oficial aberta; não são prova de ausência.

---

## 9. Métricas de avaliação

Notas: [Métricas](../05-Reliability-Performance/Metricas.md), [Benchmarks](../05-Reliability-Performance/Benchmarks.md). Para cada métrica: o que mede, por que importa, como medir e que benchmark existe. Rótulos: `[OFICIAL]` (vendor/mantenedor), `[BENCHMARK-INDEP]` (terceiros, qualidade variável), `[ESTIMATIVA]`/`[HIPOTESE]` (a validar). **Fonte neutra de medição**: timestamps gravados pela aplicação na tabela `job_event` (`submitted_at`, `enqueued_at`, `started_at`, `finished_at`, `attempt`) mais Prometheus (Flower, `rabbitmq_prometheus`, métricas do SDK do Temporal, `kube-state-metrics`, métricas do controller do Argo) e um efeito sintético em tabela `effects(job_id, attempt_id)` no SQL Server para contar perdas e duplicatas sem confiar no estado da própria ferramenta `[INFERENCIA]`.

### 9.1 Performance

| Métrica | O que mede / por que importa | Como medir | Benchmark publicado |
|---|---|---|---|
| Throughput (jobs/s) | Jobs concluídos por tempo com N workers saturados; capacidade em picos | M jobs sintéticos; M / (t_fim - t_início) | 20.000 no-ops, 10 workers, M2 Pro, Redis: Dramatiq 1,53 s (padrão) / Celery 11,68 s (threads) / RQ 51 s `[BENCHMARK-INDEP informal]`. Temporal, Prefect, Airflow, Argo, K8s: nenhum comparável |
| Latência de enfileiramento | Tempo da submissão até broker/DB confirmado; impacta a resposta do FastAPI | `submit()` p50/p95/p99, com/sem publisher confirms | Enfileirar 20.000: Huey 2,40 s, Dramatiq 3,27 s, RQ 4,03 s, Celery 6,34 s, Procrastinate 17,51 s (totais, não por job). Temporal StartWorkflowExecution p50/p90 23,8/42,6 ms (self-hosted, MySQL) `[OFICIAL vendor, 2024]` |
| Latência submissão a início | Fila de espera; experiência e SLA | `started_at - enqueued_at`; Temporal `schedule_to_start_latency` | Temporal workflow completo p50 750 ms self-hosted `[OFICIAL vendor]`; demais: nenhum |
| Tempo de processamento | Separa custo do job do overhead da ferramenta | `finished_at - started_at` | Depende do workload |
| Latência de recuperação após falha | Do kill do worker ao reinício do job | `kill -9`/`kubectl delete pod --grace-period=0`; tempo até `attempt=2 started` | Nenhum publicado. Parametrizável: visibility timeout Celery+Redis 1 h `[OFICIAL]`; heartbeat Temporal; Prefect 9 min no Cloud `[OFICIAL]` |
| Overhead da ferramenta | Tempo extra vs função local | Job `noop` | Temporal ~0,4 a 0,9 s por workflow completo `[OFICIAL vendor]`; startup de Pod no K8s `[HIPOTESE]`, sem número publicado |
| CPU e memória | Dimensionamento e custo | `kubectl top`, cAdvisor, Prometheus por componente | Nenhum comparável encontrado |

### 9.2 Confiabilidade

| Métrica | O que mede | Como medir | Benchmark |
|---|---|---|---|
| Taxa de jobs perdidos | Jobs aceitos que nunca chegam a estado final (requisito principal) | `submitted - (done + failed + dead)` após experimento com falhas | Nenhum. Esperado `[INFERENCIA]`: Celery default (ack early) > 0; `acks_late`/Dramatiq/Temporal ~0 em kill de worker |
| Execução duplicada | Execuções por `job_id` > 1 | `count(distinct attempt_id)` por job | Nenhum |
| Efeito duplicado no negócio | Linhas duplicadas apesar da idempotência | Duplicatas em `effects` | Nenhum |
| Taxa de sucesso, falha e retry | SLO; custo e saúde de dependências | Contadores por estado final; `sum(attempt-1)/n` | Nenhum |
| MTTR | Tempo até o job voltar a progredir | Ver recuperação | Nenhum |
| Recuperação após restart de pod | % dos jobs em voo que terminam após kill | Experimentos C de [Plano de Benchmark](../05-Reliability-Performance/Plano-de-Benchmark.md) | Nenhum |
| Indisponibilidade de broker/banco | Rejeita, bufferiza ou perde | Chaos (NetworkPolicy/Chaos Mesh) por X s | Nenhum; qualitativo na seção 11 |

### 9.3 Escalabilidade

| Métrica | Como medir | Benchmark |
|---|---|---|
| Throughput com 1, 2, 4 e 8 workers; eficiência `T(N)/(N*T(1))` | Repetir o teste de throughput com N workers | Nenhum multi-N comparável (só N=10 no estudo informal) |
| Múltiplas filas (isolamento) | 2 filas com cargas distintas; latência da fila "quente" | Nenhum |
| Aumento de carga | Rampa com k6/Locust no endpoint de submissão | Nenhum |
| Limite global e por tipo | 100 jobs com cap 4; máximo de `running` simultâneo | Nenhum |

### 9.4 Operação e manutenção (majoritariamente qualitativo)

Complexidade de implantação (manifestos/Helm values, tempo até "hello job"); número de componentes (Celery+RabbitMQ: broker + worker + Beat + result backend + Flower; Temporal: 4 serviços + banco; Airflow: scheduler, API, workers, metadata DB) `[INFERENCIA]`; complexidade de configuração (defaults perigosos do Celery: `acks_late`, `reject_on_worker_lost`, visibility timeout, prefetch 4, delivery limit 20 `[OFICIAL]`); facilidade de atualização (simular upgrade em staging); intervenção manual (contar nos experimentos: DLQ, zombie, requeue); troubleshooting (cronometrar "job preso"); maturidade da comunidade (estrelas, releases, contribuidores na seção 12); qualidade da documentação (a doc responde "o que acontece se o worker morrer?": Celery, Temporal, Airflow sim; RQ e Dramatiq deixam lacunas).

### 9.5 Experiência de desenvolvimento

Integração com FastAPI (linhas e tempo para submissão + status; Taskiq nativo; Celery/Dramatiq/RQ/Procrastinate exigem padrão de projeto; Temporal sem guia oficial); curva de aprendizado (horas até o primeiro job com retry+timeout; Temporal exige determinismo); facilidade de testes (Dramatiq stub broker, Celery `task_always_eager` não prova garantias de entrega, Temporal test environment `[HIPOTESE]`); esforço de novas funcionalidades; SDKs.

### 9.6 Custo

Infraestrutura (vCPU/GB por componente em repouso e sob carga x preço; `[DELL-NAO-CONFIRMADO]` preços e cotas do KOB/DDC); recursos estimados (K8s Jobs: zero custo em repouso `[INFERENCIA]`); licenciamento (seção 12); serviços gerenciados (Temporal Cloud por Actions); custo operacional (horas/mês `[HIPOTESE]`).

### 9.7 O que os benchmarks publicados realmente dizem

- **Steven Yue** (GitHub, jun/2024, atualizado em 2025-11-01) `[BENCHMARK-INDEP informal]`: M2 Pro 16 GB, Redis (Procrastinate em PostgreSQL), 20.000 jobs no-op, 10 workers, tempo total em segundos: Taskiq 2,03; Dramatiq 1,53 (padrão 10p x 8t; 4,12 a 4,35 em outras configs); Huey 3,62/4,15; Celery 11,68 (threads)/17,60 (processos); Procrastinate 27,46; ARQ 35,37; RQ 51,05. Limitações: versões não informadas, jobs no-op, laptop, sem repetições, sem falhas, sem RabbitMQ, sem SAQ. Mede **overhead de gerenciamento**, provavelmente irrelevante para análises de minutos `[HIPOTESE]`. [Repositório](https://github.com/steventen/python_queue_benchmark), [artigo](https://stevenyue.com/blogs/exploring-python-task-queue-libraries-with-load-test).
- **Temporal, latência Cloud vs self-hosted** (blog do vendor, 2024-05-22) `[OFICIAL vendor]`: self-hosted com MySQL, um workflow por vez; WorkflowEndToEnd p50/p90 750/950 ms (self-hosted) vs 376/476 ms (Cloud). Não é throughput. [Blog](https://temporal.io/blog/benchmarking-latency-temporal-cloud-vs-self-hosted-temporal).
- **Windmill** compara Airflow, Prefect, Temporal, Hatchet, Kestra (autor é concorrente; página de conclusão sem números): só indício.
- Números de blogs secundários (bswen, index.dev, dasroot, markaicode) **não foram verificados** (HTTP 403 ou sem metodologia); discordam entre si em ordens de grandeza; não entram na decisão.
- **Não encontrado**: benchmark independente de Prefect, Airflow, Argo, K8s Jobs; recuperação (MTTR), perda e duplicidade de qualquer ferramenta; CPU/memória comparáveis; SQL Server como backend; benchmark Redis vs RabbitMQ para Celery; nada do ambiente Dell.

---

## 10. Proposta de benchmark

Nota: [Plano de Benchmark](../05-Reliability-Performance/Plano-de-Benchmark.md). **Plano `[INFERENCIA]`; nada foi executado.** Disponibilidade de Chaos Mesh, `kubectl delete` e brokers no KOB: `[DELL-NAO-CONFIRMADO]`.

**Objetivo.** Comparar, com mesmo workload e infraestrutura, as finalistas (reduzir a 4 ou 5): Celery + RabbitMQ (quorum, `acks_late`), Celery + Redis, Dramatiq + RabbitMQ, RQ + Redis, Temporal, mais uma baseline K8s Job/CronJob ou Argo. Prefect e Airflow só se a recomendação indicar orquestração de DAGs.

**Ambiente.** Namespace dedicado (kind/k3d para ensaio); mesmos `requests/limits` por worker (ex. 1 vCPU/1 GiB), mesma imagem e threads; broker/DB com HA como em produção (RabbitMQ 3 nós quorum; Redis AOF `everysec`; Temporal com PostgreSQL); versões exatas registradas; SQL Server (ou contêiner equivalente) para efeitos sintéticos; Prometheus/Grafana; timestamps com `SYSUTCDATETIME()` do banco.

**Workload sintético** `[HIPOTESE de domínio]` (calibrar com tempos reais): tarefa `analysis(job_id, tipo, duracao)` com (1) leitura no SQL Server, (2) processamento (CPU/sleep), (3) chamada a serviço externo simulado com 5% de 503 transitórios, (4) efeito: `INSERT` em `effects` e upsert do resultado em uma transação, (5) estado `done`. Perfis: P0 noop (overhead), P1 2 s, P2 30 s (típica `[HIPOTESE]`), P3 5 a 10 min (fim de dia; testa timeouts, heartbeat, visibility timeout). Mix: 80% P1/P2 sob demanda (Poisson), rajada de fim de dia (P3, N=200) por cron; 2 níveis de prioridade; limite global W e por tipo (ex. 2 simultâneas do tipo "pesada").

| Experimento | O que faz | Cenários cobertos |
|---|---|---|
| A. Overhead e throughput | 20.000 jobs P0; N em {1, 2, 4, 8} workers; 5 repetições; com/sem publisher confirms; prefetch 1 vs 4 | desempenho, escala |
| B. Escalabilidade realista | Rampa até saturação no `POST /analyses` (k6/Locust); mede latência da API, queue-wait, cap respeitado, starvation | 10 |
| C. Falhas de worker | C1 delete pod `--grace-period=0`; C2 SIGKILL do filho (OOM); C3 kill **após o efeito e antes do ack**; C4 kill antes de iniciar; C5 partição de rede worker-broker/DB (visibility timeout curto) | 1, 5, 6, 7 |
| D. Falhas de infraestrutura | D1 broker fora 60 s; D2 banco fora 60 s; D3 rollout de API e workers com `terminationGracePeriodSeconds` curto vs longo | 2, 3, 4, 11 |
| E. Agendamento e duplicidade | Cron por minuto com job de 90 s (sobreposição), 2 e 3 réplicas, agendador parado 5 min | 9, 10 |
| F. Cancelamento e timeout | Cancelar 50 jobs em execução e 50 pendentes; timeouts soft/hard | 8, 12 |
| G. Jobs presos (opcional) | Desligar heartbeat/lease e medir detecção | recuperação |

**Ferramentas.** k6 ou Locust (carga); Chaos Mesh/LitmusChaos (PodChaos, NetworkChaos, StressChaos) com fallback `kubectl delete pod`/`kubectl exec kill -9`/NetworkPolicy; Makefile e Helm values versionados; CSV/Parquet; ponto de partida: `steventen/python_queue_benchmark` e `temporalio/benchmark-latency` + Omes.

**Critérios de sucesso propostos** `[HIPOTESE]`: jobs perdidos em C1 a C5 e D1/D2 = 0; efeito duplicado com idempotência = 0; execuções duplicadas apenas quantificadas; MTTR de worker morto <= 2 min (ajustar); caps global/por tipo nunca excedidos; cron sem sobreposição com 2 a 3 réplicas = 1 execução por janela; queue-wait p95 da fila interativa < alvo de UX (ex. 5 s); eficiência 1 a 8 workers >= 70% até o gargalo externo; intervenção manual 0 em falhas de worker. **Eliminatórios sugeridos**: perda de jobs em C1/D1 sem mitigação razoável; impossibilidade de impor cap por tipo; duplicidade de cron sem solução limpa.

**Ameaças à validade.** Mesma imagem, recursos e versões; ordem aleatória dos tratamentos; 5 a 10 repetições com mediana e IQR; aquecimento; monitorar broker/DB como gargalo oculto; noisy neighbor no KOB `[DELL-NAO-CONFIRMADO]`; configuração ruim de uma ferramenta enviesa (usar configuração recomendada pela doc com revisão cruzada); workload sintético distante do real.

**Experimentos adicionais pós-análise do código (2026-11-17)** `[INFERENCIA]`, nenhum executado: **H. Claim concorrente** (N workers disputando `UPDATE ... OUTPUT` com `UPDLOCK, READPAST, ROWLOCK` em SQL Server real, com RCSI desligado e ligado; medir claim duplicado, deadlock, starvation, carga no banco); **I. Cancel cross-instance** (cancelar na API um job que roda em outro pod; medir latência até o checkpoint e execução residual, e o caso de dono morto); **J. RPM global** (N workers com limitador no cliente LLM; contar 429 do gateway com e sem limitador; comparar bucket em tabela x lotes de permissões x 45/N); **K. Drenagem em SIGTERM** (rollout com job em voo: checkpoint gravado, lease liberado, retomada por outro worker); **L. Perfil Whisper** (tempo de carga do modelo, pico de RAM por job, OOM-kill do worker e recuperação por heartbeat). Notas de apoio: [Limite Global de Taxa do LLM](../05-Reliability-Performance/Limite-Global-de-Taxa-LLM.md), [Cancelamento e Pausa Cooperativos](../05-Reliability-Performance/Cancelamento-e-Pausa-Cooperativos.md), [Workers com Modelos Locais](../05-Reliability-Performance/Workers-com-Modelos-Locais.md), [Opção S0](../06-Decision/Opcao-Endurecer-Codigo-Atual.md).

**Templates de resultado** (preencher com a origem do dado: MEDIDO / PUBLICADO / ESTIMATIVA): Tabela 1 throughput e latência (ferramenta, workers, perfil, jobs/s, enqueue p95, queue-wait p50/p95/p99, CPU, memória); Tabela 2 escalabilidade (T(1), T(2), T(4), T(8), eficiência, gargalo); Tabela 3 resiliência (cenário, enviados, perdidos, execuções duplicadas, efeitos duplicados, MTTR, preso, intervenção manual); Tabela 4 agendamento e controle (disparos esperados/executados/duplicados/perdidos, sobreposição, caps, tempo de cancelamento); Tabela 5 operação (componentes extras, passos de deploy, horas para implementar, dificuldade de diagnóstico 1-5). Cronograma sugerido `[ESTIMATIVA]`: ~8 dias (ambiente e instrumentação, workload e adaptadores, A/B, C a F, análise).

---

## 11. Análise de cenários de falha

Nota: [Cenários de Falha](../05-Reliability-Performance/Cenarios-de-Falha.md) (com tabelas por ferramenta). **Tudo abaixo vem de documentação, não de teste.** Configuração de referência: Celery = RabbitMQ quorum queue (e variante Redis); Dramatiq = RabbitMQ; RQ = Redis; Temporal = self-hosted com PostgreSQL/MySQL; Airflow = KubernetesExecutor/CeleryExecutor. `NV` = não verificado.

### 11.1 Tabela dos 12 cenários

| # | Cenário | Celery (RabbitMQ/Redis) | Dramatiq | RQ | Temporal | Prefect/Airflow | K8s Job / Argo | Limitações comuns |
|---|---|---|---|---|---|---|---|---|
| 1 | Pod do worker morre durante a execução | Default: **job perdido** (ack early). `acks_late`: reentregue; OOM/SIGKILL do filho pode ser acked sem `task_reject_on_worker_lost` (loops, descarte após 20). Redis: espera visibility timeout (1 h) | Reentregue (ack só ao fim) | Job abandonado vai a `FailedJobRegistry`, sem reexecução automática (tempo NV) | Activity retentada em outro worker após Start-To-Close/Heartbeat Timeout; workflow reconstruído por replay | Prefect: run "zombie" até heartbeat/automation marcar `Crashed` (não reexecuta por padrão `[COMUNIDADE]`). Airflow: heartbeat timeout, zombie, retry | Job: novo Pod (`backoffLimit`). Argo: `retryStrategy` | Duplicatas possíveis; atraso = timeout configurado |
| 2 | Pod da API reiniciado | Jobs seguem (API != worker). Beat embutido perde `last_run` (arquivo local) | Idem | Idem | Idem; Schedules vivem no servidor | Idem | CronJob/CronWorkflow vivem no controller | Submissão em voo pode ou não ter gravado: exige `Idempotency-Key` `[INFERENCIA]`. Scheduler atual perde fila e agenda |
| 3 | Broker indisponível temporariamente | Publicação falha (`OperationalError`) sem retry; workers reconectam; quorum sobrevive a perda minoritária. Redis sem AOF perde desde o último snapshot | Sai com código 3 no startup (precisa supervisor) | Sem Redis nada roda | "Broker" é servidor + DB: bloqueia novos workflows; estado persistido é preservado | NV; flows em execução podem continuar | Pods existentes continuam; novos não são criados | Sem publisher confirms (opt-in) há perda em voo; API precisa de outbox/DB-first |
| 4 | Banco de persistência indisponível | Tarefa executa, não grava resultado; retry; fila segue | Idem | Resultado no Redis | Servidor para até o DB voltar | Airflow para (metadata DB; SQL Server não testado em HA); Prefect depende do Postgres | n/a | Efeito parcial: idempotência; circuit breaker `[INFERENCIA]` |
| 5 | Worker recebe job e morre antes de iniciar | Default: **perdido**. `acks_late`: reentregue; prefetch 4 segura mensagens em limbo (usar `worker_prefetch_multiplier=1`) | Reentregue | Ver cenário 1 | Fica na Task Queue até timeout Schedule-To-Start/Start-To-Close; outro worker pega | Retry | Pod falha antes do start: retentado | Prefetch cria desbalanceamento |
| 6 | Worker morre após executar, antes de confirmar | Reexecuta (`acks_late`); default: não reexecuta, mas o estado fica sem conclusão | Reexecuta | Job em Failed; reexecução manual | Activity reexecutada ("may partially complete more than once") | Retry reexecuta | Retry reexecuta | **Separa execução de efeito único**: só idempotência garante U. Mitigação: resultado + estado na mesma transação |
| 7 | Dois workers tentam executar o mesmo job | Redis: visibility timeout expira com job longo/ETA. RabbitMQ: redelivery após falsa queda | Idem | Pop atômico do Redis entrega a um worker `[INFERENCIA]` | Retry após timeout com o worker antigo ainda rodando (zumbi); heartbeat falha para o antigo | Airflow: locks de linha evitam duplo enfileiramento | CronJob "two Jobs might be created"; `Forbid` não é garantia absoluta | Claim atômico + fencing por `attempt` |
| 8 | Usuário cancela job em execução | `revoke(terminate=True)` mata o processo filho (último recurso; lista em memória) | Só pacote de terceiros | `send_stop_job_command` | Cancel cooperativo; Activity só recebe via **heartbeat**; `terminate` forçado | Prefect: com worker e infra compatível; Airflow: marcar failed | Job: delete/`suspend`; Argo: stop (com exit handlers) / terminate | Pode deixar **efeitos parciais**; job deve tratar SIGTERM |
| 9 | Análise agendada dispara com a anterior em execução | Beat: "tasks may overlap"; exige lock | Sobrepõe sem lock | Sobrepõe (lock próprio) | Overlap policy `Skip` (padrão); BufferOne/CancelOther/etc. | Airflow: `max_active_runs` (NV); Prefect: limites (NV) | CronJob `Allow` padrão, `Forbid`/`Replace`; >100 perdidos só o último. Argo: `Allow` padrão; DST pode duplicar/pular | `max_concurrency=1` do tipo no catálogo cobre |
| 10 | Múltiplas réplicas de API e workers | Workers competem pela fila; **Beat deve ser único** | Idem | Idem; scheduler por fila | Workers por Task Queue; escala horizontal | Airflow multi-scheduler (SQL Server NV) | Cada Job um Pod; controller único do Argo | Cron duplicado é o risco clássico do scheduler atual |
| 11 | Rollout dos deployments | SIGTERM: warm shutdown; cold = reentrega; Redis cold atrasa até o visibility timeout; `worker_soft_shutdown_timeout` | Shutdown gracioso (NV detalhes) | SIGTERM espera o job; 2º sinal SIGKILL | Worker drena; workflows exigem versionamento (patching/Worker Versioning) | Airflow: versionamento de DAG (NV) | Jobs em execução não são afetados por rollout de Deployments | `terminationGracePeriodSeconds` > maior job, ou etapas curtas com checkpoint |
| 12 | Job ultrapassa o timeout | `SoftTimeLimitExceeded`; hard mata o filho; com `acks_on_failure_or_timeout` a mensagem é acked e **não** reenfileira (só `retry()`) | `time_limit` 10 min best-effort; retry via Retries | `job_timeout`: interrompe e marca failed | Heartbeat/Start-To-Close/Schedule-To-Close; retry conforme RetryPolicy | Airflow `execution_timeout` (SIGTERM e SIGKILL); Prefect `timeout_seconds` (NV) | K8s: `activeDeadlineSeconds` (falha por `DeadlineExceeded`, sem retry). Argo: `retryStrategy` | Timeout não desfaz efeitos já realizados |

### 11.2 Entrega, execução e efeito único

| Ferramenta | Entrega da mensagem | Execução (padrão) | Execução (configurada) | Efeito único |
|---|---|---|---|---|
| Celery + RabbitMQ (quorum) | Forte (quórum + confirms, se habilitados) | At-most-once (ack early) | At-least-once (`acks_late` + `reject_on_worker_lost`), risco de loop/descarte (limite 20) | Implementação adicional |
| Celery + Redis | Fraca/depende de RDB/AOF; visibility 1 h | At-most-once | At-least-once; reentrega espúria se > visibility timeout | Implementação adicional |
| Dramatiq | Forte (mesmo broker) | At-least-once | + retries/DLQ nativos | Implementação adicional |
| RQ | Depende do Redis | Falha visível em registry, sem redelivery automático documentado | `Retry` | Implementação adicional |
| Temporal | Forte (persistido no servidor) | Workflow: exactly-once lógico; Activity: at-least-once | Heartbeat/timeouts/RetryPolicy | **Parcial** (idempotência das Activities) |
| Prefect | Persistido no DB | Crash vira zombie até automação | Retries + automation | Implementação adicional |
| Airflow | Persistido no metadata DB | At-least-once (retries/zombie) | idem | Implementação adicional |
| K8s Job/CronJob | etcd | CronJob: 0 ou 2 Jobs; Job: >1 Pod possível | `concurrencyPolicy`, `backoffLimit` | Implementação adicional |
| Argo | etcd (CRD) | At-least-once por step | `expression`, `limit` | Implementação adicional |

**Diferença entre as três garantias.** *Entrega* é forte onde há persistência replicada e confirmada (RabbitMQ quorum + confirms, Temporal, etcd) e fraca em Redis sem AOF. *Execução* é at-most-once (Celery padrão) ou at-least-once; **nenhuma ferramenta entrega "exatamente uma execução" sob falha**. *Efeito único* é sempre da aplicação.

**Por que idempotência continua necessária.** Porque a recuperação existe: toda ferramenta que reexecuta após falha (e é isso que se quer) torna a duplicata possível na janela "efeito feito, ack não enviado". Mesmo K8s documenta que "o mesmo programa pode ser iniciado duas vezes", e o Temporal que a Activity "pode completar parcialmente mais de uma vez". Defesas: índice único `idem_key` na submissão; claim com fencing por `attempt`; upsert por chave determinística na mesma transação que muda o estado; outbox para efeitos externos com dedupe no destino; cache por hash do input antes de chamada paga ao LLM; chave de disparo `eod:{data}` no cron.

### 11.3 Atualização pós-análise do código (2026-11-17): falhas que o código real expõe

Resumo das quatro notas novas do Vault; os fatos de código vêm de [Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md) (citações não reverificadas) e as afirmações sobre ferramentas, de documentação oficial lida pelos agentes (partes marcadas "não verificado" nas notas).

| Tema | Resumo | Nota |
|---|---|---|
| **Cancelamento e pausa cooperativos (multi-instância)** | Hoje `_JobSignal` (dois `threading.Event`) + `signal.check()` em pontos seguros, só na instância dona; o cancel de job de outra instância viva grava `cancelled` sem checar `owner_id` e a execução continua (bug latente com 1 réplica, real ao escalar). Quatro operações distintas: pausar **fila**, pausar **worker**, suspender **workflow/job**, cancelar **execução**. Padrão comum a qualquer ferramenta: **flag no banco + polling nos checkpoints** (latência = intervalo entre checkpoints). Celery `revoke(terminate=True)` é último recurso (lista em memória, mata o filho); Temporal cancela Activity só via heartbeat e o pause de Activity interrompe no heartbeat (exige checkpoint, recurso recente); Hatchet/Procrastinate cancelam cooperativamente (pause não verificado); Argo `terminate`/`stop`; K8s Job `suspend` mata o Pod. Recomendação: `cancel` checar `owner_id`, gravar `cancel_requested`, deixar o reaper concluir se o dono morreu e usar término forçado só após timeout | [Cancelamento e Pausa Cooperativos](../05-Reliability-Performance/Cancelamento-e-Pausa-Cooperativos.md) |
| **Limite global de taxa do LLM (RPM)** | `llm_max_requests_per_minute` = 45 com pacing adaptativo **por processo**; até 100 threads de LLM por job; com N workers a taxa agregada vira até N x 45 e o gateway devolve 429 (risco Alto). Celery `rate_limit` é **por worker**, não global; Temporal tem `max_task_queue_activities_per_second` (despacho de Activities, não RPM) e `max_activities_per_second` por worker; Hatchet traz rate limits globais por chave (escopo multi-worker inferido); Dramatiq usa rate limiters com Redis; Argo e Kueue não limitam RPM. Padrões: token bucket em Redis com Lua `[INFERENCIA]`, bucket em tabela do SQL Server com `UPDLOCK, ROWLOCK` (linha quente, 45 RPM é carga trivial), lotes de permissões por worker, divisão estática 45/N (provisória), fila `llm` com 1 worker, adaptativo por 429 sobre o limite global. Conclusão: limitador **dentro do cliente LLM**, portável entre S0/S1/S3. Não verificado: se o limite é do provedor, do gateway ou autoimposto; TPM | [Limite Global de Taxa do LLM](../05-Reliability-Performance/Limite-Global-de-Taxa-LLM.md) |
| **Workers com modelos locais (Whisper) e perfis de recurso** | `faster-whisper` no mesmo processo, pod 4-8 Gi, 4 pools (LLM 100 threads, Whisper 1). Celery prefork: fork é inseguro com threads e extensões C (mitigação `worker_pool_start_method=spawn`, 5.7), cada filho carrega sua cópia do modelo, `worker_max_memory_per_child` recicla (e recarrega o modelo), `acks_late` não protege de filho morto por sinal (OOM-kill pode perder o job, daí o reaper). Desenho natural: fila `analysis` (LLM-bound, pod menor) e `transcribe` (Whisper, pod grande, concorrência 1), o que exige dividir o pipeline (refatoração). Temporal: task queues separadas e `max_concurrent_activities=1`. Autoscaling: KEDA RabbitMQ/Redis por tamanho de fila (a página não cita Celery), KEDA MSSQL por query T-SQL (aplicável ao S0); scale-down exige grace alto e drenagem. Com volume baixo, réplicas fixas por perfil bastam. Não medido: RAM, tempo de carga do modelo, GPU | [Workers com Modelos Locais](../05-Reliability-Performance/Workers-com-Modelos-Locais.md) |
| **Opção S0: endurecer o código atual** | Claim com lease (`UPDATE ... OUTPUT` com `UPDLOCK, READPAST, ROWLOCK`, `[OFICIAL]` para fila em tabela; `READPAST` funciona direto com RCSI desligado e exige `READCOMMITTEDLOCK` com RCSI ligado), flags de cancel/pause, timeout, prioridade, drenagem em SIGTERM, limitador de RPM, API/worker separados. Não resolve observabilidade/UI, retry/DLQ genéricos, cron robusto nem RPM sozinho; riscos de reinventar a roda (concorrência, fencing, bus factor). Service Broker descartado (sem ganho para dezenas de jobs/dia). Evolui para S1 sem retrabalho se o claim ficar atrás de `JobQueue` | [Opção S0](../06-Decision/Opcao-Endurecer-Codigo-Atual.md) |

Efeito nos 12 cenários da tabela 11.1: os cenários 1, 5, 6 e 11 (morte de worker, rollout) são parcialmente cobertos hoje pelo recovery e pelo checkpoint do código, mas **sem drenagem**; o cenário 8 (cancelar em execução) funciona só na instância dona; o cenário 10 (várias réplicas) é a lacuna central (1 réplica forçada, RPM e semáforo por processo); o cenário 12 (timeout) **não existe** no código. Benchmarks: nenhum número novo; os experimentos H a L acima são só plano.

---

## 12. Licenciamento e maturidade

Nota: [Licenças e Custos](../04-Infraestrutura-Dell/Licencas-e-Custos.md). Verificação em 2026-11-17 por API do GitHub, PyPI e arquivos LICENSE. **Política jurídica da Dell sobre AGPL/SSPL/RSAL/BUSL/LGPL e custos internos: não acessados** (`[DELL-NAO-CONFIRMADO]`).

### 12.1 Ferramentas

| Ferramenta | Versão atual (release) | Licença | Estrelas / observação de comunidade | Versão paga / cloud |
|---|---|---|---|---|
| Celery | 5.7.0 (2026-11-05) | BSD-3-Clause (PyPI; GitHub classifica NOASSERTION) | ~29,2 mil; ~1.628 contribuidores; 814 issues abertas | Sem |
| Flower | 2.2.0 | BSD | n/d | Sem |
| Dramatiq | 2.2.1 (2026-09-02) | **LGPL-3.0-or-later** | ~5,3 mil; ~133 contribuidores; autor principal | Sem |
| RQ | 3.0 (2026-10-28) | BSD-2-Clause | ~10,7 mil; ~383 contribuidores; breaking changes na 3.0 | Sem |
| Taskiq | 0.13.0 (2026-09-26) | MIT | ~2,4 mil; ~87 contribuidores; 0.x | Sem |
| Procrastinate | 3.11.0 (2026-11-10) | MIT | ~1,46 mil; ~90 contribuidores | Sem |
| Huey | 3.5.4 (2026-11-01) | MIT | ~6,06 mil; ~72; mantenedor único | Sem |
| APScheduler | 3.11.3 (2026-06-28); 4.0.0a6 alfa | MIT | ~7,7 mil; ~74 | Sem |
| SAQ | 0.26.5 (tag) | MIT | ~902; ~43; 0.x | Sem |
| RedBeat | v2.4.2 (2026-07-27) | Apache-2.0 | ~1,06 mil | Sem |
| Temporal (servidor) | v1.32.2 (2026-11-02); SDK Python 1.36.1 | MIT | ~24,5 mil | Temporal Cloud (pago, SaaS) |
| Prefect | 3.9.3 (2026-11-13) | Apache-2.0 | ~24,2 mil | Prefect Cloud (RBAC/SSO/SCIM/SLA só no Enterprise) |
| Airflow | 3.4.0 (2026-11-06) | Apache-2.0 | ~47,5 mil | Astronomer e similares (preço não pesquisado) |
| Argo Workflows | v4.1.6 (2026-10-22) | Apache-2.0 (CNCF graduado) | ~17,1 mil | n/a |
| Hatchet | v0.114.2 (2026-10-26) | MIT | ~8,3 mil; 0.x | Hatchet Cloud |
| Restate | v1.8.1 (2026-10-21) | **BUSL 1.1** (converte a Apache 2.0 após 4 anos por versão) | ~4,7 mil | n/d |
| Kueue | v0.20.6 (2026-11-12) | Apache-2.0 | ~3,2 mil; 0.x | n/a |
| BullMQ | não verificado | MIT (página oficial) | não verificado | não verificado |

### 12.2 Infraestrutura

| Componente | Licença | Observações |
|---|---|---|
| Redis <= 7.2 | BSD-3 | Última versão permissiva |
| Redis 7.4 a 7.x | RSALv2 / SSPLv1 | Não OSI; RSALv2 impede oferecer Redis como serviço gerenciado (7.4 não reaberto individualmente) |
| Redis 8+ | RSALv2, SSPLv1 **ou AGPLv3** | AGPLv3 aprovada pela OSI (2025-05-01); uso interno como broker sem modificar raramente aciona obrigações `[INFERENCIA]`; jurídico Dell deve validar |
| Valkey | BSD-3 | Fork do Redis 7.2.4 (Linux Foundation, 2024); compatibilidade com Celery/RQ/Dramatiq é `[HIPOTESE]` |
| RabbitMQ | MPL 2.0 (Broadcom) | Edição comercial (Tanzu RabbitMQ) à parte; Cluster Operator MPL e usa CRDs |
| PostgreSQL | PostgreSQL License (permissiva) | `[INFERENCIA]`, não verificado nesta sessão |

### 12.3 Preços públicos de cloud (não reverificados na validação; SaaS externo provavelmente bloqueado por política `[HIPOTESE]`)

- **Temporal Cloud**: modelo de Actions + Storage. Developer US$ 0 base + 10% do uso; Business maior entre US$ 500/mês e 10% do uso (inclui 2,5 M Actions); US$ 50 por milhão de Actions descendo até US$ 25; Enterprise sob cotação. [Preços](https://temporal.io/pricing).
- **Prefect Cloud**: Hobby grátis (2 usuários, 5 deployments); Starter US$ 100/mês; Team US$ 100/usuário/mês; Enterprise sob cotação. [Preços](https://www.prefect.io/pricing).
- **Hatchet Cloud**: 1 M runs/mês gratuitos, depois US$ 30 por milhão; plano Custom sob cotação. [Preços](https://hatchet.run/pricing).

### 12.4 Pontos de atenção de licença e maturidade

1. **Dramatiq (LGPL)**, **Redis 7.4+ (RSAL/SSPL/AGPL)** e **Restate (BUSL)** exigem parecer jurídico; nenhuma é "gratuita em todos os cenários".
2. Imaturidade (0.x ou pré-1.0): Hatchet, Taskiq, SAQ, Kueue; APScheduler 4.x é alfa; RQ 3.0 tem breaking changes; Workflow Pause do Temporal é recente (1.30+).
3. Histórico de relicenciamento: Redis (março de 2024: RSAL/SSPL; maio de 2025: AGPLv3 adicionado). Para Temporal, Airflow e Hatchet não foi encontrado histórico de relicenciamento (não verificado em profundidade).
4. Custo interno Dell (chargeback, serviços gerenciados): **desconhecido**. Recursos típicos (CPU/memória) não verificados; não registrar números sem benchmark.

---

## 13. Shortlist

Notas: [Shortlist](../06-Decision/Shortlist.md), [Critérios de Decisão](../06-Decision/Criterios-de-Decisao.md), [Matriz Ponderada](../06-Decision/Matriz-Ponderada.md).

> [!warning] Como ler os números
> Notas de 1 a 5 e pesos são **julgamento do agente de decisão `[INFERENCIA]`**, não medição. Uma nota ±1 em critério de peso 20 move o total em 0,20; diferenças menores que ~0,3 são empate técnico. A viabilidade Dell é tratada como risco explícito em **dois cenários**: **A** "poucos componentes" (no máximo um entre Redis/RabbitMQ/PostgreSQL, sem CRDs) e **B** "liberdade de instalar" (CRDs, operadores e Helm permitidos; SaaS externo continua fora). Tudo sobre a Dell é "Não confirmada".

**Critérios e pesos** (soma 100; V viabilidade Dell, R requisitos críticos, F confiabilidade, O simplicidade operacional, S encaixe com SQL Server, M migração/FastAPI, B observabilidade, T manutenibilidade/maturidade, C custo/licença): cenário A = V20 R20 F15 O12 S8 M8 B6 T7 C4; cenário B = V8 R25 F20 O10 S5 M8 B8 T12 C4. Fórmula: `Total = Σ(peso x nota)/100`. Popularidade não é critério; benchmarks de throughput não entram.

### 13.1 Pontuação (resumo da matriz ponderada)

| Alternativa | Cenário A | Cenário B |
|---|---|---|
| Fila própria SQL Server + CronJob | **3,55** | 3,16 |
| Celery + RabbitMQ (+ catálogo) | 3,35 | 3,62 |
| Celery + Redis | 3,28 | 3,48 |
| Temporal | 3,10 | **3,89** |
| Hatchet | 3,10 | 3,40 |
| K8s Jobs (+Kueue) | 3,08 | 3,14 |
| Dramatiq + RabbitMQ | 2,95 | 3,03 |
| Procrastinate | 2,94 | 3,20 |
| RQ | 2,81 | 2,77 |
| Argo Workflows | 2,66 | 3,18 |
| Prefect | 2,65 | 3,07 |
| Airflow | 2,31 | 2,85 |

Exemplos de conta: Celery + RabbitMQ em A = 20x3 + 20x3 + 15x4 + 12x2 + 8x3 + 8x4 + 6x4 + 7x5 + 4x4 = 335, logo 3,35. **Sensibilidade (9 variantes de pesos):** Celery + RabbitMQ fica no top 2 em todas; perde para a fila própria quando V ou S dominam e para o Temporal quando R/F dominam e O pesa pouco. O Temporal só vence com baixo peso de complexidade/viabilidade (cenário B base 3,89; sai do top 4 se O sobe). Redis vs RabbitMQ: diferença pequena (0,07 a 0,14), decide a disponibilidade, a licença e a persistência. Se a Dell tiver só PostgreSQL, o Procrastinate sobe para ~3,3 em A `[INFERENCIA]`.

### 13.2 As 5 soluções da shortlist

| # | Solução | Nota A / B | Papel |
|---|---|---|---|
| 1 | **Celery + RabbitMQ + catálogo de jobs no SQL Server** (dispatcher + Beat único ou CronJob) | 3,35 / 3,62 | **Recomendada** |
| 2 | **Fila própria sobre SQL Server + CronJob** (workers com claim `READPAST`) | 3,55 / 3,16 | Plano C; piso de viabilidade |
| 3 | **Procrastinate** (PostgreSQL) | 2,94 / 3,20 | Plano B1 |
| 4 | **Temporal** (self-hosted com PostgreSQL/MySQL) | 3,10 / 3,89 | Evolução se workflows duráveis forem requisito |
| 5 | **Hatchet** (Postgres) | 3,10 / 3,40 | Alternativa mais leve ao Temporal; risco 0.x |

Variante da 1: **Celery + Redis** (3,28 / 3,48) é o Plano B2 se só houver Redis.

**1. Celery + RabbitMQ + catálogo.** *Por que*: maturidade, ecossistema (Flower, OTel), robustez à escolha de pesos, pouca mudança no código (continua Python/FastAPI), só **um** serviço novo. *Atende bem*: fila e distribuição, retry com backoff e jitter, time limit, prioridade (classic), sob demanda, separação API/workers. *Exige implementação adicional*: limite global e por tipo (dispatcher), pausa de fila (dispatcher para de despachar; pausa de execução em curso não suportada), cancelar em execução (flag no catálogo; `terminate` só último recurso), cron sem duplicar (um Beat `replicas: 1` ou CronJob + chave `eod:{data}`), status/progresso e exclusão (tabela `job`), idempotência. *Riscos*: ack padrão at-most-once; quorum descarta após 20 redeliveries; muitos settings; Beat ponto único; RabbitMQ com licença MPL mas edição comercial à parte. *Infra*: RabbitMQ (quorum, vhost dedicado), Deployments de API, worker, Beat (1 réplica), Flower; SQL Server existente; sem banco novo. *Complexidade*: média-alta `[INFERENCIA]` (o grosso é catálogo + dispatcher + reconciliador). *Vantagens*: muitas pessoas conhecem; migração incremental; broker substituível porque o catálogo é a fonte da verdade. *Desvantagens*: 4-5 componentes; cancelamento bruto; código próprio de catálogo. *Dell*: RabbitMQ gerenciado Não confirmada; autohospedado Possibilidade técnica (operador com CRDs; Não confirmada); imagem aprovada Não confirmada; MPL documentada publicamente, política Dell Não confirmada.

**2. Fila própria sobre SQL Server + CronJob.** *Por que*: única opção **sem serviço de estado novo**; melhor nota em A (empate técnico com a 1). *Como*: a API insere linha `job` (idempotência por índice único); workers em Deployment próprio fazem claim com `UPDLOCK, READPAST`, lease + heartbeat, fencing por `attempt`, reaper; CronJob `Forbid` com `timeZone` insere os disparos. *Atende*: tudo é possível porque a tabela é sua (prioridade, limites, pausa, cancelar, excluir, status, progresso). *Exige*: praticamente tudo é código próprio (retry, backoff, timeout, dispatch, métricas, UI). *Riscos*: bugs de concorrência (histórico de armadilhas com `MERGE` `[COMUNIDADE, não verificado]`); `READPAST` não funciona com `READ_COMMITTED_SNAPSHOT` sem `READCOMMITTEDLOCK` `[OFICIAL]`; polling carrega o SQL Server de negócio; baixa manutenibilidade; reintroduz a dívida do problema atual, fora do processo da API. *Dell*: possibilidade técnica; `batch/v1` liberado e carga extra no SQL Server (DBA) Não confirmados.

**3. Procrastinate.** *Por que*: resolve nativamente cron sem duplicar com réplicas, `lock`/`queueing_lock`, cancelamento cooperativo, retry exponencial, estado em SQL, sem broker. *Exige adicional*: pausa, timeout, `retry_stalled_jobs` próprio, limite global por tipo, UI/métricas, progresso. *Riscos*: **PostgreSQL obrigatório** (segundo banco, sem transação com SQL Server: outbox); comunidade pequena; cron só com worker ativo; sem guia FastAPI. *Infra*: PostgreSQL 13+. *Dell*: PostgreSQL gerenciado Não confirmada; autohospedado Possibilidade técnica; licenças MIT/PostgreSQL documentadas.

**4. Temporal.** *Por que*: melhor cobertura nativa (durable execution, schedules com overlap/timezone, cancel gracioso, Workflow Pause 1.30+, Query de progresso, retry/timeouts, UI). *Exige*: limite por tipo (Task Queues separadas ou semáforo), idempotência das Activities, heartbeat para cancelar, guia FastAPI, exclusão não verificada. *Riscos*: SQL Server não suportado (banco novo); 4 serviços + banco; curva (determinismo, versionamento); Workflow Pause recente; Cloud é SaaS externo. *Veredito*: excessivo para "fila com limites e cron"; justificado se houver análises multi-etapa longas que retomem do ponto de falha, pausa real, ou Temporal já operado pela Dell. *Dell*: interno Não confirmada; self-hosted Possibilidade técnica.

**5. Hatchet.** *Por que*: melhor equilíbrio "fila + concorrência por tipo + cron + UI + Prometheus" com **apenas Postgres**. *Exige adicional*: timezone (cron só UTC), prioridade (3 níveis por workflow), pausa de run individual. *Riscos*: **0.x**, comunidade pequena, ticks de cron perdidos com engine fora, sem benchmark independente. *Dell*: Não confirmada; self-hosted Possibilidade técnica.

### 13.3 Descartadas e por quê

| Alternativa | Motivo |
|---|---|
| Dramatiq + RabbitMQ | Cron, cancelar e UI dependem de terceiros; LGPL exige parecer jurídico; comunidade menor; ganho sobre Celery (defaults de retry/ack) não compensa. Pode voltar como substituto de worker |
| RQ | Job abandonado vai a Failed sem reexecução; pausa só global; agendamento por fila com failover lento; v3.0 recente com breaking changes |
| Celery + Redis como principal | Mesma API, garantias mais fracas (visibility timeout 1 h, RDB/AOF, eviction); licença variável. Mantido só como Plano B2 |
| Taskiq | 0.x; scheduler único; sem cancelamento; ack padrão incerto. Melhor FastAPI async; PoC futura |
| Huey | At-most-once explícito, sem acks |
| SAQ | Pré-1.0, garantias com pouca evidência |
| APScheduler | Não é fila; 3.x sem coordenação multi-réplica; 4.x alfa; só gatilho auxiliar |
| Prefect | Sem durabilidade intra-flow; cancelamento depende do worker; recursos corporativos atrás do Cloud pago; banco novo |
| Airflow | Voltado a pipelines batch; pesado; cancelamento fraco; SQL Server removido/não testado |
| Argo Workflows | CRDs cluster-scoped, pod por job, controller único, FastAPI por REST; só se o KOB já oferecer |
| Restate | BUSL 1.1; cron sem Python nativo; concorrência/prioridade não verificadas |
| K8s Jobs/CronJobs puros | Sem fila, prioridade, limite global, status de negócio. **Reaproveitado** como gatilho de cron nas soluções 1 e 2 |
| BullMQ | Não é Python-nativo e **não foi avaliado em profundidade** (lacuna; seção 6.8) |

### 13.4 Atualização pós-análise do código (2026-11-17): opção S0, notas revisadas e sensibilidade

Fonte dos fatos: [Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md) (citações não reverificadas; confiança média-baixa). Cálculo completo e justificativa nota a nota: [Matriz Ponderada](../06-Decision/Matriz-Ponderada.md) seção 7. **As tabelas 13.1 e 13.2 acima são a rodada 1.** Notas continuam sendo julgamento, não medição.

**Notas alteradas (e por quê)**: Fila própria (S2) M 2→3 (reaproveita `jobs`, heartbeat, recovery e trava única; menor complexidade, 3,40) e R 3→4 (pause/cancel de execução, status e cron sem duplicar já existem); Celery + RabbitMQ e Celery + Redis M 4→3 (S1 = 3,90, alta); Temporal M 2→1 (S3 = 4,35, muito alta) e R 5→4 (o pause de Activity interrompe no heartbeat e exige checkpoint). **S0 (nova)**: V5 R4 F3 O4 S5 M4 B2 T2 C5. As demais (Hatchet, Procrastinate, K8s Jobs, Dramatiq, RQ, Argo, Prefect, Airflow) não mudaram, pois o Devin não as avaliou.

| Alternativa | Cenário A (antes) | Cenário B (antes) |
|---|---|---|
| **S0 Endurecer código atual** (nova) | **3,91** | **3,57** |
| Fila própria SQL Server + CronJob (S2) | 3,83 (3,55) | 3,49 (3,16) |
| Celery + RabbitMQ | 3,27 (3,35) | 3,54 (3,62) |
| Celery + Redis | 3,20 (3,28) | 3,40 (3,48) |
| Temporal | 2,82 (3,10) | 3,56 (3,89) |
| Hatchet | 3,10 (3,10) | 3,40 (3,40) |
| Procrastinate | 2,94 | 3,20 |

Contas: S0 em A = 20×5 + 20×4 + 15×3 + 12×4 + 8×5 + 8×4 + 6×2 + 7×2 + 4×5 = 391; S0 em B = 8×5 + 25×4 + 20×3 + 10×4 + 5×5 + 8×4 + 8×2 + 12×2 + 4×5 = 357.

**Sensibilidade revisada**: em A, S0/S2 lideram em todas as variantes, exceto requisitos dominantes com o R do Temporal restaurado a 5 (Temporal 3,72 contra S0 3,66); em B, S0, Temporal e Celery + RabbitMQ ficam empatados (spread 0,03), o Temporal vence se R e F dominam (3,76), S0 vence se a simplicidade operacional pesa (3,68), e **S0 com notas pessimistas (R=3, O=3, M=3) cai a 3,14 e perde**. A afirmação "Celery + RabbitMQ no top 2 em todas as variantes" da rodada 1 **deixa de valer**. **Complexidade do Devin**: entra no critério M e como desempate (regra do Devin: empate < 0,30, desempatar por C8 e C9); substituir M por (6 − score) inverte B a favor do Temporal (3,61 contra 3,47 e 3,46), porque a escala do Devin é comprimida e mede esforço, não reuso; por isso informa, não decide.

**Vieses reconhecidos**: completude na rodada 1 (notas altas para ferramentas completas sem ver o código), possível correção excessiva agora (S0 é a opção mais recente e R=4 é generoso), o mesmo agente atribui notas e pesos, e V e S pesam 28 em A (premiam por construção quem não adiciona componentes). S0 e S2 são a mesma família e não contam como duas opiniões.

---

## 14. Recomendação arquitetural

Notas: [Recomendação Arquitetural](../06-Decision/Recomendacao-Arquitetural.md), [Arquitetura Proposta](../06-Decision/Arquitetura-Proposta.md).

> [!warning] Recomendação condicional
> A Dell **não foi confirmada** e o código do CX Expert foi analisado **só por leitura, com confiança média-baixa**. Esta é a melhor decisão sob incerteza, com plano B explícito; deve ser reavaliada quando as respostas da seção 19 chegarem. Não é uma decisão final. **As subseções 14.1 a 14.6 são a rodada 1; a recomendação vigente está na 14.7 (atualização de 2026-11-17).**

### 14.1 Recomendação (rodada 1)

**Adotar uma arquitetura "catalog-first": o SQL Server passa a ser a fonte da verdade do ciclo de vida dos jobs (tabela `job` com chave de idempotência, lease, estado, progresso, flags de cancelamento/pausa), e a execução é delegada a workers fora do processo da API. Executor preferido: Celery + RabbitMQ (quorum queues), com um dispatcher que aplica prioridade e limites antes de publicar no broker, e agendamentos por Kubernetes CronJob (ou um único Beat) que apenas inserem jobs com chave de disparo única.**

Por que assim e não "escolher um produto":
1. **Nenhuma ferramenta atende sozinha** e o SQL Server não é backend de nenhuma delas; logo a tabela no SQL Server é necessária em qualquer caso e torna a escolha de broker **reversível**.
2. Celery + RabbitMQ ficou no top 2 em todas as 9 variantes de pesos *(afirmação da rodada 1, **retirada** na rodada 2 após a inclusão de S0; ver 14.7)*, exige **um** serviço novo e mantém Python/FastAPI com migração incremental.
3. Não escolhe pela completude (o Temporal é o mais completo, 3,89 em B, mas exige banco novo, 4 serviços e mudança de paradigma) nem pela popularidade (o Celery só é preferido na medida em que o catálogo corrige seus pontos fracos: cancelamento, concorrência por tipo, status).

| Eixo | Avaliação |
|---|---|
| Requisitos | Atende com catálogo; **pause de execução em curso não é atendido** (só pausa de fila/agendamento e checkpoints cooperativos) |
| Confiabilidade | `acks_late` + `reject_on_worker_lost` + quorum + reconciliador + idempotência: at-least-once com efeito único via idempotência |
| Complexidade operacional | Média-alta: broker, workers, CronJob/Beat, Flower; a parte mais frágil do desenho |
| Compatibilidade Dell | Depende de RabbitMQ (ou Redis) aprovado: **Não confirmada** |
| Custo | Só infraestrutura; BSD-3 (Celery) e MPL 2.0 (RabbitMQ) |
| Migração | Incremental: tabela e API, depois workers, depois cron |
| Manutenibilidade | Boa (comunidade); o catálogo/dispatcher é código próprio a manter |

### 14.2 Plano B condicionado às respostas da Dell

```mermaid
flowchart TD
    Q0["Perguntas 3, 4, 5, 7, 12 (secao 19)"] --> Q1{"RabbitMQ gerenciado ou instalavel?"}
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

- **B2 (Redis)** só com AOF, `maxmemory-policy noeviction` e licença aprovada (BSD <= 7.2, Valkey BSD, ou AGPL com parecer). O catálogo mitiga a perda de mensagens: o reconciliador reenfileira o que estiver `queued` ou com lease vencido.
- **B1 (Procrastinate)** troca o catálogo no SQL Server pelo estado no PostgreSQL (ainda é preciso espelho mínimo para o frontend). Aceitar: sem pause, sem timeout nativo, `retry_stalled_jobs` próprio.
- **C (fila própria)** é o piso de viabilidade; só se nada novo for aprovado; aceitar o custo de manutenção.
- Se a Dell permitir CRDs e Postgres **e** os jobs forem análises multi-etapa longas, pause real ou fan-out: **Temporal** (completo, pesado) ou **Hatchet** (mais leve, 0.x) passam a valer PoC. Temporal Cloud (SaaS) é improvável por política de dados `[HIPOTESE]`.
- Nunca recomendar Airflow, Prefect, Argo, RQ ou Dramatiq como principal.

**O que mudaria a recomendação:** Dell oferece Temporal/plataforma de jobs pronta (usar o interno); CRDs + PostgreSQL liberados e requisito de retomada multi-etapa ou pause real (Temporal lidera, 3,89 em B); equipe pequena e carga baixa (fila própria ou Celery enxuto; Temporal sai); só PostgreSQL (Procrastinate sobe); nada novo aprovado (fila própria); PoCs de falha contradizerem as premissas; Hatchet atingir 1.0 com pause e timezone.

**Decisões que dependem de confirmação interna**

| # | Decisão | Depende de | Impacto se negativo |
|---|---|---|---|
| 1 | Qual broker/banco | Perguntas 3, 4, 5, 7 | Muda para B2, B1 ou C |
| 2 | Operador RabbitMQ/CRDs | 7, 8 | RabbitMQ gerenciado, StatefulSet manual, ou B2/B1/C |
| 3 | Licença Redis (RSAL/SSPL/AGPL) e LGPL | 11, 12 | Valkey; descartar Redis |
| 4 | CronJob e `timeZone` (K8s >= 1.27) | Versão do K8s, política batch | Beat único `replicas: 1` |
| 5 | Criar tabelas de jobs no SQL Server e carga de polling | Equipe do banco | Banco de jobs separado |
| 6 | Existe plataforma de jobs/Temporal interno | 6 | Reavaliar tudo |
| 7 | SaaS externo proibido | 12 | Já assumido como proibido |
| 8 | "Pause" é de fila, agendamento ou execução? | Produto | Execução em curso empurra para Temporal/Argo |
| 9 | Duração/granularidade das análises, carga, `terminationGracePeriodSeconds` | Código (Devin) | Define se `acks_late` basta ou se precisa de checkpoints |

**Riscos principais e mitigação:** duplicidade (idempotência em 4 níveis, fencing por `attempt`, outbox); job fantasma (reconciliador republica `queued`); job preso (lease + heartbeat + reaper); rollout durante análise longa (`terminationGracePeriodSeconds` >= maior job ou checkpoints; `worker_soft_shutdown_timeout`); Beat duplicado (CronJob `Forbid` + chave única, ou um Beat com `Recreate`); quorum descarta "veneno" após 20 redeliveries (DLX configurada; reconciliador marca `failed`).

### 14.3 Como o catálogo cobre o que o Celery não suporta

| Requisito | Suporte do Celery + RabbitMQ | Como é coberto |
|---|---|---|
| Limite global | Parcial (soma de concorrência) | Dispatcher publica só `global_max - (dispatched + running)` |
| Limite por tipo | Implementação adicional | Dispatcher com `ROW_NUMBER() OVER (PARTITION BY job_type ...)` contra `job_type.max_concurrency - em_execucao` |
| Prioridade | Configurável (divergência em quorum) | Ordem do dispatcher (`priority DESC, created_at`); fila simples no broker |
| Pausar fila / job pendente | Parcial / Não suportado | `job_type.paused=1` ou `status='paused'`; dispatcher ignora |
| Pausar execução em curso | Não suportado | **Não coberto**, exceto checkpoint cooperativo (exige análise divisível em etapas). Se inegociável: Temporal |
| Cancelar pendente / em execução | Parcial | `status='canceled'`; flag `cancel_requested` + `cancel_deadline` checada nos checkpoints; após o prazo, `revoke(terminate=True)` como último recurso |
| Excluir job | Implementação adicional | Exclusão lógica só em estados finais; purge por retenção |
| Status e progresso | Configurável, `PENDING` ambíguo | `job.status`, `progress_pct`, `progress_msg` no SQL Server; `ignore_result` |
| Cron sem duplicar | Beat único/RedBeat | CronJob `Forbid` + `timeZone` + `idem_key`; tipo "EOD" com `max_concurrency=1` |
| Retry/backoff, timeout, job preso | Nativo / Nativo / Configurável | Retry na tarefa e/ou no catálogo (`run_at = agora + backoff`); `soft_time_limit` + lease; heartbeat + reaper |

API para o frontend: `POST /jobs` (com `Idempotency-Key`, 202), `GET /jobs/{id}`, `GET /jobs?status=&type=&cursor=`, `POST /jobs/{id}/cancel`, `POST /jobs/{id}/pause|resume`, `PUT /job-types/{tipo}`, `POST /internal/schedules/{nome}/fire` (autenticado, só CronJob), `GET /metrics`. O frontend lê o catálogo (polling ou SSE), sem depender de worker vivo. Observabilidade: Flower (`/metrics`) + gauges do catálogo (`jobs_by_status`, `oldest_queued_age_seconds`, `running_expired_lease`, `dispatched_unclaimed`), JSON estruturado com `job_id`/`attempt`, OpenTelemetry. Prometheus/Grafana e coleta de logs do KOB: Não confirmada. O T-SQL do modelo de dados, do claim com fencing e do dispatcher está em [Arquitetura Proposta](../06-Decision/Arquitetura-Proposta.md) (ilustrativo, precisa de teste).

### 14.4 Implantação no KOB (hipóteses)

| Deployment | Réplicas | Observações |
|---|---|---|
| `api` | N | Sem scheduler em processo |
| `worker` | N | Mesma imagem Python, outro comando; `terminationGracePeriodSeconds` ajustado; HPA por fila `[HIPOTESE]` |
| `dispatcher` (+ reaper, outbox publisher) | 2 (1 ativo via `sp_getapplock` `[HIPOTESE]`) | Ou CronJob de 1 min |
| `flower` | 1 | Exposição sob SSO: Não confirmada |
| `CronJob` | 1 por agenda | `Forbid`, `startingDeadlineSeconds`, `timeZone` |
| RabbitMQ | 3 nós (quorum) | Gerenciado ou operador: Não confirmada |

### 14.5 Configuração do Celery relevante `[OFICIAL]`

`task_acks_late=True`; `task_reject_on_worker_lost=True` (cuidado com loops: limitar por `attempt` no catálogo); `worker_prefetch_multiplier=1`; quorum queues com DLQ; `confirm_publish`; `worker_soft_shutdown_timeout`; `terminationGracePeriodSeconds` >= maior etapa; `consumer_timeout` do RabbitMQ maior que a maior análise. O nome do setting que cria quorum queues e o `confirm_publish` devem ser conferidos na versão adotada `[HIPOTESE]`. Usar Python 3.11+.

### 14.6 Divergências entre agentes e notas, e como foram resolvidas

Formato exigido na seção 17 das instruções. Agente 1 = Task Queues, 2 = Orquestração, 3 = Infra Dell, 4 = Confiabilidade, 5 = Decisão, V = validação cruzada.

| # | Divergência | Quem afirmou o quê | Evidência | Conclusão adotada |
|---|---|---|---|---|
| 1 | Parâmetros de K8s Job/CronJob: verificados? | Ag. 2 os rotulou `[OFICIAL]`; Ag. 4 disse "não verificado"; Ag. 3 os marcou `[INFERENCIA]` | Doc oficial lida por Ag. 5 e V: `backoffLimit` 6, backoff até 10 min, `timeZone` estável 1.27, >100 perdidos, "dois Jobs ou nenhum" | Ag. 2 estava certo; `[OFICIAL]`; notas corrigidas |
| 2 | Teto do backoff do Job: 6 ou 10 min | Retry-e-Backoff: 6 min; Kubernetes-Jobs e Comparativo-Orchestrators: 10 min | job.md: "capped at ten minutes" | **10 min**; nota corrigida |
| 3 | Licença do Dramatiq | Ag. 3: "permissivas"; Ag. 1: **LGPL-3.0+** | PyPI e GitHub | LGPL (copyleft fraco; parecer jurídico); Licenças corrigida |
| 4 | Licença do RQ | "BSD sem variante" | PyPI `license_expression` | **BSD-2-Clause**; a Matriz Comparativa original ainda dizia "variante não confirmada": corrigido nesta cópia |
| 5 | Temporal e SQL Server | Ag. 3: "não confirmado"; Ag. 2: "não consta" | Página oficial de persistência: Cassandra, PostgreSQL, MySQL, SQLite (dev) | **Não suportado** (confirmado) |
| 6 | Airflow e SQL Server | Ag. 3: MSSQL **removido** no 2.9.0; Ag. 4: "não testado em HA" | scheduler.rst confirma só "not tested with HA"; remoção no 2.9.0 não reverificada | Tratado como **não suportado** (conservador); reverificar se virar candidato |
| 7 | Licença do Temporal servidor | Ag. 3: MIT por fontes secundárias; Ag. 2: MIT via GitHub | API do GitHub (V) | MIT `[OFICIAL]` |
| 8 | Garantia de execução do RQ | Ag. 1: at-most-once efetivo `[INFERENCIA]`; Ag. 4: falha visível sem redelivery documentado | A página workers não descreve morte abrupta | Compatíveis, ambos inferência; "falha visível, sem reexecução" até PoC |
| 9 | Prefect com worker offline | Doc oficial: timeout automático de 300 s; comunidade: runs presas em CANCELLING | Ag. 2 adotou o oficial com ressalva | Risco a testar se Prefect voltar à lista (não está) |
| 10 | Prioridade em quorum queues do Celery | Doc do Celery cita `x-max-priority`; RabbitMQ diz que é ignorado; estrita só 4.3+ | Ambos confirmados | `[HIPOTESE]`: não usar prioridade estrita em quorum sem PoC; prioridade no dispatcher |
| 11 | Publisher confirms no Celery | Ag. 4: "por padrão não usa confirms `[HIPOTESE]`" | kombu `pyamqp.py`: `confirm_publish=True` "enables" | **Confirmado: opt-in**; habilitar e testar |
| 12 | Pausa no Hatchet | Ag. 2 e Recomendação: "não verificado" | docs.hatchet.run/v1/pausing-workflows (V) | Existe, no workflow inteiro: **Parcial**; a Recomendação e a Matriz original ainda a marcavam não verificada |
| 13 | Timeouts do Hatchet | Shortlist: "não verificados" | `execution_timeout` 60 s, `schedule_timeout` 5 min (V) | **Nativo**; a Shortlist ainda dizia não verificado |
| 14 | Ack padrão do Taskiq | Core `WHEN_SAVED` vs README do aio-pika `when_received` | receiver.py confirma `WHEN_SAVED`; README atual não menciona ack | `WHEN_SAVED` no core; aio-pika segue inconclusivo (PoC); Taskiq descartado |
| 15 | Metadado Python do Celery 5.7 | PyPI `>=3.10` vs descrição "5.7.x roda em 3.11+" | pypi.org/pypi/celery/json | Usar 3.11+; confirmar versão do backend atual |
| 16 | Dramatiq: "30 dias" no guia vs 7 dias de `max_backoff`; versão 2.2.0 (site) vs 2.2.1 | Guia/site vs código/PyPI | `DEFAULT_MAX_BACKOFF = 86400000 * 7` | **7 dias** e **2.2.1** (código/PyPI) |
| 17 | Benchmarks | Benchmarks mostra Dramatiq ~3x mais rápido que Celery; outras fontes divergem em ordens de grandeza | Metodologias diferentes; no-ops em laptop | Nenhum número entra na decisão |
| 18 | **Ordem da shortlist: Temporal x Procrastinate** | Shortlist lista Procrastinate (3) antes do Temporal (4) pelo papel (plano B1 x evolução); Plano de Migração observa que na pontuação o Temporal supera o Procrastinate nos dois cenários | Matriz Ponderada (3,10/3,89 vs 2,94/3,20) | A ordem reflete **papel**, não nota. Para a avaliação com Devin entram Celery+RabbitMQ, fila própria e Temporal; Procrastinate e Hatchet ficam condicionais |
| 19 | **Orquestração (Ag. 2) x decisão (Ag. 5)** | Ag. 2 (Comparativo Orchestrators) coloca Temporal, Hatchet e Argo no topo pela cobertura nativa; Ag. 5 recomenda Celery + RabbitMQ + catálogo | Matriz Ponderada: peso de viabilidade Dell e SQL Server; sensibilidade | A divergência é de critério (completude vs viabilidade). Adotado Ag. 5, com Temporal/Hatchet como evolução condicionada às respostas da Dell e a requisitos de workflow durável |
| 20 | Limites de histórico do Temporal | Garantias-de-Execucao: lacuna; Temporal.md traz os limites | Coberto em Temporal.md | Sem conflito; lacuna coberta |
| 21 | Versões e datas "2026" | Várias notas citam versões via API do GitHub | Reconfirmadas pela V; RabbitMQ atual 4.4.1, Redis 8.10.3, K8s v1.37.2 não contradizem | Reconferir na implantação |
| 22 | **Dramatiq: "default seguro" e ack** | Dramatiq.md (seção 6) diz que o momento do ack "não foi verificado"; Garantias e motivation.rst dizem que o ack é só ao fim | motivation.rst (doc "last updated in 2019") | Adotado: ack só ao fim; ressalva de doc antiga |

Todas as notas e a Matriz Comparativa foram revisadas para esta seção; onde uma nota ainda carrega a afirmação antiga (itens 4, 12 e 13), **este documento adota a versão corrigida pela validação cruzada**.

### 14.7 Atualização pós-análise do código (2026-11-17): recomendação vigente

Notas: [Recomendação Arquitetural](../06-Decision/Recomendacao-Arquitetural.md) seção 8, [Arquitetura Proposta](../06-Decision/Arquitetura-Proposta.md) seção 10, [Opção S0](../06-Decision/Opcao-Endurecer-Codigo-Atual.md), [Shortlist](../06-Decision/Shortlist.md). Fatos de código: [Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md) (citações não reverificadas; confiança média-baixa).

**Veredito: ajustar de forma material (não manter, não inverter).** A ideia *catalog-first* continua e já existe em parte no código. Muda a **ordem de adoção**: S0 primeiro, atrás de `JobQueue.claim/ack/nack`; Celery + RabbitMQ (S1) e Temporal (S3) como evoluções condicionais a gatilhos.

Por que não manter a recomendação da rodada 1: (1) ela partia de premissas do briefing que o código refuta em parte (estado já persistido, recovery, checkpoint, trava de agendamento), então a dor que justificava um broker novo é menor; (2) o pause de execução em curso já existe e deve ser preservado, o que S0/S1 fazem por flags e o Temporal só substitui por outro mecanismo que ainda exige checkpoint; (3) a complexidade de migração medida é menor para a família S2/S0 (3,40) que para S1 (3,90) e S3 (4,35); (4) RabbitMQ segue `[DELL-NAO-CONFIRMADO]`; (5) nenhuma ferramenta resolve sozinha RPM global, Whisper no worker ou cancel cross-instance. Por que **não** concluir "S0 e pronto": T=2 e B=2 (dívida de manutenção, bus factor, sem UI/DLQ), empate de três vias em B, volume/SLA/tipos de job desconhecidos, claim com `READPAST` sem teste de concorrência, cobertura não medida.

| Fase | O que fazer | Gatilho para a próxima |
|---|---|---|
| 0. Fundamentos | Corrigir o cancel cross-instance (`cancel` checar `owner_id`); testes de caracterização; medir cobertura, volume, duração; obter SLA; confirmar "pause" | Evidência de volume e SLA |
| 1. S0 atrás de `JobQueue` | Claim com lease; `cancel_requested`/`pause_requested` lidos nos `signal.check()`; `deadline_at`; prioridade; drenagem em SIGTERM; limitador global de RPM no cliente LLM; API e worker em Deployments separados; perfil `transcribe` se o Whisper local permanecer | Testes de concorrência e de falha passando |
| 2. Operar e medir | 2 a 3 workers; métricas por tipo/estado | Gatilhos de evolução |
| 3a. S1 | Vários tipos de tarefa curta, autoscaling por fila, retry/ETA/rate limit prontos ou dor de manutenção do runner; `claim` vira `task.delay(job_id)` | RabbitMQ aprovado pela Dell |
| 3b. S3 ou Hatchet | Workflows longos multi-etapa, timers duráveis, signals/queries e histórico auditável **centrais**; PoC de pause equivalente ao atual | Dell opera Temporal ou libera PostgreSQL e CRDs |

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

**Plano B por resposta da Dell**: RabbitMQ gerenciado/instalável, S1 viável como evolução; só Redis, B2; só PostgreSQL, B1 ou permanecer em S0; nada novo aprovado, **S0 permanece** (antes "Plano C"); DBA recusa colunas/polling, tabelas de fila em schema/banco separado ou evolução mais cedo; RCSI ligado, claim com `READCOMMITTEDLOCK` e teste de `UPDLOCK` + `READPAST` (não verificado); Temporal/plataforma interna, reavaliar tudo; limites de pod/GPU para Whisper, definem perfis; SaaS externo proibido, Temporal Cloud descartado.

**Novas divergências** (continuam a numeração do item 22 acima): **23** briefing x código (premissas parcialmente refutadas; reverificar as citações); **24** viés de completude na rodada 1 e risco de correção excessiva agora (aceita a mudança de ênfase e mantém S1/S3 como evolução com gatilhos); **25** S0 x S2 (mesma família, não duas opiniões); **26** pause nativo do Temporal: R 5→4, discutível, volta a 5 se PoC provar equivalência (então lidera em B e em A com requisitos dominantes); **27** score do Devin x matriz: substituir M por (6 − score) inverte B para o Temporal (3,61); **28** RCSI desligado: a avaliação o lista como risco para S2, a nota de S0 mostra que `READPAST` funciona com RCSI desligado e exige `READCOMMITTEDLOCK` com RCSI ligado; é condicionante de teste, não bloqueio; **29** RPM global: `rate_limit` do Celery é por worker, Hatchet tem limite global (escopo multi-worker inferido), Temporal limita despacho por task queue; adotado limitador no cliente LLM; **30** as quatro notas novas estavam sob validação cruzada em paralelo; correções do validador prevalecem.

**O que continua pendente**: (1) **definição de "pause"**: o código mostra que a pausa de **execução em curso já existe** e provavelmente deve ser preservada; o produto precisa **confirmar** e dizer se também quer pausa de fila ou de agendamento; (2) **SLA** da análise de fim do dia (hoje: habilitada em prd às 03:00 com prazo 08:00 America/Chicago, segundo o configmap lido) e **volume/duração** reais; (3) **respostas da Dell** (seção 19), incluindo DBA e limites de pod para Whisper; (4) reverificar citações, medir cobertura e executar a suíte; (5) escopo de topic runs e demais loops em thread; (6) se o Whisper local continua e se o 45 RPM é do provedor, do gateway ou autoimposto; (7) PoCs de falha e concorrência.

---

## 15. Diagrama Mermaid

Fonte: [Arquitetura Proposta](../06-Decision/Arquitetura-Proposta.md). Desenho de referência `[INFERENCIA]`; RabbitMQ, CronJob, tabelas novas no SQL Server e Flower/ingress são **hipóteses** a validar com a Dell.

### 15.1 Componentes

```mermaid
flowchart LR
    FE["Frontend"] -->|"HTTPS"| API["FastAPI (N replicas)<br/>submit, status, cancel, pause"]
    API -->|"INSERT job, UPDATE flags"| DB[("SQL Server<br/>job, job_type, job_event, outbox")]
    CRON["K8s CronJob<br/>timeZone, Forbid"] -->|"POST fire com idem_key"| API
    DISP["Dispatcher + Reaper<br/>1 ativo via sp_getapplock"] -->|"le elegiveis, marca dispatched"| DB
    DISP -->|"publish job_id"| MQ[("RabbitMQ<br/>quorum queues + DLQ")]
    MQ -->|"consume, acks_late"| W["Celery workers (N replicas)<br/>Deployment separado"]
    W -->|"claim, lease, heartbeat, progresso, resultado"| DB
    W -->|"efeitos externos via outbox"| EXT["Servicos externos<br/>LLM, e-mail, etc."]
    OUT["Outbox publisher"] -->|"le outbox, envia"| EXT
    OUT --> DB
    API -->|"GET /metrics"| PROM["Prometheus"]
    W -->|"eventos"| FL["Flower /metrics"]
    FL --> PROM
    PROM --> GRAF["Grafana + alertas"]
    API -->|"OTel traces, logs JSON"| OBS["Logs e tracing do KOB"]
    W -->|"OTel traces, logs JSON"| OBS
```


Responsabilidades: **FastAPI** valida, grava `job` de forma idempotente, expõe status/progresso, recebe cancel/pause/resume e `/metrics`, e recebe disparos do CronJob (não executa análises nem agenda em processo). **SQL Server** é a fonte da verdade (estado, prioridade, limites, flags, lease, progresso, idempotência), não transporta mensagens. **Dispatcher** aplica prioridade, limites, pausa e `run_at` e publica no broker só o que pode rodar. **Reaper/reconciliador** reenfileira ou falha jobs com lease vencido e republica `dispatched` sem claim. **RabbitMQ** só entrega a mensagem `{job_id}` com durabilidade (quorum). **Celery worker** faz claim, executa por etapas com checkpoint, atualiza progresso e checa cancelamento (não é fonte de verdade; sem result backend). **CronJob** só dispara horários fixos. **Flower** dá visão operacional.

### 15.2 Ciclo de vida de um job

```mermaid
sequenceDiagram
    autonumber
    participant FE as Frontend
    participant API as FastAPI
    participant DB as SQL Server
    participant DS as Dispatcher
    participant MQ as RabbitMQ
    participant WK as Worker
    FE->>API: POST /jobs com Idempotency-Key
    API->>DB: INSERT job (idem_key unico)
    DB-->>API: ok ou violacao (devolve existente)
    API-->>FE: 202 job_id
    DS->>DB: seleciona elegiveis (prioridade, limite global e por tipo)
    DS->>DB: status = dispatched
    DS->>MQ: publish job_id
    MQ->>WK: entrega (acks_late)
    WK->>DB: claim, attempt+1, lease
    alt claim afeta 0 linhas
        WK->>MQ: ack e descarta (duplicada ou cancelada)
    else claim ok
        loop a cada etapa
            WK->>DB: heartbeat, progresso, checa cancel_requested
        end
        alt usuario cancela durante a execucao
            FE->>API: POST /jobs/id/cancel
            API->>DB: cancel_requested = 1, cancel_deadline
            WK->>DB: ve a flag no checkpoint
            WK->>DB: status = canceled (cleanup)
            WK->>MQ: ack
        else worker morre no meio
            Note over WK,DB: lease expira
            DS->>DB: reaper acha lease vencido
            alt attempt menor que max_attempts
                DS->>DB: status = queued, run_at = backoff
            else esgotou tentativas
                DS->>DB: status = failed
            end
        else erro transitorio
            WK->>DB: attempt registrado, status = queued, run_at = backoff
            WK->>MQ: ack
        else sucesso
            WK->>DB: TRAN: upsert resultado + status succeeded + outbox
            WK->>MQ: ack
        end
    end
    FE->>API: GET /jobs/id
    API->>DB: SELECT status e progresso
    API-->>FE: estado atual
```

Se o worker morrer **depois** de gravar o resultado e **antes** do `ack`, a mensagem é reentregue; o claim vê `status='succeeded'` e afeta 0 linhas, então o efeito não se repete (cenário 6 da seção 11).

---

## 16. Plano de migração

Notas: [Plano de Migração](../07-Migracao/Plano-de-Migracao.md), [Impactos no Backend](../07-Migracao/Impactos-no-Backend.md), [Riscos](../07-Migracao/Riscos.md).

> [!warning] Plano da rodada 1: genérico, não calibrado ao código (ver 16.6)
> Na rodada 1 o repositório do CX Expert não tinha sido acessado: não há estimativa de horas e as suposições das seções 16.1 a 16.5 eram `[HIPOTESE]`. **A subseção 16.6 troca hipóteses por evidência da análise do código (etapa 1 parcialmente concluída) e traz a trilha faseada S0.** S0 = endurecer o código atual; S1 = Celery + RabbitMQ + catálogo; S2 = fila própria + CronJob; S3 = Temporal.

### 16.1 Princípios para não perder jobs

1. **Strangler, não big-bang**: o gerenciamento antigo vive até a etapa 10; cada etapa tem rollback.
2. **Catálogo primeiro**: a tabela de jobs vira fonte da verdade antes de qualquer worker externo (S1 e S2; em S3 o histórico vive no Temporal e o catálogo vira espelho).
3. **Dual-write / shadow**: toda submissão grava no caminho antigo **e** no novo; no *shadow* o novo recebe mas não executa (ou executa em dry-run sem efeitos externos) e compara.
4. **Feature flag `legacy | shadow | new`** por tipo de job, lida em tempo de execução; corte gradual começando pelo tipo de menor impacto.
5. **Idempotência antes da duplicação**: `idem_key` única é pré-requisito da etapa 5.
6. **Drenagem** da fila antiga ao virar a flag; jobs só em memória no processo antigo são o principal risco de perda `[HIPOTESE]`.
7. **Reconciliação** por `idem_key` (contagem e estado) entre motor antigo e catálogo; divergência bloqueia o avanço.
8. **Rollback**: flag volta a `legacy`; jobs `queued` não iniciados são reimportados ou drenados pelo novo.

```mermaid
flowchart TD
    E1["1. Inventario do gerenciamento atual"] --> E2["2. Modelo de dados dos jobs"]
    E2 --> E3["3. Escolha e implantacao da infra"]
    E3 --> E4["4. Integracao FastAPI: dual-write"]
    E4 --> E5["5. Workers externos: shadow, depois new por tipo"]
    E5 --> E6["6. Migracao dos agendamentos"]
    E6 --> E7["7. Status e progresso"]
    E7 --> E8["8. Retry, timeout, cancelamento"]
    E8 --> E9["9. Testes de falha e recuperacao"]
    E9 --> E10["10. Desativacao do legado"]
    E5 -. "divergencia na reconciliacao" .-> RB["Rollback: flag volta a legacy"]
    E6 -. "disparo duplicado ou perdido" .-> RB
    E9 -. "perda de job em teste de falha" .-> RB
    RB --> E5
```

### 16.2 As 10 etapas

| # | Etapa | Atividades principais | Critério de saída | Rollback |
|---|---|---|---|---|
| 1 | Identificação e documentação do gerenciamento atual | Roteiro de investigação do Devin: inventário de fila, scheduler, concorrência, estado, ciclo de vida, recuperação no restart; tipos, duração, volume e picos de job; contratos de API/DB consumidos pelo frontend | Inventário com evidência `arquivo:linha` por capacidade; lista de contratos; decisão sobre o que preservar | Não se aplica (somente leitura) |
| 2 | Modelo de dados dos jobs | Tabelas `job_type`, `job`, `job_event` e auxiliares; migrations **aditivas** (só `CREATE`); `UNIQUE(idem_key)`; índice de despacho; mapa dos estados atuais para o novo vocabulário; revisão do DBA | Migrations em teste e reversíveis; mapeamento de estados; modelo revisado | `DROP` das tabelas novas; nada legado alterado |
| 3 | Escolha e implantação da infraestrutura | S1: RabbitMQ (quorum, vhost), workers, Flower, CronJob; S2: workers + CronJob (nenhum serviço novo); S3: cluster Temporal + PostgreSQL/MySQL + workers. PoC de matar worker e rollout | Serviço operacional em homologação com métricas e logs; PoC documentada; ADR mantendo ou trocando a solução conforme a Dell | Desligar os Deployments novos |
| 4 | Integração com FastAPI | Camada `JobGateway` com implementações `legacy` e `new` (nome ilustrativo); flag por tipo; `idem_key` por regra de domínio; endpoints de status/cancel/pause consultam o catálogo conforme a flag; `/metrics` | Em `shadow`, 100% das submissões do tipo piloto aparecem nos dois lados, sem divergência; nenhuma regressão nos testes | Flag para `legacy` |
| 5 | Migração do processamento para workers externos | Extrair a lógica de análise para função invocável por worker; shadow, depois `new` por tipo com o motor antigo em drenagem; dispatcher com limites; `terminationGracePeriodSeconds` | Tipo piloto em `new` sem perda ou duplicidade; motor antigo sem pendências do tipo; métricas visíveis | Flag do tipo volta a `legacy` |
| 6 | Migração dos agendamentos | CronJob `Forbid` com `idem_key = eod:{data_local}` ou Beat único (S3: Schedule com timezone e overlap policy); período em **dual-run** (a `idem_key` descarta o segundo disparo); plano para janelas perdidas | N dias úteis seguidos com exatamente uma execução por janela; teste de "cluster fora na hora do cron" | Reativar o scheduler antigo |
| 7 | Status e progresso | Worker grava `progress_pct`/`progress_msg` e `job_event`; endpoint mantém o contrato atual; métricas por tipo/estado | Frontend exibe status igual ou melhor, sem mudança incompatível | Camada de compatibilidade até a etapa 10 |
| 8 | Retry, timeout e cancelamento | Erros transitórios x permanentes; backoff com jitter e `max_attempts` por tipo; `soft_time_limit` + lease; cancelamento cooperativo com `cancel_deadline`; DLQ e alerta | Política documentada por tipo; cancelar pendente e em execução testado; nenhuma tarefa infinita | Configuração por tipo revertida por flag |
| 9 | Testes de falha e recuperação | Matar pod durante job e durante ack; rollout; queda de broker/banco; cron com 3 réplicas; dois workers no mesmo job; mensagem duplicada; cancelamento; pico de carga | 0 jobs perdidos, 0 efeitos duplicados, recuperação dentro do alvo; relatório no ADR | Volta à etapa de origem do defeito |
| 10 | Desativação do gerenciamento antigo | Drenar e confirmar fila antiga vazia; remover caminho `legacy`; apagar scheduler, concorrência e estado em memória; limpar dependências; runbooks; tag do último commit com o legado | Código removido por PR(s); testes verdes; alerta silencioso por um ciclo completo | `git revert` + flag `legacy`; a flag só sai no último PR |

Detalhes por etapa (entradas, objetivo, diferenças S1/S2/S3) estão em [Plano de Migração](../07-Migracao/Plano-de-Migracao.md).

### 16.3 O que reimplementar e o que delegar `[INFERENCIA]`

| Capacidade | S1 Celery + RabbitMQ + catálogo | S2 Fila própria + CronJob | S3 Temporal |
|---|---|---|---|
| Distribuição para múltiplos workers | Delegar | Reimplementar (claim `READPAST`, lease) | Delegar |
| Persistência do estado | Reimplementar (catálogo) | Reimplementar | Delegar (histórico) + espelho |
| Limite global e por tipo | Reimplementar (dispatcher) | Reimplementar | Parcial (Task Queues/semáforo) |
| Prioridade | Reimplementar no dispatcher | Reimplementar | Parcial |
| Retry/backoff | Delegar | Reimplementar | Delegar |
| Timeout | Delegar (time limits) + lease | Reimplementar | Delegar |
| Cron/agenda | CronJob/Beat + `idem_key` | CronJob + `idem_key` | Delegar (Schedules) |
| Pausar fila/tipo | Reimplementar (flag) | Reimplementar | Parcial |
| Pausar execução em curso | Não suportado (checkpoint) | idem | Delegar (Workflow Pause, recente) |
| Cancelar em execução | Cooperativo via flag | Cooperativo via flag | Delegar com heartbeat |
| Status/progresso por API | Reimplementar | Reimplementar | Parcial (Query/UI) |
| Excluir job | Reimplementar | Reimplementar | Não verificado |
| Recuperação de job travado | Reimplementar (reaper) + `acks_late` | Reimplementar | Delegar |
| Idempotência de efeitos | Reimplementar | Reimplementar | Reimplementar (Activities at-least-once) |
| Observabilidade | Flower, Prometheus, OTel | Reimplementar | UI e métricas do servidor |

### 16.4 Impactos esperados no backend (hipóteses)

Não há código analisado; a estrutura em camadas é só vocabulário típico de FastAPI. Intensidade esperada (qualitativa): **routers** Médio nas três; **services** Alto (remover fila, scheduler e concorrência em processo; criar submissão idempotente, dispatcher, reaper, tarefas); **models/repositories** Alto em S1 e S2, Médio em S3; **configuração** Médio (S1), Baixo (S2), Alto (S3); **Dockerfile/deployments** Alto em S1 e S3, Médio em S2; **migrations** Médio em S1 e S2, Baixo a Médio em S3 (o Temporal exige **outro banco**); **testes** Alto nas três (integração com broker, concorrência/fencing, resiliência; S3: replay/determinismo); **CI/CD** Médio em S1 e S3. Candidatos a **remoção** (a confirmar): fila em memória, scheduler em processo, semáforos/pools, estado de job em memória, rotinas de retomada no startup, threads/asyncio de execução dentro da API. A **preservar**: contratos HTTP/DB do frontend, semântica de status, regras de negócio da análise, horário/timezone do fim do dia, auditoria, logs.

### 16.5 Riscos da migração (resumo)

Escalas qualitativas (`[INFERENCIA]`); reclassificar após o relatório do Devin. Detalhe em [Riscos](../07-Migracao/Riscos.md) (26 riscos).

| Risco (id) | Prob. | Impacto | Mitigação |
|---|---|---|---|
| Dependências Dell não confirmadas (R1) | Alta | Alto | Enviar perguntas cedo; começar pelas etapas 1 e 2 |
| Perda de jobs na transição (R2) | Média | Alto | Inventário de persistência, dual-write, drenagem, reconciliação |
| Jobs duplicados (R3) | Alta | Alto | `UNIQUE(idem_key)`, fencing, `eod:{data}`, outbox |
| Efeito externo duplicado, ex. LLM/e-mail (R4) | Média | Alto | Cache por hash, registrar chamada concluída, chave no destino |
| Cancelamento cooperativo não interrompe análise que não checa o flag (R5) | Alta | Médio | Checkpoints, `cancel_deadline`, `terminate` como último recurso |
| Pause de execução é requisito mas não suportado em S1/S2 (R6) | Média | Alto | Esclarecer com produto; avaliar S3 |
| Carga de polling no SQL Server de negócio (R11) | Média | Alto | Intervalos conservadores, índice, DBA, banco separado se preciso |
| `READPAST` ineficaz com `READ_COMMITTED_SNAPSHOT`; armadilhas de `MERGE` (R12) | Média | Alto | Verificar isolamento, `READCOMMITTEDLOCK`, `UPDATE`+`INSERT` com índice único |
| SQL Server não suportado no Temporal: banco novo, 4 serviços (R13) | Alta (se S3) | Alto | PoC; só com requisito de workflow durável |
| Regressão de comportamento visível (R15) | Média | Alto | Camada de compatibilidade, testes de contrato, shadow |
| Acoplamento da análise à API (R16) | Média | Alto | Inventário e refatoração por interface antes de mover |
| Rollout derruba job longo (R17) | Alta | Médio | Grace period, etapas curtas com checkpoint |
| Cron perde disparo ou DST (R18, R19) | Média | Alto/Médio | Recuperação de janela, alerta, `timeZone` explícito |
| Falta de testes atuais (R23) | Média | Alto | Testes de caracterização na etapa 1 |

### 16.6 Atualização pós-análise do código (2026-11-17)

Notas: [Plano de Migração](../07-Migracao/Plano-de-Migracao.md) seção 9, [Impactos no Backend](../07-Migracao/Impactos-no-Backend.md) seção 7, [Riscos](../07-Migracao/Riscos.md). Fonte: [Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md) (**citações não reverificadas; confiança média-baixa; nada executado**).

**Hipóteses trocadas por evidência** `[fonte: AVALIACAO_MIGRACAO_JOBS]`: (a) "jobs só em memória no restart" (princípio 6) é falso em grande parte: `jobs` persistida, `recover_interrupted`, retomada por checkpoint, então R2 cai para Baixa a Média; (b) a chave de disparo e a trava de agendamento **já existem** (índice único `(schedule_name, business_date)`), então a etapa 6 é só troca de gatilho (thread para CronJob), opcional; (c) a etapa 2 é **evolução aditiva** da tabela `jobs` (lease, flags, prioridade, deadline) e não criação do zero, com Alembic já em uso (27 revisões); (d) a etapa 5 exige desacoplar ≥ 4 arquivos (`dependencies.py`, `jobs.py`, `main.py`, `transcription_progress.py`) e tem 25 usos externos de símbolos a manter compatíveis; (e) retry existe só do dia e das chamadas LLM, **timeout não existe**, pause/cancel de execução existem em memória (a **preservar**); (f) 9 de 70 arquivos de teste tocam o código de jobs, cobertura não medida.

**Etapa 1 parcialmente concluída.** Resta: reverificar citações; medir cobertura; volume, duração e SLA; tipos de job em produção; definição de "pause"; política Dell.

**Riscos novos** (R27 a R32 em Riscos): cancel de job em outra instância só muda o banco (Alta ao escalar); RPM global do LLM (45 por processo); Whisper e modelos no worker (pod 4-8 Gi; OOM pode perder o job); `READPAST` com RCSI (hoje desligado; com RCSI ligado exige `READCOMMITTEDLOCK`); topic runs que viram `failed` em vez de retomar; SIGTERM sem drenagem (grace 60 s, `Recreate`). Reclassificados: R2 e R3 e R5 menores; R16 sobe para Alta; R17 confirmada.

**Plano ajustado (trilha faseada S0)**: etapa 1b (corrigir cancel cross-instance e testes de caracterização) → interface `JobQueue` e claim com lease atrás de flag `legacy|shadow|new` → `cancel_requested`/`pause_requested`, `deadline_at`, prioridade → drenagem em SIGTERM e reaper periódico → limitador global de RPM no cliente LLM → API e worker em Deployments separados (perfil `transcribe` se Whisper local permanecer) → testes de falha e de concorrência (cancel cross-instance, dois workers no claim, SIGTERM com checkpoint, 429 com N workers, OOM com Whisper) → operar 2 a 3 workers e medir → gatilhos para S1 ou S3. As etapas 2 a 10 das tabelas acima valem para S1/S3; em S0 as etapas 3 e 6 viram opcionais e a 10 remove apenas o semáforo por processo e a execução por `BackgroundTasks`, mantendo a recuperação no startup como rede de segurança. Complexidade medida: S2 3,40 < S1 3,90 < S3 4,35 (S0 não pontuado; subconjunto de S2, `[ESTIMATIVA]`).

---

## 17. Avaliação de complexidade com Devin

Notas: [Avaliação Devin](../07-Migracao/Avaliacao-Devin.md). **Esta avaliação já foi executada (2026-11-17); o resultado está em [Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md) e resumido na seção 17.6.** O texto de 17.1 a 17.5 é a metodologia original (rodada 1): ela não estima horas e define o que investigar, como medir e como pontuar. Limiares das bandas são padrões propostos `[HIPOTESE]`, calibráveis pela equipe antes da execução. Soluções comparadas: **S1** Celery + RabbitMQ + catálogo, **S2** fila própria + CronJob, **S3** Temporal (Procrastinate e Hatchet ficam fora, como condicionais).

### 17.1 O que investigar no código

Onde vive a fila (estrutura, persistência em memória ou banco); o scheduler (biblioteca ou laço próprio, timezone, como evita duplicar com réplicas); a concorrência (semáforos, pools, `asyncio`, limites por tipo); o estado dos jobs (onde, vocabulário, transições); o ciclo de vida (cancelar, pausar, excluir, retry, timeout, reação a restart e SIGTERM); os tipos de job (acoplamento a objetos da API, duração, chamadas externas); contratos externos (rotas, schemas, tabelas lidas pelo frontend); persistência (ORM, driver, isolamento `READ_COMMITTED_SNAPSHOT`, migrations); configuração e deploy (réplicas, probes, `terminationGracePeriodSeconds`); testes; observabilidade.

### 17.2 Componentes, integrações e funcionalidades

- **Provavelmente alterados**: routers de jobs, serviços de enfileiramento/scheduler, repositórios e modelos de estado, configuração, Dockerfile e manifestos, migrations, testes, pipeline.
- **Integrações novas**: S1 cliente/worker Celery, RabbitMQ (quorum, DLQ), dispatcher/reaper/outbox, Flower/Prometheus, CronJob ou Beat; S2 worker com claim `READPAST`, lease, heartbeat, CronJob, métricas próprias; S3 SDK Python do Temporal, cluster e banco, Schedules, espelho de status no SQL Server.
- **Removíveis (a confirmar com `arquivo:linha`)**: fila e scheduler em processo, controle de concorrência em processo, estado em memória, retomada no startup.
- **A preservar**: contratos HTTP/DB, semântica de status, regras de negócio, horários e timezone do fim do dia, auditoria, logs, comportamento observável de prioridade e limites.
- **Riscos que complicam a migração**: acoplamento da análise à API, ausência de testes, estado só em memória, contratos externos, isolamento do banco, dependências Dell (ver seção 16.5).

### 17.3 Metodologia

1. **Somente leitura**: o Devin não altera código; produz um plano de mudança hipotético por solução (conjuntos M modificados, C criados, D removidos) e mede sobre ele.
2. **Evidência obrigatória**: cada número vem de comando reproduzível ou `arquivo:linha`; sem evidência, a nota é a pior da banda e leva `[SEM-EVIDENCIA]`.
3. **Sem pressupor estrutura**: o passo 0 descobre a estrutura.
4. **Mesma linha de base** para as três: o footprint legado F (arquivos do gerenciamento atual) é definido uma vez.
5. **Estimativas rotuladas** com `[ESTIMATIVA]` e a analogia usada.

Definições: N_app = arquivos de código de aplicação (sem testes, migrations geradas, vendor); F = footprint legado; A_k = |M ∪ C ∪ D| por solução, separando A_app e A_infra.

### 17.4 Escala 1 a 5 e critérios

1 = muito baixa complexidade, 2 = baixa, 3 = média, 4 = alta, 5 = muito alta; ajustes de +1 têm teto 5.

| Critério (peso) | Como medir | Bandas |
|---|---|---|
| C1 Arquivos afetados (10) | r = A_app/N_app; criticidade (arquivos em caminho crítico) | r ≤2% → 1; >2-5% → 2; >5-10% → 3; >10-20% → 4; >20% → 5; +1 se ≥30% de A_app em caminho crítico |
| C2 Componentes alterados (10) | K = componentes lógicos distintos tocados (routers, services, models/repositories, schemas, configuração, startup, middleware, tarefas) | K ≤2 → 1; 3-4 → 2; 5-6 → 3; 7-9 → 4; ≥10 → 5 |
| C3 Código removido (5) | S_ext = usos fora de F a símbolos removidos (risco de remover, não benefício); LOC de D só informativo | 0-2 → 1; 3-5 → 2; 6-10 → 3; 11-20 → 4; >20 → 5; +1 se D sem teste |
| C4 Código novo (15) | N_novo = componentes novos + integrações externas novas | ≤4 → 1; 5-7 → 2; 8-10 → 3; 11-14 → 4; ≥15 → 5; +1 se extrair a análise do acoplamento com a API mexer em >3 arquivos |
| C5 Mudanças de infraestrutura (15) | I: Deployment/CronJob/Job novo 1; serviço com estado novo (broker, banco, cluster Temporal) 3; CRD/cluster-scoped 3; imagem/pipeline novo 1; segredo/config por serviço 1 | I ≤2 → 1; 3-5 → 2; 6-9 → 3; 10-14 → 4; ≥15 → 5 |
| C6 Alterações no banco (10) | B: tabela nova 1; coluna nova 1; alteração destrutiva 3; índice 0,5; novo motor de banco 5 | ≤2 → 1; >2-5 → 2; >5-9 → 3; >9-14 → 4; >14 → 5; novo motor força mínimo 4 |
| C7 Testes (10) | T_afet/T_tot; categorias novas necessárias | ≤5% → 1; >5-10% → 2; >10-20% → 3; >20-40% → 4; >40% → 5; +1 por categoria nova; nota 5 se nenhum teste cobre F |
| C8 Risco de regressão (15) | Média arredondada de (a) fan-in fora de F, (b) contratos incompatíveis após camada de compatibilidade, (c) cobertura de testes sobre F | (a) ≤3 → 1; 4-8 → 2; 9-15 → 3; 16-30 → 4; >30 → 5. (b) 0 → 1; 1 → 2; 2-3 → 3; 4-6 → 4; ≥7 → 5. (c) ≥80% → 1; 60-79% → 2; 40-59% → 3; 20-39% → 4; <20% ou não medida → 5. +1 se jobs só em memória puderem se perder |
| C9 Complexidade operacional (10) | O = componentes permanentes novos (CronJob conta 0,5); runbooks | ≤1 → 1; >1-2 → 2; >2-4 → 3; >4-6 → 4; >6 → 5; +1 se serviço com estado novo sem oferta gerenciada confirmada |

**Fórmula:** `Score_k = (10*C1 + 10*C2 + 5*C3 + 15*C4 + 15*C5 + 10*C6 + 10*C7 + 15*C8 + 10*C9) / 100`, de 1,00 a 5,00. Faixas: 1,00-1,80 muito baixa; 1,81-2,60 baixa; 2,61-3,40 média; 3,41-4,20 alta; 4,21-5,00 muito alta.

**Regras:** diferença menor que 0,30 = empate técnico (desempate por C8 e C9); **flag de veto** para qualquer C5, C6 ou C8 igual a 5 (não zera, exige justificativa); **sensibilidade** recalculando com pesos (i) uniformes, (ii) em foco de código (C1, C2, C4, C7 dobrados), (iii) em foco de operação (C5, C8, C9 dobrados) e informando se a ordem muda; itens dependentes da Dell entram numa coluna "Condicionantes" e não alteram a nota; a complexidade de migração é **uma** entrada da decisão e não substitui a matriz ponderada (seção 13).

### 17.5 Roteiro de investigação

Passo 0 descoberta da estrutura (`git ls-files`, contagem por extensão, `grep "FastAPI("`); passo 1 inventário do footprint F por capacidade (enfileirar, consumir, agendar, evitar duplicar, limitar concorrência, prioridade, estado, pausar, cancelar, excluir, retry, timeout, restart/SIGTERM, recuperação); passo 2 estado e persistência (tabelas, estados, isolamento); passo 3 contratos externos (rotas e schemas); passo 4 fan-in e acoplamento (script AST do Anexo A do prompt); passo 5 infraestrutura (réplicas, probes, grace period, pipeline); passo 6 testes (T_tot, T_afet, categorias, cobertura); passo 7 plano de mudança M/C/D por solução; passo 8 medição de C1 a C9; passo 9 riscos e perguntas; passo 10 entrega em documento único e branch própria. Os comandos exatos estão no prompt da seção 18. Perguntas que o Devin deve devolver: o estado dos jobs sobrevive a restart hoje? há mais de uma réplica e como o scheduler evita duplicar? quais tipos de job, duração e divisibilidade em etapas? qual isolamento do banco e ferramenta de migrations? o pause é de fila, de agendamento ou de execução? há conflitos de dependências com Celery/SDK do Temporal?

### 17.6 Atualização pós-análise do código (2026-11-17): resultado da execução

Fonte: [Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md) (documento interno; **citações de arquivo e linha não reverificadas**). Detalhe e recomendações: [Avaliação Devin](../07-Migracao/Avaliacao-Devin.md) seção 13.

- **Base**: commit `23ee842b76fb99db4fb04f771a89d83f21fe5643` (`origin/develop`); N_app = 111, T_tot = 70; F = 4 arquivos, 2.527 LOC; T_afet = 9; fan-in 13 (5 só de produção); S_ext = 25. Análise somente leitura (`git archive`).
- **Scores de complexidade** (1 = muito baixa, 5 = muito alta): **S2 3,40 (média) < S1 3,90 (alta) < S3 4,35 (muito alta)**; diferenças > 0,30; ordem estável em pesos uniformes, foco em código e foco em operação; **nenhuma flag de veto**. Por critério (S1/S2/S3): C1 5/5/5, C2 5/5/5, C3 5/5/5, C4 5/4/5, C5 3/2/4, C6 2/2/4, C7 4/4/4, C8 3/3/3, C9 4/2/5.
- **Limitações**: **confiança média-baixa**; **C1, C2 e C3 saturados em 5**; **cobertura de testes não medida** (C8c recebeu a pior nota); suíte não executada (exige SQL Server real); listas M/C/D hipotéticas; Dell não confirmada; sem horas.
- **Recomendações para uma segunda rodada**: reverificar citações críticas; medir cobertura e executar a suíte; medir volume e duração reais e obter o SLA; pontuar S0 (e a variante faseada) com o mesmo método; calibrar bandas de C1 a C3; PoC do claim com `READPAST`, do cancel cross-instance, do limitador de RPM e da drenagem em SIGTERM.

---

## 18. Prompt pronto para o Devin

> [!info] Atualização (2026-11-17): prompt já executado
> O prompt abaixo **continua válido** (por exemplo, para reexecutar na segunda rodada ou em outro repositório), mas **já foi executado** e o resultado está em [Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md) (resumo na seção 17.6). Ao reexecutar, acrescentar ao prompt a opção S0 e a medição de cobertura.

Este é o conteúdo completo do arquivo [PROMPT_DEVIN.md](PROMPT_DEVIN.md), copiado abaixo para que o documento seja autocontido. **Como usar:** preencher os campos `<...>` (repositório, branch base, branch de saída) e copiar **todo** o bloco. O prompt é somente leitura, exige evidência `arquivo:linha`, proíbe push para a branch principal e force push, e inclui o script de fan-in. Revisar as bandas da seção 17 antes de enviar, se a equipe quiser calibrá-las. Depois do relatório, compará-lo com a matriz ponderada (seção 13): complexidade de migração é uma entrada, não a decisão.

````markdown
# Tarefa: avaliar a complexidade de migração do gerenciamento de jobs do CX Expert

## 1. Contexto

O CX Expert é uma aplicação cujo backend usa FastAPI e SQL Server e roda em Kubernetes (ambiente chamado KOB). Pelo briefing, o próprio processo do backend é responsável por: enfileirar análises, agendar análises automáticas (por exemplo, a análise executada no fim do dia), controlar a concorrência, gerenciar o estado dos jobs e controlar o ciclo de vida das tarefas em execução.

Limitações conhecidas do desenho atual: dificuldade de escalar para múltiplas réplicas; possibilidade de perder jobs em restart ou queda de pod; dificuldade de monitorar tarefas; ausência de mecanismo centralizado de gerenciamento; retry, timeout e cancelamento pouco consistentes; acoplamento entre a API e a execução das análises.

Uma pesquisa prévia (sem acesso ao código) selecionou três soluções candidatas para substituir o gerenciamento em processo. **Você é a primeira pessoa a olhar o código real.** Tudo o que a pesquisa disse sobre o código é hipótese; seu trabalho é confirmar ou refutar com evidência.

### As 3 soluções a avaliar

- **S1. Celery + RabbitMQ + catálogo de jobs no SQL Server** (arquitetura "catalog-first"): uma tabela `job` no SQL Server é a fonte da verdade (estado, idempotência por chave única, lease/heartbeat, progresso, flags de cancelamento e pausa, prioridade, tentativas). Um dispatcher publica no RabbitMQ (quorum queues) apenas o que pode rodar, respeitando limite global e por tipo; workers Celery (Deployment separado) fazem claim com fencing por tentativa, executam por etapas com checkpoint e atualizam progresso; um reaper/reconciliador reenfileira jobs com lease vencido; agendamentos por CronJob do Kubernetes (ou um único Beat) que apenas inserem jobs com chave de disparo única (por exemplo, `eod:{data}`); efeitos externos via outbox.
- **S2. Fila própria sobre SQL Server + CronJob do Kubernetes**: mesma tabela de jobs, sem broker; workers em Deployment próprio fazem claim com `UPDLOCK, READPAST`, lease e heartbeat, reaper; retry, backoff, timeout e despacho são código próprio; CronJob (`concurrencyPolicy: Forbid`, `timeZone`) insere os disparos periódicos.
- **S3. Temporal (self-hosted)**: workflows e Activities em Python (SDK do Temporal), Schedules para agendamento, retry e timeouts nativos, cancelamento com heartbeat; o Temporal **não** suporta SQL Server como persistência (exige PostgreSQL ou MySQL), então há um banco novo; o SQL Server manteria no máximo um espelho de status para a API.

Alternativas fora desta avaliação (não analisar): Procrastinate e Hatchet.

## 2. Objetivo

Produzir **um documento Markdown** com: (a) inventário do gerenciamento de jobs atual, com evidência; (b) avaliação de complexidade de migração de S1, S2 e S3 com a metodologia e a escala abaixo; (c) riscos; (d) perguntas em aberto.

## 3. Restrições (obrigatórias)

1. **Somente leitura**: não altere nenhum arquivo do código, dos testes, da infraestrutura nem das migrations. Não rode migrations, não suba o app contra bancos reais, não chame serviços externos, não execute jobs. Rodar comandos de leitura (`git`, `grep`, `find`, `wc`, scripts de análise estática) é permitido. Rodar a suíte de testes só é permitido se for local, sem rede e sem tocar em bancos ou serviços reais; se tiver dúvida, não rode e registre.
2. **Não invente**: se não encontrou, escreva "não encontrado" e mostre o comando de busca usado. Se não mediu, escreva "não medido" e use a pior nota da banda do critério, marcando `[SEM-EVIDENCIA]`.
3. **Cite evidência** como `caminho/arquivo.py:linha` (ou `caminho:linha-linha`) para toda afirmação sobre o código. Valores derivados de analogia ou extrapolação devem levar o rótulo `[ESTIMATIVA]` e explicar a analogia. Não estime horas.
4. **Não pressuponha a estrutura do repositório**: descubra-a primeiro (passo 0). Os termos de busca abaixo são genéricos; amplie-os se o repo usar outro vocabulário.
5. **Informações sobre a infraestrutura Dell (KOB, brokers aprovados, imagens, PostgreSQL, CRDs, políticas) não são conhecidas**: marque como `[DELL-NAO-CONFIRMADO]` e não afirme disponibilidade.
6. **Git**: trabalhe em uma **branch própria** criada a partir de `<branch-base>` (por exemplo, `devin/avaliacao-migracao-jobs`). Faça commit **apenas** do documento de saída. **Não faça push para a branch principal** (`main`/`master`/`develop` ou equivalente) e **não use `--force`/`--force-with-lease`** em nenhuma circunstância. Pode dar push somente da sua branch própria. Não abra merge automático.
7. Não exponha segredos: se encontrar credenciais no código, relate apenas o caminho e a linha, sem copiar o valor.

## 4. Entradas

- Repositório: `<URL ou caminho do repositório do CX Expert>`
- Branch base: `<branch-base>`
- Branch de saída: `<branch-de-saida, ex.: devin/avaliacao-migracao-jobs>`
- Caminho do documento de saída: `docs/avaliacao-migracao-jobs.md` (ajuste se o repo tiver outra convenção de docs)
- Contexto adicional opcional: `<links, tickets ou observações do time>`

## 5. Passos de investigação

**Passo 0. Descobrir a estrutura.**

```bash
git rev-parse --show-toplevel && git log -1 --format=%H
git ls-files | wc -l
git ls-files | sed -E 's/.*\.//' | sort | uniq -c | sort -rn | head -20
git ls-files | grep -Ei '(requirements|pyproject|poetry|Pipfile|setup\.(py|cfg)|Dockerfile|docker-compose|\.ya?ml|alembic|migrat)'
grep -rIn "FastAPI(" --include=*.py .
```

Registre: pasta do código da aplicação, pasta de testes, ponto de entrada, gerenciador de dependências, versão de Python, ORM e driver do SQL Server, ferramenta de migrations. Defina **N_app** = número de arquivos de código de aplicação (excluindo testes, migrations geradas e vendor): `git ls-files '<pasta-app>' | grep '\.py$' | wc -l` (ajuste).

**Passo 1. Inventário do gerenciamento atual (footprint F).**

```bash
grep -rIlEi "queue|scheduler|schedule|cron|apscheduler|BackgroundTasks|create_task|ThreadPool|ProcessPool|Semaphore|threading|multiprocessing|asyncio\.(Queue|gather)|worker|concurren|job|lifespan|on_event|startup" --include=*.py . | sort
```

Leia os candidatos e **separe o que realmente gerencia jobs**. Defina **F** = esses arquivos (um caminho relativo por linha, salve em `footprint.txt` **fora do repositório**, por exemplo em `/tmp`). Para cada capacidade abaixo, registre `arquivo:linha` ou "não encontrado": enfileirar; consumir; agendar (inclusive fim do dia e timezone); evitar agendamento duplicado com várias réplicas; limite de concorrência global e por tipo; prioridade; manter estado; pausar/retomar (fila, agendamento, execução em curso); cancelar pendente; cancelar em execução; excluir; consultar/alterar estado; retry/backoff; timeout; comportamento em restart/SIGTERM; recuperação de jobs em voo.

**Passo 2. Estado e persistência.** Onde o estado do job vive (memória, tabelas, ambos)? Vocabulário de estados e transições; quem escreve; tabelas/colunas envolvidas; nível de isolamento do banco (procure `READ_COMMITTED_SNAPSHOT` ou configuração equivalente); migrations existentes.

```bash
grep -rInE "status|state|PENDING|RUNNING|QUEUED|FAILED|CANCEL" --include=*.py <arquivos de F>
grep -rInE "Table\(|__tablename__|CREATE TABLE|Column\(" --include=*.py --include=*.sql .
```

**Passo 3. Contratos externos.** Liste rotas relacionadas a jobs/análises, schemas de entrada e saída, códigos de resposta, e tabelas/colunas que outros consumidores (frontend, relatórios) possam ler.

```bash
grep -rInE "@(app|router)\.(get|post|put|patch|delete)|APIRouter\(" --include=*.py .
```

**Passo 4. Acoplamento e fan-in.** Verifique se a lógica de análise depende de objetos da API (sessão de banco da requisição, request context, estado global). Calcule o fan-in com o script do Anexo A.

**Passo 5. Infraestrutura.**

```bash
git ls-files | grep -Ei 'Dockerfile|docker-compose|k8s|kubernetes|helm|charts|deploy|manifest|\.github|azure-pipelines|Jenkinsfile|\.gitlab-ci'
```

Registre: número de réplicas, probes, `terminationGracePeriodSeconds`, variáveis de ambiente, imagem base, pipeline de build/deploy, onde o horário do agendamento é configurado.

**Passo 6. Testes.**

```bash
git ls-files | grep -Ei '(^|/)(tests?|spec)(/|_)|test_.*\.py|.*_test\.py'
grep -rlE "<símbolos exportados por F, separados por |>" <pasta de testes>
```

Meça **T_tot** (arquivos de teste) e **T_afet** (arquivos de teste que referenciam símbolos de F). Liste categorias existentes (unitário, integração, e2e, carga, resiliência) e se há medição de cobertura.

**Passo 7. Plano de mudança hipotético por solução.** Para S1, S2 e S3, liste os arquivos a **modificar (M)**, **criar (C)** e **remover (D)**, com justificativa de uma linha e evidência do ponto de mudança. Não altere nada: é só uma lista. Considere a estratégia de migração incremental: gateway de jobs com feature flag `legacy|shadow|new` por tipo de job, dual-write para o catálogo, drenagem da fila antiga, reconciliação por chave de idempotência.

**Passo 8. Medição dos critérios** (seção 6) e cálculo do score.

**Passo 9. Riscos e perguntas** (seção 8).

**Passo 10. Entrega** (seção 9).

## 6. Metodologia e escala (1 a 5)

Notas: 1 = muito baixa complexidade; 2 = baixa; 3 = média; 4 = alta; 5 = muito alta. Ajustes de +1 têm teto 5. Os limiares abaixo são padrões propostos; se algum for claramente inadequado ao tamanho do repo, informe, mas **calcule também com o padrão**.

Definições: **N_app** (passo 0), **F** (passo 1), **A_app** = |M ∪ C ∪ D| de arquivos de aplicação e **A_infra** = o mesmo para infraestrutura, por solução.

| Critério | Peso | Como medir | Bandas |
|---|---|---|---|
| C1 Arquivos afetados | 10 | r = A_app / N_app; criticidade: arquivos de A em caminho crítico (inicialização, injeção de dependências, routers de jobs, alto fan-in) | r ≤2% → 1; >2 a 5% → 2; >5 a 10% → 3; >10 a 20% → 4; >20% → 5. +1 se ≥30% de A_app em caminho crítico |
| C2 Componentes alterados | 10 | K = componentes lógicos distintos tocados (routers, services, models/repositories, schemas, configuração, startup, middleware, tarefas); listar nomes reais | K ≤2 → 1; 3 a 4 → 2; 5 a 6 → 3; 7 a 9 → 4; ≥10 → 5 |
| C3 Código removido | 5 | S_ext = usos (imports, chamadas, referências) fora de F a símbolos removidos; relatar também LOC de D com `wc -l`. Mede risco/esforço de remover, não benefício | S_ext 0 a 2 → 1; 3 a 5 → 2; 6 a 10 → 3; 11 a 20 → 4; >20 → 5. +1 se D não tem nenhum teste |
| C4 Código novo | 15 | N_novo = componentes novos (gateway, modelos/repositórios, dispatcher, reaper, outbox, entrypoint do worker, tarefas/atividades/workflows, trigger de agendamento, métricas/health, configuração) + integrações externas novas (broker, banco, SDK) | N_novo ≤4 → 1; 5 a 7 → 2; 8 a 10 → 3; 11 a 14 → 4; ≥15 → 5. +1 se extrair a análise do acoplamento com a API exigir mexer em >3 arquivos. LOC só como `[ESTIMATIVA]` |
| C5 Mudanças de infraestrutura | 15 | I = Deployment/CronJob/Job novo (1) + serviço com estado novo: broker, banco, cluster Temporal (3) + recurso cluster-scoped/CRD (3) + imagem/pipeline novo (1) + segredo/config relevante por serviço (1) | I ≤2 → 1; 3 a 5 → 2; 6 a 9 → 3; 10 a 14 → 4; ≥15 → 5 |
| C6 Alterações no banco | 10 | B = tabela nova (1) + coluna nova em tabela existente (1) + alteração destrutiva/de compatibilidade (3) + índice novo (0,5) + novo motor de banco (5) | B ≤2 → 1; >2 a 5 → 2; >5 a 9 → 3; >9 a 14 → 4; >14 → 5. Novo motor de banco força mínimo 4 |
| C7 Testes | 10 | T_afet / T_tot; categorias novas necessárias que hoje não existem (integração com serviço externo, concorrência no banco, resiliência/falha, contrato de API, replay/determinismo para S3) | ≤5% → 1; >5 a 10% → 2; >10 a 20% → 3; >20 a 40% → 4; >40% → 5. +1 se exigir categoria nova. Nota 5 se nenhum teste cobre F |
| C8 Risco de regressão | 15 | Média arredondada de (a) fan-in (módulos fora de F que importam F), (b) contratos externos alterados de forma incompatível (após considerar camada de compatibilidade), (c) cobertura de testes sobre F | (a) ≤3 → 1; 4-8 → 2; 9-15 → 3; 16-30 → 4; >30 → 5. (b) 0 → 1; 1 → 2; 2-3 → 3; 4-6 → 4; ≥7 → 5. (c) ≥80% → 1; 60-79% → 2; 40-59% → 3; 20-39% → 4; <20% ou não medida → 5. +1 se jobs só em memória puderem se perder na troca sem drenagem simples |
| C9 Complexidade operacional | 10 | O = componentes permanentes novos a operar (Deployments de longa duração, brokers, bancos, serviços Temporal; CronJob conta 0,5); runbooks novos | O ≤1 → 1; >1 a 2 → 2; >2 a 4 → 3; >4 a 6 → 4; >6 → 5. +1 se houver serviço com estado novo sem oferta gerenciada confirmada `[DELL-NAO-CONFIRMADO]` |

**Fórmula**: `Score = (10*C1 + 10*C2 + 5*C3 + 15*C4 + 15*C5 + 10*C6 + 10*C7 + 15*C8 + 10*C9) / 100`, resultado de 1,00 a 5,00.

**Faixas**: 1,00 a 1,80 muito baixa; 1,81 a 2,60 baixa; 2,61 a 3,40 média; 3,41 a 4,20 alta; 4,21 a 5,00 muito alta.

**Regras**: diferença menor que 0,30 entre soluções = empate técnico (desempate por C8 e depois C9). Marque como **flag de veto** qualquer C5, C6 ou C8 igual a 5 (com justificativa). Faça uma **análise de sensibilidade** recalculando com pesos (i) uniformes, (ii) em foco de código (C1, C2, C4, C7 dobrados, renormalizar), (iii) em foco de operação (C5, C8, C9 dobrados, renormalizar), e diga se a ordem muda. Itens que dependem da Dell entram numa coluna "Condicionantes `[DELL-NAO-CONFIRMADO]`" e não alteram a nota.

## 7. Funcionalidades a classificar

Para cada capacidade do passo 1, classifique: **preservar**, **remover do backend** (delegar à ferramenta) ou **reimplementar** (por solução). Hipóteses de partida, a confirmar: remover fila em memória, scheduler em processo, controle de concorrência em processo, estado em memória e retomada no startup; preservar contratos HTTP/DB do frontend, semântica de status, regras de negócio da análise, horário/timezone do fim do dia, auditoria e logs. Distinga pausar **fila**, pausar **worker**, suspender **workflow** e cancelar **execução**; distinga garantia de **entrega**, de **execução** e de **efeito único**.

## 8. Riscos e perguntas

Relate riscos com evidência, usando esta lista como checklist: jobs só em memória perdidos na troca; jobs duplicados (at-least-once, CronJob que dispara 0 ou 2 vezes, Beat duplicado); efeito externo duplicado (chamada a LLM, e-mail); cancelamento cooperativo que não interrompe análises longas; pause de execução em curso como requisito; acoplamento da análise com a API; isolamento do banco incompatível com `READPAST`; carga de polling no SQL Server; contratos externos; ausência de testes; fuso horário e DST do agendamento; vendor lock-in e licenças; dependências Dell não confirmadas; rollout derrubando job longo.

Devolva também perguntas que o código não responde: volumes e picos reais, SLA da análise de fim do dia, tipos de job em produção e duração de cada um, política da Dell para broker/PostgreSQL/CRDs/imagens, se o pause é de fila, de agendamento ou de execução.

## 9. Formato de saída

Entregue **um único documento Markdown** (`docs/avaliacao-migracao-jobs.md`) com as seções, nesta ordem:

1. **Resumo executivo** (máx. 15 linhas): resultado, ordem das soluções por score, flags de veto, nível de confiança, principais bloqueios.
2. **Metodologia e premissas**: commit analisado (hash), data, comandos usados, limitações, o que não foi possível medir.
3. **Estrutura do repositório** (passo 0).
4. **Inventário do gerenciamento atual**: tabela `Capacidade | Existe? | Onde (arquivo:linha) | Como funciona | Observações` para cada capacidade do passo 1; diagrama simples (Mermaid) do fluxo atual enfileirar, agendar, executar, estado.
5. **Contratos externos e dados**: rotas, schemas, tabelas e estados.
6. **Funcionalidades a remover, preservar e reimplementar** (seção 7).
7. **Avaliação por solução (S1, S2, S3)**: para cada uma, o plano de mudança (M, C, D) e a tabela:

| Critério | Peso | Medida bruta | Comando/evidência (`arquivo:linha`) | Nota 1-5 | Nota ponderada | Observações |
|---|---|---|---|---|---|---|

   terminando com a linha **Score**.
8. **Comparativo**: tabela com C1 a C9, Score, flags de veto, condicionantes Dell, resultado da sensibilidade, confiança (alta/média/baixa) e por quê.
9. **Riscos**: tabela `Risco | Evidência | Probabilidade | Impacto | Solução afetada | Mitigação sugerida`.
10. **Perguntas em aberto** e **itens não medidos** (`[SEM-EVIDENCIA]`).
11. **Anexos**: listas M/C/D completas, `footprint.txt`, saídas dos comandos relevantes (truncadas com indicação).

## 10. Entrega em branch própria

```bash
git fetch origin
git switch -c <branch-de-saida> origin/<branch-base>
# criar apenas o documento de saída
git add docs/avaliacao-migracao-jobs.md
git commit -m "docs: avaliacao de complexidade de migracao do gerenciamento de jobs"
git push -u origin <branch-de-saida>
```

Regras finais: não faça push para a branch principal, não use force push, não altere outros arquivos e não faça merge. Ao terminar, informe o hash do commit e o caminho do documento.

## Anexo A. Script de fan-in (somente leitura)

Rode com a raiz do pacote importável (por exemplo, o pai da pasta `app/` ou `src/`) e o `footprint.txt` com caminhos relativos a essa raiz:
`python3 -I fanin.py <raiz> /tmp/footprint.txt`. Salve o script fora do repositório (por exemplo, em `/tmp/fanin.py`).

```python
#!/usr/bin/env python3
import ast, sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
fp = {l.strip().replace("\\", "/") for l in open(sys.argv[2], encoding="utf-8") if l.strip()}

def modname(p: Path) -> str:
    parts = list(p.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)

fp_mods = {modname(Path(p)): p for p in fp if p.endswith(".py")}
fanin = {m: set() for m in fp_mods}

for f in root.rglob("*.py"):
    rel = f.relative_to(root)
    rels = str(rel).replace("\\", "/")
    if rels in fp:
        continue
    try:
        tree = ast.parse(f.read_text(encoding="utf-8"))
    except Exception:
        continue
    pkg = modname(rel).split(".")
    if rel.name != "__init__.py":
        pkg = pkg[:-1]
    for n in ast.walk(tree):
        names = []
        if isinstance(n, ast.Import):
            names = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            base = n.module or ""
            if n.level:
                up = pkg[: max(len(pkg) - (n.level - 1), 0)]
                base = ".".join(up + ([base] if base else []))
            names = [base] + [base + "." + a.name for a in n.names]
        for nm in names:
            for m in fp_mods:
                if nm == m or nm.startswith(m + "."):
                    fanin[m].add(rels)

all_importers = set().union(*fanin.values()) if fanin else set()
print("modulos de F com importadores externos:", sum(1 for v in fanin.values() if v))
print("importadores externos distintos (fan-in total):", len(all_importers))
for m, v in sorted(fanin.items(), key=lambda kv: -len(kv[1])):
    print(len(v), m, sorted(v)[:5])
```
````


---

## 19. Dúvidas pendentes para a equipe Dell

Nota: [Pendências de Infraestrutura](../04-Infraestrutura-Dell/Pendencias-Infraestrutura.md). **Atualização (2026-11-17): nenhuma pergunta foi respondida por fonte interna da Dell; algumas receberam resposta *parcial* extraída do repositório do backend** (evidência do que o projeto usa hoje, citações não reverificadas): 1 parcial (base Python aprovada; imagens de Redis/RabbitMQ/PostgreSQL/Temporal não encontradas); 2 parcial (SQL Server, Vault, Artifactory, ingress); 3, 4, 5, 6 e 11 em aberto (sem referência no projeto); 7 parcial (admin do namespace; só 4 tipos de objeto no pipeline; CRD com bloqueio provável); 8 parcial (RFC com aprovação manual); 9 parcial (NetworkPolicy bloqueada; **StorageClass não confirmada**); 10 parcial (pod 1 CPU/4 Gi a 4 CPU/8 Gi); 12 parcial (SaaS novo: tratar como proibido). Perguntas gerais: rollout `Recreate`, 1 réplica, grace 60 s, sem PDB; sem Prometheus (Dynatrace); CronJob/StatefulSet/PVC não testados. A tabela abaixo mantém a coluna "pendente" original; consulte a nota para o detalhe. Preencher a coluna de resposta conforme chegarem (resposta, fonte, data). O que mais destrava a decisão: perguntas 3, 4, 5, 7, 8 e 12, mais a definição de "pause" pelo produto.

### 19.1 Itens da seção 6 das instruções

| # | Pergunta | Equipe | Prioridade | Resposta / fonte / data |
|---|---|---|---|---|
| 1 | Quais imagens Docker são aprovadas (Redis, RabbitMQ, PostgreSQL, Temporal, Airflow, Argo, imagem base Python)? Qual registry ou espelho e quais regras (digest, scan, non-root)? | Segurança / KOB | Alta | pendente |
| 2 | Quais serviços gerenciados existem hoje no catálogo do DDC? | DDC | Alta | pendente |
| 3 | Existe Redis gerenciado? Versão, licença (RSAL/SSPL/AGPL ou Valkey), HA, persistência (AOF/RDB), TLS, SLA? | DDC | Alta | pendente |
| 4 | Existe RabbitMQ gerenciado? Versão, filas quorum, HA, plugins (management, Prometheus), vhost por aplicação? | DDC | Alta | pendente |
| 5 | Existe PostgreSQL gerenciado? Versão, backup, quem administra, pode hospedar metadados de Temporal/Airflow/Prefect/Procrastinate? | DDC | Alta | pendente |
| 6 | Existe Temporal (ou Airflow, Argo, Control-M etc.) disponibilizado internamente? Existe plataforma corporativa de jobs que devamos usar? | DDC / Arquitetura | Alta | pendente |
| 7 | É permitido instalar essas ferramentas diretamente no KOB (autohospedadas pela equipe)? | KOB | Alta | pendente |
| 8 | Quais permissões e aprovações são necessárias (change, revisão de segurança, arquitetura, FinOps)? Prazo típico? | KOB / Segurança | Alta | pendente |
| 9 | Restrições de rede (NetworkPolicy, egress, portas), armazenamento (StorageClass, PVC, RWX), persistência e backup? | KOB | Alta | pendente |
| 10 | Existe custo (chargeback) por CPU, memória ou serviço gerenciado? Como estimar? | DDC / FinOps | Média | pendente |
| 11 | Há licenças comerciais necessárias (Tanzu RabbitMQ, Redis Enterprise, Astronomer, Temporal Cloud)? Existe contrato corporativo? | Jurídico / Compras | Média | pendente |
| 12 | AGPL/SSPL/RSAL/BUSL/LGPL são permitidas? SaaS externo (Temporal/Prefect Cloud) é proibido? Dados de clientes podem sair? | Segurança / Jurídico | Alta | pendente |

### 19.2 Perguntas gerais sobre o KOB

- Qual a distribuição e a versão do Kubernetes (`timeZone` do CronJob exige >= 1.27; Airflow chart 1.22.0 exige >= 1.30.13)? É de fato Tanzu? (não assumir)
- Quem tem cluster-admin? Equipes podem criar CRDs, ClusterRoles e operadores? Há admission controllers (OPA/Kyverno/PSA) que bloqueiem?
- Quotas de namespace, limites de pods, nós dedicados, PriorityClass?
- CronJob e Job (`batch/v1`) estão liberados? Há política contra pods run-to-completion? `ttlSecondsAfterFinished` e `suspend` disponíveis? Kueue pode ser instalado?
- Como funciona o rollout (`terminationGracePeriodSeconds`, PodDisruptionBudget) para workers de longa duração?
- Há Prometheus/Grafana, tracing e agregação de logs padrão? Como expor métricas de novos componentes?
- Ingress/SSO corporativo para expor UIs (Flower, Temporal UI, Argo UI)?
- O SQL Server é acessível a partir de pods novos (firewall, credenciais, secrets)? O DBA aceita novas tabelas de jobs e a carga de polling e heartbeats? Qual o nível de isolamento (`READ_COMMITTED_SNAPSHOT`)?

### 19.3 Por ferramenta

| Ferramenta | Perguntas específicas |
|---|---|
| Celery + RabbitMQ | Vhost/usuário dedicado? Quorum queues? Operador (CRDs) permitido? Management e métricas Prometheus? |
| Celery + Redis / RQ | Versão e licença do Redis? Valkey aceito? AOF e `noeviction`? Sentinel/Cluster? |
| Dramatiq / Taskiq | Mesmos de Redis/RabbitMQ; PyPI liberado no build? Mirror interno? |
| Temporal | PostgreSQL/MySQL e Elasticsearch/OpenSearch disponíveis? (SQL Server não é backend suportado) |
| Prefect | Prefect Cloud (SaaS) permitido? Senão, Postgres e Redis para o Server? |
| Airflow | PostgreSQL disponível? Helm chart oficial permitido? |
| K8s Jobs/CronJobs | RBAC para a API criar Jobs (ServiceAccount com `create/delete jobs`)? Kueue? |
| Argo Workflows | CRDs e instalação por namespace aceitos? Persistência em Postgres/MySQL? |
| Todas | Alguma ferramenta já tem aprovação prévia de outro time (reuso)? |

### 19.4 Perguntas para produto e para o código (não são da Dell)

1. **Pause (decidido: job em execução e agendamento; dias perdidos descartados; job pausado libera o slot; um comando pausa job e agendamento; subquestões em aberto)**: como tratar `POST /schedule/run` e qual o contrato da API do comando (alvo: a análise agendada)? (Pausar o agendamento sem job em curso foi decidido: possível.) Reinício durante a pausa? Valor de T (alerta de espera) e passo do aging? (A política de ordem ao retomar foi decidida: prioridade do agendado e aging configurável.) Ver [Decisão sobre a definição de pause](../06-Decision/Decisao-Definicao-de-Pause.md).
2. Tipos de job, duração, volume, picos, SLA da análise de fim do dia e divisibilidade em etapas (define se `acks_late` basta ou se precisa de checkpoints).
3. Cancelar em execução precisa ser imediato ou o cancelamento cooperativo é aceitável?
4. **Pause (reforço, 2026-11-17)**: o código mostra que a pausa de **execução em curso já existe**; confirmar que deve ser **preservada** e se pausa de fila/agendamento também é desejada.
5. O Whisper local (`stt_fallback`) continua? O limite de 45 RPM é do provedor, do gateway ou autoimposto? Há limite de tokens/min?
6. O DBA aceita colunas novas, índice dedicado, polling e, se necessário, RCSI ligado (hoje desligado) no banco de jobs? Existe StorageClass e permissão para StatefulSet/CronJob no namespace (`kubectl get storageclass`, `kubectl auth can-i`)?
7. Escopo: topic runs, `topic-index`, mix de áudio e loop de data tables entram na migração?

### 19.5 Como obter as respostas

1. Autenticar o MCP do Atlassian (login interativo do usuário) e buscar no Confluence por KOB, DDC, "service catalog", RabbitMQ, Redis, Temporal.
2. Opcional, só com autorização do usuário: abrir o catálogo DDC no Chrome com a sessão Dell.
3. Abrir chamado nos canais das equipes KOB, DDC e Segurança com a lista acima.

---

## 20. Referências e links

Todas as URLs abaixo constam nas notas do Vault (lidas ou consultadas pelos agentes), exceto onde indicado; **nenhuma foi inventada**. Data de acesso: **2026-11-17** (padrão do Vault; a data de publicação ou atualização só é informada quando conhecida, caso contrário "n/d"). Tipo: **Oficial** (documentação/repositório oficial), **Benchmark indep.**, **Comunidade**, **Vendor** (blog ou preço do fabricante), **Pública Dell**. Detalhe por afirmação: notas do Vault e [Validação Cruzada](../00-Home/Validacao-Cruzada.md).

### 20.1 Task queues

| Fonte (organização) | URL | Tipo | Sustenta |
|---|---|---|---|
| Celery: tasks (Celery) | https://docs.celeryq.dev/en/stable/userguide/tasks.html | Oficial | acks_late, retry/backoff, `rate_limit` por worker, `PENDING` ambíguo |
| Celery: workers | https://docs.celeryq.dev/en/stable/userguide/workers.html | Oficial | revoke/terminate, `cancel_consumer`, shutdown, `--concurrency=auto` |
| Celery: configuration | https://docs.celeryq.dev/en/stable/userguide/configuration.html | Oficial | `task_reject_on_worker_lost`, `task_retry_on_worker_lost`, delivery limit |
| Celery: periodic-tasks | https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html | Oficial | Beat único, last-run perdido |
| Celery: routing e optimizing | https://docs.celeryq.dev/en/stable/userguide/routing.html ; https://docs.celeryq.dev/en/stable/userguide/optimizing.html | Oficial | prioridade, prefetch, `acks_late` |
| Celery: broker RabbitMQ / Redis | https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/rabbitmq.html ; https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html | Oficial | quorum queues, visibility timeout 1 h |
| Celery: monitoring; Flower | https://docs.celeryq.dev/en/stable/userguide/monitoring.html ; https://flower.readthedocs.io/en/latest/ | Oficial | eventos, Flower, Prometheus |
| OpenTelemetry Celery | https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/celery/celery.html | Oficial | tracing |
| FastAPI: background tasks | https://fastapi.tiangolo.com/tutorial/background-tasks/ | Oficial | Celery como opção para tarefas pesadas |
| RedBeat | https://github.com/sibson/redbeat | Oficial | Beat com lock no Redis |
| Celery (PyPI/GitHub) | https://pypi.org/pypi/celery/json ; https://api.github.com/repos/celery/celery | Oficial | versão 5.7.0, BSD-3, estrelas |
| Dramatiq | https://dramatiq.io/guide.html ; https://dramatiq.io/cookbook.html ; https://dramatiq.io/motivation.html ; https://github.com/Bogdanp/dramatiq ; https://pypi.org/pypi/dramatiq/json | Oficial | ack, retry, DLQ, LGPL |
| dramatiq-abort | https://github.com/Flared/dramatiq-abort | Comunidade/terceiros | cancelamento |
| RQ | https://python-rq.org/docs/ ; https://python-rq.org/docs/workers/ ; https://python-rq.org/docs/exceptions/ ; https://github.com/rq/rq ; https://pypi.org/pypi/rq/json | Oficial | registries, abandoned jobs, BSD-2-Clause |
| Taskiq | https://taskiq-python.github.io/ ; https://github.com/taskiq-python/taskiq ; https://github.com/taskiq-python/taskiq-aio-pika ; https://github.com/taskiq-python/taskiq-redis ; https://pypi.org/project/taskiq-cancellation/ | Oficial / terceiros | acks, scheduler único, cancelamento |
| Procrastinate | https://procrastinate.readthedocs.io/en/stable/ ; https://github.com/procrastinate-org/procrastinate | Oficial | PostgreSQL, cron, abort, stalled jobs |
| Huey | https://huey.readthedocs.io/en/latest/ ; https://huey.readthedocs.io/en/latest/consumer.html | Oficial | at-most-once explícito |
| APScheduler | https://apscheduler.readthedocs.io/en/3.x/userguide.html ; https://github.com/agronholm/apscheduler | Oficial | job stores, 4.x alfa |
| SAQ | https://github.com/tobymao/saq | Oficial | UI, status, Postgres |
| BullMQ (consulta rápida) | https://docs.bullmq.io/ | Oficial | backend, SDKs, licença MIT, features, at-least-once (ver 6.8) |

### 20.2 Brokers e bancos

| Fonte | URL | Tipo | Sustenta |
|---|---|---|---|
| RabbitMQ: quorum queues | https://www.rabbitmq.com/docs/quorum-queues | Oficial | delivery limit 20, prioridade 4.3+, WAL |
| RabbitMQ: confirms, consumers, priority | https://www.rabbitmq.com/docs/confirms ; https://www.rabbitmq.com/docs/consumers ; https://www.rabbitmq.com/docs/priority | Oficial | acks, `consumer_timeout`, prioridade |
| RabbitMQ: licenciamento; Cluster Operator | https://www.rabbitmq.com/licensing ; https://github.com/rabbitmq/cluster-operator | Oficial | MPL 2.0, edição comercial, CRDs |
| Redis: persistência; licenças | https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/ ; https://redis.io/legal/licenses/ | Oficial | RDB/AOF; BSD/RSAL/SSPL/AGPL |
| Redis: retorno ao open source | https://www.theregister.com/2025/05/01/redis_returns_to_open_source/ | Imprensa | AGPLv3 no Redis 8 (2025-05-01) |
| Microsoft: table hints T-SQL | https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table | Oficial | `READPAST`, `UPDLOCK` |

### 20.3 Orquestradores e Kubernetes

| Fonte | URL | Tipo | Sustenta |
|---|---|---|---|
| Temporal | https://docs.temporal.io/ ; https://docs.temporal.io/temporal-service/persistence ; https://docs.temporal.io/evaluate/development-production-features/schedules ; https://docs.temporal.io/encyclopedia/workflow/workflow-pause ; https://docs.temporal.io/develop/python/workflows/cancellation ; https://docs.temporal.io/encyclopedia/detecting-activity-failures ; https://docs.temporal.io/activity-definition ; https://docs.temporal.io/encyclopedia/retry-policies ; https://docs.temporal.io/self-hosted-guide/defaults ; https://docs.temporal.io/self-hosted-guide/deployment ; https://github.com/temporalio/temporal | Oficial | persistência, schedules, pausa, cancelamento, garantias, limites |
| Temporal SDK Python (código) | https://raw.githubusercontent.com/temporalio/sdk-python/main/temporalio/worker/_worker.py | Oficial | parâmetros de concorrência |
| Prefect | https://www.prefect.io/docs/v3/concepts/work-pools ; https://www.prefect.io/docs/v3/advanced/cancel-workflows ; https://www.prefect.io/docs/v3/concepts/schedules ; https://www.prefect.io/docs/v3/advanced/detect-zombie-flows ; https://github.com/PrefectHQ/prefect | Oficial | work pools, cancelamento, zombies |
| Airflow | https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/scheduler.html ; https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/pools.html ; https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html ; https://airflow.apache.org/docs/apache-airflow/stable/howto/set-up-database.html ; https://github.com/apache/airflow | Oficial | HA, pools, zombies, bancos suportados |
| Kubernetes Job e CronJob | https://kubernetes.io/docs/concepts/workloads/controllers/job/ ; https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/ ; https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/job.md ; https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/workloads/controllers/cron-jobs.md | Oficial | `backoffLimit`, `timeZone`, at-least-once |
| Kueue | https://kueue.sigs.k8s.io/docs/overview/ ; https://github.com/kubernetes-sigs/kueue | Oficial | filas, quotas, prioridade, Apache-2.0 |
| Argo Workflows | https://argo-workflows.readthedocs.io/en/latest/cron-workflows/ ; https://argo-workflows.readthedocs.io/en/latest/synchronization/ ; https://argo-workflows.readthedocs.io/en/latest/retries/ ; https://argo-workflows.readthedocs.io/en/latest/workflow-archive/ ; https://argo-workflows.readthedocs.io/en/latest/scaling/ ; https://argo-workflows.readthedocs.io/en/latest/installation/ ; https://github.com/argoproj/argo-workflows | Oficial | CronWorkflow, semáforos, retry, CRDs |
| Hatchet | https://docs.hatchet.run/home/cron-runs ; https://docs.hatchet.run/home/priority ; https://docs.hatchet.run/home/concurrency ; https://docs.hatchet.run/v1/pausing-workflows ; https://docs.hatchet.run/v1/timeouts ; https://docs.hatchet.run/self-hosting ; https://github.com/hatchet-dev/hatchet | Oficial | cron UTC, prioridade, pausa, timeouts |
| Restate | https://docs.restate.dev/ ; https://docs.restate.dev/services/invocation/managing-invocations ; https://docs.restate.dev/guides/cron ; https://raw.githubusercontent.com/restatedev/restate/main/LICENSE | Oficial | cancel/kill/pause, sem cron nativo, BUSL 1.1 |

### 20.4 Benchmarks, preços e fontes públicas sobre a Dell

| Fonte | URL | Tipo | Sustenta |
|---|---|---|---|
| python_queue_benchmark (Steven Yue) | https://github.com/steventen/python_queue_benchmark ; https://stevenyue.com/blogs/exploring-python-task-queue-libraries-with-load-test | Benchmark indep. (informal) | 20.000 no-ops, 10 workers |
| Temporal: latência Cloud vs self-hosted (2024-05-22) | https://temporal.io/blog/benchmarking-latency-temporal-cloud-vs-self-hosted-temporal | Vendor | latência de workflow |
| Windmill: comparação de orquestradores | https://www.windmill.dev/docs/misc/benchmarks/competitors/results/conclusion | Vendor concorrente | indício qualitativo, sem números |
| Judoscale | https://judoscale.com/blog/choose-python-task-queue | Comunidade (secundário) | resumo do teste de Steven Yue |
| Fórum Temporal: throughput | https://community.temporal.io/t/temporal-throughput/2263 | Comunidade (não aberto; só snippet) | relatos anedóticos |
| Preços Temporal / Prefect / Hatchet | https://temporal.io/pricing ; https://docs.temporal.io/cloud/pricing ; https://www.prefect.io/pricing ; https://hatchet.run/pricing | Vendor | preços públicos de cloud (não reverificados) |
| Blog Dell Digital: "Dell Digital Transforms and Protects the Developer Experience" (2023-01-10) | https://www.dell.com/en-us/blog/dell-digital-transforms-and-protects-the-developer-experience/ | Pública Dell (marketing) | TI interna escolheu VMware Tanzu Kubernetes; não prova KOB nem catálogo DDC |
| Airflow Helm chart | https://airflow.apache.org/docs/helm-chart/stable/index.html | Oficial | K8s >= 1.30.13 |

Fontes de blog citadas só em [Benchmarks](../05-Reliability-Performance/Benchmarks.md) e **não verificadas** (HTTP 403 ou sem metodologia): bswen, index.dev, dasroot.net, markaicode. A única citação de "Dell Digital Cloud" como catálogo self-service veio de snippet de busca e foi **descartada** por não ser verificável. **Nenhuma fonte interna da Dell (Confluence, DDC, KOB) foi consultada.**

### 20.5b Fontes das notas novas (rodada 2) e dados internos

URLs citadas nas notas novas do Vault (lidas pelos agentes que as escreveram, acesso 2026-11-17; **não reverificadas por este agente**): Celery [tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html), [workers](https://docs.celeryq.dev/en/stable/userguide/workers.html), [optimizing](https://docs.celeryq.dev/en/stable/userguide/optimizing.html), [contrib.abortable](https://docs.celeryq.dev/en/stable/reference/celery.contrib.abortable.html); Temporal [Python SDK Worker](https://python.temporal.io/temporalio.worker.Worker.html), [pause de Activity](https://docs.temporal.io/activity-operations/pause), [cancelamento e término](https://docs.temporal.io/encyclopedia/workflow/cancellation-and-termination); Hatchet [rate limits](https://docs.hatchet.run/home/rate-limits), [cancelamento](https://docs.hatchet.run/home/cancellation); Procrastinate [cancelamento](https://procrastinate.readthedocs.io/en/stable/howto/advanced/cancellation.html); Dramatiq [cookbook](https://dramatiq.io/cookbook.html); Argo [synchronization](https://argo-workflows.readthedocs.io/en/latest/synchronization/), [terminate](https://argo-workflows.readthedocs.io/en/latest/cli/argo_terminate/); Kueue [overview](https://kueue.sigs.k8s.io/docs/overview/); KEDA [RabbitMQ](https://keda.sh/docs/2.16/scalers/rabbitmq-queue/), [Redis Lists](https://keda.sh/docs/2.16/scalers/redis-lists/), [MSSQL](https://keda.sh/docs/2.16/scalers/mssql/); Microsoft [table hints](https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table), [OUTPUT](https://learn.microsoft.com/en-us/sql/t-sql/queries/output-clause-transact-sql), [Service Broker](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/sql-server-service-broker); Kubernetes [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/), [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/). Correções da validação cruzada da rodada 2 prevalecem sobre os resumos da seção 11.3 (por exemplo: `worker_process_init` só em prefork/solo; KEDA RabbitMQ tem cinco modos; Request Cancel x Pause no Temporal não verificado; Activity Pause confirmado no SDK Python 1.12+, mas a flag do servidor self-hosted é inconclusiva; `UPDLOCK` + `READPAST` sob RCSI exige teste em SQL Server real; `preStop`/grace inconclusivo). Dado interno: [Avaliação de migração de jobs](AVALIACAO_MIGRACAO_JOBS.md) e [Pendências de Infraestrutura](../04-Infraestrutura-Dell/Pendencias-Infraestrutura.md) (do repositório do backend; citações não reverificadas).

Notas novas: [Opção S0](../06-Decision/Opcao-Endurecer-Codigo-Atual.md) · [Limite Global de Taxa do LLM](../05-Reliability-Performance/Limite-Global-de-Taxa-LLM.md) · [Cancelamento e Pausa Cooperativos](../05-Reliability-Performance/Cancelamento-e-Pausa-Cooperativos.md) · [Workers com Modelos Locais](../05-Reliability-Performance/Workers-com-Modelos-Locais.md).

### 20.5 Notas complementares do Vault

[Problema Atual](../01-Contexto/Problema-Atual.md) · [Requisitos Funcionais](../01-Contexto/Requisitos-Funcionais.md) · [Requisitos Não Funcionais](../01-Contexto/Requisitos-Nao-Funcionais.md) · [Arquitetura Atual](../01-Contexto/Arquitetura-Atual-CX-Expert.md) · [Comparativo Task Queues](../02-Task-Queues/Comparativo-Task-Queues.md) · [Comparativo Orchestrators](../03-Workflow-Orchestration/Comparativo-Orchestrators.md) · [Garantias de Execução](../05-Reliability-Performance/Garantias-de-Execucao.md) · [Idempotência](../05-Reliability-Performance/Idempotencia.md) · [Retry e Backoff](../05-Reliability-Performance/Retry-e-Backoff.md) · [Recuperação de Falhas](../05-Reliability-Performance/Recuperacao-de-Falhas.md) · [Métricas](../05-Reliability-Performance/Metricas.md) · [Benchmarks](../05-Reliability-Performance/Benchmarks.md) · [Cenários de Falha](../05-Reliability-Performance/Cenarios-de-Falha.md) · [Plano de Benchmark](../05-Reliability-Performance/Plano-de-Benchmark.md) · [Matriz Comparativa](../06-Decision/Matriz-Comparativa.md) · [Matriz Ponderada](../06-Decision/Matriz-Ponderada.md) · [Shortlist](../06-Decision/Shortlist.md) · [Recomendação Arquitetural](../06-Decision/Recomendacao-Arquitetural.md) · [Arquitetura Proposta](../06-Decision/Arquitetura-Proposta.md) · [Plano de Migração](../07-Migracao/Plano-de-Migracao.md) · [Impactos no Backend](../07-Migracao/Impactos-no-Backend.md) · [Riscos](../07-Migracao/Riscos.md) · [Avaliação Devin](../07-Migracao/Avaliacao-Devin.md) · [Validação Cruzada](../00-Home/Validacao-Cruzada.md) · [Prompt do Devin](PROMPT_DEVIN.md).
