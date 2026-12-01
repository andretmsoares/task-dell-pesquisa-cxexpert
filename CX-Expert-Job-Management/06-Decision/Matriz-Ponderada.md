---
title: Matriz Ponderada
type: decision
category: decision
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - decisao
  - matriz-ponderada
  - sensibilidade
sources:
  - https://docs.temporal.io/temporal-service/persistence
  - https://docs.celeryq.dev/en/stable/userguide/workers.html
  - https://docs.hatchet.run/home/cron-runs
  - https://kubernetes.io/docs/concepts/workloads/controllers/job/
---

# Matriz de Decisão Ponderada

Critérios e justificativa dos pesos: [[Criterios-de-Decisao]]. Células de origem: [[Matriz-Comparativa]]. Saída: [[Shortlist]] e [[Recomendacao-Arquitetural]].

> [!warning] Como ler
> Notas 1-5 são **julgamento do agente `[INFERENCIA]`** a partir das notas dos outros agentes; não são medições. Uma nota ±1 em um critério de peso 20 move o total em 0,20. Diferenças menores que ~0,3 devem ser lidas como **empate técnico**. Nada aqui é confirmado na Dell (`[DELL-NAO-CONFIRMADO]`).

> [!info] Atualização pós-análise do código (2026-11-17)
> As seções 3 a 6 abaixo são a **rodada 1** (sem acesso ao código) e ficam preservadas para rastreabilidade. A análise do código real ([[AVALIACAO_MIGRACAO_JOBS]]) mudou premissas e notas: ver a **seção 7**, que traz a opção S0, as notas alteradas com o motivo, os cenários A e B recalculados e a sensibilidade revisada. Onde as seções 3 a 6 divergirem da seção 7, vale a seção 7.

## 1. Fórmula

`Total = Σ (peso_i × nota_i) / 100`, com pesos somando 100. Colunas: V viabilidade Dell, R requisitos críticos, F confiabilidade, O simplicidade operacional (5 = simples), S encaixe com SQL Server, M migração/FastAPI, B observabilidade, T manutenibilidade/maturidade, C custo/licença.

"Fila própria SQL Server + CronJob" = workers (Deployment separado da API) que fazem claim em tabela de jobs no SQL Server com `UPDLOCK, READPAST` (ver [[Idempotencia]] 3.5) + K8s CronJob para disparos; é código próprio, não um produto. "K8s Jobs (+Kueue)" é um Job por análise.

## 2. Justificativa das notas (resumo; base nas notas das ferramentas)

| Alternativa | Notas que merecem explicação |
|---|---|
| Celery+RabbitMQ | R=3: cancel em execução só por `terminate`, sem limite por tipo/pause nativos, PENDING ambíguo. F=4: `acks_late` + quorum + reconciliação, mas padrões são at-most-once e quorum descarta após 20 redeliveries. O=2: 4-5 componentes (broker, workers, Beat, Flower, backend). T=5: maduro (5.7.0, BSD-3 confirmada). |
| Celery+Redis | F=3: RDB/AOF, eviction, visibility timeout 1 h. C=3: licença do Redis depende da versão (BSD até 7.2; RSAL/SSPL/AGPL depois). |
| Procrastinate | R=4: cron sem duplicar (banco), cancel cooperativo, locks; sem pause/timeout/UI. S=2: exige PostgreSQL, sem transação conjunta com SQL Server. B=2: sem UI/métricas. |
| Dramatiq+RabbitMQ | R=2: cron, cancel e UI dependem de terceiros. C=3: LGPL-3.0+ (parecer jurídico). |
| RQ | F=2: abandonado vai para Failed, sem reexecução; R=2. |
| Temporal | R=5, F=5 (event history, schedules, cancel, pause 1.30+, queries). O=1 (4 serviços + banco não-SQL Server). S=2. M=2 (determinismo, novo paradigma). V=1 em A (banco + 4 serviços). |
| Hatchet | R=4 (CEL concurrency, cron, UI, métricas; cron só UTC, 3 prioridades, pause não verificado). T=2 (0.x, comunidade pequena). |
| Argo | V=1 em A (CRDs). R=3: limites bons, mas sem progresso, pod por job, integração FastAPI por REST. |
| K8s Jobs | R=2: sem fila/prioridade/limite global sem Kueue; sem API de negócio. |
| Fila própria | V=5, S=5, O=4, C=5. M=2, T=2, B=2: recria o que o backend já faz, só que fora do processo da API; exige testes de resiliência próprios. R=3 e F=3 assumem implementação cuidadosa (lease, fencing, reaper). **[Rodada 1; parcialmente obsoleto: o código já tem persistência, heartbeat, recovery e trava única, então M e R mudam na seção 7.]** |
| Prefect | V=1 (server + Postgres), S=2; cancelamento depende do worker. |
| Airflow | O=1, S=1 (MSSQL removido no 2.9.0), foco em pipelines batch. |

