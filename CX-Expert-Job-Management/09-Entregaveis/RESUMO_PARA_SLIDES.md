---
title: Resumo para Slides
type: deliverable
category: reference
status: partial
research_date: 2026-11-25
tags:
  - cx-expert
  - job-management
  - slides
  - resumo
sources:
  - "[[Recomendacao-Arquitetural]]"
  - "[[Shortlist]]"
  - "[[Matriz-Ponderada]]"
  - "[[Comparativo-Task-Queues]]"
  - "[[Comparativo-Orchestrators]]"
  - "[[AVALIACAO_MIGRACAO_JOBS]]"
---

# CX Expert: gerenciamento de jobs e agendamento (resumo para slides)

Cada seção `##` abaixo é um slide (ou dois). Fontes e detalhes: [[Home]], [[Recomendacao-Arquitetural]], [[Shortlist]], [[Matriz-Ponderada]].

> [!warning] Escopo e limites
> - As notas (1 a 5) e os totais da matriz são **julgamento da pesquisa**, não medição. Diferença menor que ~0,3 é empate técnico.
> - Não houve PoC nem benchmark próprio. A análise do código do CX Expert foi feita por leitura (confiança média-baixa).
> - **Validação no ambiente Dell** (KOB, DDC, imagens aprovadas, licenças, serviços gerenciados) **não faz parte deste resumo**: está em [[#13. Próximos trabalhos]].

---

## 1. O problema

O backend do CX Expert (FastAPI + SQL Server, hospedado em Kubernetes) executa **fila, scheduler e controle de concorrência dentro do próprio processo da API**.

O que se queria: tirar isso da API e adotar uma ferramenta ou arquitetura que cuide de enfileiramento, agendamento, concorrência, retry, timeout, cancelamento e estado dos jobs, deixando a API só como interface de controle.

**O que a análise do código real mostrou (corrige o briefing):**

| Suposição do briefing | O que o código mostra |
|---|---|
| Jobs se perdem no restart | **Não**: o estado já fica no SQL Server (`owner_id`, `heartbeat_at`), há recuperação no startup e retomada por checkpoint |
| Agendamento pode duplicar | **Já mitigado**: trava por índice único |
| (lacuna real) Escala | Forçado a **1 réplica** |
| (lacuna real) Pause/cancel | Só funcionam na **instância dona** do job |
| (lacuna real) Timeout e prioridade | **Não existem** |
| (lacuna real) Limite de chamadas ao LLM | Controlado **por processo**, não global |

Conclusão: o problema é menos "perde job" e mais **"não escala nem se controla a partir de qualquer réplica"**.

---

## 2. O que a solução precisa fazer

**Requisitos funcionais** ([[Requisitos-Funcionais]]):
- Fila com prioridade e limite de concorrência global e por tipo; múltiplos workers e réplicas.
- Agendamento sob demanda, cron, data/hora específica, timezone, sem execução duplicada.
- Ciclo de vida: pause/resume, cancelar (pendente e em execução), excluir, consultar e alterar estado, tolerar worker interrompido.
- API FastAPI separada dos workers, status e progresso para o frontend, integração com SQL Server.

**Pause, como decidido** ([[Decisao-Definicao-de-Pause]]):
- Um comando pausa o job em execução **e** o agendamento (quando o job é o agendado do fim do dia).
- Dias perdidos na pausa são descartados; job pausado libera o slot.
- Ao retomar: mantém o horário original na fila, o agendado tem prioridade sobre o manual, com aging configurável e sem preempção.

---

## 3. Como a pesquisa foi feita

- **Quantidade analisada:** 15 ferramentas, mais 3 componentes de apoio e 2 desenhos próprios.
  - **8 filas e agendadores Python**: Celery (com variantes RabbitMQ e Redis), Dramatiq, RQ, Taskiq, Procrastinate, Huey, SAQ, APScheduler.
  - **7 orquestradores**: Temporal, Prefect, Airflow, Argo Workflows, Hatchet, Restate, Kubernetes Jobs/CronJobs (com Kueue).
  - Apoio: Flower, RedBeat, Kueue (ARQ foi vista de passagem).
  - **2 desenhos próprios**: fila sobre SQL Server + CronJob, e S0 (endurecer o código atual).
  - **12 alternativas** pontuadas na matriz ponderada, em 2 cenários (A: poucos componentes; B: liberdade de instalar) e 9 variantes de pesos.
- **Evidência:** documentação oficial, PyPI e GitHub, verificados em 2026-11-17. Cada afirmação tem rótulo de evidência (`OFICIAL`, `INFERENCIA`, etc.).
- **Etapas:** pesquisa pública → validação cruzada → análise do código real → decisões de produto (pause) → recomendação condicional.

---

## 4. Achado central

1. **Nenhuma ferramenta atende sozinha a todos os requisitos.**
2. **Nenhuma suporta o SQL Server como backend de jobs** (Temporal, Hatchet e Procrastinate pedem PostgreSQL ou MySQL; Celery e Dramatiq pedem broker).
3. Limite **por tipo**, **pause de fila** e **catálogo com status e progresso** exigem uma **tabela de jobs própria** em quase qualquer opção.
4. Logo, a arquitetura-base é **"catalog-first"**: o SQL Server é a fonte da verdade do ciclo de vida do job e o executor (fila, broker, orquestrador) é **substituível** atrás de uma interface `JobQueue.claim/ack/nack`. Ver [[Arquitetura-Proposta]].

```mermaid
flowchart LR
    API["API FastAPI<br/>(controle)"] --> CAT[("Catálogo de jobs<br/>SQL Server<br/>fonte da verdade")]
    CRON["Agendador<br/>(CronJob / Beat)"] --> CAT
    CAT --> EXE["Executor substituível<br/>S0 / Celery / Temporal / ..."]
    EXE --> W["Workers<br/>(fora da API)"]
    W --> CAT
```

---

## 5. Panorama: filas e agendadores Python (8)

| Ferramenta | Backend | Pros | Contras |
|---|---|---|---|
| **Celery** (+RabbitMQ / +Redis) | RabbitMQ ou Redis | Mais maduro (~29 mil estrelas, BSD-3); retry, time limit, prioridade, Flower/Prometheus; migração incremental | Padrão é at-most-once (precisa `acks_late`); sem limite por tipo nem pause nativos; cancelar em execução é bruto; 4-5 componentes |
| **Dramatiq** | RabbitMQ, Redis | API simples, boa confiabilidade com RabbitMQ | LGPL-3.0 (parecer jurídico); cron, cancelamento e UI dependem de terceiros |
| **RQ** | Redis | Muito simples | Job abandonado vai para Failed, sem reexecução; poucos recursos de agendamento |
| **Taskiq** | RabbitMQ, Redis, NATS, SQS, Kafka | Async nativo, muitos brokers | 0.x, cancelamento por pacote de terceiros, comunidade pequena (~2,4 mil) |
| **Procrastinate** | PostgreSQL | Cron sem duplicar (garantido pelo banco), locks, cancelamento cooperativo, retry exponencial, estado em SQL, MIT | Exige PostgreSQL; sem pause, sem timeout, sem UI; comunidade pequena (~1,5 mil) |
| **Huey** | Redis, PG, SQLite | Leve | Não cancela execução; recursos limitados para este caso |
| **SAQ** | Redis, PG | Async, abort | 0.x, ~900 estrelas |
| **APScheduler** | Memória / SQL | Bom só para agendar; pausa de agendamento | Não é fila nem executor distribuído; 4.x ainda alpha |

---

## 6. Panorama: orquestradores e outros (7)

| Ferramenta | Pros | Contras |
|---|---|---|
| **Temporal** (MIT, v1.32) | Execução durável, schedules com timezone e overlap policy, cancel gracioso, Workflow Pause (1.30+), progresso por Query, UI | **Não suporta SQL Server**; 4 serviços + banco novo; curva (workflows determinísticos); pause recente |
| **Hatchet** (MIT, 0.x) | Só Postgres; concorrência por chave (CEL), cron, UI, Prometheus, retries | Versão 0.x, comunidade pequena; cron só em UTC; pause e timeouts não verificados |
| **Prefect** | Python nativo, UI, retries | Server + Postgres; cancelamento depende do worker; foco em pipelines de dados |
| **Airflow** | Muito difundido (~47 mil estrelas) | Pesado, foco em pipelines batch; suporte a SQL Server removido na 2.9 |
| **Argo Workflows** | Nativo de K8s, limites bons | Exige CRDs, um pod por job, integração por REST/YAML, sem progresso |
| **Restate** | Execução durável moderna | Licença **BUSL 1.1**, comunidade pequena, concorrência não verificada |
| **K8s Jobs/CronJobs (+Kueue)** | Sem componente novo, CronJob com `timeZone` | Sem fila, prioridade ou limite global sem Kueue; sem API de negócio |

---

## 7. Como foi a comparação

- 9 critérios ponderados: viabilidade, requisitos críticos, confiabilidade, simplicidade operacional, encaixe com SQL Server, migração/FastAPI, observabilidade, maturidade, custo/licença.
- **Cenário A**: poucos componentes novos (peso alto em viabilidade e simplicidade).
- **Cenário B**: liberdade de instalar (peso alto em requisitos e confiabilidade).
- Pontuação 1 a 5, análise de sensibilidade com 9 variantes de pesos.

Leitura geral:
- Em A ganha quem **não adiciona infraestrutura** (S0 e fila própria).
- Em B há **empate técnico de três vias**: S0, Temporal e Celery + RabbitMQ.
- O Temporal só lidera se o peso de complexidade operacional for baixo.

---

## 8. Top 5 combinações

Notas da rodada 2 (após o código real), cenário A / B. Notas são julgamento.

| # | Combinação | Nota A / B | Papel |
|---|---|---|---|
| 1 | **S0: endurecer o código atual + catálogo SQL Server** | 3,91 / 3,57 | **Fase 1 recomendada** |
| 2 | **Celery + RabbitMQ + catálogo SQL Server** (variante: Redis, 3,20 / 3,40) | 3,27 / 3,54 | Evolução S1, se escalar workers virar necessidade |
| 3 | **Temporal self-hosted** | 2,82 / 3,56 | Evolução S3, se workflows longos e pause nativo forem centrais |
| 4 | **Hatchet** | 3,10 / 3,40 | Alternativa leve ao Temporal (risco 0.x) |
| 5 | **Procrastinate (PostgreSQL) + outbox** | 2,94 / 3,20 | Plano B se só houver PostgreSQL |

A "fila própria sobre SQL Server + CronJob" (3,83 / 3,49) é a mesma família do S0 (o S0 é o caminho incremental dela) e fica fora da lista por isso.

---

## 9. Top 1: S0, endurecer o código atual

**Como funciona**
- O runner continua em Python, mas sai do processo da API para um **Deployment de workers** separado.
- Uma interface `JobQueue.claim/ack/nack` isola o executor.
- O **claim** é feito no SQL Server com `UPDLOCK, READPAST` e `OUTPUT` (cada worker pega o próximo job sem bloquear os outros), com **lease** e **heartbeat**.
- O agendamento vira **CronJob do K8s** (`concurrencyPolicy: Forbid`, `timeZone`) que só insere o disparo na tabela, com chave única (ex.: `eod:{data}`).
- Cancelamento e pause por **flag no catálogo**, verificada pelo job em pontos de checagem (cooperativo).

**Como atende aos requisitos**

| Requisito | Como |
|---|---|
| Várias réplicas | Claim atômico com lease no SQL Server |
| Sem duplicidade no agendamento | CronJob `Forbid` + índice único de disparo |
| Pause, cancel, excluir | Flags e estado na tabela, acessíveis de qualquer réplica |
| Prioridade e aging | `ORDER BY priority, created_at` e regra de aging na consulta do claim |
| Limite global e por tipo | Contagem sob lock na tabela |
| Limite do LLM global | Contador compartilhado ([[Limite-Global-de-Taxa-LLM]]) |
| Timeout | Prazo no catálogo + reaper |

**Pros:** nenhum serviço novo, aproveita o que o código já tem (persistência, heartbeat, recovery), menor risco de migração.
**Contras:** continua sendo código de infraestrutura próprio a manter; polling extra no SQL Server; baixa maturidade comparada a um produto.
Detalhes: [[Opcao-Endurecer-Codigo-Atual]].

---

## 10. Top 2 e 3: Celery + RabbitMQ e Temporal

**Celery + RabbitMQ + catálogo**
- *Como funciona:* a API grava o job no catálogo; um dispatcher publica no RabbitMQ (quorum queues) respeitando limites e prioridade; workers Celery com `acks_late` e `reject_on_worker_lost` executam; um reconciliador reenfileira jobs `queued` sem lease; cron por CronJob ou Beat único.
- *Atende:* fila, retry com backoff, time limit, prioridade, múltiplos workers, Flower e métricas. Limite por tipo, pause de fila e status vêm do catálogo. Cancelar em execução via flag cooperativa (`revoke(terminate)` só como último recurso).
- *Pros:* maduro, muita gente conhece, migração incremental, broker substituível.
- *Contras:* 4-5 componentes, at-least-once (exige idempotência), código de catálogo e dispatcher próprio.

**Temporal self-hosted**
- *Como funciona:* cada análise é um workflow durável; o histórico de eventos permite retomar do ponto de falha; Schedules fazem o cron com timezone e política de overlap; Activities executam o trabalho com heartbeat.
- *Atende:* retry e timeouts nativos, cancelamento gracioso, **Workflow Pause**, progresso por Query, UI, cron sem duplicar.
- *Pros:* cobertura nativa mais completa (3,56 em B), ótimo para análises multi-etapa longas.
- *Contras:* banco novo (PostgreSQL ou MySQL), 4 serviços, paradigma novo (determinismo, versionamento), pode ser excessivo para "fila com limites e cron".

---

## 11. Top 4 e 5: Hatchet e Procrastinate

**Hatchet (Postgres)**
- *Como funciona:* engine própria sobre Postgres; workers Python registram tarefas; concorrência por chave com `max_runs`; cron e retries nativos; dashboard e Prometheus.
- *Atende:* limite por tipo, cron, retry, cancelamento cooperativo, observabilidade.
- *Pros:* mais leve que o Temporal; rate limit global nativo.
- *Contras:* 0.x (API pode mudar), cron só UTC, pause e timeouts não verificados.

**Procrastinate (PostgreSQL) + outbox**
- *Como funciona:* jobs ficam em tabelas do PostgreSQL; workers fazem claim com locks; cron garantido pelo banco; um outbox espelha o estado para o SQL Server que o frontend lê.
- *Atende:* prioridade, cron com timezone, retry, cancelamento cooperativo, locks por tipo.
- *Pros:* sem broker, simples, MIT.
- *Contras:* segundo banco sem transação com o SQL Server, sem pause nem timeout nativos, sem UI.

---

## 12. Recomendação

Caminho **faseado**, condicional:

1. **Fase 1 (S0):** extrair o runner para workers fora da API, atrás de `JobQueue`, com claim por lease no SQL Server, CronJob para o agendamento, pause/cancel por flag, timeout, prioridade com aging e limite de LLM global.
2. **Gatilhos para evoluir:**
   - Precisar de muitos workers ou throughput alto, ou o código de fila virar custo de manutenção: **S1 (Celery + RabbitMQ)**.
   - Surgir análise multi-etapa longa que precise retomar do ponto de falha ou pause de execução nativo: **S3 (Temporal)**, com Hatchet como alternativa mais leve.
3. **Plano B:** só PostgreSQL disponível → Procrastinate; só Redis → Celery + Redis.

Por que não começar direto por Celery ou Temporal: o código atual já resolve persistência e recuperação, então o ganho de trocar de ferramenta é menor do que o custo de operar um serviço novo; e a interface `JobQueue` mantém a troca **reversível**.

---

## 13. Próximos trabalhos

- **Validação no ambiente Dell** (12 perguntas em [[Pendencias-Infraestrutura]]): KOB, DDC, imagens aprovadas, licenças, RabbitMQ/Redis/PostgreSQL gerenciados, CRDs e CronJob com `timeZone`.
- **PoCs de falha** ([[Plano-de-Benchmark]]): matar pod durante a análise, rollout, cron com 3 réplicas, dois workers no mesmo job, cancelar execução, ordem ao retomar.
- **Teste de concorrência do claim** em SQL Server real (`UPDLOCK, READPAST` com RCSI).
- **Reverificar o código:** citações de arquivo e linha, cobertura de testes sobre o código de jobs.
- **Medir:** volume e duração reais dos jobs; obter o SLA da análise de fim do dia.
- **Definir:** limite de alerta T, passo do aging, tratamento de `POST /schedule/run` e contrato da API do comando de pause.
- **Itens não verificados:** Hatchet (pause e timeouts), Restate (concorrência), Airflow com SQL Server; BullMQ não avaliado.
