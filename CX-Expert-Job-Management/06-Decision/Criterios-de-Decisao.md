---
title: Critérios de Decisão
type: decision
category: decision
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - decisao
  - criterios
  - pesos
sources:
  - https://kubernetes.io/docs/concepts/workloads/controllers/job/
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
  - https://docs.temporal.io/temporal-service/persistence
  - https://docs.celeryq.dev/en/stable/userguide/workers.html
  - https://docs.hatchet.run/home/cron-runs
  - https://pypi.org/pypi/celery/json
---

# Critérios de Decisão

Parte de [[Home]]. Usados em [[Matriz-Ponderada]]; resultado em [[Shortlist]] e [[Recomendacao-Arquitetural]]. Insumos: [[Requisitos-Funcionais]], [[Requisitos-Nao-Funcionais]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]], [[Servicos-Gerenciados]], [[Pendencias-Infraestrutura]], [[Garantias-de-Execucao]], [[Idempotencia]].

> [!warning] Premissa central: a Dell NÃO está confirmada
> Nenhuma informação interna (KOB, DDC, Confluence, imagens aprovadas, serviços gerenciados) foi acessada por qualquer agente ([[KOB]], [[DDC]]). Redis, RabbitMQ, PostgreSQL, CRDs e operadores estão todos como `[DELL-NAO-CONFIRMADO]` / "Não confirmada / pendente de validação interna". Esse desconhecimento é tratado aqui como **risco explícito**, e por isso a decisão é feita em **dois cenários**.

> [!danger] Restrição central: SQL Server
> Nenhuma candidata usa SQL Server como backend oficialmente suportado de fila ou de estado:
> - Temporal: persistência = Cassandra, PostgreSQL, MySQL (SQLite só dev). `[OFICIAL]` re-verificado em https://docs.temporal.io/temporal-service/persistence (2026-11-17): SQL Server não listado.
> - Airflow: MSSQL removido no 2.9.0 `[OFICIAL, via [[Servicos-Gerenciados]], não re-verificado]`.
> - Hatchet, Prefect, Procrastinate: PostgreSQL. Argo (archive opcional): Postgres/MySQL. Celery/Dramatiq/RQ: brokers RabbitMQ/Redis.
> - Celery: `db+mssql://` como result backend é `[HIPOTESE]` (a doc só lista sqlite/mysql/postgresql/oracle); não há broker SQL Server `[OFICIAL, [[Celery]]]`.
>
> Consequência: o SQL Server do CX Expert só pode ser **catálogo de jobs/estado de negócio escrito pela aplicação**. Qualquer ferramenta, exceto K8s Jobs puros e uma camada própria, implica **um serviço de estado a mais** (broker ou banco). Esse é o fator de maior peso.

## 1. Dois cenários de infraestrutura

| | Cenário A: "poucos componentes" | Cenário B: "liberdade de instalar" |
|---|---|---|
| Premissa `[DELL-NAO-CONFIRMADO]` | Só serviços comuns, provavelmente permitidos: no máximo **um** entre Redis, RabbitMQ ou PostgreSQL (gerenciado ou instalável via imagem/Helm), sem CRDs, sem operadores, sem cluster-admin | CRDs, operadores e Helm de terceiros permitidos (Temporal, Argo, Kueue, RabbitMQ Cluster Operator), com PostgreSQL disponível; SaaS externo (Temporal Cloud, Prefect Cloud) continua **fora** `[HIPOTESE]` |
| O que pesa mais | Viabilidade (nº de componentes novos, probabilidade de aprovação, licença do componente) | Atendimento a requisitos e confiabilidade; manutenibilidade a longo prazo |
| Candidatas realistas | Celery+RabbitMQ ou +Redis com catálogo no SQL Server; Procrastinate (se só houver PostgreSQL); camada própria sobre SQL Server + CronJob | As de A, mais Temporal, Hatchet, Argo (+Kueue), Prefect |
| Status | Cenário mais prudente para planejar `[INFERENCIA]` (CRDs costumam exigir aprovação da equipe de plataforma) | Depende das respostas 7, 8 e 12 de [[Pendencias-Infraestrutura]] |

## 2. Critérios e pesos

Nove critérios, soma 100 em cada cenário. A coluna "Nota 5 significa" define a escala 1-5.

