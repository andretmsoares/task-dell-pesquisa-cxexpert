---
title: Plano de Migração
type: architecture
category: migration
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - migracao
  - strangler
  - dual-write
  - mermaid
sources:
  - "[[Instrucoes-Originais]] (seções 12 e 13)"
  - https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
  - https://docs.celeryq.dev/en/stable/userguide/workers.html
---

# Plano de Migração (10 etapas)

Base: [[Recomendacao-Arquitetural]], [[Arquitetura-Proposta]], [[Shortlist]]. Notas irmãs: [[Impactos-no-Backend]], [[Riscos]], [[Avaliacao-Devin]]. Garantias: [[Idempotencia]], [[Cenarios-de-Falha]], [[Recuperacao-de-Falhas]]. Pendências: [[Pendencias-Infraestrutura]].

> [!info] Atualização pós-análise do código (2026-11-17)
> O código foi analisado por leitura ([[AVALIACAO_MIGRACAO_JOBS]]; citações **não reverificadas**, suíte não executada, cobertura não medida, confiança média-baixa). A **etapa 1 está parcialmente concluída** e várias hipóteses abaixo viraram evidência; a seção 9 no fim desta nota traz o resumo, o ajuste do plano e a **trilha faseada S0**. O texto original (rodada 1) foi mantido.

> [!warning] Status original (rodada 1): plano genérico, não calibrado ao código
> O repositório do CX Expert **não foi acessado** na rodada 1. O estado atual é conhecido só pelo briefing: FastAPI + SQL Server, com fila, scheduler, concorrência e estado dos jobs dentro do processo `[DELL-NAO-CONFIRMADO]`. Nada aqui estima arquivos, horas ou nomes de módulos. Toda suposição sobre o código é `[HIPOTESE]` e vira item de investigação em [[Avaliacao-Devin]]. As soluções comparadas são as três de maior relevância na [[Shortlist]] (ver seção 8).

## 1. Princípios para não perder jobs

1. **Strangler, não big-bang**: o gerenciamento antigo continua vivo até a etapa 10; cada etapa tem rollback.
2. **Catálogo primeiro**: a tabela de jobs no SQL Server passa a ser a fonte da verdade antes de qualquer worker externo (vale para as soluções 1 e 2; no Temporal o histórico vive no Temporal, e o catálogo vira espelho para consulta `[INFERENCIA]`).
3. **Dual-write / shadow mode**: durante a transição, toda submissão grava no caminho antigo **e** no catálogo novo. No *shadow*, o novo caminho recebe o job mas **não executa** (ou executa em modo "dry-run" sem efeitos externos) e só se compara o resultado.
4. **Feature flag por tipo de job e por ambiente** (`legacy`, `shadow`, `new`), lida em tempo de execução, sem redeploy. Corte gradual: um tipo de job por vez, começando pelo de menor impacto.
5. **Idempotência antes da duplicação**: como durante o dual-run o mesmo job pode ser visto pelos dois motores, a chave `idem_key` única ([[Idempotencia]]) é pré-requisito da etapa 5.
6. **Drenagem da fila antiga**: ao virar a flag para `new`, o motor antigo para de aceitar, mas continua processando o que já tem em memória até esvaziar (ou até um prazo). Jobs que só existem em memória no processo antigo são o principal risco de perda `[HIPOTESE]`: a etapa 1 deve dizer se há persistência.
7. **Reconciliação**: job de comparação (contagem e estado por `idem_key`) entre o motor antigo e o catálogo; divergência bloqueia a avançar a etapa.
8. **Rollback**: flag volta a `legacy`; jobs `queued` no catálogo novo ainda não executados são reimportados no motor antigo ou deixados drenar pelo novo (decisão por tipo, registrada na etapa).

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

Estados da feature flag por tipo de job:

```mermaid
stateDiagram-v2
    [*] --> legacy
    legacy --> shadow: etapa 4 concluida
    shadow --> new: reconciliacao sem divergencia
    new --> shadow: rollback parcial
    shadow --> legacy: rollback total
    new --> removed: etapa 10
    removed --> [*]
```