## 3. Cenário A: poucos componentes (pesos V20 R20 F15 O12 S8 M8 B6 T7 C4)

Nota de V em A: nº de serviços novos e necessidade de CRDs. 5 = nenhum; 3 = um broker comum; 2 = banco PostgreSQL novo + componente; 1 = banco + vários serviços ou CRDs.

| Alternativa | V | R | F | O | S | M | B | T | C | Total |
|---|---|---|---|---|---|---|---|---|---|---|
| Fila própria SQL Server + CronJob | 5 | 3 | 3 | 4 | 5 | 2 | 2 | 2 | 5 | **3,55** |
| Celery + RabbitMQ | 3 | 3 | 4 | 2 | 3 | 4 | 4 | 5 | 4 | **3,35** |
| Celery + Redis | 3 | 3 | 3 | 3 | 3 | 4 | 4 | 5 | 3 | **3,28** |
| Temporal | 1 | 5 | 5 | 1 | 2 | 2 | 4 | 5 | 3 | **3,10** |
| Hatchet | 2 | 4 | 4 | 3 | 2 | 3 | 4 | 2 | 4 | **3,10** |
| K8s Jobs (+Kueue) | 3 | 2 | 3 | 4 | 4 | 2 | 2 | 5 | 5 | **3,08** |
| Dramatiq + RabbitMQ | 3 | 2 | 4 | 3 | 3 | 3 | 3 | 3 | 3 | **2,95** |
| Procrastinate | 2 | 4 | 3 | 3 | 2 | 3 | 2 | 3 | 5 | **2,94** |
| RQ | 3 | 2 | 2 | 4 | 3 | 3 | 3 | 3 | 4 | **2,81** |
| Argo Workflows | 1 | 3 | 4 | 2 | 3 | 2 | 3 | 4 | 4 | **2,66** |
| Prefect | 1 | 3 | 3 | 3 | 2 | 3 | 4 | 4 | 3 | **2,65** |
| Airflow | 1 | 2 | 4 | 1 | 1 | 2 | 4 | 5 | 4 | **2,31** |

Conta de exemplo, Celery+RabbitMQ: 20×3 + 20×3 + 15×4 + 12×2 + 8×3 + 8×4 + 6×4 + 7×5 + 4×4 = 60+60+60+24+24+32+24+35+16 = 335, logo 3,35.
Fila própria: 20×5 + 20×3 + 15×3 + 12×4 + 8×5 + 8×2 + 6×2 + 7×2 + 4×5 = 100+60+45+48+40+16+12+14+20 = 355, logo 3,55.

Leitura: em A, "fila própria" e "Celery + RabbitMQ" ficam a 0,20 de distância, **empate técnico**. A fila própria ganha por V e S (zero componente novo); Celery ganha em T, M, B e F. Temporal e Hatchet só aparecem com R alto e V baixo. Procrastinate é penalizado em A porque exige um PostgreSQL novo e tem pouca observabilidade.

## 4. Cenário B: liberdade de instalar (pesos V8 R25 F20 O10 S5 M8 B8 T12 C4)

Nota de V em B: CRDs permitidos, PostgreSQL disponível; 5 = nenhum componente novo; 4 = broker comum; 3 = banco + serviços via Helm/operador; 2 = banco + vários serviços ou licença/SaaS problemática.

| Alternativa | V | R | F | O | S | M | B | T | C | Total |
|---|---|---|---|---|---|---|---|---|---|---|
| Temporal | 3 | 5 | 5 | 1 | 2 | 2 | 4 | 5 | 3 | **3,89** |
| Celery + RabbitMQ | 4 | 3 | 4 | 2 | 3 | 4 | 4 | 5 | 4 | **3,62** |
| Celery + Redis | 4 | 3 | 3 | 3 | 3 | 4 | 4 | 5 | 3 | **3,48** |
| Hatchet | 3 | 4 | 4 | 3 | 2 | 3 | 4 | 2 | 4 | **3,40** |
| Procrastinate | 3 | 4 | 3 | 3 | 2 | 3 | 2 | 3 | 5 | **3,20** |
| Argo Workflows | 3 | 3 | 4 | 2 | 3 | 2 | 3 | 4 | 4 | **3,18** |
| Fila própria SQL Server + CronJob | 5 | 3 | 3 | 4 | 5 | 2 | 2 | 2 | 5 | **3,16** |
| K8s Jobs (+Kueue) | 4 | 2 | 3 | 4 | 4 | 2 | 2 | 5 | 5 | **3,14** |
| Prefect | 2 | 3 | 3 | 3 | 2 | 3 | 4 | 4 | 3 | **3,07** |
| Dramatiq + RabbitMQ | 4 | 2 | 4 | 3 | 3 | 3 | 3 | 3 | 3 | **3,03** |
| Airflow | 2 | 2 | 4 | 1 | 1 | 2 | 4 | 5 | 4 | **2,85** |
| RQ | 4 | 2 | 2 | 4 | 3 | 3 | 3 | 3 | 4 | **2,77** |

