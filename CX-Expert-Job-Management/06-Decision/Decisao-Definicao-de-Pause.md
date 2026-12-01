---
title: Decisão sobre a definição de pause
type: decision
category: decision
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - decisao
  - pause
sources:
  - "Resposta do usuário na sessão de pesquisa, 2026-11-17: \"a pausa em andamento deve pausar o job e o agendamento\""
  - "[[AVALIACAO_MIGRACAO_JOBS]] (estado atual do código, citações não reverificadas)"
---

# Decisão: o que significa "pause" no CX Expert

Parte de [[Home]] · Relacionadas: [[Cancelamento-e-Pausa-Cooperativos]], [[Recomendacao-Arquitetural]], [[Matriz-Ponderada]], [[Criterios-de-Decisao]], [[Opcao-Endurecer-Codigo-Atual]].

## Decisão

> **A pausa em andamento deve pausar o job (a execução em curso) e o agendamento.**

Fonte: resposta do usuário em 2026-11-17 (`[DECISAO-USUARIO]`). Ela resolve a pergunta que estava em aberto desde a rodada 1 ("pause é de fila, de agendamento ou de execução em curso?"). Não foi pedido pausar a **fila** como operação própria; ver subquestão 7.

Interpretação adotada: a ação "pausar" cobre **dois efeitos**: (a) a execução em curso congela no próximo ponto seguro; (b) o agendamento (análise automática de fim do dia) deixa de disparar novos jobs. O desenho deve permitir comandar os dois **juntos** e também **separados**, porque isso custa pouco e evita refazer se o produto mudar de ideia. A interpretação "um comando só" precisa de confirmação (subquestão 1).

## O que isso muda na pesquisa

| Ponto | Efeito |
|---|---|
| Pause de execução em curso | Deixa de ser "desejável" e vira **requisito confirmado**. O código já tem pausa cooperativa em memória (`_JobSignal`, `signal.check()`) só na instância dona `[evidência do Devin]`; o requisito é **preservá-la e torná-la multi-instância** |
| Pause de agendamento | Requisito novo e simples em qualquer opção (um flag consultado antes de disparar). **Não verificado** se o código atual já tem "pausar agendamento" como ação distinta; a evidência mostra `GET/PUT /schedule`, `POST /schedule/run` e configuração em `app_settings` (`scheduler.py:213-224, 442-491`), o que sugere um flag de habilitação |
| Filtro entre ferramentas | Pause de execução continua só nativo em [[Temporal]] (Activity Pause no SDK Python 1.12+ e Workflow Pause 1.30+; flag self-hosted **inconclusiva**) e Argo (`suspend`). O pause "nativo" interrompe a Activity no próximo heartbeat e **não congela**: o checkpoint próprio continua necessário ([[Cancelamento-e-Pausa-Cooperativos]]) |
| Escolha | Reforça flags no catálogo lidas nos `signal.check()` existentes (S0/S1/S2). Não elimina o Temporal; ver sensibilidade abaixo |

## Como cada opção cobre os dois efeitos

| Opção | Pausar execução em curso | Pausar agendamento | Observação |
|---|---|---|---|
| S0 / S2 (catálogo no SQL Server) | `pause_requested` na tabela de jobs, lido pelo worker dono nos checkpoints (mesmos pontos do `signal.check()`) | Flag `schedule_enabled` no catálogo (ou `app_settings`), checada por quem insere o job agendado | Implementação adicional, mas pequena e coerente com o código atual |
| S1 (Celery + RabbitMQ + catálogo) | Idem; `revoke(terminate)` não serve para pausar (e é desaconselhado) | Flag no catálogo; **não** depender de suspender o Beat/CronJob (ver nota RBAC abaixo) | Pause de fila no Celery é só `cancel_consumer` e não pausa execução |
| S3 (Temporal) | Activity Pause / Workflow Pause nativos, com checkpoint próprio | Pause de Schedule nativo | Cobre os dois efeitos por API; o custo é a migração (complexidade 4,35) e o PostgreSQL novo |
| Hatchet | Pausa por **workflow**, não por run (validação cruzada) → parcial | Cron só em UTC; pausa não verificada | Não cobre bem o efeito (a) |
| Procrastinate | Abort cooperativo; pausa **não encontrada** | Cron nativo sem duplicar | Não cobre (a) |
| Argo / K8s CronJob | `suspend` de Workflow (Argo) / de Job (K8s, SIGTERM aos pods) | `suspend` do CronJob / CronWorkflow | Exige RBAC e CRDs que a evidência de infra indica como provável bloqueio |