## 2. Etapas

Convenção: **Reimplementar** = código próprio que o CX Expert terá de manter; **Delegar** = funcionalidade entregue pela ferramenta. A coluna depende da solução (S1 = Celery + RabbitMQ + catálogo; S2 = fila própria sobre SQL Server + CronJob; S3 = Temporal). Todas as classificações são `[INFERENCIA]` a partir da [[Shortlist]]; o código atual pode já ter parte disso.

### Etapa 1. Identificação e documentação do gerenciamento atual

- **Objetivo**: saber exatamente o que existe antes de mexer (fila, scheduler, concorrência, estado, ciclo de vida, recuperação no restart).
- **Entrada**: acesso de leitura ao repositório; entrevista com quem mantém o backend; [[Avaliacao-Devin]] pronta.
- **Atividades**: executar o roteiro de investigação do Devin (inventário, mapa de dependências, pontos de persistência, contratos da API de jobs); registrar jobs em voo no restart; levantar tipos de job, duração, volume, picos, SLA da análise de fim do dia `[HIPOTESE: tipos e volumes desconhecidos]`.
- **Saída (critério)**: inventário com evidência `arquivo:linha` para cada capacidade (enfileirar, agendar, limitar concorrência, estado, cancelar, retry); lista de contratos de API/DB que o frontend consome; decisão sobre o que será preservado.
- **Reimplementar vs delegar**: nada ainda; define a lista que alimenta as etapas seguintes.
- **Rollback**: não se aplica (somente leitura).

### Etapa 2. Modelo de dados dos jobs

- **Objetivo**: tabelas `job_type`, `job`, `job_event` e auxiliares conforme [[Arquitetura-Proposta]] (seção 2), ajustadas ao inventário.
- **Entrada**: etapa 1 concluída; revisão do DBA `[DELL-NAO-CONFIRMADO: política de DDL e carga de polling]`.
- **Atividades**: migrations aditivas (só `CREATE`, nenhuma alteração de tabela existente); `UNIQUE (idem_key)`; índice de despacho; mapeamento dos estados atuais para o novo vocabulário (`queued`, `dispatched`, `running`, `succeeded`, `failed`, `canceled`, `paused`); backfill opcional do histórico.
- **Saída**: migrations aplicadas em ambiente de teste e reversíveis; documento de mapeamento de estados; modelo revisado pelo DBA.
- **S1/S2**: tabela é a fonte da verdade (reimplementar). **S3**: tabela vira espelho e índice de consulta; o estado durável é do Temporal (delegar), mas o catálogo ainda atende a API existente.
- **Rollback**: migration de `DROP` das tabelas novas; nada legado foi alterado.

### Etapa 3. Escolha e implantação da infraestrutura

- **Objetivo**: ambiente de desenvolvimento e homologação com o serviço escolhido; só entra em produção depois da etapa 9.
- **Entrada**: respostas relevantes de [[Pendencias-Infraestrutura]] (broker, PostgreSQL, CRDs, `batch/v1`, imagens aprovadas, SaaS proibido). Sem elas, o plano trava aqui, de propósito.
- **Atividades**: S1: RabbitMQ (quorum queues, vhost dedicado), Deployment de workers, Flower, CronJob; S2: Deployment de workers + CronJob, nenhum serviço novo; S3: cluster Temporal (frontend, history, matching, worker) + PostgreSQL ou MySQL + workers Python. PoC pequena do [[Plano-de-Benchmark]] e cenários de [[Cenarios-de-Falha]] (matar pod, rollout).
- **Saída**: serviço operacional em homologação com métricas e logs; PoC de "matar worker durante job" executada e documentada; decisão formal (ADR) mantendo ou trocando a solução com base nas respostas da Dell.
- **Rollback**: desligar os Deployments novos; sem impacto no legado.

### Etapa 4. Integração com FastAPI

