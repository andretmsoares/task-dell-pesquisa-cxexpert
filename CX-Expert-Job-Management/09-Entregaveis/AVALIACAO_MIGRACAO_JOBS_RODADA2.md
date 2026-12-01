---
title: Avaliação de migração de jobs, rodada 2 (código real)
type: deliverable
category: migration
status: executed
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - rodada-2
  - s0
  - pause
sources:
  - "[[AVALIACAO_MIGRACAO_JOBS]] (rodada 1, preservada)"
  - "[[Decisao-Definicao-de-Pause]]"
  - "[[Opcao-Endurecer-Codigo-Atual]]"
  - "[[Limite-Global-de-Taxa-LLM]]"
  - "[[Workers-com-Modelos-Locais]]"
---

# Avaliação de migração de jobs, rodada 2

Complementa [[AVALIACAO_MIGRACAO_JOBS]] (preservada, não sobrescrita). Escopo: as cinco perguntas da segunda rodada, em **somente leitura** sobre o repositório `genesys-data-analysis`. Nada foi alterado no repositório; a suíte de testes e qualquer job **não** foram executados; **não houve acesso ao banco nem ao cluster** (o `.env` do clone não foi aberto). Onde um item exige banco ou cluster, está registrado como não medido e há consulta pronta (seção 11).

## 1. Resumo executivo

- **Código analisado**: `origin/develop` em `2ea9e522` (2026-11-17). Entre `23ee842b` (rodada 1) e `2ea9e522` mudaram só `app/api/dependencies.py` e `tests/test_auth.py` (`git diff --stat`); nenhum arquivo do footprint de jobs mudou, então as conclusões da rodada 1 continuam válidas.
- **Citações reverificadas**: 78 citações únicas `arquivo:linha` de [[AVALIACAO_MIGRACAO_JOBS]] conferidas por script contra os dois commits: **69 batem e 9 pareciam fora do intervalo por erro do meu script** (mapeou `models.py` para `app/auth/` e `agent_chat.py` para `app/schemas/`); as 9 foram conferidas à mão e batem. **Nenhuma citação de linha estava errada.** Duas **afirmações de conteúdo** precisam de correção (seção 6): o limite de 45 RPM não é o de produção, e o fallback do Whisper está desligado nos três ConfigMaps (mas liga por job).
- **Bug de cancel entre instâncias: real.** `cancel()` grava `cancelled` sem checar `owner_id` (`jobs.py:335-343`). Reproduzido com banco falso, importando a classe real: o cancel numa instância com o dono vivo em outra devolve `True`, grava `cancelled` e não sinaliza ninguém (seção 5). Não é só latente: o próprio código registra o incidente de duas instâncias no mesmo banco em 15/10 (`models.py:382-385`).
- **Achado novo sobre "pausar libera recursos"**: a pausa de hoje só bloqueia a thread do job; **as análises já submetidas ao pool de LLM continuam rodando** e **nada é persistido enquanto pausado** (a colheita roda na thread bloqueada). O slot do semáforo é mantido. Detalhes e tamanho da mudança na seção 3.
- **S0 pontuado** com os mesmos 9 critérios: **S0 mínimo 3,05** e **S0 completo (com as decisões de pause, prioridade com aging e RPM global) 3,30**, contra S2 3,40, S1 3,90 e S3 4,35 da rodada 1. S0 completo e S2 ficam em empate técnico (diferença 0,10 < 0,30), desempatando por C9 a favor do S0. Seção 4.
- **Bandas C1 a C3 saturam e continuam saturando** mesmo recalibradas: o problema é estrutural (todas as soluções tocam os mesmos pontos de integração). Alternativa testada: reduzir os pesos de C1 a C3 e recalibrar; a ordem não muda (seção 8).
- **Cobertura (C8c)**: **não medida** (exige SQL Server real). Faixa estática, que não é cobertura: **piso 48% e teto 98% das linhas** de F. Seção 7.
- **RPM do LLM**: o 45 é o padrão do código e o início em dev/hml; **produção começa em 150, adaptativo até 600**. A cota é do gateway da Dell, **medida e não publicada**, e existe limite de **tokens** (erro `429 Token limit exceeded`). O limitador vive em `llm_client.py:73-148` (um por processo). Seção 9.
- **Whisper**: padrão `whisper-tiny` com `int8` (peso de 75,5 MB no Hugging Face); fallback de job **desligado** em dev, hml e prd, mas o formulário permite ligar por job. Memória real **não medida**. Seção 10.
- **Volume e duração**: sem banco, a saída é a consulta pronta (seção 11) mais evidências indiretas da documentação (~81 mil conversas/dia na organização, jobs de 4,2 mil, 8,6 mil e 25 mil conversas, um job de ~17 h).

## 2. O que foi lido para dar contexto

Lidos integralmente: `README`, `Home`, `Research-Overview`, `Arquitetura-Atual-CX-Expert`, `Problema-Atual`, `Requisitos-Funcionais` e `-Nao-Funcionais`, `Decisao-Definicao-de-Pause`, `Opcao-Endurecer-Codigo-Atual`, `Limite-Global-de-Taxa-LLM`, `Workers-com-Modelos-Locais`, `Cancelamento-e-Pausa-Cooperativos`, `Avaliacao-Devin` (metodologia e seção 13) e `Recomendacao-Arquitetural` (seções 1 a 8). **Não li linha a linha** os catálogos por ferramenta (`02-Task-Queues`, `03-Workflow-Orchestration`), as listas de referências (`08-Referencias`, `Instrucoes-Originais`, `Instruções.md`, o `ANALISE_GERENCIAMENTO_JOBS_CX_EXPERT` de 214 KB) nem as matrizes (`Matriz-Ponderada` só nos títulos). Nada disso muda as respostas desta rodada, que dependem do código.

## 3. Definição de pause: as sete perguntas

### 3.1 Já existe "pausar agendamento" como ação distinta?

**Não.** Só existe `PUT /api/v1/analysis/schedule` com o campo `enabled` (`routes_analysis.py:121-126`; `schemas/api.py` `ScheduleConfigRequest.enabled`) e o interruptor On/Off da tela (`ScheduleSettings/index.tsx:233-241`). Detalhes que importam para o desenho:

- `enabled=false` apenas faz o laço **não chamar `tick()`** (`scheduler.py:201-210`). Não registra nada na tabela.
- **Reabilitar dispara catch-up**: `tick()` percorre `due_business_dates` a cada passada (`scheduler.py:250-260`, `83-95`), que devolve os últimos `auto_analysis_catchup_days` dias fechados (padrão 3, limitado a 1..30 em `scheduler.py:462`). Ou seja, **o "desligar e ligar" de hoje já se comporta como uma pausa com catch-up**, e o catch-up não é só no startup, como a descrição do campo diz (`schemas/api.py`: "upon startup"): roda em todo passe.
- `/api/v1/analysis/schedule` está em `ADMIN_WRITE_PREFIXES` (`dependencies.py:143-148`): **só admin escreve** em `PUT /schedule` e `POST /schedule/run`. Já `POST /jobs/{id}/pause` é permitido a operador. Se o comando único pausar o agendamento a partir de um job agendado, um operador passaria a alterar um recurso de admin. **Decisão de permissão pendente.**

### 3.2 Como `signal.check()` espera? Segura o slot?

**Segura o slot e só bloqueia a thread do job.**

- `check()` faz `while not self._pause.wait(timeout=1.0)` (`jobs.py:80-91`): a thread dorme em laço de 1 s.
- O slot é adquirido em `run()` (`jobs.py:362-369`) e só liberado no `finally` (`jobs.py:383-386`). Pausado, o slot continua tomado; o job seguinte fica `queued` com `stage=waiting_for_job_slot`.
- O heartbeat continua batendo (thread própria, `jobs.py:225-242`).
- **Os pools continuam.** As análises de LLM são enviadas por `executor.submit` (`jobs.py:1136`) e `timed_analysis`/`_analyze_one` **não têm nenhuma checagem de sinal** (as 7 chamadas de `signal.check()` estão em `jobs.py:368, 1193, 1263, 1271, 1274, 1287, 1680`, todas no laço da thread do job ou na etapa da base de conhecimento). Pausada, a thread do job para, mas os futures já submetidos terminam. Como a colheita (`process_completed`, `submit_result`, escrita em lote) também roda nessa thread (`jobs.py:1148, 1187, 1282-1288`), **os resultados ficam só em memória até a retomada**; uma queda do pod durante a pausa os perde e a retomada os refaz.
- Na prática, a pausa de hoje **não interrompe o gasto de LLM já em voo** (ordem de centenas de análises: a prefetch é 500 conversas, `config.py:32`, e o pool de produção tem 250 workers, `k8s/prd/configmap.yaml:24`).

**Tamanho da mudança para "pausar = checkpoint, parar e liberar o slot"** (leitura, sem implementar):

| Peça | Situação hoje | Mudança |
|---|---|---|
| Parar sem esperar | Já existe o padrão do cancel: `_JobCancelled` + `_JobThreadPoolExecutor.__exit__` com `cancel_futures` (`jobs.py:94-102, 1166-1169, 1283-1286`) | Novo `_JobPaused` tratado igual no `__exit__`, ou drenar antes de sair |
| Liberar slot | O `finally` de `run()` já libera (`jobs.py:383-386`) | Nada: sair por exceção libera |
| Gravar `paused` | `pause()` já grava o status (`jobs.py:262-263`) | Gravar no `except` de `run()` |
| Retomar | `play()` **já relança do estado durável** quando não há sinal local (`jobs.py:298-324`, `skip_existing=False`, retomada em `_load_resume_state`, `jobs.py:1517-1566`) | Nada: `resume()` cai nesse caminho sozinho |
| Futures em voo | Perdidos no cancel (não colhidos) | **Decidir**: drenar (espera ~latência do LLM, ~67 s em média segundo `docs/feature-ingestion-pipeline.md:156`) ou aceitar refazer |

Custo de não drenar `[ESTIMATIVA]` (documentação, não medido): até 250 análises em voo × ~22,5 mil tokens (`docs/feature-ingestion-pipeline.md:134-135`) ≈ 5,6 milhões de tokens refeitos por pausa. Esforço no código `[ESTIMATIVA]`: dezenas de linhas em `jobs.py`, mais testes; o resto do mecanismo já existe.

### 3.3 O semáforo atende em ordem de chegada?

**Não.** `run()` tenta `acquire(blocking=False)` e depois fica em `acquire(timeout=1.0)` (`jobs.py:362-369`); um waiter que estoura o timeout sai da fila interna e volta ao **fim**, e quem chega entre a liberação e o despertar pode passar na frente (`acquire(blocking=False)` do job novo). Reproduzi o padrão só com a stdlib (`sem_order2.py`): com 4 jobs chegando a cada 0,2 s e liberação em instante aleatório entre 1 e 3 s, **a ordem de chegada foi respeitada em 14 de 40 execuções** (ordens vistas: `1,2,3,0` em 14, `2,3,0,1` em 9, `3,0,1,2` em 3). Consequência: a política decidida ("o retomado mantém o horário original na fila") **exige fila ordenada pelo catálogo**; o semáforo atual não a implementa.

### 3.4 A recuperação do startup relança um job `paused`?

**Não.** `_RECOVERABLE_STATUSES = ("running", "queued", "recovering")` (`jobs.py:128`). O job fica `paused` até alguém chamar Play (`jobs.py:298-324`), que relança do banco. Ressalvas:

- **Reiniciar durante a pausa** perde as análises em voo (3.2) e mantém a `scheduled_analysis_runs` do dia em `running` (o `_reconcile` só converte `completed`, `failed` e `cancelled`, `scheduler.py:285-301`); a tela marca `late` depois do prazo (`scheduler.py:425`).
- Existe teste da retomada de job pausado órfão (`tests/test_jobs_recovery.py:180`) e da recuperação que ignora job de instância viva (`tests/test_jobs_recovery.py:235`); **não** há teste de "reinício durante a pausa mantém o estado de pausa do agendamento" (o estado de pausa do agendamento ainda não existe).

### 3.5 O status de `scheduled_analysis_runs` aceita "ignorado por pausa"? Como `due_business_dates` e o catch-up consultam a tabela?