| # | Critério | Peso A | Peso B | Nota 5 significa | Justificativa do peso |
|---|---|---|---|---|---|
| V | **Viabilidade Dell** (nº de serviços novos, aprovação, CRDs, licença do componente, SaaS) | **20** | 8 | Nenhum componente novo, ou apenas um serviço comum | Em A é o maior peso: uma solução tecnicamente ótima que não pode ser implantada vale zero. Em B o risco cai |
| R | **Aderência a requisitos críticos** (cancelar em execução, cron sem duplicar, limite global e por tipo, prioridade, pause, status/progresso) | 20 | **25** | Todos nativos | Requisitos do briefing ([[Requisitos-Funcionais]]). A nota mede o que a **ferramenta** entrega, não o que se consegue construir |
| F | **Confiabilidade e recuperação** (queda de pod, redelivery, jobs presos, garantias) | 15 | **20** | Recuperação nativa e verificada | Dor principal do briefing (perda de jobs em restart) |
| O | **Complexidade operacional** (5 = simples) | 12 | 10 | 1-2 componentes simples, pouca configuração | Equipe pequena `[HIPOTESE]`; custo contínuo |
| S | **Encaixe com SQL Server** (sem banco relacional extra; estado integrável) | 8 | 5 | Funciona com o SQL Server atual sem novo banco | Restrição central; peso moderado porque já pesa em V |
| M | **Migração e integração FastAPI** (esforço, reuso do código atual, API/worker separados) | 8 | 8 | Migração incremental simples | Briefing, seção 12 |
| B | **Observabilidade** (UI, Prometheus, tracing) | 6 | 8 | UI + métricas + OTel nativos | Exigida, mas contornável com consultas ao catálogo |
| T | **Manutenibilidade e maturidade** (comunidade, releases, documentação, estabilidade de API) | 7 | 12 | Projeto maduro, 1.0+, grande comunidade | Pesa mais em B porque a escolha será mantida por anos |
| C | **Custo e licenciamento** | 4 | 4 | Licença permissiva, só custo de infra | Baixo peso: volume de jobs provavelmente baixo `[HIPOTESE]`; mas AGPL/SSPL/BSL/LGPL exigem parecer jurídico |

Notas:
- Os pesos são **julgamento do agente `[INFERENCIA]`**, não medidos. A [[Matriz-Ponderada]] traz análise de sensibilidade para mostrar quanto o resultado depende deles.
- Popularidade **não** é critério. Completude de recursos só entra via R e é penalizada via O e V.
- Benchmarks de throughput **não** entram: os disponíveis medem overhead de tarefas no-op em laptop `[BENCHMARK-INDEP]` ([[Benchmarks]]), e jobs de análise duram minutos `[HIPOTESE]`. Revisar após [[Plano-de-Benchmark]].

## 3. Como tratar "o que não foi verificado"
- Célula sem fonte oficial recebe nota conservadora e marcador "?" ou "não verificado" na [[Matriz-Comparativa]]. Ausência na documentação aberta **não prova** ausência na ferramenta.
- Requisito que a ferramenta não cobre, mas que se resolve com tabela de jobs no SQL Server, conta como "Implementação adicional" (nunca "Nativo"). O custo de construir aparece em M, O e T.

## 4. Requisitos inegociáveis vs desejáveis `[HIPOTESE, validar com o usuário]`
| Tipo | Requisitos |
|---|---|
| Inegociáveis (filtro eliminatório) | Não perder jobs em restart de pod; cron sem duplicar com N réplicas; cancelar job pendente; limite de concorrência global; status consultável pela API; Python/FastAPI |
| Alta prioridade | Cancelar em execução (cooperativo é aceitável?); limite por tipo; retry/backoff/timeout; prioridade |
| Desejáveis | Pause/resume **real de execução em curso** (nenhuma fila avaliada oferece; só orquestradores como Temporal e Argo); UI própria; tracing |

**Resolvida em 2026-11-17 ([[Decisao-Definicao-de-Pause]]): a pausa deve pausar o job em execução e o agendamento.** Texto original da pergunta, preservado: "pause" significa pausar a **fila** (parar de despachar), pausar um **agendamento** ou congelar uma **execução em andamento**? Muda a escolha: as duas primeiras são simples com catálogo em SQL Server; a terceira só é nativa em [[Temporal]] (Workflow Pause 1.30+, atrás de flag) e [[Argo-Workflows]] (suspend). Ver [[Glossary]].

