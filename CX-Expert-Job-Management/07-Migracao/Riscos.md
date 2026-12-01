---
title: Riscos da Migração
type: research
category: migration
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - riscos
  - migracao
sources:
  - "[[Shortlist]]"
  - "[[Recomendacao-Arquitetural]]"
---

# Riscos da Migração

Parte de [[Plano-de-Migracao]] · Ver [[Impactos-no-Backend]], [[Avaliacao-Devin]], [[Cenarios-de-Falha]], [[Idempotencia]], [[Pendencias-Infraestrutura]], [[Shortlist]].

> [!warning] Probabilidade e impacto são julgamentos qualitativos
> Escalas: Baixa/Média/Alta. São `[INFERENCIA]` sem dados do código ou da Dell. Reclassificar após o relatório do Devin. Donos sugeridos são **papéis**, não pessoas: confirmar com o time.

Soluções: **S1** Celery + RabbitMQ + catálogo ([[Celery]]); **S2** fila própria + CronJob; **S3** [[Temporal]]; **Todas**.

| # | Risco | Prob. | Impacto | Mitigação | Dono sugerido | Solução |
|---|---|---|---|---|---|---|
| R1 | Dependências Dell não confirmadas (RabbitMQ, PostgreSQL, CRDs, `batch/v1`, imagens, SaaS proibido) bloqueiam a etapa 3 `[DELL-NAO-CONFIRMADO]` | Alta | Alto | Enviar as perguntas de [[Pendencias-Infraestrutura]] cedo; decidir pela árvore de [[Recomendacao-Arquitetural]]; começar pelo que independe (etapas 1 e 2) | Líder técnico + contato de plataforma Dell | Todas (S1 e S3 mais; S2 menos) |
| R2 | Perda de jobs na transição (jobs só em memória, restart durante o corte) | Média | Alto | Inventário de persistência (etapa 1); dual-write/shadow; drenagem; reconciliação por `idem_key`; flag por tipo | Dev responsável pela migração | Todas |
| R3 | Jobs duplicados (at-least-once, dois motores ativos, CronJob com 0 ou 2 Jobs, Beat duplicado) | Alta | Alto | `UNIQUE (idem_key)`; claim com fencing por `attempt`; `eod:{data}`; outbox para efeitos externos ([[Idempotencia]]) | Dev backend | Todas |
| R4 | Efeito externo duplicado (chamada paga ao LLM, e-mail) mesmo com job único | Média | Alto | Cache por hash de input; registrar chamada concluída antes do resultado; chave de idempotência no destino | Dev backend | Todas |
| R5 | Cancelamento cooperativo não interrompe análise longa que não checa o flag | Alta | Médio | Checkpoints; `cancel_deadline`; `revoke(terminate=True)` como último recurso; testar cenário | Dev backend | S1, S2 (S3 exige heartbeat) |
| R6 | Pause de execução em curso é requisito, mas não é suportado em S1/S2 | Média | Alto | Esclarecer com produto se é pausa de fila, agendamento ou execução; checkpoint cooperativo; avaliar S3 | Produto + arquiteto | S1, S2 |
| R7 | Job preso em `running` ou "fantasma" (linha criada sem mensagem publicada) | Média | Alto | Lease + heartbeat + reaper; reconciliador republica `queued` ([[Recuperacao-de-Falhas]]) | Dev backend | S1, S2 |
| R8 | Código próprio (dispatcher, reaper, catálogo) vira novo legado difícil de manter | Alta | Médio | Escopo mínimo; testes de concorrência; documentação; revisar se S3/Procrastinate compensam depois | Líder técnico | S1, S2 (S2 pior) |
| R9 | Vendor lock-in e licenças: Temporal (API própria, determinismo), Redis/RabbitMQ, LGPL em Dramatiq (fora da shortlist) | Média | Médio | Catálogo como fonte da verdade (S1 reversível); abstração JobGateway; parecer jurídico; ver [[Licencas-e-Custos]] | Arquiteto + jurídico | S3 (maior), S1 |
| R10 | Quorum queue descarta mensagem após 20 redeliveries; "veneno" some | Baixa | Médio | DLQ configurada; reconciliador marca `failed` por catálogo | SRE | S1 |
| R11 | Carga de polling e heartbeats degrada o SQL Server de negócio | Média | Alto | Intervalos conservadores; índice de despacho; medir; banco separado de jobs se necessário; aprovação do DBA | DBA + dev | S1, S2 (S2 mais) |
| R12 | `READPAST` ineficaz com `READ_COMMITTED_SNAPSHOT`; armadilhas de `MERGE` | Média | Alto | Verificar isolamento; hint `READCOMMITTEDLOCK`; preferir `UPDATE` + `INSERT` com índice único; testes de concorrência | Dev backend + DBA | S1, S2 |
| R13 | SQL Server não suportado como persistência do Temporal: banco novo e operação de 4 serviços | Alta (se S3) | Alto | PoC em homologação; só adotar com requisito de workflow durável; alternativa Hatchet/Procrastinate condicional | SRE + arquiteto | S3 |
| R14 | Curva de aprendizado de Temporal (determinismo, versionamento, replay) | Alta | Médio | Treinamento; começar por um tipo; padrões de versionamento | Líder técnico | S3 |
| R15 | Regressão de comportamento visível (ordem, tempos, status exibidos ao frontend) | Média | Alto | Camada de compatibilidade; testes de contrato; shadow com comparação | QA + dev frontend | Todas |
| R16 | Acoplamento da lógica de análise ao processo da API dificulta extração para workers | Média | Alto | Inventário; refatorar por trás de interface antes de mover; estimativa só após [[Avaliacao-Devin]] `[HIPOTESE]` | Dev backend | Todas |
| R17 | Rollout/queda de pod mata job longo (`terminationGracePeriodSeconds` insuficiente) | Alta | Médio | Ajustar grace period; etapas curtas com checkpoint; `acks_late` + retry | SRE | Todas |
| R18 | Cron perde disparo (>100 perdidos no CronJob; pod fora; Beat parado); atraso não recuperado | Média | Alto | Recuperação de janela perdida; alerta de "EOD não executou"; monitorar `lastScheduleTime` | SRE | S1, S2 (S3 parcial) |
| R19 | Fuso horário/DST do agendamento do fim do dia | Média | Médio | `timeZone` explícito (K8s >= 1.27) ou Temporal timezone; testes de DST | Dev backend | Todas |
| R20 | Beat ou dispatcher com ponto único de falha | Média | Médio | `replicas: 1` com `Recreate` ou `sp_getapplock`; CronJob com `Forbid` | SRE | S1 |
| R21 | Dual-write entre bancos (SQL Server e Temporal/PostgreSQL) sem transação | Média | Alto | Outbox; reconciliador; tratar Temporal como fonte do estado de execução | Arquiteto | S3 |
| R22 | Ferramenta em evolução rápida (Celery 5.7 com metadado de Python inconsistente; Workflow Pause recente) | Média | Médio | Fixar versões; testar upgrades; checar Python 3.11+ | Dev backend | S1, S3 |
| R23 | Falta de testes atuais do ciclo de vida impede detectar regressão `[HIPOTESE]` | Média | Alto | Escrever testes de caracterização na etapa 1; Devin reporta cobertura | QA + dev | Todas |
| R24 | Desativar o legado cedo demais (etapa 10) sem período de observação | Baixa | Alto | Critérios de saída; flag mantida até o último PR; tag do legado | Líder técnico | Todas |
| R25 | Observabilidade insuficiente para diagnosticar jobs distribuídos | Média | Médio | `job_id` em logs e traces; métricas por tipo; Flower/UI Temporal; alertas | SRE | Todas |
| R26 | Segredos e rede (broker, Temporal, mTLS, ingress do Flower) rejeitados por segurança Dell `[DELL-NAO-CONFIRMADO]` | Média | Médio | Envolver segurança cedo; Flower só interno; credenciais por secret | SRE + segurança | S1, S3 |