- **Aceita.** `status` é `String(20)` sem restrição (`models.py:406`; migration `c8a1f6d3e925`: sem `CHECK`). Um valor como `skipped` (7 caracteres) cabe. `MavenScheduleRun.status` no frontend é `... | string`, então exibe o texto sem quebrar (`lib/maven.ts:786`; pílula neutra em `ScheduleSettings/index.tsx:546`).
- **`due_business_dates` não consulta a tabela**: só calcula datas (`scheduler.py:83-95`). Quem consulta é `_launch_if_needed` (`scheduler.py:303-341`): sem linha, insere e lança; com linha `failed` (e `_may_retry`) ou `cancelled` (só com `force_retry`), tenta reivindicar; **qualquer outro status cai em `else: return None`** (`scheduler.py:339-340`). Logo, **uma linha `skipped` bloqueia o catch-up e o disparo**, como a decisão pede.
- Efeito colateral: `POST /schedule/run` (`run_day`, `force_retry=True`) também devolveria `None` para um dia `skipped`, e a rota responderia 409 "already running or completed" (`routes_analysis.py:139-140`), mensagem enganosa. Precisa de tratamento explícito se o admin puder reexecutar um dia descartado.
- **Quem grava o `skipped`**: hoje, enquanto `enabled=false`, o laço nem chama `tick()`. Para descartar dias, é preciso escrever as linhas `skipped` **durante** a pausa (ou ao retomar, gravando o intervalo). A linha exige `window_start`/`window_end` (colunas não nulas); `day_window()` calcula as duas (`scheduler.py:49-54`).

### 3.6 `params.trigger` é preenchido de forma consistente?

**Não.** Quatro caminhos criam ou relançam jobs:

| Caminho | `params.trigger` | Evidência |
|---|---|---|
| `POST /jobs` | `manual`, sempre definido pelo servidor | `routes_analysis.py:88-90` |
| Scheduler (tick) | `scheduled` | `scheduler.py:356-368` |
| `POST /schedule/run` (admin) | **`scheduled`** (usa o mesmo `job_params`) e `created_by` = usuário do sistema; **a pessoa que pediu não é registrada** | `scheduler.py:262-269, 360, 364` |
| Chat do agente | **ausente** (o job é montado de `AnalysisJobRequest.model_dump()` sem a chave) | `agent_chat.py:789-796`; `routes_agent_chat.py:63-64` |
| Recuperação/Play | preserva o que estava gravado (`{**params, "skip_existing": False}`) | `jobs.py:182, 307` |

O valor ausente é tratado como manual no repositório (`repository.py:3762-3765`) e na tela (`isScheduledJob` exige `=== 'scheduled'`, `MavenApp/index.tsx:253-255`), então hoje funciona, mas **por omissão**. A regra "só pausa o agendamento se o job for o agendado" precisa decidir o caso do `POST /schedule/run`: tecnicamente é `scheduled`, porém foi disparado por uma pessoa (a hipótese da nota era tratá-lo como manual).

### 3.7 Contrato com o frontend: o comando único cabe sem quebrar `JobResponse`?

**Cabe, se for aditivo.**

- A tela usa `POST /jobs`, `GET /jobs`, `GET|PUT /schedule`, `POST /schedule/run` e `pause|resume|play|cancel|DELETE /jobs/{id}` (`lib/api.ts:421-475`). Campos novos opcionais em `JobResponse` ou no status do `schedule` são ignorados pelo TypeScript.
- Como o alvo é "a análise agendada", e não um `job_id` (quando não há job, não existe id), o comando natural é no recurso do agendamento (por exemplo `POST /schedule/pause` e `/schedule/resume`), **aditivo** e **admin-only** pelo prefixo existente. A pausa por job (`/jobs/{id}/pause`) permanece como está para jobs manuais.
- **Ponto que quebra a experiência**: a tela trata `paused` como ativo (`ACTIVE_JOB_STATUSES`, `MavenApp/index.tsx:164, 2811`) e avisa "This analysis will queue and start only after it finishes" (`index.tsx:4792`). Com a decisão de liberar o slot, isso passa a ser **falso** para um job pausado. Ajuste pequeno, mas obrigatório. Os botões já cobrem os estados (`index.tsx:4386-4413`).
- O status `skipped` aparece na lista de dias como texto neutro; sem quebra.
- Atualizar o `docs/feature-*` do backend e do frontend, conforme os `AGENTS.md` dos dois repositórios.

## 4. S0 pontuado com os mesmos 9 critérios

**Definição** (de [[Opcao-Endurecer-Codigo-Atual]] e [[Decisao-Definicao-de-Pause]]): manter o runner, com `JobQueue.claim/ack/nack` por trás, claim com lease (`UPDLOCK, READPAST`) na tabela `jobs` existente, flags `cancel_requested`/`pause_requested`, timeout, drenagem em SIGTERM, API e worker em Deployments separados. Duas variantes: **S0 mínimo** (os gaps confirmados) e **S0 completo** (+ pausa que libera o slot, prioridade do agendado com aging, pausa do agendamento e limitador global de RPM).

### Listas M/C/D (hipotéticas, de leitura)

| | S0 mínimo | S0 completo |
|---|---|---|
| **M** | `jobs.py`, `scheduler.py` (enfileira em vez de iniciar thread), `routes_analysis.py`, `routes_agent_chat.py`, `dependencies.py`, `main.py` (recovery e scheduler só no worker), `config.py`, `models.py` (colunas), `repository.py` (claim, lease, flags), `transcription_progress.py` (estado vai ao banco) = **10** | os 10 + `clients/llm_client.py` (limitador global) = **11** |
| **C** | `job_queue.py` (interface e claim em SQL), `worker.py` (entrypoint), `job_metrics.py` + migration Alembic = **3** + migration | os 3 (o contador/limitador global entra em `llm_client.py` e na migration) |
| **D** | 0 | 0 |
| **A_app** | 13 | 14 |

### Tabela de critérios