- **Objetivo**: a API passa a gravar no catálogo (dual-write) sem mudar o comportamento visível.
- **Entrada**: etapas 2 e 3 em homologação.
- **Atividades**: camada de abstração "JobGateway" com implementações `legacy` e `new` (nome ilustrativo, hipótese de desenho); flag `legacy|shadow|new` por tipo; `idem_key` gerada por regra de domínio; endpoints de status/cancelar/pause consultam o catálogo quando a flag permitir; `/metrics` da API.
- **Saída**: em `shadow`, 100% das submissões do tipo piloto aparecem nos dois lados; reconciliação sem divergência por um período definido pelo time; nenhuma regressão nos testes existentes.
- **S1/S2**: API grava `job` e publica (S1: via dispatcher). **S3**: API inicia workflow; `job` espelha (cuidado com dual-write entre dois bancos: usar outbox).
- **Rollback**: flag para `legacy`; o código novo fica inerte.

### Etapa 5. Migração do processamento para workers externos

- **Objetivo**: a execução sai do processo da API.
- **Entrada**: etapa 4 estável; idempotência dos efeitos validada ([[Idempotencia]]).
- **Atividades**: extrair a lógica de análise para uma função/serviço invocável por worker (o desenho depende de como o código atual está acoplado `[HIPOTESE]`); shadow: worker executa sem efeitos externos ou contra cópia e compara; depois `new` para um tipo piloto, com o motor antigo em drenagem; repetir por tipo. Dispatcher com limite global e por tipo (S1/S2). `terminationGracePeriodSeconds` ajustado à duração real das análises.
- **Saída**: tipo piloto em `new` sem perda ou duplicidade na reconciliação; motor antigo sem jobs pendentes do tipo; métricas de fila e tempo de execução visíveis.
- **Reimplementar**: dispatcher, claim com lease e fencing, reaper (S1/S2); S2 também retry, fila e despacho. **Delegar**: S1 entrega distribuição e `acks_late`; S3 entrega distribuição, durabilidade e retry de Activities.
- **Rollback**: flag do tipo volta a `legacy`; jobs `queued` não iniciados são reimportados ou drenados pelo novo.

### Etapa 6. Migração dos agendamentos

- **Objetivo**: a análise de fim do dia e outros agendamentos deixam de depender do processo da API.
- **Entrada**: etapa 5 concluída para o tipo agendado; `batch/v1`/CronJob e `timeZone` confirmados (K8s >= 1.27 `[OFICIAL]`, disponibilidade no KOB `[DELL-NAO-CONFIRMADO]`).
- **Atividades**: S1/S2: CronJob (`concurrencyPolicy: Forbid`) que insere job com `idem_key = eod:{data_local}`, ou Beat único em `replicas: 1`; S3: Temporal Schedule com `timezone` e overlap policy. Período em **dual-run**: o scheduler antigo e o novo disparam, mas só um executa (a `idem_key` descarta o segundo); comparar horários e janelas perdidas; plano para disparos atrasados (pod fora do ar na hora).
- **Saída**: N dias úteis consecutivos com exatamente uma execução por janela; teste de "cluster fora do ar na hora do cron" documentado; scheduler antigo desligado por flag.
- **Reimplementar**: S1/S2 a chave de disparo e a política de recuperação de janelas perdidas (o CronJob perde disparos >100 `[OFICIAL]`). **Delegar**: S3 fornece schedules, timezone e overlap nativos.
- **Rollback**: reativar o scheduler antigo (a `idem_key` evita rodar duas vezes).

### Etapa 7. Status e progresso

- **Objetivo**: consulta de estado e progresso confiável, via API existente ou compatível.
- **Entrada**: etapa 5 em andamento.
- **Atividades**: worker grava `progress_pct`/`progress_msg` e `job_event`; endpoint de leitura mantém contrato atual (verificar no inventário); S3: Query ou atualização do espelho por Activity; métricas Prometheus por tipo e estado ([[Metricas]]).
- **Saída**: frontend exibe status igual ou melhor que antes sem mudança incompatível; dashboards com fila, tempo de espera e falhas.
- **Reimplementar**: S1/S2 (progresso no catálogo). **Delegar parcialmente**: S3 tem UI e Query; a API ainda precisa do mapeamento.
- **Rollback**: contrato antigo mantido por camada de compatibilidade até a etapa 10.