Conta, Temporal: 8×3 + 25×5 + 20×5 + 10×1 + 5×2 + 8×2 + 8×4 + 12×5 + 4×3 = 24+125+100+10+10+16+32+60+12 = 389, logo 3,89.

Leitura: em B o Temporal lidera com 0,27 sobre Celery+RabbitMQ, valor perto do limite de ruído. A vantagem vem de R e F (nota 5), e quase toda se perde se o peso de O (complexidade) subir (seção 5). Hatchet fica atrás de Celery por T (0.x).

## 5. Análise de sensibilidade

Cada linha altera os pesos (sempre normalizados para soma 100) e mostra as 4 primeiras posições.

| Variante | Pesos (V R F O S M B T C) | Top 4 |
|---|---|---|
| A base | 20 20 15 12 8 8 6 7 4 | Fila própria 3,55; C+RMQ 3,35; C+Redis 3,28; Temporal/Hatchet 3,10 |
| A, pesos iguais | 11 em cada | C+RMQ 3,56; Fila própria 3,44; C+Redis 3,44; K8s Jobs 3,33 |
| A, viabilidade dominante | 35 15 10 10 8 7 4 7 4 | Fila própria 3,86; C+RMQ 3,29; C+Redis 3,25; K8s Jobs 3,14 |
| A, SQL Server dominante | 20 16 12 10 20 8 4 6 4 | Fila própria 3,80; C+RMQ 3,30; C+Redis 3,24; K8s Jobs 3,22 |
| A, requisitos dominantes, viabilidade baixa | 8 30 20 8 6 8 6 10 4 | **Temporal 3,80**; C+RMQ 3,50; Hatchet 3,36; C+Redis 3,34 |
| A, confiabilidade dominante | 15 15 30 10 6 6 5 7 4 (soma 98, normalizado) | C+RMQ 3,50; Temporal 3,48; Fila própria 3,43; Hatchet 3,27 |
| B base | 8 25 20 10 5 8 8 12 4 | Temporal 3,89; C+RMQ 3,62; C+Redis 3,48; Hatchet 3,40 |
| B, pesos iguais | 11 em cada | C+RMQ 3,67; C+Redis 3,56; K8s Jobs 3,44; Fila própria 3,44 |
| B, simplicidade operacional alta | 8 18 15 25 5 8 6 11 4 | C+Redis 3,44; C+RMQ 3,38; K8s Jobs 3,36; Fila própria 3,34 (Temporal sai do top 4) |

Conclusões da sensibilidade:
1. **[Retirada na rodada 2, ver seção 7.9 e item 3 da lista final] Celery+RabbitMQ aparece no top 2 em todas as 9 variantes**; é a alternativa mais robusta à escolha de pesos `[INFERENCIA]`. Ele nunca é imbatível; perde para "fila própria" quando V ou S dominam, e para Temporal quando R/F dominam e O pesa pouco.
2. **Temporal vence apenas quando o peso de complexidade operacional e viabilidade é baixo.** Se a equipe for pequena ou a Dell exigir banco extra aprovado, ele cai.
3. **"Fila própria" vence quando a viabilidade Dell é tudo.** Seu ponto fraco (T=2, M=2) não aparece se o horizonte for curto; mas ele reintroduz exatamente a dívida descrita em [[Problema-Atual]].
4. Se "Dell não confirmada" for tratado como risco explícito, o resultado correto **não é um vencedor único** e sim uma árvore de decisão: ver [[Recomendacao-Arquitetural]].
5. Redis vs RabbitMQ: a diferença é pequena (0,07 a 0,14). Decide-se pela disponibilidade, licença do Redis e garantias de persistência, não pela nota.
6. Procrastinate sobe de 2,94 (A) para 3,20 (B). Se a Dell tiver PostgreSQL gerenciado e **não** tiver Redis/RabbitMQ, a nota de V dele sobe para 4 e ele chega a ~3,3 em A `[INFERENCIA]`, comparável a Celery. É a alternativa 1 do Plano B.

## 6. Limitações desta matriz
- Notas de F e R de Dramatiq, Procrastinate, Hatchet, Argo e Prefect vêm de leitura de documentação, sem PoC. Falta o [[Plano-de-Benchmark]].
- Custos monetários não entram quantitativamente (sem dados Dell; ver [[Licencas-e-Custos]]).
- Não há medida de esforço real de migração: depende da análise do repositório ([[Avaliacao-Devin]]). **[Atualização: a análise do código foi feita por leitura; ver seção 7.7 e as ressalvas de confiança média-baixa.]**