| Critério | Peso | S0 mínimo: medida e nota | S0 completo: medida e nota | Observação |
|---|---|---|---|---|
| C1 Arquivos | 10 | r = 13/111 = 11,7% → 4; críticos `main, dependencies, routes_analysis, routes_agent_chat, jobs, scheduler` = 6/13 = 46% ≥ 30% → +1 = **5** | 14/111 = 12,6% → 4; 6/14 = 43% → +1 = **5** | Critério saturado (ver seção 8) |
| C2 Componentes | 10 | K = 9 (routers, serviço de jobs, scheduler, models/repository, config, startup, DI, progresso, entrypoint do worker) = **4** | K = 10 (+ cliente LLM) = **5** | |
| C3 Código removido | 5 | S_ext = 8 usos fora de F dos símbolos de **lançamento em processo** (`routes_analysis.py:93`, `routes_agent_chat.py:64`, `main.py:86, 88, 113, 115, 126, 128`, contando imports) = **3** | idem = **3** | O runner permanece como fachada; os usos em `main.py` são mais realocados para o worker do que removidos. Em S1 a S3 da rodada 1 contei 25 porque assumi `get_job_runner`/`get_auto_scheduler` substituídos; **a base de comparação não é a mesma** (nota na seção 4.1) |
| C4 Código novo | 15 | N_novo = 9 (`JobQueue`, claim, reaper, entrypoint, métricas/health, config, modelo/repo, watchdog de timeout, handler de SIGTERM); sem integração externa; +1 por desacoplar em > 3 arquivos (`dependencies, jobs, main, transcription_progress`) = **4** | N_novo = 13 (+ limitador global, prioridade/aging, estado de pausa do agendamento, pausa que libera o slot); +1 = **5** | |
| C5 Infra | 15 | I = 2 (Deployment do worker 1 + job de deploy 1) = **1** | I = 2 = **1** | Sem broker nem banco novo. Segredos e imagem reaproveitados |
| C6 Banco | 10 | B = 7,5 (7 colunas novas em `jobs`: `priority, attempt, lease_until, cancel_requested, pause_requested, deadline_at, enqueued_at` + 1 índice de claim 0,5) = **3** | B = 8,5 (+ tabela do limitador) = **3** | Colunas nulas (sem migração destrutiva). Em S2 da rodada 1 usei tabela nova (B = 3,5); reaproveitar `jobs` pontua mais por contar colunas, **efeito da métrica** |
| C7 Testes | 10 | 9/70 = 12,9% → 3; +1 por categoria nova (concorrência de claim no SQL Server, multiprocesso) = **4** | idem = **4** | `tests/test_jobs_recovery.py:156` caracteriza o cancel sem sinal; a correção do cancel precisa preservá-lo (job órfão sem dono vivo) |
| C8 Regressão | 15 | (a) fan-in 13 (script; 5 só de produção) = 3; (b) contratos incompatíveis 0 → 1; (c) não medida → 5 `[SEM-EVIDENCIA]`; média 3,0 = **3** | idem = **3** | Com (c) = piso estático 48% → 3, a média cai para 2,3 e C8 = 2 (-0,15) |
| C9 Operação | 10 | O = 1 (Deployment do worker; sem broker, sem CronJob: o scheduler continua em thread dentro do worker) = **1** | O = 1 = **1** | Sem estado novo, sem `+1` |
| **Score** | | **3,05 (média)** | **3,30 (média)** | Fórmula: (10·5 + 10·4 + 5·3 + 15·4 + 15·1 + 10·3 + 10·4 + 15·3 + 10·1)/100 = 305/100; completo: 330/100 |

### 4.1 Comparação com a rodada 1 e ressalvas

| Solução | Score | Faixa | Fonte |
|---|---|---|---|
| S0 mínimo | **3,05** | Média | esta rodada |
| S0 completo | **3,30** | Média | esta rodada |
| S2 fila própria + CronJob | 3,40 | Média | rodada 1 |
| S1 Celery + RabbitMQ + catálogo | 3,90 | Alta | rodada 1 |
| S3 Temporal | 4,35 | Muito alta | rodada 1 |

- **Empate técnico**: S0 completo x S2 (0,10 < 0,30). Pela regra, desempata C8 (3 x 3) e depois C9 (1 x 2): **S0 vence**. S0 mínimo x S2: 0,35 (S0 menos complexo). S0 x S1 e S0 x S3: diferenças > 0,60.
- **Flags de veto**: nenhuma (C5, C6 e C8 ≠ 5).
- **Sensibilidade** (S0 mínimo / S0 completo): pesos uniformes 3,11 / 3,33; foco em código 3,41 / 3,76; foco em operação 2,68 / 2,86. Contra S2 (3,56 / 3,72 / 3,11 da rodada 1), S0 completo fica **igual ou abaixo** em todos (3,76 contra 3,72 em foco em código é empate dentro de 0,30). A ordem relativa não muda.
- **Assimetrias que o leitor deve ter em mente**: (1) o S0 reaproveita a tabela `jobs` e mantém o runner como fachada (C3 menor, C6 por colunas); S1 a S3 da rodada 1 assumiram tabela nova e substituição do runner. Se S1 a S3 também mantivessem a fachada, C3 deles cairia para 2 e eles perderiam 0,15 em C3. (2) As decisões de pause, prioridade com aging e RPM global **aumentam o escopo de qualquer opção** (no S0 já estão em "completo"; em S1 a S3 da rodada 1 não foram contadas). (3) Notas de C4 a C6 vêm de listas hipotéticas.
- **Confiança**: média-baixa, como na rodada 1.

## 5. Bug de cancel entre instâncias

**É real, e não só latente.**

- **Código**: se `signal is None`, `cancel()` grava `status="cancelled"` sem olhar `owner_id` nem `_owned_by_live_instance` (`jobs.py:326-343`). Só quem tem o `_JobSignal` (a instância dona) consegue parar a execução. Ao fim, o job dono grava `completed` por cima (`jobs.py:591`, `save(status="completed", ...)` incondicional).
- **Reprodução com banco falso** (`cancel_demo.py`, importa `app.services.jobs` da cópia extraída de `origin/develop`, com `repo` e `session_scope` substituídos em memória; nada externo tocado):

```
instancia que recebe o cancel: pod-A | dono do job: pod-B | heartbeat ha 0.003 s
is_active em pod-A (sinal em memoria): False
owned_by_live_instance (pod-B esta vivo): True
cancel() retornou: True
escritas no banco: [('J', {'status': 'cancelled', 'stage': 'cancelled', 'error': None, 'finished_at': ...})]
status final no banco: cancelled | stage: cancelled
pause() em pod-A de job vivo em pod-B: False | status: running
```