> [!note] RBAC
> Hoje os pods têm `automountServiceAccountToken: false` e o pipeline só aplica secret, configmap, deployment e service ([[Pendencias-Infraestrutura]]). Por isso a pausa do agendamento deve ser um **flag no banco**, e não um `suspend` do CronJob feito pela API, que exigiria permissão no cluster `[INFERENCIA]`.

## Subquestões que a decisão abre (precisam de resposta do produto)

1. ~~**Um comando ou dois?**~~ **Respondida (2026-11-17): um comando.** Pausar pausa o job e o agendamento juntos. Ver "Respostas do usuário, terceira rodada" abaixo; abre a questão de escopo (qual job e se vale para todos).
2. ~~**Retomar e catch-up**~~ **Respondida (2026-11-17): os dias perdidos são descartados.** Ver a seção "Respostas do usuário" abaixo. Com o comando único (subquestão 1), **assumo que retomar também é um comando que reativa os dois efeitos** `[HIPOTESE]`; confirmar.
3. **Job agendado em execução quando se pausa o agendamento:** pausa também a execução (efeito a) ou só impede os próximos?
4. ~~**Slot de concorrência**~~ **Respondida (2026-11-17): o job pausado deve liberar o slot, para que os demais não fiquem em starvation.** Ver "Respostas do usuário". Ainda **verificar no código** como `signal.check()` espera hoje, para saber o tamanho da mudança.
5. **Reinício durante a pausa:** o job `paused` não deve ser relançado por `recover_interrupted`. Verificar o comportamento atual (o código relança `running/queued/recovering`) e criar teste.
6. **Prazo e alerta:** uma análise de fim do dia pausada passa do prazo (08:00 America/Chicago). Quem é alertado e existe teto de pausa?
7. **Pausa de fila (parar de despachar) como operação própria:** não foi pedida. Se pausar o agendamento já impede novos jobs agendados e o job manual continua permitido, a pausa de fila pode não ser necessária; confirmar.

## Respostas do usuário (2026-11-17, segunda rodada)

`[DECISAO-USUARIO]`, dadas na sessão de pesquisa.

### 1. Dias perdidos durante a pausa do agendamento são descartados

- **Regra:** ao retomar, o agendamento dispara apenas o **próximo dia de negócio devido**. Os dias que venceram enquanto estava pausado **não** são recuperados.
- **Conflito com o código atual:** o scheduler tem catch-up de N dias `[evidência do Devin: scheduler.py]`. Esse catch-up foi pensado para queda e indisponibilidade, não para pausa deliberada. É preciso **distinguir** os dois casos: o catch-up por falha continua; o catch-up após pausa é suprimido.
- **Desenho possível** `[INFERENCIA]`: registrar o momento da pausa e, ao retomar, gravar os dias do intervalo como **ignorados** na tabela `scheduled_analysis_runs`. O índice único `(schedule_name, business_date)` já impede disparo duplicado, então uma linha com status "ignorado por pausa" também impede o catch-up. **Verificar** se o enum de status do código aceita um valor assim e como `due_business_dates` consulta a tabela.
- **Fronteira:** o descarte vale para dias **sem job disparado**. O job do dia que **já estava em execução** quando se pausou **não** é descartado; ele retoma do checkpoint ao retomar (efeito a).
- **Em outras ferramentas:** o Schedule do Temporal tem Catchup Window com **padrão de 1 ano e mínimo de 10 s** ([[Temporal]], `[OFICIAL]`, confirmado na validação cruzada). Ou seja, **pelo padrão ele recuperaria** as ações perdidas ao despausar; para descartar os dias seria preciso configurar uma janela curta, e o efeito exato com pause e retomada de dias de negócio deve ser confirmado na PoC `[HIPOTESE]`. No catálogo (S0/S1/S2), o descarte é lógica própria.
- **Alerta:** descartar silenciosamente um dia da análise é arriscado para o negócio. Registrar em log e em tabela cada dia descartado, e avisar quem pausou.

### 2. Job pausado deve liberar o slot de concorrência