> [!info] Atualização pós-análise do código (2026-11-17)
> A seção "Atualização pós-análise do código" no fim desta nota reclassifica riscos da rodada 1 com a evidência de [[AVALIACAO_MIGRACAO_JOBS]] (citações **não reverificadas**, confiança média-baixa) e acrescenta os riscos R27 a R32. A tabela acima (rodada 1) foi preservada.

## Riscos de maior prioridade (alta probabilidade ou impacto alto em muitas soluções)

R1, R2, R3, R5, R11, R15, R16. Tratar na etapa 1 e na etapa 3.

## Observações

- Alguns riscos só se materializam por solução: R13 e R14 apenas em S3; R8 é o custo principal de S2; R5 e R6 são a contrapartida de usar fila simples em vez de workflow durável.
- Nenhum risco foi quantificado em horas ou custo; falta dado do código ([[Avaliacao-Devin]]).
- Cenários de teste correspondentes em [[Cenarios-de-Falha]].

## Atualização pós-análise do código (2026-11-17)

Fonte: [[AVALIACAO_MIGRACAO_JOBS]] §9 (`[fonte: AVALIACAO_MIGRACAO_JOBS]`; dado interno, **citações não reverificadas**, suíte não executada). Nova solução avaliada: **S0** (endurecer o código atual, [[Opcao-Endurecer-Codigo-Atual]]). Escalas continuam qualitativas `[INFERENCIA]`.

