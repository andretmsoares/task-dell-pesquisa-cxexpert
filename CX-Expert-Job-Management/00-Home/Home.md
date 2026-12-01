---
title: Home
type: research
category: reference
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - home
  - moc
sources: []
---

# CX Expert: gerenciamento de jobs e agendamento

Ponto de entrada do vault. Metodologia e limites: [[Research-Overview]]. Termos: [[Glossary]]. Padrão de notas: [[Padrao-de-Documentacao]]. Briefing: [[Instrucoes-Originais]].

## Objetivo da pesquisa

Encontrar a ferramenta (ou arquitetura) que substitua o scheduler e a fila embutidos no processo do backend do CX Expert, assumindo enfileiramento, agendamento, limite de concorrência, retry, timeout, cancelamento e estado dos jobs, deixando a API FastAPI apenas como interface de controle.

## Contexto do CX Expert

Backend FastAPI com SQL Server, hospedado no KOB (Kubernetes da Dell). Hoje a fila, o scheduler (por exemplo, a análise de fim do dia), o controle de concorrência e o estado dos jobs vivem no processo da aplicação. Isso impede escalar em várias réplicas sem duplicar execução, perde jobs em reinício de pod e dificulta monitoramento. **Atualização (2026-11-17):** a análise do código real refutou parte do briefing: o estado dos jobs já é persistido no SQL Server, há recuperação no startup e trava de agendamento por índice único; as lacunas reais são 1 réplica forçada, pause/cancel só na instância dona, ausência de timeout e prioridade, e limite de RPM do LLM por processo ([[Arquitetura-Atual-CX-Expert]]). Detalhes: [[Problema-Atual]], [[Requisitos-Funcionais]], [[Requisitos-Nao-Funcionais]], [[Arquitetura-Atual-CX-Expert]].

## Status da investigação

> [!warning] Leia antes de usar as conclusões
> - **Dell interna NÃO acessada**: KOB, DDC, Confluence e catálogo de imagens não foram consultados. Tudo sobre a Dell é `[DELL-NAO-CONFIRMADO]`.
> - **Código do CX Expert analisado só por leitura e por um agente externo (Devin)**: ver [[AVALIACAO_MIGRACAO_JOBS]]. As citações de arquivo e linha não foram reverificadas neste vault; a suíte de testes não foi executada e a cobertura não foi medida.
> - **Nenhuma PoC nem benchmark próprio executado**: os benchmarks publicados são informais e não entram na decisão.
> - A recomendação é **condicional** (status `partial`), com plano B explícito.

| Frente | Status |
|---|---|
| Pesquisa de 8 filas/agendadores e 7 orquestradores | Concluída com fontes públicas ([[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]]) |
| Confiabilidade e desempenho | Concluída na teoria; benchmarks e PoCs pendentes ([[Plano-de-Benchmark]]) |
| Infraestrutura Dell | Perguntas formuladas, sem respostas ([[Pendencias-Infraestrutura]]) |
| Validação cruzada | Feita ([[Validacao-Cruzada]]) |
| Decisão | Recomendação condicional ([[Recomendacao-Arquitetural]]) |
| Migração | Plano preliminar ([[Plano-de-Migracao]]); análise do código real executada ([[AVALIACAO_MIGRACAO_JOBS]]): complexidade S2 3,40 < S1 3,90 < S3 4,35, confiança média-baixa |
| Reforço pós-código | Nova opção S0 e lacunas reveladas pelo código: [[Opcao-Endurecer-Codigo-Atual]], [[Limite-Global-de-Taxa-LLM]], [[Cancelamento-e-Pausa-Cooperativos]], [[Workers-com-Modelos-Locais]] |
| Entregáveis | [[ANALISE_GERENCIAMENTO_JOBS_CX_EXPERT]] e [[PROMPT_DEVIN]] |

## Agentes envolvidos

| Agente | Responsabilidade | Onde |
|---|---|---|
| Research Lead / Software Architect | Estrutura, padrão, consolidação | [[Padrao-de-Documentacao]] |
| Task Queues Specialist | Filas Python | 02-Task-Queues |
| Workflow Orchestration Specialist | Orquestradores e K8s Jobs | 03-Workflow-Orchestration |
| Kubernetes & Dell Infrastructure Specialist | KOB, DDC, licenças | 04-Infraestrutura-Dell |
| Reliability & Performance Engineer | Garantias, falhas, métricas | 05-Reliability-Performance |
| Architecture & Decision Analyst | Critérios, matrizes, arquitetura | 06-Decision, 07-Migracao |
| Technical Writer & Knowledge Manager | Home, glossário, referências, entregáveis | 00-Home, 08-Referencias, 09-Entregaveis |
| Validador cruzado | Revisão independente | [[Validacao-Cruzada]] |