## 7. Atualização pós-análise do código (2026-11-17)

Fonte dos fatos de código: [[AVALIACAO_MIGRACAO_JOBS]] (dado interno, feito por outro agente; **citações de arquivo e linha não reverificadas aqui**, suíte não executada, cobertura não medida, confiança média-baixa, Dell não confirmada). Opção nova: [[Opcao-Endurecer-Codigo-Atual]] (S0). Notas de apoio: [[Limite-Global-de-Taxa-LLM]], [[Cancelamento-e-Pausa-Cooperativos]], [[Workers-com-Modelos-Locais]].

> [!warning] Continua sendo julgamento, não medição
> Todas as notas 1-5 abaixo são `[INFERENCIA]` do agente de decisão, o mesmo que fez a rodada 1. Mudar uma nota por causa da evidência do código é legítimo, mas **a escolha de quais notas mudar também é julgamento**, e há risco de viés (ver 7.8). Nenhum número desta seção foi medido em teste, benchmark ou na Dell.

### 7.1 O que o código mudou (fato confirmado por leitura x consequência para as notas)

| Premissa do briefing / rodada 1 | O que a leitura do código mostra `[fonte: AVALIACAO_MIGRACAO_JOBS]` | Consequência para a matriz `[INFERENCIA]` |
|---|---|---|
| "Jobs se perdem em restart" | Tabela `jobs` com `owner_id`/`heartbeat_at`; `recover_interrupted` no startup; retomada por checkpoint (`_load_resume_state`) | A dor "perda de jobs" é **menor** do que se supunha: o ganho de F ao trocar de ferramenta é menor. Não altera a nota F de cada ferramenta (F mede o que a ferramenta entrega), mas reduz o peso defensável de F (ver variante A8 em 7.6) |
| "Agendamento pode duplicar com réplicas" | Índice único `(schedule_name, business_date)` + `INSERT` com `IntegrityError` | Dor menor; o "Beat duplicado" do desenho S1 já tem solução no código. Reduz o ganho de Procrastinate/Temporal Schedules |
| "Pause de execução é desejável" | Pause/resume/cancel **de execução em curso** já existem (cooperativos, `_JobSignal`, `signal.check()`), só na instância dona | Vira **requisito a preservar**. Pesa contra Temporal (pause nativo interrompe a Activity e exige checkpoint, não "congela": [[Cancelamento-e-Pausa-Cooperativos]]) e a favor de flags no catálogo (S0/S1/S2) |
| Lacunas reais | 1 réplica/1 worker forçado; cancel cross-instance só muda o banco; sem timeout nem prioridade; sem drenagem em SIGTERM; RPM do LLM por processo (45); Whisper no mesmo processo (pod 4-8 Gi); RCSI desligado | São o que qualquer opção precisa resolver. Nenhuma ferramenta resolve RPM global nem modelos locais sozinha ([[Limite-Global-de-Taxa-LLM]], [[Workers-com-Modelos-Locais]]) |
| "Migração incremental simples" (M) | Complexidade de migração: S2 3,40 (média) < S1 3,90 (alta) < S3 4,35 (muito alta), ordem estável nos 3 cenários de sensibilidade do Devin; confiança média-baixa | M de S1 e S3 era otimista; M de S2 era pessimista (muito do que seria "recriado" já existe) |

### 7.2 Notas alteradas (cada uma com o motivo)

Só mudou o que a evidência de código sustenta. Todas as demais notas das seções 3 e 4 ficam como estavam (inclusive Dramatiq, RQ, Argo, Prefect, Airflow, Procrastinate, Hatchet e K8s Jobs, que o Devin **não** avaliou).

| Alternativa | Critério | Antes | Depois | Por quê |
|---|---|---|---|---|
| Fila própria (S2) | M | 2 | 3 | O Devin dá a S2 a menor complexidade (3,40): reaproveita `jobs`, heartbeat, recovery e trava única; só falta o módulo de claim, retry/timeout e separação API/worker |
| Fila própria (S2) | R | 3 | 4 | Pause/cancel de execução em curso, status/progresso e cron sem duplicar **já existem** e seriam preservados; a nota 3 supunha construir tudo do zero. Fica 4 e não 5 por falta de UI, retry genérico e limite global (RPM) |
| Celery + RabbitMQ | M | 4 | 3 | S1 tem complexidade 3,90 (alta): 18 arquivos, 12 componentes novos, desacoplar ≥ 4 arquivos de singletons de processo, RabbitMQ novo; "migração incremental" continua possível, mas não é simples |
| Celery + Redis | M | 4 | 3 | Mesmo motivo (variante de S1; o Devin avaliou S1 com RabbitMQ, Redis não foi medido) |
| Temporal | M | 2 | 1 | S3 tem complexidade 4,35 (muito alta): reescrever o pipeline de 4 pools e 100 threads em Activities com heartbeat; espelho do status no SQL Server; PostgreSQL novo |
| Temporal | R | 5 | 4 | O pause "nativo" só interrompe a Activity no próximo heartbeat e exige checkpoint próprio (já existente no código, em outro formato); a vantagem sobre flags é menor do que na rodada 1. **Julgamento sensível**: se uma PoC provar pause equivalente ao atual, R volta a 5 (efeito na sensibilidade, 7.6) |