### Reclassificação de riscos da rodada 1

| Risco | Mudança | Evidência / motivo |
|---|---|---|
| R2 Perda de jobs na transição | Média → **Baixa a Média** | `jobs` persistida, `recover_interrupted`, retomada por checkpoint; a perda é de execução em voo (retomada), não de registro |
| R3 Jobs duplicados | Alta → **Média** | Trava única `(schedule_name, business_date)` e `skip_existing`/upsert por conversa existem; continua alta para execução concorrente em multi-réplica sem claim com lease |
| R5 Cancelamento cooperativo | Alta → **Média** (já existe em memória) | `_JobSignal` e `signal.check()` em pontos seguros; o problema passou a ser R27 (cross-instance) |
| R6 Pause de execução não suportado em S1/S2 | Média/Alto → **Alta para S3 e para qualquer troca que não preserve**; Média para S0/S1 | Pause/resume de execução **já existe** e deve ser preservado (flag no banco lida nos mesmos checkpoints) |
| R12 `READPAST` x RCSI | Média → **Média (condicionante de teste)** | RCSI está desligado segundo a documentação do repositório (`READPAST` funciona direto); com RCSI ligado exige `READCOMMITTEDLOCK`; o risco é esquecer o hint ([[Opcao-Endurecer-Codigo-Atual]]) |
| R16 Acoplamento da análise à API | Média → **Alta** | Singletons em `dependencies.py`, contadores process-wide, `main.py`, `transcription_progress.py`: ≥ 4 arquivos |
| R17 Rollout derruba job longo | Alta → **Alta (confirmada)** | `Recreate`, grace 60 s, sem handler de SIGTERM; recuperação cobre, mas o job é interrompido |
| R23 Falta de testes | Média → **Média (incerta)** | 9 de 70 arquivos de teste tocam o código de jobs; cobertura não medida; suíte exige SQL Server |

### Riscos novos (R27 a R35)