- **Regra:** um job pausado **não conta** no limite de concorrência e **não pode segurar** thread, slot ou modelo. Isso evita starvation dos demais.
- **Consequência de desenho:** a pausa passa a ser **"checkpoint, parar e liberar"**, e a retomada passa a ser **"reenfileirar e retomar do checkpoint"**, e não "acordar uma thread dormindo". Isso é coerente com o que o código já faz na recuperação (retomada por checkpoint, `skip_existing`), então reaproveita lógica existente `[INFERENCIA]`.
- **O que liberar ao pausar:** o slot do semáforo (ou da contagem no catálogo), os 4 `ThreadPoolExecutor` (LLM 100 threads, Whisper 1, transcrição, enriquecimento), o consumo do limitador global de RPM ([[Limite-Global-de-Taxa-LLM]]) e, se o worker for separado, a memória do modelo Whisper ([[Workers-com-Modelos-Locais]]).
- **Risco inverso (starvation do job retomado):** ao retomar, o job volta para a fila e pode esperar atrás de outros por tempo indefinido. É preciso uma política explícita: por exemplo, manter a posição original por tempo de criação, ou dar prioridade igual à de um job novo do mesmo tipo. **Decisão de produto pendente.**
- **Efeito nas opções:** reforça S0/S1/S2 (checkpoint e reenfileiramento já fazem parte do desenho). No Temporal, o pause de Activity interrompe a execução e libera o slot do worker, mas a retomada depende do retry e do heartbeat, e a política de ordem na fila é do servidor. Nenhuma nota da [[Matriz-Ponderada]] foi alterada.
- **Teste de aceitação:** o experimento 3 do [[Plano-de-Benchmark]] passa a ser critério de aceite: pausar o único job em execução e provar que um segundo job manual começa a rodar sem esperar a retomada.

### 3. Volume de conversas é relativo; considerar o fuso horário americano

- **Leitura:** não existe um número fixo de conversas por dia. O volume varia por dia de negócio, e o "dia" é definido no fuso americano. O código usa `America/Chicago` `[evidência do Devin: scheduler.py e k8s/prd/configmap.yaml]`, com janela do dia convertida para UTC e tratamento de horário de verão. **Assumo `America/Chicago`**; se o fuso de referência for outro, avisar.
- **Consequências:**
  1. O dimensionamento e os benchmarks devem usar uma **distribuição** (mediana, percentil 95 e máximo por dia de negócio), e não um valor único. Cenários de teste: dia típico, dia de pico e dia de horário de verão (23 h e 25 h).
  2. A análise de fim do dia roda às 03:00 com prazo às 08:00 no fuso americano; a janela de 5 h é o orçamento de tempo para o pior dia.
  3. O catch-up e o descarte da decisão 1 também se medem em **dia de negócio americano**, não em dia UTC.
- **Como obter os números** (pendente): na segunda rodada do Devin ou por consulta somente leitura ao banco, usando a **mesma função de janela do dia** do scheduler (`day_window`), contar conversas por dia de negócio nos últimos meses e tirar mediana, p95 e máximo. O esquema das tabelas de conversas não foi examinado aqui, então a consulta **não** está escrita; é uma tarefa para quem tem o código.

## Respostas do usuário, terceira rodada (2026-11-17)

`[DECISAO-USUARIO]`: **um comando** pausa o job em execução e o agendamento. A interpretação "um comando só" deixou de ser hipótese.

### Consequências de desenho

- **Atomicidade:** os dois efeitos devem ser registrados **na mesma transação** no catálogo (por exemplo, `pause_requested` no job e `schedule_enabled = false`), para não haver estado intermediário em que o job pausou mas o agendamento ainda dispara, ou o contrário. Se a transação falhar, nada muda. Em ferramentas sem transação entre as duas operações (por exemplo, Temporal: pause de Schedule e pause de Activity são chamadas distintas), é preciso orquestrar com compensação e tratar a falha parcial `[INFERENCIA]`.
- **Ordem sugerida:** pausar o agendamento primeiro (para nenhum job novo nascer durante a pausa) e depois sinalizar o job em curso. Na retomada, a ordem inversa: retomar o job e só então reativar o agendamento.
- **Idempotência do comando:** pausar algo já pausado e retomar algo já ativo devem ser operações seguras (sem erro e sem efeito duplicado), porque a API será chamada de várias réplicas e o frontend pode repetir cliques.
- **Retomada:** assumo **um comando** que reativa os dois e aplica o descarte dos dias perdidos (decisão 1 da rodada anterior) `[HIPOTESE]`; confirmar.
- **Contrato da API:** hoje existem rotas `POST /jobs/{id}/pause|resume` por job e `GET|PUT /schedule` `[evidência do Devin]`. O comando único precisa de uma decisão de contrato (estender a rota existente ou criar uma nova) que **preserve os estados e o `JobResponse`** consumidos pelo frontend. Não foi analisado o impacto no frontend.