### Etapa 8. Retry, timeout e cancelamento

- **Objetivo**: políticas consistentes ([[Retry-e-Backoff]]).
- **Entrada**: etapa 7.
- **Atividades**: classificar erros em transitório e permanente; backoff com jitter e `max_attempts` por tipo; `soft_time_limit` + lease/heartbeat (S1/S2); cancelamento cooperativo por `cancel_requested` com `cancel_deadline` e `revoke(terminate)` apenas como último recurso (S1); S3: timeouts de Activity e cancelamento com heartbeat; DLQ e alerta para "veneno" (quorum descarta após 20 redeliveries `[OFICIAL]`).
- **Saída**: cada tipo com política documentada; cancelar pendente e em execução testado; nenhuma tarefa infinita.
- **Reimplementar**: cancelamento cooperativo, catálogo de retry persistente (S1/S2). **Delegar**: retry/backoff/time limit em S1 (nativo) e S3 (nativo); S2 tudo é próprio.
- **Pause**: distinguir pausa de **fila/tipo**, de **agendamento** e de **execução em curso** (esta só com checkpoint cooperativo em S1/S2; nativa em S3 `[OFICIAL via Shortlist]`, funcionalidade recente a validar).
- **Rollback**: configurações por tipo, revertidas por flag.

### Etapa 9. Testes de falha e recuperação

- **Objetivo**: provar a ausência de perda e de duplicidade antes de desligar o legado.
- **Entrada**: etapas 5 a 8 em homologação; plano em [[Cenarios-de-Falha]].
- **Atividades**: matar pod de worker durante o job e durante o ack; rollout com jobs em voo; queda do broker/banco; cron com 3 réplicas; dois workers no mesmo job (fencing); mensagem duplicada; cancelamento em execução; carga de pico; restauração a partir do catálogo (reconciliador republica `queued`).
- **Saída**: todos os cenários passam com critério objetivo (0 jobs perdidos, 0 efeitos duplicados, tempo de recuperação dentro do alvo definido pelo time); relatório anexado ao ADR.
- **Rollback**: falha em qualquer cenário crítico volta à etapa de origem do defeito.

### Etapa 10. Desativação do gerenciamento antigo

- **Objetivo**: remover o código e a configuração do motor em processo.
- **Entrada**: todos os tipos em `new` por período de observação acordado; reconciliação limpa; nenhuma submissão no caminho `legacy` (métrica da flag).
- **Atividades**: drenar e confirmar fila antiga vazia; remover o caminho `legacy` do gateway; apagar scheduler, controle de concorrência e estado em memória (lista exata vem do inventário); limpar dependências e variáveis de ambiente; atualizar runbooks; manter tag do último commit com o legado.
- **Saída**: código removido por PR(s) revisados; testes verdes; alerta de "job antigo" silencioso por um ciclo completo (por exemplo, uma semana de fim de dia).
- **Rollback**: `git revert` do PR e flag para `legacy` (por isso o corte final fica **depois** de um período de observação e a flag só sai no último PR).

## 3. Reimplementar versus delegar (visão consolidada, `[INFERENCIA]`)

| Capacidade | S1 Celery + RabbitMQ + catálogo | S2 Fila própria + CronJob | S3 Temporal |
|---|---|---|---|
| Distribuição para múltiplos workers | Delegar (Celery/RabbitMQ) | Reimplementar (claim `READPAST`, lease) | Delegar |
| Persistência do estado | Reimplementar (catálogo) | Reimplementar (catálogo) | Delegar (histórico do Temporal) + espelho |
| Limite global e por tipo | Reimplementar (dispatcher) | Reimplementar | Parcial (Task Queues ou semáforo) |
| Prioridade | Reimplementar no dispatcher | Reimplementar | Parcial |
| Retry/backoff | Delegar (nativo) | Reimplementar | Delegar |
| Timeout | Delegar (time limits) + lease | Reimplementar | Delegar |
| Cron/agenda | CronJob/Beat + `idem_key` | CronJob + `idem_key` | Delegar (Schedules) |
| Pausar fila/tipo | Reimplementar (flag no dispatcher) | Reimplementar | Parcial |
| Pausar execução em curso | Não suportado (checkpoint cooperativo) | Idem | Delegar (Workflow Pause, recente) |
| Cancelar em execução | Cooperativo via flag | Cooperativo via flag | Delegar com heartbeat |
| Status/progresso por API | Reimplementar | Reimplementar | Parcial (Query/UI) |
| Excluir job | Reimplementar | Reimplementar | Não verificado |
| Recuperação de job travado | Reimplementar (reaper) + `acks_late` | Reimplementar | Delegar |
| Idempotência de efeitos | Reimplementar | Reimplementar | Reimplementar (at-least-once nas Activities) |
| Observabilidade | Flower, Prometheus, OTel | Reimplementar | UI e métricas do servidor |