- **Assimetria útil**: `pause()` do mesmo caso **recusa** (devolve `False`, a rota responde 409) porque checa `_owned_by_live_instance` (`jobs.py:246-257`); `cancel()` não tem essa guarda. A correção natural é espelhar a guarda e gravar `cancel_requested` quando o dono está vivo.
- **Efeitos práticos**: o job continua gastando LLM; a tela mostra `cancelled`; `_reconcile` marca o dia do agendamento como `cancelled` e **nunca o reinicia sozinho** (`scheduler.py:296-300`), embora o job siga rodando e termine em `completed`.
- **Quando acontece hoje**: no pod de produção há 1 réplica com `Recreate`, então não ocorre entre pods. Ocorre com **duas instâncias no mesmo banco**: um backend local contra o banco compartilhado e o pod (o próprio código registra o incidente de 15/10, `models.py:382-385`; os ambientes dev e hml usam schemas diferentes no mesmo servidor, `docs/feature-ci-cd.md:85-100`).
- **Teste existente a preservar**: `test_cancel_updates_orphaned_queued_job_without_signal` (`tests/test_jobs_recovery.py:156`) cancela um job `queued` **sem dono**; a correção deve manter esse comportamento (sem dono vivo, cancela direto).

## 6. Reverificação das citações da rodada 1 e correções

**Método**: `verify_cites.py` extrai toda citação `arquivo:linha` do documento, lê o trecho em `23ee842b` e em `origin/develop` (`git show`) e compara; mostra a primeira e a última linha do trecho. **Resultado**: 78 únicas; 69 `OK` (trecho idêntico nos dois commits e coerente com a afirmação nas amostras abertas); 9 marcadas fora do intervalo por mapeamento errado de nome de arquivo do script, conferidas à mão e corretas (`models.py:369-387, 369-528, 390-413, 397-398, 481-502, 484`; `agent_chat.py:844-847, 844-846, 844`). **0 linhas erradas.** Leitura do conteúdo (amostra de ~25 citações abertas nesta rodada, entre elas `jobs.py:58-92, 98-102, 122-128, 136-191, 197-211, 225-242, 244-348, 354-388, 873-881, 1193, 1517-1566`, `scheduler.py:83-95, 171-210, 250-341, 343-354`, `routes_analysis.py:77-209`, `k8s/prd/deployment.yaml:13-74`): as afirmações batem.

**Correções de conteúdo** (não de linha) para [[AVALIACAO_MIGRACAO_JOBS]] e notas derivadas:

| Onde | O que dizia | O que o código mostra |
|---|---|---|
| §4 e §9 (risco de RPM), [[Limite-Global-de-Taxa-LLM]] §1, [[Arquitetura-Atual-CX-Expert]] lacuna 7 | "RPM 45 por processo" como valor atual | 45 é o **padrão do código** (`config.py:165`) e o **início** em dev/hml (`k8s/dev|hml/configmap.yaml`); **prd começa em 150, adaptativo, teto 600, piso 20** (`k8s/prd/configmap.yaml:24-28`). O limitador é por processo e **adaptativo (AIMD)**, não fixo (`llm_client.py:73-148`) |
| §4/§9 (Whisper), [[Workers-com-Modelos-Locais]] §1 | "se `stt_fallback` continua ativo é pergunta em aberto" | `ANALYSIS_STT_FALLBACK_ENABLED: "false"` em dev, hml e prd (`k8s/*/configmap.yaml`), embora o padrão do código seja `true` (`config.py:231`). Ainda assim cada job pode ligar (seção 10) |
| §5 do documento ("catch-up por reinício") e [[Decisao-Definicao-de-Pause]] item 1 | catch-up associado a queda/reinício | catch-up roda **em todo passe do laço** enquanto `enabled`, e **reabilitar** dispara catch-up de até `catchup_days` (`scheduler.py:250-260`) |
| §4 ("Cancelar em execução ... só na instância dona") | correto | acrescentar: `cancel` não tem a guarda de dono que `pause` tem (seção 5) |

## 7. Cobertura de testes sobre o código de jobs (C8c)

- **Não medida.** O CI roda `pytest --cov` no SQL Server real (`docs/feature-ci-cd.md:102-108`); aqui a suíte não foi executada (regra de somente leitura e necessidade de banco). O percentual do Sonar/GitLab **não foi obtido**.
- **Panorama medido**: 70 arquivos de teste e **814 funções de teste** (`def test_*`); **122** nos 9 arquivos que tocam F. O CI documenta ~800 testes de lógica pura e ~200 que precisam do SQL Server (`feature-ci-cd.md:104`).
- **Faixa estática** (`static_cov2.py`; **não é cobertura**, nada é executado): piso = linhas das funções de F cujo nome aparece nos testes; teto = piso + funções alcançáveis por chamada a partir delas.

| Arquivo de F | Funções | LOC | Piso | Teto | Fora do teto |
|---|---|---|---|---|---|
| `jobs.py` | 43 | 1641 | 45% | 99% | `_whisper_task`, `is_active` |
| `scheduler.py` | 32 | 392 | 53% | 95% | `_loop`, `get_auto_scheduler` |
| `persistence.py` | 10 | 115 | 76% | 100% | nenhuma |
| `transcription_progress.py` | 8 | 59 | 47% | 83% | `set_current`, `set_progress` |
| **Total** | | 2207 | **48%** | **98%** | |

- **Leitura**: a faixa é larga demais para decidir (48% a 98%); o piso cairia na banda 40-59% (nota 3) e o teto na banda ≥ 80% (nota 1). Mantive **C8(c) = 5 `[SEM-EVIDENCIA]`** nas notas e testei a sensibilidade: com (c) = 3, C8 = 2 em S0, S1 e S2 (−0,15 cada) e o S3 fica em 3; **a ordem não muda**.
- **Lacunas relevantes mesmo no piso**: não há teste para `_owned_by_live_instance`, `_held_by_this_instance`, `_start_heartbeat` (só indiretos), nem para `_reconcile`, `_launch_if_needed` e `_may_retry` do scheduler pelo nome; o `_stream_pipeline` (615 LOC) só é exercitado de forma indireta. Os testes de cancel/pause/recuperação existentes estão listados em §3.4 e §5.
- **Para medir de verdade** (ambiente com SQL Server descartável, fora desta rodada): `python -m pytest -q -p no:cacheprovider -n 8 --cov=app --cov-report=term-missing tests/test_jobs_parallelism.py tests/test_jobs_recovery.py tests/test_jobs_skip_existing.py tests/test_scheduler.py tests/test_persistence_batch.py tests/test_all_calls.py` e ler as linhas de `app/services/{jobs,scheduler,persistence,transcription_progress}.py`.