### Questão nova que esta resposta abre: qual é o escopo do comando? (respondida: opção 3, ver a seção seguinte)

1. **Qual job?** O comando pausa um job específico (`/jobs/{id}/pause`) **e também** o agendamento? Isso implica que pausar uma análise **manual** pararia a análise automática de fim do dia, o que talvez não seja o desejado.
2. **Ou é um comando global** ("pausar tudo"), que pausa todos os jobs em execução e o agendamento?
3. **Ou só vale quando o job pausado é o agendado** (o do fim do dia), caso em que pausar um job manual não mexe no agendamento?
4. Se houver vários jobs em execução no futuro (hoje o limite é 1), "pausar" pausa todos?

**Recomendação (a validar com o produto):** oferecer o comando global como o "um comando" pedido, mantendo a rota por job só para o job individual. Mas isso é uma suposição minha; a resposta depende de como o produto usa a pausa hoje.

## Respostas do usuário, quarta rodada (2026-11-17): escopo do comando

`[DECISAO-USUARIO]`: **o agendamento só é pausado quando o job pausado é o agendado (o do fim do dia). Pausar um job manual não mexe no agendamento.**

### Regras resultantes

| Situação | O que o comando faz |
|---|---|
| Pausar um job **agendado** (o do fim do dia) | Pausa a execução em curso **e** o agendamento, na mesma transação; libera o slot; não dispara novos jobs agendados |
| Pausar um job **manual** | Pausa só aquele job (checkpoint, parar, liberar o slot); o agendamento **não** é alterado |
| Retomar um job agendado | Retoma do checkpoint e reativa o agendamento; os dias que venceram durante a pausa são descartados |
| Retomar um job manual | Só reenfileira aquele job; o agendamento não é tocado |

### Como distinguir job agendado de manual

O código já registra a origem do job em `params.trigger` (manual ou agendado) `[evidência do Devin: AVALIACAO_MIGRACAO_JOBS §4]`. A regra pode se apoiar nesse campo, sem criar tipo novo de job. **Não verificado**: se todos os caminhos que criam jobs preenchem o campo de forma consistente, inclusive `POST /schedule/run` (execução manual do agendamento) e o `routes_agent_chat`, que também cria jobs.

### Pontos de desenho que essa regra cria

1. **Restaurar, não reativar cegamente:** se o agendamento já estava **desabilitado** pelo usuário (por exemplo, via `PUT /schedule`) antes da pausa, retomar **não** deve reabilitá-lo. Guardar o estado anterior do agendamento no momento da pausa (por exemplo, `schedule_was_enabled`) e restaurar só o que o próprio comando alterou `[INFERENCIA]`.
2. ~~**Pausar o agendamento sem job agendado em execução**~~ **Respondida (2026-11-17): o comando pausa o agendamento mesmo sem job em execução; no horário combinado, nada roda.** Ver a seção seguinte, que **ajusta** a regra desta lista.
3. **`POST /schedule/run`:** o job disparado manualmente pelo agendamento é "agendado" (trigger do scheduler) ou "manual" (acionado por um usuário)? Define se pausá-lo pausa o agendamento. Sugestão: tratar como **manual** quando o disparo vem de uma pessoa, e como **agendado** só quando vem do scheduler `[HIPOTESE]`; confirmar.
4. **Pausa que atravessa a virada do dia:** se o job agendado do dia D está pausado quando chegaria o disparo do dia D+1, o agendamento (pausado) não dispara D+1. Ao retomar, o job de D continua do checkpoint, o agendamento reativa, e D+1 é descartado conforme a decisão sobre dias perdidos. Faz sentido, mas é um cenário a testar.
5. **Job manual e agendado simultâneos:** o limite global é 1 hoje. Pausar o agendado libera o slot para o manual esperar (decisão sobre slot). Pausar o manual não afeta o agendado, que segue na fila ou em execução.

### Efeito nas opções