## 4. Matriz de estratégia anti-perda por etapa

| Risco de perda/duplicidade | Etapa | Controle |
|---|---|---|
| Job só em memória do processo antigo no restart | 1, 5 | Inventário de persistência; drenagem; reimport |
| Job gravado, mas nunca publicado | 4, 5 | Reconciliador republica `queued` |
| Mesmo job nos dois motores | 4, 5 | `idem_key` única; flag por tipo |
| Agendamento duplicado ou perdido | 6 | `idem_key = eod:{data}`; dual-run; teste de janela |
| Pod morto no meio do job | 5, 9 | Lease + heartbeat + reaper; `acks_late` |
| Contrato de API quebra o frontend | 4, 7 | Camada de compatibilidade até etapa 10 |

## 5. Pontos de decisão e critérios de parada

- **Parar e reavaliar** se as respostas de [[Pendencias-Infraestrutura]] mudarem o broker ou o banco permitido (ver árvore em [[Recomendacao-Arquitetural]]).
- **Parar** se a etapa 1 revelar que as análises não são divisíveis em etapas e que pause de execução é requisito: o peso de S3 sobe.
- **Parar** se a reconciliação mostrar perda em qualquer tipo.

## 6. Itens para o Devin (resumo; detalhe em [[Avaliacao-Devin]])

- Onde e como o estado dos jobs é persistido hoje (memória, SQL Server, ambos).
- Que garantias o motor atual dá após restart.
- Quais contratos de API e tabelas o frontend consome.
- Existência de testes cobrindo o ciclo de vida.

## 7. Limitações

- Ordem e dependências assumem que o motor atual pode coexistir com o novo no mesmo repositório; o código pode tornar isto difícil `[HIPOTESE]`.
- Não há estimativa de esforço por etapa porque não há acesso ao código.

## 8. Escolha das 3 soluções avaliadas

Base: notas da [[Shortlist]] (A/B): Celery+RabbitMQ 3,35/3,62; fila própria 3,55/3,16; Temporal 3,10/3,89; Procrastinate 2,94/3,20; Hatchet 3,10/3,40. As três avaliadas são Celery+RabbitMQ+catálogo, fila própria sobre SQL Server+CronJob e Temporal. **Desvio de ordem**: na lista da Shortlist o Procrastinate aparece como item 3 e o Temporal como item 4 (a numeração reflete o papel de plano B1 e de evolução), mas na pontuação o Temporal supera o Procrastinate nos dois cenários (3,10 contra 2,94 em A; 3,89 contra 3,20 em B). Por isso o Temporal entra na avaliação de complexidade. [[Procrastinate]] (exige PostgreSQL) e Hatchet (0.x, Postgres) ficam como **alternativas condicionais**, reavaliadas se a Dell oferecer apenas PostgreSQL ou se o Temporal for descartado. Ver [[Celery]] e [[Temporal]].

## 9. Atualização pós-análise do código (2026-11-17)

Fonte: [[AVALIACAO_MIGRACAO_JOBS]] (dado interno; **citações de arquivo:linha não reverificadas neste vault**). Decisão vigente: [[Recomendacao-Arquitetural]] seção 8. Opção S0: [[Opcao-Endurecer-Codigo-Atual]]. Desenho: [[Arquitetura-Proposta]] seção 10.