## 8. Calibração das bandas C1 a C3

**Diagnóstico**: o repositório tem 111 arquivos de aplicação, mas o footprint F tem só 4 e 5 importadores de produção. Qualquer mudança real toca ≥ 9 a 10 arquivos, então r = A_app/N_app nunca fica abaixo de 8%, e a regra de criticidade (+1 com ≥ 30%) dispara em todas. C2 (K ≥ 10) e C3 (S_ext > 20) saturam porque contam as mesmas integrações (rotas, DI, startup, chat). **Não há nota de C1 a C3 que diferencie as soluções**: todas tocam os mesmos pontos; a diferença está em C4 a C6 e C9.

**Calibração testada** `[HIPOTESE]` (limiares propostos, não validados):

| Critério | Proposta | S0 mín. | S0 compl. | S1 | S2 | S3 |
|---|---|---|---|---|---|---|
| C1 por número absoluto de arquivos: ≤ 4 → 1; 5-8 → 2; 9-12 → 3; 13-17 → 4; ≥ 18 → 5; +1 só se ≥ 50% críticos | A_app | 13 → **4** | 14 → **4** | 18 → **5** | 16 → **4** | 18 → **5** |
| C2 com peso 0,5 para componentes só de fiação (DI, startup, config) | K ponderado | 7,5 → **4** | 8,5 → **4** | 8,5 → **4** | 8,5 → **4** | 9,5 → **4** |
| C3 por **arquivos distintos** com uso externo (em vez de usos) | arquivos | 3 → **2** | 3 → **2** | 5 → **2** | 5 → **2** | 5 → **2** |

Com os limiares calibrados e os demais critérios inalterados: **S0 mínimo 2,90; S0 completo 3,05; S2 3,05; S1 3,65; S3 4,10**. S0 completo e S2 ficam iguais; a ordem relativa se mantém, com diferenças menores.

**Alternativa**: reduzir C1, C2 e C3 de 10/10/5 para 5/5/5 e passar 10 pontos para C4 (20) e C5 (20), mantendo as notas padrão (as de C3 do S0 são 3): **S0 mínimo 2,85; S0 completo 3,10; S2 3,20; S1 3,80; S3 4,30**. A ordem **não muda**.

**Recomendação**: a complexidade de migração discrimina por **C4 a C6 e C9**; vale tratar C1 a C3 como informativos (peso reduzido) e manter a decisão em [[Matriz-Ponderada]]. Ficam `[HIPOTESE]` até uma implementação de referência medir o esforço real.

**Não medido nesta rodada**: o fan-in e o uso de `session_scope()` em `topic_discovery` (recomendação da rodada 1) não foram ampliados; o runner e o indexador de tópicos seguem fora de F (ver seção 12).

## 9. Limite global de taxa do LLM

- **De onde vem o limite?** Do **gateway Dell GenAI**, não do código nem de um provedor externo. Evidências no próprio repositório: o comentário de `config.py:136-137` cita uma "cota de 300 RPM confirmada" no experimento; `docs/feature-ingestion-pipeline.md:141-144` registra que, com a chave de **produção**, 150 req/min fixos geraram **37% de 429** (5.531 de 15.108 requisições, job de 28/10) e que "a cota real da chave **não é publicada**". Por isso o ritmo é adaptativo. O valor oficial da cota não está no código: `[DELL-NAO-CONFIRMADO]` (perguntar à equipe do gateway).
- **Existe limite de tokens (TPM)?** **Sim, o gateway devolve `429 Token limit exceeded`** (`docs/feature-ingestion-pipeline.md:133-136`). O 45 RPM padrão foi escolhido para ficar perto de **~1 milhão de tokens/min** com ~22,5 mil tokens por análise (`config.py:162-165`). O limitador do código **só conta requisições**, não tokens; o TPM é respeitado indiretamente pelo RPM e pelo recuo em 429. O teto real em tokens/min também não está publicado.
- **Onde o limitador vive?** `_RequestPacer` em `app/clients/llm_client.py:73-148`, instanciado **uma vez por `LLMClient`** (`llm_client.py:289`), e o `LLMClient` é singleton do processo (`dependencies.py:30-32`, `lru_cache`). É usado em `_create_with_retry` (`llm_client.py:390-465`): `acquire()` antes de cada chamada, `on_rate_limited()` em 429, `on_success()` em sucesso, `defer()` no recuo. Mecanismo: reserva de um slot a cada `60/RPM` segundos (sem rajada); AIMD: +0,1 req/min por sucesso se não houve 429 nos últimos 30 s; −25% por 429, no máximo uma vez a cada 20 s (`llm_client.py:81-88, 131-148`).
- **Quem passa por ele**: todas as chamadas do processo que usam esse cliente (análise, juiz de profanidade, chat do agente, resumos). Os **embeddings de tópicos têm pacer próprio** (`topic_discovery/embeddings.py:132-143`, `TOPIC_EMBEDDING_REQUESTS_PER_MINUTE`, padrão 120) e o indexador usa 200 req/min ocioso (`docs/feature-topic-discovery.md:105`). Ou seja, já há **dois** limitadores independentes por processo.
- **Valores por ambiente** (`k8s/*/configmap.yaml`): prd inicia em 150 (teto 600, piso 20, 250 workers); hml 45 (teto 200, 50 workers); dev 45 (teto 120, 20 workers). O padrão do código é 45/600/20/100 workers.
- **Consequência para o desenho**: com N workers, cada um tem seu AIMD e a soma excede a cota. Um limitador global precisa de estado compartilhado (tabela em SQL Server, a opção 3.2 da nota) **e** manter o AIMD como camada local (3.5). Como o AIMD já converge em minutos (`docs/feature-ingestion-pipeline.md:147-150`), uma divisão estática (3.3) é aceitável como mitigação provisória: `cota_total / N` como `LLM_MAX_REQUESTS_PER_MINUTE` por worker, mantendo o teto.
- **Diagnóstico**: `GET /api/v1/diagnostics` expõe o ritmo em vigor (`llm_rpm_limit` no progresso do job, `llm_client.py:307-309`).

