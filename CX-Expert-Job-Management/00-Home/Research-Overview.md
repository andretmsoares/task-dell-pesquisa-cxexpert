---
title: Research Overview
type: research
category: reference
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - metodologia
  - escopo
sources: []
---

# Research Overview

Metodologia, cronologia, escopo e limitações da pesquisa. Ponto de entrada: [[Home]]. Briefing original: [[Instrucoes-Originais]]. Padrões: [[Padrao-de-Documentacao]]. Termos: [[Glossary]].

## 1. Objetivo

Identificar uma ferramenta (ou combinação) para assumir fila, agendamento, concorrência, retry, timeout, cancelamento e estado dos jobs do backend do CX Expert (FastAPI + SQL Server, no KOB), hoje executados dentro do próprio processo da API. Problema em [[Problema-Atual]]; requisitos em [[Requisitos-Funcionais]] e [[Requisitos-Nao-Funcionais]].

## 2. Metodologia

### 2.1 Pesquisa multiagente

Seguiu a seção 16 das [[Instrucoes-Originais]]: um coordenador (Research Lead / Software Architect) e especialistas trabalhando em paralelo, cada um escrevendo em sua pasta do vault.

| Agente | Foco | Pastas / notas principais |
|---|---|---|
| Research Lead / Software Architect | Estrutura, padrão, distribuição, consolidação | [[Padrao-de-Documentacao]], [[Recomendacao-Arquitetural]] |
| 1. Task Queues Specialist | Celery, Dramatiq, RQ, Taskiq, Procrastinate, Huey, SAQ, APScheduler | 02-Task-Queues ([[Comparativo-Task-Queues]]) |
| 2. Workflow Orchestration Specialist | Temporal, Prefect, Airflow, Argo, Kubernetes Jobs, Hatchet, Restate | 03-Workflow-Orchestration ([[Comparativo-Orchestrators]]) |
| 3. Kubernetes & Dell Infrastructure Specialist | KOB, DDC, imagens, serviços gerenciados, licenças | 04-Infraestrutura-Dell ([[Pendencias-Infraestrutura]]) |
| 4. Reliability & Performance Engineer | Garantias, idempotência, retry, falhas, métricas, benchmarks | 05-Reliability-Performance ([[Garantias-de-Execucao]]) |
| 5. Architecture & Decision Analyst | Critérios, matrizes, shortlist, arquitetura | 06-Decision ([[Matriz-Comparativa]], [[Shortlist]]) |
| 6. Technical Writer & Knowledge Manager (6a, 6b) | Home, glossário, referências, documento consolidado, prompt Devin | 00-Home, 08-Referencias, 09-Entregaveis |
| Validador cruzado | Revisão independente de afirmações-chave | [[Validacao-Cruzada]] |

### 2.2 Validação cruzada

Conforme a seção 17 das instruções, o validador reabriu as fontes (texto-fonte da documentação e código no GitHub, APIs do GitHub e PyPI) e classificou itens como confirmado, corrigido, refutado ou inconclusivo, editando as notas quando estavam erradas. Exemplos de correções registrados: teto de backoff do Job do Kubernetes (6 min para 10 min), licença do Dramatiq (LGPL, não "permissiva"), Temporal não suporta SQL Server. As divergências restantes entre agentes estão na seção 6 de [[Recomendacao-Arquitetural]] (14 itens). Resultados completos em [[Validacao-Cruzada]].

### 2.3 Rótulos de evidência

Toda afirmação importante carrega um rótulo (definidos em [[Padrao-de-Documentacao]]):

| Rótulo | Significado |
|---|---|
| `[OFICIAL]` | Documentação ou repositório oficial |
| `[BENCHMARK-INDEP]` | Benchmark independente (aqui sempre informal) |
| `[COMUNIDADE]` | Fórum, blog, relato de experiência |
| `[INFERENCIA]` | Dedução técnica do agente |
| `[HIPOTESE]` | A validar (PoC, código ou Dell) |
| `[DELL-NAO-CONFIRMADO]` | Informação sobre a Dell sem fonte interna |

Disponibilidade Dell: Confirmada na Dell, Documentada publicamente, Possibilidade técnica de implantação, Não confirmada / pendente. **Nenhuma** informação ficou como "Confirmada na Dell".

Classificação de funcionalidades: Nativo, Configurável, Implementação adicional, Parcial, Não suportado, sempre com observação curta ([[Matriz-Comparativa]]).