### 9.1 Hipóteses trocadas por evidência (etapa 1 parcialmente concluída)

| Hipótese deste plano (rodada 1) | Evidência da análise do código `[fonte: AVALIACAO_MIGRACAO_JOBS]` | Efeito |
|---|---|---|
| Princípio 6: "jobs só em memória no processo antigo são o principal risco de perda" | Tabela `jobs` com `owner_id`/`heartbeat_at`; `recover_interrupted` relança órfãos no startup; retomada por checkpoint | Risco R2 **menor**; a perda por restart é parcial: o job em voo é interrompido e retomado, não perdido |
| Matriz anti-perda: "agendamento duplicado ou perdido" (etapa 6) | Índice único `(schedule_name, business_date)`, `INSERT` com `IntegrityError`, retry por `UPDATE ... WHERE status AND attempts`, catch-up de N dias | A chave de disparo e a trava **já existem**; a etapa 6 é troca de gatilho (thread para CronJob), opcional |
| Etapa 2: criar `job`, `job_type`, `job_event` | Existem `jobs`, `job_conversations`, `scheduled_analysis_runs`, `app_settings`, `topic_runs`, `topic_segments`; estados `queued, running, paused, recovering, cancelling, cancelled, completed, failed` | Etapa 2 vira **evolução aditiva** da tabela `jobs` (colunas de lease, flags, prioridade, deadline), não criação do zero; Alembic com 27 revisões já em uso |
| Etapa 4: criar `JobGateway` | Rotas e `JobResponse` já são contrato do frontend; runner acessado por `get_job_runner` em 4 pontos (`routes_analysis`, `routes_agent_chat`, `agent_chat`, `main`) | O gateway é a interface `JobQueue` + fachada do runner; 25 usos externos de símbolos a manter compatíveis |
| Etapa 5: extrair a lógica de análise para worker `[HIPOTESE de acoplamento]` | A análise **não** usa a sessão da requisição (`session_scope()`), mas depende de singletons em `dependencies.py` (`lru_cache`), de contadores do processo, de `main.py` e de `transcription_progress.py` (lock de módulo) | Acoplamento real: **≥ 4 arquivos** a desacoplar; mover o progresso de transcrição para o banco |
| Etapa 8: retry/timeout/cancelamento a criar | Retry existe só no nível do dia (`auto_analysis_max_attempts`=3) e nas chamadas LLM (`llm_max_retries`=3); **sem timeout** por job; cancel cooperativo em memória | Timeout e cancel cross-instance são trabalho novo; pause/cancel de execução em curso é para **preservar** |
| Etapa 9: matar pod durante o job | Sem handler de SIGTERM; grace de 60 s; `Recreate`; 1 réplica forçada (`--workers 1`) | O teste é essencial; rollout hoje interrompe o job e o recovery o retoma |
| R23: "falta de testes" | 70 arquivos de teste; 9 tocam o código de jobs (`test_jobs_recovery`, `test_jobs_skip_existing`, `test_scheduler` etc.); suíte exige SQL Server real; **cobertura não medida** | Há base de testes; falta medir cobertura, testes de concorrência de claim e de multi-instância |

Escopo da etapa 1 que **continua pendente**: volume e duração reais; SLA da análise de fim do dia; tipos de job em produção além de manual e agendado; subquestões da definição de pause ([[Decisao-Definicao-de-Pause]]: decidido pausar job em execução e agendamento); política Dell; cobertura sobre o código de jobs; reverificação das citações.

### 9.2 Plano ajustado: trilha faseada S0 (principal) e trilhas S1/S3 (condicionais)