## 10. Workers com modelos locais (Whisper)

- **O fallback está ativo em produção?** **Desligado por padrão em dev, hml e prd**: `ANALYSIS_STT_FALLBACK_ENABLED: "false"` (`k8s/prd/configmap.yaml:36`; hml `:35`; dev `:36`), apesar de o padrão do código e da documentação ser `true` desde 13/11 (`config.py:231`; `docs/feature-transcription-and-audio.md:60`). **Mas pode ligar por job**: o corpo da requisição aceita `stt_fallback` (`schemas/api.py`), a tela tem o seletor `auto / true / false` (`MavenApp/index.tsx:1944, 2057-2058`) e o chat também (`AgentChat/index.tsx:37`); a regra é `jobs.py:408-413` (se vier explícito, vale `stt_enabled and stt_fallback`). `STT_ENABLED: "true"` nos três ambientes. Além disso, **a construção da base de conhecimento e o `maven_success` usam o STT sempre que `stt_enabled` for verdadeiro** (`knowledge_base.py:105`, `maven_success.py:49`) e a **transcrição local sob demanda** (`LocalTranscriptionRunner`, `local_transcription.py:32-49`) também. Se algum job de produção usou Whisper só o banco responde: ver consultas na seção 11.
- **Modelo e tamanho**: padrão `openai/whisper-tiny`, alias para `Systran/faster-whisper-tiny` (`config.py:232`, `stt_local.py:14`), `compute_type = int8`, `device = cpu`, `beam_size = 1`, até 200 chamadas por job e áudio de até 40 min (`config.py:233-237`). Nenhum ConfigMap muda o modelo. Tamanho do peso no Hugging Face (arquivo `model.bin`, CTranslate2; medido via API pública em 2026-11-17): **tiny 75,5 MB; small 483,5 MB; medium 1,53 GB; large-v3 3,09 GB**.
- **Carga do modelo**: preguiçosa e única por processo (`LocalTranscriber._load`, `stt_local.py:56-70`, com lock), **download na primeira execução** para `MODELS_DIR` (`/app/models`, `emptyDir` de 2 Gi no pod, `k8s/prd/deployment.yaml:98-99`); o `Dockerfile` **não** embute o modelo. Atrás de SSL corporativo o download pode falhar (`docs/feature-transcription-and-audio.md:54-57`). **Efeito para um worker novo**: cold start com download, e `small`/`medium` caberiam no volume de 2 Gi só até o `medium`; `large-v3` não (3,09 GB).
- **Memória real do Whisper**: **não medida** `[SEM-EVIDENCIA]`. O peso em disco indica a ordem de grandeza (o `tiny` é desprezível diante do pod de 4 a 8 Gi); o consumo do processo inteiro (pipeline com até 250 threads de LLM, caches e `umap`/`scikit-learn`) é que define os 4-8 Gi, sem separar a parte do Whisper. RAM por etapa exige medição (`tracemalloc` ou RSS) no ambiente com o modelo carregado.
- **Concorrência**: um único worker de Whisper por job (`_JobThreadPoolExecutor(max_workers=1)`, `jobs.py:879`), teto 200 chamadas por job (`jobs.py:1075`).
- **Efeito no desenho**: com `tiny` e fallback desligado por padrão, um **perfil "transcribe" separado só se justifica se o uso real for relevante** (consulta da seção 11). Caso contrário, manter o Whisper no mesmo worker e deixar o `stt_fallback` por job.

## 11. Volume e duração: consultas prontas e evidência indireta

**Sem acesso ao banco**, então nada foi medido. As consultas abaixo são **somente leitura** e usam as tabelas e colunas do código (`conversations.conversation_start`, `jobs.started_at/finished_at/params/progress`, `scheduled_analysis_runs`, `transcripts.transcript_source`). Rodar com um login de leitura do schema do ambiente (em produção, `dbo`).

**Passo 0: tipo da coluna** (decide qual variante usar):

```sql
SELECT DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = 'conversations' AND COLUMN_NAME = 'conversation_start';
```

**A. Conversas por dia de negócio (America/Chicago), mediana, p95 e máximo** (a mesma regra de `day_window`, `scheduler.py:49-54`). Variante para `datetime2`/`datetime` (UTC): 

```sql
;WITH d AS (
  SELECT CAST(TODATETIMEOFFSET(conversation_start, '+00:00') AT TIME ZONE 'Central Standard Time' AS date) AS business_date
  FROM conversations
  WHERE conversation_start >= DATEADD(day, -180, SYSUTCDATETIME())
), c AS (SELECT business_date, COUNT(*) AS n FROM d GROUP BY business_date)
SELECT DISTINCT
  PERCENTILE_CONT(0.5)  WITHIN GROUP (ORDER BY n) OVER () AS mediana,
  PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY n) OVER () AS p95,
  MAX(n) OVER () AS maximo, MIN(n) OVER () AS minimo, COUNT(*) OVER () AS dias
FROM c;
```

Se o tipo for `datetimeoffset`, trocar a expressão de `d` por `CAST(conversation_start AT TIME ZONE 'Central Standard Time' AS date)`. Para listar os dias de pico e de horário de verão, substituir o `SELECT DISTINCT` por `SELECT business_date, n FROM c ORDER BY n DESC` (`'Central Standard Time'` aplica o horário de verão automaticamente).

> A tabela `conversations` guarda **o que os jobs trouxeram**, não as ~81 mil conversas/dia da organização (`docs/feature-ingestion-pipeline.md:4`). Para o volume que o job do fim do dia realmente processa, usar a consulta B (`conversations_found`).

**B. Duração e volume por job** (separando agendados e manuais):

```sql
SELECT job_id, JSON_VALUE(params, '$.trigger') AS trigger, JSON_VALUE(params, '$.business_date') AS business_date,
       status, started_at, finished_at,
       DATEDIFF(second, started_at, finished_at) / 3600.0 AS horas_de_relogio,
       JSON_VALUE(progress, '$.conversations_found') AS conversas,
       JSON_VALUE(progress, '$.analyzed') AS analisadas,
       JSON_VALUE(progress, '$.llm_api_calls') AS chamadas_llm,
       JSON_VALUE(progress, '$.transcripts_whisper') AS whisper
FROM jobs
WHERE started_at >= DATEADD(day, -180, SYSUTCDATETIME())
ORDER BY started_at;
```