## 4b. Atualização pós-análise do código (2026-11-17)

Fonte: [[AVALIACAO_MIGRACAO_JOBS]] (dado interno; **citações não reverificadas**; confiança média-baixa; nada executado; Dell não confirmada). Aplicação: [[Matriz-Ponderada]] seção 7.

**Evidência do código que afeta critérios e requisitos** `[fonte: AVALIACAO_MIGRACAO_JOBS]`:
- **Requisitos inegociáveis da seção 4**: "não perder jobs em restart" e "cron sem duplicar com N réplicas" **já estão parcialmente atendidos** pelo código (estado em `jobs`, recovery, checkpoint, índice único de agendamento). Continuam inegociáveis para qualquer solução, mas deixam de ser o diferencial entre elas. Peso defensável de F (confiabilidade) menor: variante A8 da matriz.
- **Pause de execução em curso**: o código **já** pausa/retoma/cancela execução (cooperativo, só na instância dona). Sai da coluna "Desejáveis" e passa a **requisito a preservar** (**pedir confirmação do produto**). Efeito no critério R: ferramentas que o entregam como flag no catálogo (S0, S1) preservam o comportamento; o pause "nativo" do Temporal interrompe a Activity no heartbeat e exige checkpoint ([[Cancelamento-e-Pausa-Cooperativos]]).
- **Requisitos novos**: limite global de RPM do LLM por chamada ([[Limite-Global-de-Taxa-LLM]]); perfis de worker para Whisper local e modelos ([[Workers-com-Modelos-Locais]]); cancel cross-instance; timeout; prioridade; drenagem em SIGTERM.
- **Nova alternativa**: S0, endurecer o código atual ([[Opcao-Endurecer-Codigo-Atual]]), avaliada com os **mesmos critérios e pesos**.

**Score de complexidade de migração do Devin: como entra (critério M e desempate)**. Escala 1 (muito baixa) a 5 (muito alta); S2 = 3,40, S1 = 3,90, S3 = 4,35; ordem estável nos cenários de sensibilidade; C1-C3 saturam em 5; confiança média-baixa; S0 não foi pontuado (subconjunto de S2, `[ESTIMATIVA]` qualitativa). Regras adotadas:
1. **Entrada do critério M** (migração e integração FastAPI): ajustou M de S1 (4→3), S2 (2→3) e S3 (2→1) com o motivo registrado em [[Matriz-Ponderada]] 7.2.
2. **Desempate**: diferença < 0,30 na matriz é empate técnico; desempatar pelas regras do Devin (C8 e C9). Em B isso favorece S0/S2, depois Celery + RabbitMQ, depois Temporal.
3. **Sensibilidade**: substituir M por (6 − score) é uma variante; ela **inverte a liderança em B para o Temporal** (3,61) porque a escala do Devin é comprimida e mede esforço de mudança, não reuso nem risco operacional. Por isso **não** é critério independente e **não** decide.
4. A matriz continua sendo julgamento `[INFERENCIA]`; o score do Devin é a única entrada derivada de leitura de código, e ainda assim com lista M/C/D hipotética.

## 5. Verificações extras feitas por este agente (2026-11-17)
| Ponto | Resultado | Fonte |
|---|---|---|
| Temporal não lista SQL Server na persistência | Confirmado (Cassandra, PostgreSQL, MySQL, SQLite só dev) | docs.temporal.io/temporal-service/persistence |
| Celery `revoke`: terminate mata o processo filho; lista de revogados é em memória (`--statedb` persiste); `cancel_consumer`/`add_consumer` existem | Confirmado | docs.celeryq.dev/en/stable/userguide/workers.html |
| Hatchet cron só UTC; ticks perdidos com o engine fora não são repostos | Confirmado | docs.hatchet.run/home/cron-runs |
| Celery 5.7.0 e licença BSD-3-Clause | Confirmado (PyPI). Inconsistência nova: metadado `Requires-Python >=3.10` vs descrição "5.7.x roda em 3.11+" | pypi.org/pypi/celery/json |
| Parâmetros de K8s Job/CronJob | Confirmado (ver [[Recomendacao-Arquitetural]], seção Divergências) | kubernetes.io |