### 7.3 Opção S0 (endurecer o código atual): notas e justificativa

Definição, o que resolve e o que não resolve: [[Opcao-Endurecer-Codigo-Atual]]. S0 é essencialmente S2 aplicada de forma incremental, **sem** módulo de fila separado; as duas **não são independentes** (nunca somar nem contar como duas "opiniões"). Mesmos critérios e pesos das seções 3 e 4.

| Critério | Nota S0 | Justificativa (fato do código ou julgamento) |
|---|---|---|
| V Viabilidade Dell | 5 | Nenhum serviço novo, nenhum CRD; usa o SQL Server e o Deployment já existentes (CronJob é opcional). Ressalva: carga e colunas novas dependem do DBA `[DELL-NAO-CONFIRMADO]` |
| R Requisitos críticos | 4 | Já atende pause/resume e cancel de execução (cooperativos), status/progresso, exclusão, cron sem duplicar. Faltam e são construíveis: cancel/pause cross-instance por flag, limite global de jobs (contagem no claim), timeout, prioridade. Não é 5: sem retry genérico/DLQ, sem limite global de RPM pronto e sem UI |
| F Confiabilidade | 3 | Há heartbeat, recovery e checkpoint por conversa (bom), mas faltam claim atômico com fencing, drenagem em SIGTERM e testes de concorrência; cobertura não medida. Fica em 3 por prudência (sensibilidade F=4 em 7.6) |
| O Simplicidade operacional | 4 | Sem componente de estado novo; 2 Deployments da mesma imagem (API e worker). Perde 1 ponto por manter o runner e por polling no banco |
| S Encaixe com SQL Server | 5 | É o próprio SQL Server (`UPDLOCK, READPAST` documentados para fila em tabela; com RCSI desligado funciona direto, com RCSI ligado exige `READCOMMITTEDLOCK`: [[Opcao-Endurecer-Codigo-Atual]]) |
| M Migração/FastAPI | 4 | Menor mudança de todas (subconjunto das mudanças de S2); mas separar API e worker ainda exige desacoplar `dependencies.py`, `jobs.py`, `main.py` e `transcription_progress.py` |
| B Observabilidade | 2 | Já há listagem e progresso por API, mas sem UI de filas, sem métricas prontas e sem histórico de tentativas padronizado |
| T Manutenibilidade/maturidade | 2 | Código próprio, bus factor e risco de "Celery incompleto" ([[Opcao-Endurecer-Codigo-Atual]] seção 5). Mitigação: interface `JobQueue.claim/ack/nack` |
| C Custo/licença | 5 | Só infraestrutura existente; sem licença nova |

### 7.4 Cenário A revisado (pesos V20 R20 F15 O12 S8 M8 B6 T7 C4)

| Alternativa | V | R | F | O | S | M | B | T | C | Total | Antes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **S0 Endurecer código atual** (nova) | 5 | 4 | 3 | 4 | 5 | 4 | 2 | 2 | 5 | **3,91** | n/a |
| Fila própria SQL Server + CronJob (S2) | 5 | 4 | 3 | 4 | 5 | 3 | 2 | 2 | 5 | **3,83** | 3,55 |
| Celery + RabbitMQ | 3 | 3 | 4 | 2 | 3 | 3 | 4 | 5 | 4 | **3,27** | 3,35 |
| Celery + Redis | 3 | 3 | 3 | 3 | 3 | 3 | 4 | 5 | 3 | **3,20** | 3,28 |
| Hatchet (sem mudança) | 2 | 4 | 4 | 3 | 2 | 3 | 4 | 2 | 4 | **3,10** | 3,10 |
| K8s Jobs (+Kueue) (sem mudança) | 3 | 2 | 3 | 4 | 4 | 2 | 2 | 5 | 5 | **3,08** | 3,08 |
| Dramatiq + RabbitMQ (sem mudança) | 3 | 2 | 4 | 3 | 3 | 3 | 3 | 3 | 3 | **2,95** | 2,95 |
| Procrastinate (sem mudança) | 2 | 4 | 3 | 3 | 2 | 3 | 2 | 3 | 5 | **2,94** | 2,94 |
| Temporal | 1 | 4 | 5 | 1 | 2 | 1 | 4 | 5 | 3 | **2,82** | 3,10 |
| RQ, Argo, Prefect, Airflow (sem mudança) | | | | | | | | | | 2,81; 2,66; 2,65; 2,31 | idem |