| # | Risco | Prob. | Impacto | Mitigação | Dono sugerido | Solução |
|---|---|---|---|---|---|---|
| R27 | **Cancelar job que roda em outra instância viva só atualiza o banco** (`cancel` grava `cancelled` sem checar `owner_id`; a execução continua e consome LLM) | Alta ao escalar para multi-réplica (latente com 1 réplica) | Alto | Flag `cancel_requested` lida pelo dono; `cancel` checa `owner_id`; reaper conclui se o dono morreu ([[Cancelamento-e-Pausa-Cooperativos]]) | Dev backend | Todas |
| R28 | **Limite global de RPM do LLM**: 45 RPM por processo; com N workers a taxa agregada sobe e o gateway devolve 429; 100 threads por job | Alta com N workers | Alto | Limitador dentro do cliente LLM (bucket no SQL Server ou Redis), mantendo o pacing adaptativo local; mitigação provisória 45/N ([[Limite-Global-de-Taxa-LLM]]). Falta saber se o 45 é do provedor, do gateway ou autoimposto, e se há TPM `[DELL-NAO-CONFIRMADO]` | Dev backend | Todas (Hatchet: rate limit nativo, escopo não confirmado) |
| R29 | **Whisper local e modelos no worker**: `faster-whisper` no mesmo processo, pod 4-8 Gi; N workers = N cópias do modelo; cold start; OOM-kill pode perder o job com `acks_late` | Média | Médio a Alto | Perfis de worker (`analysis` leve, `transcribe` pesado, concorrência 1); carregar o modelo dentro do processo filho; reaper por heartbeat como rede de segurança; medir RAM e carga ([[Workers-com-Modelos-Locais]]) | Dev backend + SRE | Todas |
| R30 | **`READPAST` com RCSI desligado/ligado**: claim por tabela depende do isolamento do banco compartilhado; `READPAST` pode bloquear em índices secundários/FKs; comportamento de `UPDLOCK`+`READPAST` com RCSI ligado não verificado | Média | Médio | Tabela de fila enxuta com índice dedicado; `READCOMMITTEDLOCK` se RCSI for ligado; teste de concorrência com SQL Server real; DBA `[DELL-NAO-CONFIRMADO]` | Dev backend + DBA | S0, S2 |
| R31 | **Topic runs não retomam** (`topic_discovery/runner.py` marca `failed` no recovery) e outros loops em thread (`topic-index`, mix de áudio, data tables) seguem o padrão em processo | Média | Baixo a Médio | Decidir se entram no escopo; reaproveitar o claim/lease se entrarem | Líder técnico | Escopo à parte |
| R32 | **SIGTERM sem drenagem**: rollout interrompe o job em voo; com `Recreate` e grace 60 s, o job só volta no recovery do próximo pod | Alta hoje | Médio | Handler que sinaliza pausa-por-shutdown, grava checkpoint e libera o lease; `terminationGracePeriodSeconds` maior; PDB se houver mais de um worker | SRE + dev | Todas |
| R33 | **Armazenamento e objetos K8s**: StorageClass não confirmada (hoje `emptyDir`; PVC comentado); o pipeline (`devops-k8s-cli`) aplica só `secret, configmap, deployment, service`; StatefulSet, CronJob, PVC e CRD não testados; admin só do namespace | Alta para S1/S3 | Alto | Perguntar ao KOB (`kubectl get storageclass`, `auth can-i`); S0 não precisa de nada disso (só Deployment) | SRE + KOB | S1, S3 (CronJob: S0/S2 opcional) |
| R34 | **Imagem nova e RFC**: imagens de RabbitMQ/PostgreSQL/Temporal exigem processo "New DevOps Image" no DevOps360; produção exige RFC ServiceNow com aprovação manual; sem Prometheus (só Dynatrace) | Alta | Médio | Iniciar cedo; S0 usa a imagem base aprovada | Líder técnico | S1, S3 |
| R35 | **Sem permissão de API do K8s** (`automountServiceAccountToken: false`) e NetworkPolicy bloqueada: criar Jobs por API exigiria Role/RoleBinding; CronJob declarativo evita | Média | Médio | Preferir CronJob declarativo ou thread atual | SRE | S1, S2 (K8s Jobs) |

Fonte de R33 a R35: [[Pendencias-Infraestrutura]] (repositório do backend; citações não reverificadas; evidência do que o projeto usa, não política Dell).

Prioridade atualizada: **R27, R28, R16, R17, R1, R11, R15** (R1: dependências Dell continuam alta e só bloqueiam S1/S3; S0 depende do DBA). Ver também [[Plano-de-Migracao]] seção 9 e [[Recomendacao-Arquitetural]] seção 8.