Cuidado: `started_at` é gravado **uma vez** e job recuperado conta o tempo parado (`repository.py:3572-3575`; `docs/feature-phase2.md:231-237`: "28 min em vez de ~17 h"), então `horas_de_relogio` inclui interrupções. Calcular mediana, p95 e máximo por `trigger` fora do SQL.

**C. Como o job do fim do dia terminou frente ao prazo** (tabela de execuções do agendamento):

```sql
SELECT business_date, status, attempts, created_at, finished_at, last_error
FROM scheduled_analysis_runs WHERE schedule_name = 'daily-close' ORDER BY business_date;
```

**D. Quanto o Whisper é realmente usado**:

```sql
SELECT transcript_source, COUNT(*) AS n FROM transcripts GROUP BY transcript_source;
SELECT JSON_VALUE(params, '$.stt_fallback') AS stt_fallback_pedido, COUNT(*) AS jobs FROM jobs GROUP BY JSON_VALUE(params, '$.stt_fallback');
```

**E. Sobreposição entre jobs** (quanto o semáforo de 1 faz o agendado esperar um manual):

```sql
SELECT a.job_id AS agendado, b.job_id AS manual, a.started_at, b.started_at AS inicio_manual, b.finished_at AS fim_manual
FROM jobs a JOIN jobs b ON a.job_id <> b.job_id
WHERE JSON_VALUE(a.params,'$.trigger') = 'scheduled'
  AND (JSON_VALUE(b.params,'$.trigger') IS NULL OR JSON_VALUE(b.params,'$.trigger') = 'manual')
  AND a.created_at BETWEEN b.created_at AND ISNULL(b.finished_at, SYSUTCDATETIME());
```

**Como os números definem T e o passo do aging** `[HIPOTESE]`: janela do agendado = 03:00 → 08:00 = 300 min (`k8s/prd/configmap.yaml:44-45`); com p95 de duração `D95` do job agendado, o alerta de espera pode partir de `T ≈ 300 − D95 − margem`; o passo do aging deve ser pequeno o bastante para que um manual espere no máximo a duração de um job agendado típico.

**Evidências indiretas da documentação** (não medidas por mim; datas e fontes no repositório):

| Dado | Valor | Fonte |
|---|---|---|
| Conversas/dia na organização | ~81 mil | `docs/feature-ingestion-pipeline.md:4` |
| Jobs citados | 4.219 conversas (job real, 200 workers); 8,6 mil (28/10, 15.108 requisições); 25 mil (`conversation_ids`) | `feature-ingestion-pipeline.md:133, 142, 84` |
| Total já analisado | ~331 mil ligações (análise de 13/11); ~158 mil conversas antes da limpeza de 09/10 | `feature-customer-contact-reason.md:152`; `architecture/06-data-model.md:305` |
| Duração | job recuperado com ~17 h de relógio | `feature-phase2.md:231` |
| Tokens por análise | ~22,5 mil (média) | `feature-ingestion-pipeline.md:134` |
| Latência média do LLM | ~67 s | `feature-ingestion-pipeline.md:156` |

## 12. Correções e pendências sugeridas ao vault (não aplicadas)

Nenhuma nota do vault foi alterada nesta rodada, além deste novo arquivo. Sugestões:

- [[Limite-Global-de-Taxa-LLM]], [[Arquitetura-Atual-CX-Expert]], [[Problema-Atual]], [[Home]]: trocar "45 RPM" por "padrão 45; prd 150 adaptativo até 600; cota do gateway não publicada; há limite de tokens" (seção 6 e 9).
- [[Workers-com-Modelos-Locais]]: fallback desligado nos três ConfigMaps, modelo `whisper-tiny` (75,5 MB), download em tempo de execução, `emptyDir` de 2 Gi, uso por job possível (seção 10).
- [[Decisao-Definicao-de-Pause]]: registrar as respostas da seção 3 (em especial: semáforo não FIFO, pausa não interrompe o LLM já submetido, `skipped` cabe na tabela e bloqueia o catch-up, `trigger` inconsistente, prefixo admin do agendamento, mensagem do frontend sobre `paused`).
- [[Opcao-Endurecer-Codigo-Atual]] e [[Matriz-Ponderada]]: S0 pontuado em complexidade (3,05 e 3,30), com a ressalva de assimetria (seção 4.1).
- Fora de F e fora do escopo desta rodada, mas relevantes: o runner e o indexador de tópicos (`topic_discovery/runner.py`, `index.py`), o mix de áudio (`routes_interactions.py:563`) e o loop de data tables (`genesys_datatables.py:329`) seguem como threads em processo.

## 13. Limitações

- **Nada foi executado no repositório**: nem a suíte, nem job, nem migration. Os experimentos (`sem_order2.py`, `cancel_demo.py`) rodaram só com stdlib ou com `repo` e `session_scope` **falsos**, a partir de uma cópia extraída com `git archive` em `%TEMP%`; o `.env` do clone não foi aberto e nenhum banco foi contatado.
- **Sem acesso ao banco e ao cluster**: volume, duração, uso real do Whisper, SLA e memória por etapa continuam não medidos.
- **Cobertura real (C8c) não medida**; a faixa 48% a 98% é estática.
- Listas M/C/D e calibrações são hipóteses de leitura; o S0 completo inclui decisões de produto que ainda têm pontos em aberto (valor de T, passo do aging, `POST /schedule/run`, drenar ou não em pausa, permissão de operador sobre o agendamento).
- A leitura do contexto do vault foi parcial (seção 2).
- O tamanho dos pesos do Whisper vem da API pública do Hugging Face e é tamanho de arquivo, não consumo de memória.

## 14. Anexos: scripts desta rodada

Os quatro scripts estão na pasta `09-Entregaveis/rodada2-scripts/`: `verify_cites.py` (reverifica citações), `static_cov2.py` (faixa estática de cobertura), `sem_order2.py` (ordem do semáforo, só stdlib) e `cancel_demo.py` (cancel entre instâncias com banco falso). Todos são somente leitura sobre o repositório.