Contas: **S0** = 20×5 + 20×4 + 15×3 + 12×4 + 8×5 + 8×4 + 6×2 + 7×2 + 4×5 = 100+80+45+48+40+32+12+14+20 = 391, logo 3,91. **S2** = 100+80+45+48+40+24+12+14+20 = 383, logo 3,83. **Celery + RabbitMQ** = 60+60+60+24+24+24+24+35+16 = 327, logo 3,27. **Temporal** = 20+80+75+12+16+8+24+35+12 = 282, logo 2,82.

Leitura: em A, S0 e S2 (mesma família) ficam ~0,6 pontos acima do Celery + RabbitMQ. Diferença maior que o ruído de ~0,3, mas **vem principalmente de V e S**, ou seja, de "não adicionar componente", que o cenário A premia por construção.

### 7.5 Cenário B revisado (pesos V8 R25 F20 O10 S5 M8 B8 T12 C4)

| Alternativa | V | R | F | O | S | M | B | T | C | Total | Antes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **S0 Endurecer código atual** (nova) | 5 | 4 | 3 | 4 | 5 | 4 | 2 | 2 | 5 | **3,57** | n/a |
| Temporal | 3 | 4 | 5 | 1 | 2 | 1 | 4 | 5 | 3 | **3,56** | 3,89 |
| Celery + RabbitMQ | 4 | 3 | 4 | 2 | 3 | 3 | 4 | 5 | 4 | **3,54** | 3,62 |
| Fila própria SQL Server + CronJob (S2) | 5 | 4 | 3 | 4 | 5 | 3 | 2 | 2 | 5 | **3,49** | 3,16 |
| Celery + Redis | 4 | 3 | 3 | 3 | 3 | 3 | 4 | 5 | 3 | **3,40** | 3,48 |
| Hatchet (sem mudança) | 3 | 4 | 4 | 3 | 2 | 3 | 4 | 2 | 4 | **3,40** | 3,40 |
| Procrastinate; Argo; K8s Jobs; Prefect; Dramatiq; Airflow; RQ (sem mudança) | | | | | | | | | | 3,20; 3,18; 3,14; 3,07; 3,03; 2,85; 2,77 | idem |

Contas: **S0** = 8×5 + 25×4 + 20×3 + 10×4 + 5×5 + 8×4 + 8×2 + 12×2 + 4×5 = 40+100+60+40+25+32+16+24+20 = 357, logo 3,57. **Temporal** = 24+100+100+10+10+8+32+60+12 = 356, logo 3,56. **Celery + RabbitMQ** = 32+75+80+20+15+24+32+60+16 = 354, logo 3,54.

Leitura: em B há **empate técnico de três vias** (S0 3,57; Temporal 3,56; Celery + RabbitMQ 3,54; spread de 0,03). A matriz **não** separa as três em B. A liderança do Temporal da rodada 1 (3,89) desaparece com as duas notas alteradas.

### 7.6 Sensibilidade revisada

Top 4 de cada variante (pesos normalizados para soma 100; a variante "confiabilidade dominante" soma 98 e foi dividida por 98). Contas feitas com as notas revisadas de 7.4 e 7.5.