```mermaid
flowchart TD
    A0["Etapa 1 parcial: reverificar citacoes, medir cobertura, volume e SLA, confirmar pause"] --> A1["Etapa 1b: corrigir cancel cross-instance e escrever testes de caracterizacao"]
    A1 --> B1["S0-1: interface JobQueue e claim com lease atras de flag legacy shadow new"]
    B1 --> B2["S0-2: cancel_requested, pause_requested, deadline_at, prioridade"]
    B2 --> B3["S0-3: drenagem em SIGTERM e reaper periodico"]
    B3 --> B4["S0-4: limitador global de RPM no cliente LLM"]
    B4 --> B5["S0-5: API e worker em Deployments separados, perfil transcribe se preciso"]
    B5 --> B6["S0-6: testes de falha e de concorrencia; operar 2 a 3 workers e medir"]
    B6 --> G{"Gatilhos de evolucao?"}
    G -- "Nao" --> F["Manter S0"]
    G -- "Sim, Dell aprova RabbitMQ" --> S1["Trilha S1: claim vira task.delay, catalogo e flags permanecem"]
    G -- "Sim, workflows longos centrais" --> S3["Trilha S3: PoC de Temporal ou Hatchet"]
```

Ajustes etapa a etapa (o que muda em relação às 10 etapas da seção 2):

| Etapa original | Ajuste |
|---|---|
| 1. Identificação | **Parcialmente concluída** pela análise de código. Resta: reverificar citações, medir cobertura sobre `jobs.py`, `scheduler.py`, `persistence.py`, `transcription_progress.py` (2.527 LOC), volume/SLA/tipos de job, subquestões de pause ([[Decisao-Definicao-de-Pause]]) |
| 2. Modelo de dados | Evoluir `jobs` com colunas (`lease_until`, `cancel_requested`, `pause_requested`, `priority`, `deadline_at`, `attempt`) e índice `(status, priority, created_at)`; tabela `rate_limiter`. Revisão do DBA; checar RCSI e o hint `READCOMMITTEDLOCK` |
| 3. Infraestrutura | S0 não precisa de serviço novo: um Deployment de worker com a mesma imagem. Respostas da Dell só bloqueiam as trilhas S1/S3 |
| 4. Integração FastAPI | Interface `JobQueue` + flag `legacy|shadow|new` por tipo (hoje só "análise manual" e "análise agendada"); preservar rotas e `JobResponse` |
| 5. Workers externos | Em S0, o worker é o mesmo código do runner em outro Deployment; **desacoplar** `dependencies.py`, `jobs.py`, `main.py`, `transcription_progress.py`; Whisper e modelos: definir perfil (pod 4-8 Gi hoje) |
| 6. Agendamentos | Opcional em S0 (trava única já existe); CronJob é troca de gatilho. Reaproveitar `day_window`/`due_business_dates` (DST e catch-up) |
| 7. Status e progresso | Contrato já existe; mover o progresso de transcrição para o banco |
| 8. Retry, timeout, cancelamento | **Preservar** pause/cancel de execução; adicionar flags no banco, timeout e prioridade; limitador de RPM global; retry de job manual (hoje o usuário usa Play) |
| 9. Testes de falha | Incluir: cancel de job em outra instância, dois workers disputando o claim, SIGTERM com checkpoint, 429 do gateway LLM com N workers, OOM do worker com Whisper |
| 10. Desativação | Em S0 não há "legado a remover" no sentido da rodada 1: remove-se o semáforo por processo e a dependência de `BackgroundTasks` para execução; a recuperação no startup permanece como rede de segurança |

### 9.3 Riscos novos que entram no plano

Cancel cross-instance, RPM global do LLM, Whisper e modelos no worker, `READPAST` com RCSI, topic runs que não retomam e SIGTERM sem drenagem: ver os riscos R27 a R35 em [[Riscos]] (R33 a R35: armazenamento/objetos K8s, imagem nova e RFC, sem permissão de API do K8s; fonte [[Pendencias-Infraestrutura]], evidência indireta). O pipeline só aplica `secret, configmap, deployment, service`: S0 cabe nisso (segundo Deployment, thread de agenda mantida); CronJob, StatefulSet e PVC não foram testados. Complexidade de migração medida ([[AVALIACAO_MIGRACAO_JOBS]] §7): S2 3,40 (média) < S1 3,90 (alta) < S3 4,35 (muito alta); confiança média-baixa; sem estimativa de horas.