- **S0/S1/S2 (catálogo):** simples. A transação única vale só quando `trigger = agendado`; para `manual` apenas o job muda.
- **Temporal:** o comando vira uma orquestração com condição (pausar Schedule apenas se o workflow for do agendamento); a falha parcial deve ser compensada.
- **Nenhuma nota da [[Matriz-Ponderada]] foi alterada.**
- **Testes a adicionar ao [[Plano-de-Benchmark]]:** pausar um job manual com o agendamento ativo e confirmar que o agendamento **não** é afetado; pausar o job agendado e confirmar que ambos pausam; retomar e confirmar que o estado anterior do agendamento é restaurado.

### Ainda em aberto

- A dúvida do item 2 foi respondida na sexta rodada; resta a do item 3 (`/schedule/run`).
- Política de ordem ao retomar; reinício durante a pausa; prazo e alerta.

## Respostas do usuário, sexta rodada (2026-11-17): pausar o agendamento sem job em execução

`[DECISAO-USUARIO]`: **pausar o agendamento sem job agendado em execução é possível; quando chegar o horário combinado, o job não roda.** Isto **ajusta** a regra da quarta rodada, que só alcançava o agendamento através do job agendado.

### Regra revisada: o alvo do comando é a "análise agendada", não um job

| Situação | O que o comando faz |
|---|---|
| Há job agendado em execução | Pausa a execução (checkpoint, parar, liberar o slot) **e** o agendamento, na mesma transação |
| **Não** há job agendado em execução (por exemplo, antes das 03:00 ou depois de o dia terminar) | Pausa **só o agendamento**: no horário combinado nenhum job agendado é disparado |
| Pausar um job **manual** | Só esse job; o agendamento não muda (decisão da quarta rodada) |
| Retomar | Retoma o job agendado, se estiver pausado, e **restaura** o estado anterior do agendamento. Dias que venceram durante a pausa são descartados |

- **Consequência de desenho:** o comando passa a ter como alvo a **análise agendada como entidade** (agendamento mais o job em curso, se houver), e não um `job_id`. Isso afeta o contrato da API: não basta estender `POST /jobs/{id}/pause`, porque quando não há job não existe `id`. É necessário um comando no nível do agendamento (por exemplo, no recurso de `schedule`) `[INFERENCIA]`; o contrato exato fica para a decisão de API.
- **Pausa não é o mesmo que desabilitar:** o código já tem `GET/PUT /schedule` com configuração de habilitação `[evidência do Devin]`. "Pausar" deve ser temporário, restaurar o estado anterior ao retomar e aplicar o descarte dos dias perdidos; "desabilitar" é uma configuração permanente. Os dois não devem se confundir nem se sobrescrever (ponto 1 da lista de pontos de desenho).
- **O que o disparador deve verificar:** o scheduler consulta o estado de pausa **antes de criar o job** do horário combinado. Se pausado, não cria o job e **registra o dia como descartado** (decisão sobre dias perdidos), com log e alerta para quem pausou.
- **Hora exata do horário combinado:** hoje 03:00 no fuso `America/Chicago`, com prazo de 08:00 (configuração de produção `[evidência do Devin]`). A comparação deve usar o dia de negócio nesse fuso, inclusive em dias de horário de verão (23 h e 25 h).

### Testes a adicionar ao [[Plano-de-Benchmark]]

- Pausar o agendamento às 02:00 sem nenhum job em execução e confirmar que **nada roda às 03:00**; confirmar que o dia fica registrado como descartado.
- Pausar às 02:00 e retomar às 02:30, **antes** das 03:00: o job do dia **deve** rodar normalmente às 03:00 (não houve dia perdido).
- Pausar depois do término da análise do dia e retomar no dia seguinte antes das 03:00: nada é descartado.
- Pausar e reiniciar o pod: o estado de pausa do agendamento deve persistir (está no banco, não em memória).

## Respostas do usuário, quinta rodada (2026-11-17): política de ordem ao retomar

`[DECISAO-USUARIO]`: o usuário **concordou** com a política de ordem proposta. Duas respostas explícitas: **o job agendado tem prioridade** (sobre o manual) e **o aging é configurável**. A política em si é proposta da pesquisa (`[INFERENCIA]`, sem medição).

### Política adotada

1. **O job retomado mantém o horário original de entrada na fila.** A pausa não reinicia a posição e não pune o job.
2. **Sem preempção.** O retomado não tira o slot de quem já está rodando; espera o job atual terminar e então é o primeiro da fila. Com limite de 1 job, a espera máxima é o tempo restante do job atual, ou seja, limitada.
3. **Prioridade por tipo mais envelhecimento (aging).** O job **agendado tem prioridade sobre o manual** (decisão do usuário). A prioridade efetiva sobe com o tempo em que o job fica `queued`, o que impede starvation de jobs manuais. O tempo em `paused` não conta como espera. **O passo do aging é configurável** (decisão do usuário).
4. **Alerta de espera:** se um job retomado esperar mais que um limite T, gera alerta; para o agendado, T deriva do prazo das 08:00 (America/Chicago). **O valor de T e o passo inicial do aging ainda não foram definidos.**