| Variante | Pesos (V R F O S M B T C) | Top 4 |
|---|---|---|
| A base revisada | 20 20 15 12 8 8 6 7 4 | S0 3,91; S2 3,83; C+RMQ 3,27; C+Redis 3,20 |
| A, pesos iguais | média simples | S0 3,78; S2 3,67; C+RMQ 3,44; C+Redis = K8s Jobs 3,33 |
| A, viabilidade dominante | 35 15 10 10 8 7 4 7 4 | S0 4,15; S2 4,08; C+RMQ 3,22; C+Redis 3,18 |
| A, SQL Server dominante | 20 16 12 10 20 8 4 6 4 | S0 4,12; S2 4,04; C+RMQ = K8s Jobs 3,22; C+Redis 3,16 |
| A, requisitos dominantes, viabilidade baixa | 8 30 20 8 6 8 6 10 4 | S0 3,66; S2 3,58; C+RMQ = Temporal 3,42 (Hatchet 3,36). **Se R do Temporal voltar a 5: Temporal 3,72, passa S0** |
| A, confiabilidade dominante | 15 15 30 10 6 6 5 7 4 (÷98) | S0 3,70; S2 3,64; C+RMQ 3,44; Temporal = Hatchet 3,27 |
| **A8, dor revisada (nova)**: F menor, M e T maiores | 20 20 10 12 8 10 6 10 4 | S0 3,90; S2 3,80; C+RMQ 3,28; C+Redis 3,26 |
| B base revisada | 8 25 20 10 5 8 8 12 4 | S0 3,57; Temporal 3,56; C+RMQ 3,54; S2 3,49 |
| B, pesos iguais | média simples | S0 3,78; S2 3,67; C+RMQ 3,56; C+Redis = K8s Jobs 3,44 |
| B, simplicidade operacional alta | 8 18 15 25 5 8 6 11 4 | S0 3,68; S2 3,60; C+Redis = K8s Jobs 3,36; C+RMQ 3,30 |
| **B, R e F dominantes (nova)** | 5 30 25 8 4 6 8 10 4 | **Temporal 3,76**; C+RMQ 3,54; Hatchet 3,53; S0 3,52. Com R do Temporal = 5: 4,06 |
| **S0 pessimista (nova)**: R=3, O=3, M=3 (F=3, T=2) | pesos base | A: S0 3,51 (ainda acima do C+RMQ 3,27); **B: S0 3,14 (abaixo de C+RMQ 3,54 e Temporal 3,56)** |

Conclusões revisadas:
1. **No cenário A (poucos componentes), S0/S2 lideram em todas as variantes testadas**, exceto quando requisitos dominam e o R do Temporal é restaurado a 5. Isso é coerente com a lógica do cenário, não prova superioridade técnica.
2. **No cenário B, não há vencedor robusto**: S0, Temporal e Celery + RabbitMQ ficam empatados na base; Temporal vence quando R e F dominam; S0 vence quando simplicidade operacional pesa; S0 com notas pessimistas perde. Em B a escolha depende de requisitos ainda não confirmados (pause, volume, workflows longos), não da matriz.
3. **Celery + RabbitMQ deixa de ser "top 2 em todas as variantes"**: é top 3 ou 4 nas variantes A (atrás de S0 e S2) e segue competitivo em B. A afirmação robusta da rodada 1 deve ser **retirada** (ver [[Recomendacao-Arquitetural]]).
4. S0 e S2 aparecem juntos no topo porque são quase a mesma coisa; **o que a matriz mostra é "família sem componente novo" contra "ferramenta externa"**, não duas escolhas independentes.
5. Hatchet, Procrastinate e K8s Jobs não foram reavaliados com evidência do código (o Devin não os avaliou); Hatchet tem rate limit global nativo ([[Limite-Global-de-Taxa-LLM]]), o que poderia subir R/F em uma segunda rodada.

### 7.7 Complexidade de migração do Devin: como entra

Scores ([[AVALIACAO_MIGRACAO_JOBS]]): S2 3,40 < S1 3,90 < S3 4,35 (1 = muito baixa, 5 = muito alta); sem veto; ordem estável nos 3 cenários do Devin; **C1-C3 saturam em 5 nas três**, então o poder de discriminação vem de C4, C5, C6 e C9; confiança média-baixa. **S0 não foi avaliado pelo Devin**; é um subconjunto das mudanças de S2, logo `[ESTIMATIVA]` qualitativa: complexidade ≤ à de S2 (não medida).

Duas formas de usar, **ambas apenas como sensibilidade**:

| Uso | Como | Resultado |
|---|---|---|
| Desempate | Regra do próprio Devin: diferença < 0,30 é empate; desempatar por C8 e C9. C8 = 3 nas três; C9: S2 = 2, S1 = 4, S3 = 5 | Em B (empate S0 / Temporal / C+RMQ), o desempate favorece S0/S2, depois Celery + RabbitMQ, depois Temporal |
| Substituir M por (6 − score) | M(S0) = M(S2) = 2,6 `[ESTIMATIVA]`; M(S1) = 2,1; M(S3) = 1,65; demais mantêm M | **A**: S0 = S2 = 3,80; C+RMQ 3,20; C+Redis 3,20; Temporal 2,87. **B**: **Temporal 3,61**; C+RMQ 3,47; S0 = S2 3,46 |

Atenção: a substituição **muda a ordem em B** (Temporal passa à frente) porque a escala do Devin é comprimida (todas "média" a "muito alta") e mapeia S3 em 1,65, mais generoso que o M = 1 que usei, e S0/S2 em 2,6, menos generoso que o M = 3 ou 4. A complexidade de migração mede esforço de mudança, não reutilização do que existe nem risco operacional posterior; por isso **não decide**, só informa. Conta de exemplo (B, Temporal): 24+100+100+10+10+13,2+32+60+12 = 361,2.