## Principais notas (comece por aqui)

1. [[Recomendacao-Arquitetural]] e [[Shortlist]]: o que recomendamos e por quê.
2. [[Matriz-Comparativa]] e [[Matriz-Ponderada]]: como as opções se comparam.
3. [[Garantias-de-Execucao]], [[Idempotencia]], [[Cenarios-de-Falha]]: confiabilidade.
4. [[Pendencias-Infraestrutura]]: o que falta saber da Dell.
5. [[Plano-de-Migracao]] e [[Riscos]]: como chegar lá.

## Tecnologias investigadas

- **Filas e agendadores (Python)**: [[Celery]] ([[Celery-RabbitMQ]], [[Celery-Redis]]), [[Dramatiq]], [[RQ]], [[Taskiq]], [[Procrastinate]], [[Huey]], [[SAQ]], [[APScheduler]].
- **Orquestração**: [[Temporal]], [[Prefect]], [[Airflow]], [[Argo-Workflows]], [[Kubernetes-Jobs]] (com Kueue), [[Hatchet]], [[Restate]].
- Não avaliado: BullMQ e plataformas corporativas Dell (lacuna registrada em [[Shortlist]]).

## Shortlist atual

Nenhuma ferramenta atende sozinha a todos os requisitos; o SQL Server não é backend suportado por nenhuma delas. Daí a arquitetura "catalog-first": tabela de jobs no SQL Server como fonte da verdade e executor substituível ([[Arquitetura-Proposta]]). **Recomendação vigente (condicional, atualizada em 2026-11-17 após a análise do código):** caminho faseado que começa por **endurecer o código atual (S0)** atrás de uma interface `JobQueue.claim/ack/nack`, com Celery + RabbitMQ (S1) e Temporal (S3) como evoluções condicionadas a gatilhos explícitos e às respostas da Dell ([[Recomendacao-Arquitetural]] seção 8, [[Opcao-Endurecer-Codigo-Atual]]). A recomendação anterior (Celery + RabbitMQ desde já) foi preservada como rodada 1.

| # | Solução | Nota A / B (rodada 1) | Papel |
|---|---|---|---|
| 0 | S0: endurecer o código atual (runner próprio atrás de `JobQueue`) | 3,91 / 3,57 (nova) | **Recomendada como fase 1** |
| 1 | Celery + RabbitMQ + catálogo no SQL Server | 3,27 / 3,54 (3,35 / 3,62) | Evolução condicional (S1) |
| 2 | Fila própria sobre SQL Server + CronJob | 3,83 / 3,49 (3,55 / 3,16) | Mesma família do S0; piso de viabilidade |
| 3 | Procrastinate (PostgreSQL) | 2,94 / 3,20 | Plano B1 |
| 4 | Temporal (self-hosted) | 2,82 / 3,56 (3,10 / 3,89) | Evolução, se workflows longos e pause nativo forem centrais |
| 5 | Hatchet (Postgres) | 3,10 / 3,40 | Alternativa leve ao Temporal; risco 0.x |

Variante: Celery + Redis (3,20 / 3,40; antes 3,28 / 3,48) como plano B2. Em B há empate técnico de três vias (S0, Temporal, Celery + RabbitMQ). Descartadas e motivos em [[Shortlist]]. Cenários A e B, pesos e sensibilidade em [[Matriz-Ponderada]] seção 7. As notas são pontuações da pesquisa (julgamento), não medições; a avaliação do código tem confiança média-baixa. O que mudaria a recomendação está nas seções 4 e 8 de [[Recomendacao-Arquitetural]].

## Pendências

- Respostas internas da Dell (12 perguntas prioritárias): [[Pendencias-Infraestrutura]], com o prompt pronto em [[Prompt-Agente-Dell-Interno]].
- ~~Análise do repositório real~~ feita: [[AVALIACAO_MIGRACAO_JOBS]]. Pendente: reverificar as citações no repositório, medir a cobertura de testes sobre o código de jobs (C8c), medir volume e duração reais dos jobs e obter o SLA da análise de fim do dia.
- PoCs de falha e benchmark no KOB: [[Plano-de-Benchmark]].
- ~~Definir o que "pause" significa~~ **decidido (2026-11-17)**: pausar o job em execução **e** o agendamento ([[Decisao-Definicao-de-Pause]]). Respondidas em 2026-11-17: dias perdidos durante a pausa do agendamento são **descartados**, e um job pausado **libera o slot** de concorrência. Decidido também: **um comando** pausa job e agendamento. Escopo decidido: o comando só pausa o agendamento quando o job pausado é o **agendado** (o do fim do dia); pausar um job manual não mexe no agendamento. Política de ordem ao retomar **decidida**: o job retomado mantém o horário original na fila, sem preempção, com **prioridade do agendado sobre o manual** e **aging configurável** (regra nova: o código atual não tem prioridade, só a ordem de chegada ao semáforo; o agendado **não** interrompe job em execução). Restam: valor do limite de alerta T e do passo do aging, tratamento de `POST /schedule/run` e contrato da API (o alvo do comando é a análise agendada, não um `job_id`). **Decidido:** pausar o agendamento é possível sem job em execução; no horário combinado nada roda. O volume de conversas é **relativo** e deve ser tratado como distribuição por dia de negócio no fuso americano (`America/Chicago` no código).
- Itens não verificados: Hatchet (pause/timeouts), Restate (concorrência), Prefect (métricas), Airflow com SQL Server; versões "2026" além do Celery; BullMQ não avaliado.
- Fontes sinalizadas: [[Bibliografia]].