### 2.4 Decisão

[[Criterios-de-Decisao]] define os sete eixos (requisitos, confiabilidade, complexidade operacional, compatibilidade Dell, custo, migração, manutenibilidade). [[Matriz-Ponderada]] pontua em dois cenários (A e B) e testa 9 variantes de pesos. [[Shortlist]] e [[Recomendacao-Arquitetural]] fecham a decisão condicional; [[Arquitetura-Proposta]] detalha o desenho.

### 2.5 Fontes e rastreabilidade

245 URLs únicas consolidadas em [[Bibliografia]], [[Documentacoes-Oficiais]], [[Repositorios-GitHub]] e [[Artigos-Tecnicos]], com amostragem de verificação. Os campos `sources` do frontmatter de cada nota listam as URLs consultadas.

## 3. Cronologia

Todo o trabalho registrado nas notas tem data de pesquisa e de acesso **2026-11-17**; as notas não registram horários nem a ordem exata entre agentes. A sequência lógica foi:

1. Criação da estrutura do vault e do [[Padrao-de-Documentacao]] (Research Lead).
2. Pesquisa independente em paralelo: Task Queues, Orquestração, Infraestrutura Dell, Confiabilidade/Performance.
3. Contexto e critérios; matrizes e shortlist (Architecture & Decision), consumindo as notas dos demais.
4. Validação cruzada ([[Validacao-Cruzada]]): reabertura de fontes, correções, lista de divergências; fechamento da [[Recomendacao-Arquitetural]].
5. Migração: [[Plano-de-Migracao]], [[Impactos-no-Backend]], [[Riscos]], [[Avaliacao-Devin]].
6. Documentação e organização (agente 6): [[Home]], este documento, [[Glossary]], 08-Referencias; documento consolidado [[ANALISE_GERENCIAMENTO_JOBS_CX_EXPERT]] e [[PROMPT_DEVIN]] na pasta 09-Entregaveis.
7. Preparação do levantamento interno: [[Prompt-Agente-Dell-Interno]].

## 4. Escopo

**Dentro**: 8 tecnologias de fila/agendador em Python (Celery com RabbitMQ e com Redis, Dramatiq, RQ, Taskiq, Procrastinate, Huey, SAQ, APScheduler); 7 orquestradores ou primitivas (Temporal, Prefect, Airflow, Argo Workflows, Kubernetes Jobs/CronJobs com Kueue, Hatchet, Restate); confiabilidade, idempotência, retry, recuperação, métricas e benchmarks publicados; critérios, matrizes, shortlist, arquitetura e plano de migração; licenças e custos públicos.

**Fora**: BullMQ e plataformas corporativas (Control-M etc.) não foram avaliados (lacuna registrada em [[Shortlist]]); qualquer implantação; qualquer alteração de código do CX Expert.

## 4.1 Limitações (honestas)

> [!warning] O que NÃO foi feito
> - **A Dell interna não foi acessada**: nenhum acesso a Confluence, DDC, KOB ou catálogo de imagens. Todo item Dell é `[DELL-NAO-CONFIRMADO]` ([[Pendencias-Infraestrutura]]).
> - **O código do CX Expert não foi analisado**: o contexto vem só do briefing ([[Arquitetura-Atual-CX-Expert]]); duração, granularidade e carga das análises são desconhecidas.
> - **Nenhuma PoC e nenhum benchmark próprio foram executados**: [[Plano-de-Benchmark]] está pendente; os números publicados ([[Benchmarks]]) são informais, de metodologias diferentes, e não entram na decisão.
> - Versões e datas "2026" de várias ferramentas vieram da API do GitHub e só Celery 5.7.0 foi reconfirmado (PyPI).
> - Várias fontes são páginas mutáveis (latest/stable/main); algumas de blog não foram abertas ([[Bibliografia]]).
> - Afirmações sobre Hatchet (pause, timeouts), Restate (concorrência/prioridade), Prefect (métricas) e Airflow com SQL Server permanecem não verificadas.

Consequência: a recomendação é **condicional**, com plano B explícito, e deve ser reavaliada quando as respostas internas e a análise do repositório chegarem.

## 5. Como continuar

Ver "Próximos passos" em [[Home]]. Em resumo: levantamento interno com [[Prompt-Agente-Dell-Interno]], análise do repositório com [[PROMPT_DEVIN]] e PoCs de falha conforme [[Plano-de-Benchmark]].