### 7.8 Leitura honesta e limites

- **O que a matriz sustenta**: sem componente novo (cenário A), endurecer o código atual é a opção de maior nota e de menor complexidade medida pelo Devin; em B, a matriz não separa S0, Temporal e Celery + RabbitMQ.
- **O que a matriz não sustenta**: que S0 seja melhor a longo prazo (T=2 e B=2 são notas baixas e dependem de disciplina de manutenção); que o Temporal seja ruim (a mudança de R de 5 para 4 é discutível); qualquer conclusão sobre a Dell.
- **Vieses reconhecidos**: (1) *viés de completude* na rodada 1: notas altas em R/F para ferramentas completas assumindo um código pior do que o real; (2) possível *viés de correção excessiva* agora: favorecer S0 por ser a opção "descoberta" mais recente e por R=4 ser generoso; (3) o mesmo agente atribui notas e pesos; (4) V e S pesam 28 em A, o que beneficia por construção quem não adiciona componentes; (5) conta de S0 e S2 dupla na lista de topo.
- **Pendências que mudam as notas**: definição de "pause" (fila, agendamento ou execução; o código mostra execução), volume real e SLA da análise de fim do dia, necessidade de Whisper local, respostas da Dell, cobertura de testes sobre o código de jobs, e se a citação de código procede (não reverificada).
- Decisão e plano faseado: [[Recomendacao-Arquitetural]] e [[Shortlist]]. Critérios: [[Criterios-de-Decisao]].

### 7.9 Evidência indireta de infraestrutura (respostas parciais em Pendencias-Infraestrutura)

Fonte: [[Pendencias-Infraestrutura]] (respostas tiradas do repositório do backend por outro agente, **citações não reverificadas**; mostram o que o CX Expert **usa hoje**, não a política Dell; o que a Dell permite instalar de novo segue `[DELL-NAO-CONFIRMADO]`). Fatos relevantes: base Python aprovada em `harbor.dell.com/devops-images`; imagem nova exige "New DevOps Image" no DevOps360; **nenhuma referência** a Redis, RabbitMQ, PostgreSQL ou Temporal; admin do **namespace**, não do cluster; NetworkPolicy bloqueada; o pipeline só aplica `secret, configmap, deployment, service` (StatefulSet, CronJob, PVC e CRD não testados; CRDs/operadores com bloqueio provável); StorageClass **não confirmada** (hoje `emptyDir`); sem Prometheus (Dynatrace); produção exige RFC ServiceNow com aprovação manual; pacotes PyPI novos são viáveis; SaaS novo tratado como proibido.

**Efeito na ponderação dos cenários** `[INFERENCIA]`: o cenário **A (poucos componentes) é muito mais plausível que o B (CRDs e operadores liberados)**. Duas consequências:
1. **Ajuste de V** (viabilidade) pela evidência: Celery + RabbitMQ e Celery + Redis V 3→2 em A (4→3 em B): imagem nova, StatefulSet/PVC sem StorageClass confirmada, aprovações e RFC; Temporal V em B 3→2 (PostgreSQL novo, vários serviços, armazenamento). S0 e S2 mantêm V=5 (só Deployment, que o pipeline já aplica; o gatilho de agenda atual é thread, sem CronJob), com a ressalva de que um segundo Deployment pode exigir ajuste no job de deploy (não verificado) e de que o DBA ainda decide colunas/polling/RCSI.
2. **Notas recalculadas**: A: S0 3,91; S2 3,83; Celery + RabbitMQ 3,07 (20×2 + 60+60+24+24+24+24+35+16 = 307; antes 3,27); Celery + Redis 3,00; Temporal 2,82. B: S0 3,57; S2 3,49; Temporal 3,48 (8×2 + 100+100+10+10+8+32+60+12 = 348); Celery + RabbitMQ 3,46 (8×3 + 75+80+20+15+24+32+60+16 = 346). Em B, S0 passa a ficar à frente por 0,09 (ainda empate técnico).
3. **Mistura ilustrativa** (probabilidade 80% A / 20% B é **julgamento sem base empírica**, só para mostrar o efeito): S0 3,84; Celery + RabbitMQ 3,15; Temporal 2,95. Com os V ajustados, S0 fica na frente em A e em B (em B por margem de empate técnico), então a mistura não muda a ordem; ela só mostra que a escolha entre S0 e ferramentas externas depende menos da matriz e mais de gatilhos reais.

Limite: isso reforça S0/S2 por **viabilidade**, não por mérito técnico; as notas baixas de S0 em T e B e o risco de manutenção continuam. Se o KOB confirmar StorageClass, StatefulSet e RabbitMQ aprovado, a nota de V de S1 volta a 3.