Ordem de claim no catálogo: `(prioridade efetiva, horário original de entrada na fila)`, com o claim usando `READPAST` (a validar em SQL Server real).

### Consequências

- **Prioridade é funcionalidade nova, não uma inversão:** o código atual **não tem regra de prioridade** (`grep -i priority` em `jobs.py` sem resultado `[evidência do Devin]`). A ordem de hoje é a de chegada ao semáforo de 1 job; o agendado esperar atrás de um manual em execução é consequência desse semáforo, e **não** significa que o manual tenha prioridade. A decisão cria o campo de prioridade no catálogo. Falta verificar no código se o semáforo atende na ordem de chegada. *(Correção 2026-11-17: uma versão anterior desta nota dizia que a decisão "inverte o comportamento atual"; isso foi um exagero e foi retirado.)*
- **Sem preempção:** um job agendado que chega às 03:00 **não interrompe** um job manual em execução. Ele fica em primeiro na fila e começa quando o manual terminar ou for pausado. Se isso puder atrasar demais o prazo das 08:00, a saída seria o alerta de espera ou o usuário pausar o manual. **Decisão explícita do usuário (2026-11-17): o agendado não deve interromper um job em execução**; preempção automática está descartada.
- **Configuração:** o passo do aging, o limite T do alerta e os valores de prioridade devem ficar em configuração (por exemplo, `app_settings` ou variáveis do ConfigMap), com valores iniciais a definir com dados reais de duração e volume.
- **Dependência da ferramenta:** o desenho é direto com o catálogo no SQL Server (S0, S1 e S2). Em ferramentas com fila FIFO ou prioridade limitada, a ordem fica mais restrita `[INFERENCIA]`.

### Testes a adicionar ao [[Plano-de-Benchmark]]

- Pausar o job A com B e C na fila; retomar A; A deve ser o próximo depois do job atual.
- Carga contínua de jobs agendados de prioridade mais alta; um job manual deve ainda assim rodar após o tempo definido pelo aging (sem starvation).
- Job agendado chegando às 03:00 com um manual em execução: o agendado fica primeiro na fila e não preempta.
- Alerta de espera dispara quando um retomado excede T.

### Ainda em aberto

Valor de T e passo inicial do aging (dependem de dados reais); pausar o agendamento sem job agendado em execução; tratamento de `POST /schedule/run`; reinício do pod durante a pausa; prazo e alerta da análise pausada (o item T acima cobre parte).

## Sensibilidade na matriz ponderada

As notas de [[Matriz-Ponderada]] **não foram alteradas** por esta decisão (continuam julgamento, não medição). Em §7.2 o Temporal recebeu R=4 (e não 5) porque seu pause "nativo" não congela a execução e o código já tem o equivalente; a nota volta a 5 se uma PoC mostrar equivalência com o pause atual. Aritmética de sensibilidade, mudando **só** R do Temporal de 4 para 5 (pesos R=20 no cenário A e R=25 no B):

| Cenário | Temporal atual | Com R=5 | S0 (sem mudança) |
|---|---|---|---|
| A | 2,82 | 3,02 | 3,91 |
| B | 3,56 | 3,81 | 3,57 |

Leitura: em A, o S0 segue à frente; em B, o Temporal passa a liderar por pouco se a PoC confirmar a equivalência. A decisão do usuário **não muda sozinha** a recomendação faseada, mas torna a PoC de pause no Temporal o experimento de maior valor caso o cenário B (CRDs liberados) se confirme. Limitações: a aritmética supõe que as demais notas fiquem fixas; as notas são julgamento do mesmo agente que definiu os pesos.

## O que fazer a seguir

- Confirmar as subquestões 1 a 3 com o produto.
- Verificar no código (segunda rodada do Devin) as subquestões 4 e 5, e se já existe "pausar agendamento".
- Incluir no [[Plano-de-Benchmark]] um teste de pausa: pausar durante a execução, reiniciar o pod, retomar, e pausar o agendamento com um dia vencido para observar o catch-up.