## Próximos passos

1. Enviar [[Pendencias-Infraestrutura]] às equipes KOB, DDC e segurança (ou rodar [[Prompt-Agente-Dell-Interno]] em ambiente com acesso).
2. ~~Executar [[PROMPT_DEVIN]]~~ feito ([[AVALIACAO_MIGRACAO_JOBS]]). Próximo: decidir entre endurecer o código atual (S0) e adotar S1/S3 à luz das lacunas reais ([[Opcao-Endurecer-Codigo-Atual]], [[Recomendacao-Arquitetural]]).
3. Rodar PoCs de falha: matar pod durante a análise e durante o ack, rollout, cron com 3 réplicas, cancelar execução, dois workers no mesmo job ([[Plano-de-Benchmark]], [[Cenarios-de-Falha]]).
4. Reavaliar a árvore de decisão de [[Recomendacao-Arquitetural]] com as respostas.
5. Se aprovado, seguir [[Plano-de-Migracao]] (tabela e API, depois workers, depois cron).

## Mapa de conhecimento (MOC)

### 00-Home
[[Home]] · [[Research-Overview]] · [[Glossary]] · [[Padrao-de-Documentacao]] · [[Instrucoes-Originais]] · [[Validacao-Cruzada]]

### 01-Contexto
[[Problema-Atual]] · [[Requisitos-Funcionais]] · [[Requisitos-Nao-Funcionais]] · [[Arquitetura-Atual-CX-Expert]]

### 02-Task-Queues
[[Celery]] · [[Celery-RabbitMQ]] · [[Celery-Redis]] · [[Dramatiq]] · [[RQ]] · [[Taskiq]] · [[Procrastinate]] · [[Huey]] · [[SAQ]] · [[APScheduler]] · [[Comparativo-Task-Queues]]

### 03-Workflow-Orchestration
[[Temporal]] · [[Prefect]] · [[Airflow]] · [[Argo-Workflows]] · [[Kubernetes-Jobs]] · [[Hatchet]] · [[Restate]] · [[Comparativo-Orchestrators]]

### 04-Infraestrutura-Dell
[[KOB]] · [[DDC]] · [[Imagens-Aprovadas]] · [[Servicos-Gerenciados]] · [[Licencas-e-Custos]] · [[Pendencias-Infraestrutura]] · [[Prompt-Agente-Dell-Interno]]

### 05-Reliability-Performance
[[Garantias-de-Execucao]] · [[Idempotencia]] · [[Retry-e-Backoff]] · [[Recuperacao-de-Falhas]] · [[Metricas]] · [[Benchmarks]] · [[Cenarios-de-Falha]] · [[Plano-de-Benchmark]] · [[Limite-Global-de-Taxa-LLM]] · [[Cancelamento-e-Pausa-Cooperativos]] · [[Workers-com-Modelos-Locais]]

### 06-Decision
[[Criterios-de-Decisao]] · [[Matriz-Comparativa]] · [[Matriz-Ponderada]] · [[Shortlist]] · [[Recomendacao-Arquitetural]] · [[Arquitetura-Proposta]] · [[Opcao-Endurecer-Codigo-Atual]] · [[Decisao-Definicao-de-Pause]]

### 07-Migracao
[[Plano-de-Migracao]] · [[Impactos-no-Backend]] · [[Riscos]] · [[Avaliacao-Devin]]

### 08-Referencias
[[Bibliografia]] · [[Documentacoes-Oficiais]] · [[Artigos-Tecnicos]] · [[Repositorios-GitHub]]

### 09-Entregaveis
[[ANALISE_GERENCIAMENTO_JOBS_CX_EXPERT]] · [[PROMPT_DEVIN]] · [[AVALIACAO_MIGRACAO_JOBS]]
