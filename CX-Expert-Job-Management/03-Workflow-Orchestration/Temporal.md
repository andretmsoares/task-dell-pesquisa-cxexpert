---
title: Temporal
type: technology
category: workflow-orchestration
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - orchestration
  - durable-execution
  - temporal
sources:
  - https://github.com/temporalio/temporal
  - https://api.github.com/repos/temporalio/temporal/releases/latest
  - https://github.com/temporalio/sdk-python/releases/latest
  - https://docs.temporal.io/evaluate/development-production-features/schedules
  - https://docs.temporal.io/develop/python/workflows/cancellation
  - https://docs.temporal.io/develop/python/workflows/message-passing
  - https://docs.temporal.io/encyclopedia/workflow/workflow-pause
  - https://docs.temporal.io/activity-operations/pause
  - https://docs.temporal.io/encyclopedia/detecting-activity-failures
  - https://docs.temporal.io/encyclopedia/retry-policies
  - https://docs.temporal.io/task-queue
  - https://docs.temporal.io/develop/worker-performance
  - https://docs.temporal.io/design-patterns/fairness
  - https://docs.temporal.io/temporal-service/persistence
  - https://docs.temporal.io/self-hosted-guide/defaults
  - https://docs.temporal.io/self-hosted-guide/deployment
  - https://docs.temporal.io/self-hosted-guide/monitoring
  - https://docs.temporal.io/cloud/pricing
  - https://raw.githubusercontent.com/temporalio/sdk-python/main/temporalio/worker/_worker.py
---

# Temporal

Parte da pesquisa de [[Comparativo-Orchestrators]]. Relacionadas: [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]]. Concorrentes diretos: [[Hatchet]], [[Restate]], [[Prefect]].

## Resumo

Plataforma de **durable execution**: o código do workflow (Python, no nosso caso) é reexecutado deterministicamente a partir de um histórico de eventos persistido, de modo que uma queda de worker não perde progresso. É o candidato mais completo para ciclo de vida de jobs (cancelar, pausar, signal/query/update, schedules), ao custo de um **cluster próprio (servidor + banco)** ou do Temporal Cloud pago.

- Versão do servidor verificada: **v1.32.2**, publicada em 2026-11-02 `[OFICIAL]` (https://api.github.com/repos/temporalio/temporal/releases/latest, acesso 2026-11-17).
- SDK Python verificado: **1.36.1** (release de "14 Nov"; ano e Python mínimo não exibidos na página) `[OFICIAL]` (https://github.com/temporalio/sdk-python/releases/latest, acesso 2026-11-17).
- Licença do servidor: **MIT**; ~24,5 mil estrelas no GitHub `[OFICIAL]` (https://github.com/temporalio/temporal, acesso 2026-11-17).
- Descrição do repositório: "durable execution platform" que executa workflows e trata falhas intermitentes e retries automaticamente `[OFICIAL]`.

## Modelo de execução

| Conceito | O que é | Observação |
|---|---|---|
| Workflow | Função determinística, durável, que orquestra | O histórico de eventos é a fonte da verdade; replay após falha |
| Activity | Unidade de trabalho com efeitos colaterais (I/O, chamar o LLM, gravar no SQL Server) | Retentada pelo servidor; at-least-once |
| Worker | Processo nosso que executa workflows e activities fazendo polling | Escala horizontalmente; pods stateless |
| Task Queue | Fila lógica em que o servidor despacha tarefas aos workers | 4 partições por padrão, cada tarefa vai a uma partição aleatória `[OFICIAL]` (https://docs.temporal.io/task-queue) |
| Schedule | Objeto independente que dispara workflows (cron/intervalo) | Substitui o antigo "cron workflow" |

Tradução para o CX Expert `[INFERENCIA]`: cada "análise" = um Workflow (um por job, com ID de negócio como Workflow ID); as etapas pesadas (chamada ao modelo, leitura/escrita no SQL Server) = Activities; a análise automática do fim do dia = Schedule.

## Persistência de estado

- Bancos suportados para persistência (versões testadas): Cassandra (3.11, 4.0, 5.0.4+), **PostgreSQL** (13.18, 14.15, 15.10, 16.6), **MySQL** (5.7 e 8.0.19+), SQLite (somente desenvolvimento). Vitess e CockroachDB não são testados `[OFICIAL]` (https://docs.temporal.io/temporal-service/persistence, acesso 2026-11-17).
- **SQL Server não consta** na lista `[OFICIAL]`: o Temporal exigiria um banco adicional (Postgres/MySQL), mesmo que o backend siga em SQL Server. Disponibilidade na Dell: [DELL-NAO-CONFIRMADO].
- Visibilidade: Elasticsearch recomendado em produção; desde o servidor 1.20, a "advanced visibility" também funciona em MySQL 8.0.17+/PostgreSQL 12+/SQLite `[OFICIAL]` (mesma página). Ou seja, Elasticsearch não é obrigatório nas versões atuais.
- Limites padrão: histórico com aviso a 10 MB / erro a 50 MB; 10.240 eventos de aviso / 51.200 de erro; payload com aviso a 512 KB / erro a 2 MB; 2.000 activities/signals/cancels pendentes por workflow `[OFICIAL]` (https://docs.temporal.io/self-hosted-guide/defaults). Resultados grandes de análise devem ir ao SQL Server/objeto, não no payload.

## Recuperação após falhas

- Queda de pod do worker: a activity em andamento estoura o Start-To-Close/Heartbeat Timeout e é retentada em outro worker; o workflow é reexecutado por replay até o ponto da falha `[OFICIAL]` (https://docs.temporal.io/encyclopedia/detecting-activity-failures). Detalhes de semântica em [[Recuperacao-de-Falhas]].
- Garantia: activities são **at-least-once**; a atividade pode rodar duas vezes (ex.: worker morre depois de gravar no SQL Server e antes de reportar). Portanto o efeito único exige [[Idempotencia]] (usar Workflow ID + Activity ID como chave idempotente) `[INFERENCIA]`, ver [[Garantias-de-Execucao]].
- Evitar jobs "presos": Heartbeat Timeout detecta worker travado; sem heartbeat a activity só falha pelo Start-To-Close.

## Retry, backoff e timeout

- Retry Policy padrão de activities: intervalo inicial 1 s, coeficiente 2.0, intervalo máximo 100x o inicial (100 s), tentativas ilimitadas `[OFICIAL]` (https://docs.temporal.io/encyclopedia/retry-policies).
- Workflows **não** sofrem retry por padrão (mesma fonte).
- Quatro timeouts de activity: Schedule-To-Start (padrão infinito), Start-To-Close, Schedule-To-Close (padrão infinito), Heartbeat; é obrigatório definir Start-To-Close ou Schedule-To-Close `[OFICIAL]` (https://docs.temporal.io/encyclopedia/detecting-activity-failures). Ver [[Retry-e-Backoff]].

## Agendamento e execução sob demanda

- **Sob demanda**: o FastAPI chama `client.start_workflow(..., id=job_id)` `[INFERENCIA]`; Workflow ID funciona como chave de unicidade (política de reuso configurável; não verificada em detalhe nesta pesquisa).
- **Schedules**: expressões cron (strings ou campos nomeados), intervalos, exclusões, jitter, **timezone** no Spec (exclusões e fuso embutido via SDK/API, mas **não** via CLI ou Web UI) `[OFICIAL]` (https://docs.temporal.io/evaluate/development-production-features/schedules).
- **Overlap policy** (evita duplicar a análise do fim do dia): `Skip` (padrão), `BufferOne`, `BufferAll`, `CancelOther`, `TerminateOther`, `AllowAll`; um workflow pausado ainda conta como em execução (mesma fonte).
- Pausar/despausar Schedule interrompe ações futuras sem afetar execuções em curso; também há Backfill, Trigger manual, Catchup Window (padrão de um ano, mínimo 10 s) e limite de ações (mesma fonte).
- Execução em data/hora específica: possível iniciando um workflow com delay/timer `[INFERENCIA]`; não verificado em fonte.

## Controle de concorrência e prioridade

- Concorrência por worker: o SDK usa "slot suppliers" (Fixed Size, Resource-Based, Custom) por tipo de slot (workflow, activity, local activity, Nexus) `[OFICIAL]` (https://docs.temporal.io/develop/worker-performance). Parâmetros Python verificados na validação cruzada 2026-11-17 no código do SDK (`temporalio/worker/_worker.py`) `[OFICIAL]`: `max_concurrent_activities`, `max_concurrent_workflow_tasks`, `max_concurrent_local_activities`, `max_concurrent_nexus_tasks` (mutuamente exclusivos com `tuner`; sem configuração, 100 slots fixos por tipo), `max_activities_per_second` (por worker) e `max_task_queue_activities_per_second` (servidor; vale o último poller se workers divergirem).
- Concorrência **global** = soma dos slots de todos os workers de uma Task Queue `[INFERENCIA]`.
- Concorrência **por tipo de job**: não há um limite declarativo por tipo de activity verificado. Padrões práticos `[INFERENCIA]`: Task Queues separadas por tipo (cada uma com seus workers/slots), ou semáforo/Workflow que serializa. Marcado como **Parcial/Configurável**.
- Rate limit de despacho: filas de activities suportam throttling no servidor `[OFICIAL]` (https://docs.temporal.io/task-queue).
- Prioridade e fairness: números menores de prioridade são despachados primeiro; fairness com chave e peso, limites por chave; é "best-effort" e probabilística, e não reordena backlog existente `[OFICIAL/parcial via busca]` (https://docs.temporal.io/design-patterns/fairness; resultados de busca; página canônica de configuração não aberta).

## Cancelamento, pausa e diferenças de operação

Quatro operações distintas (nunca equivalentes):

| Operação | O que faz no Temporal | Fonte |
|---|---|---|
| **Cancelar** workflow | Registra `WorkflowExecutionCancelRequested`, agenda workflow task e o código pode limpar (análogo a SIGTERM) | https://docs.temporal.io/develop/python/workflows/cancellation |
| **Terminate** | Encerra imediatamente, sem executar código do workflow (análogo a kill) | mesma |
| **Pausar workflow** | Para novo progresso (nenhum novo workflow/activity task é despachado); activities já em andamento não são interrompidas; signals são aceitos; Updates e Queries são rejeitados; timeouts continuam; terminate segue valendo; pedidos de cancel são registrados e só têm efeito após Unpause (validação cruzada 2026-11-17) | https://docs.temporal.io/encyclopedia/workflow/workflow-pause |
| **Pausar Schedule** | Impede disparos futuros; não afeta execuções em curso | https://docs.temporal.io/evaluate/development-production-features/schedules |
| **Pausar Activity** | Impede novos retries (servidor 1.28+); a tentativa em curso continua | https://docs.temporal.io/activity-operations/pause |
| Pausar fila / worker | Não há "pausar Task Queue" nativo verificado; parar workers apenas deixa tarefas acumulando (a pausa de workflow não pausa Task Queues nem Namespaces, segundo a doc) | página de pause |

Detalhes importantes:
- Cancelar uma **activity em execução** só funciona se ela emite Heartbeats; sem heartbeat ela não recebe o pedido (exceto Local Activities) `[OFICIAL]` (página de cancelamento). Para análises longas, é preciso instrumentar heartbeats.
- **Workflow Pause**: exige servidor v1.30+, flag `frontend.WorkflowPauseEnabled`, CLI 1.6.0+, UI 2.47.2+; no Temporal Cloud é **pré-release e apenas por convite** `[OFICIAL]` (página de pause, acesso 2026-11-17). Antes disso a prática era um Signal que o workflow trata (`wait_condition`) `[INFERENCIA]`.
- Excluir: não verificado em fonte (terminar + retenção do namespace; há deleção por visibility/batch). Marcar como **Parcial**.

## Signals, Queries, Updates

| | Query | Signal | Update |
|---|---|---|---|
| Efeito | Lê estado | Muda estado | Muda estado e devolve resultado |
| Retorna valor | Sim | Não | Sim |
| Vai ao histórico | Não | Sim | Sim |
| Quem espera | Resposta do worker | Só aceite do servidor | Aceite e, opcionalmente, conclusão |

Fonte: https://docs.temporal.io/develop/python/workflows/message-passing (acesso 2026-11-17). Para o CX Expert, **Query** serve para progresso (`workflow.query` devolve percentual) e **Signal/Update** para pause/resume/prioridade `[INFERENCIA]`. Atenção: Queries são rejeitadas com o workflow pausado.

## Status e progresso para a API

O FastAPI pode `describe()` o workflow (status) e fazer `query` (progresso customizado) `[INFERENCIA]`. Alternativa mais barata: a activity grava o progresso no SQL Server e a API lê direto, sem depender do worker estar vivo.

## Integração Python / FastAPI

- SDK Python oficial (`temporalio`), com cliente assíncrono. **Não há guia oficial de FastAPI**; os exemplos encontrados são de terceiros (cliente criado no `lifespan` e guardado em `app.state`; worker em processo separado) `[COMUNIDADE]`, via busca web em 2026-11-17 (exemplo https://brunseba.github.io/temporal-io-tech-watch/development/fastapi-integration, conteúdo não aberto, apenas listado).
- Sandbox de workflow: código de workflow roda em sandbox que restringe imports não determinísticos (página não aberta; não verificado detalhes).
- Separar API e workers é o padrão (pods distintos, mesma imagem ou imagens separadas) `[INFERENCIA]`.

## UI, logs e métricas

- Web UI nativa lista execuções, histórico de eventos, filtra por status (ex.: `ExecutionStatus="Paused"`). Dashboards de Grafana comunitários para métricas de servidor e SDK; servidor e SDK expõem métricas Prometheus mediante configuração `[OFICIAL]` (https://docs.temporal.io/self-hosted-guide/monitoring). Helm chart já popula dashboard Grafana (mesma fonte). Ver [[Metricas]].

## Infraestrutura necessária (autohospedado)

- Serviços do Temporal Server (frontend, history, matching, worker) + UI + banco (Postgres ou MySQL) + opcional Elasticsearch. Helm charts rodam no Kubernetes ligados a um banco existente; imagens 1.30+ exigem chart 0.73.1+ `[OFICIAL]` (https://docs.temporal.io/self-hosted-guide/deployment). Docker Compose oficial traz Postgres + Elasticsearch para dev.
- O servidor deve ser protegido como um banco de dados e não exposto à internet (mesma fonte).
- Detalhes de dimensionamento (número de shards imutável etc.) não foram abertos: não verificado.
- Disponibilidade no KOB/DDC: [DELL-NAO-CONFIRMADO]. Ver [[Recomendacao-Arquitetural]].

## Temporal Cloud e custos

- Modelo de consumo (Actions + Storage) mais plano de suporte `[OFICIAL]` (https://docs.temporal.io/cloud/pricing, acesso 2026-11-17):
  - Actions: US$ 50 por milhão (Developer); planos maiores têm faixas decrescentes (US$ 50/45/40/35/30/25 por milhão).
  - Storage: ativo US$ 0,042/GBh, retido US$ 0,00105/GBh.
  - Planos: Developer US$ 0 base + 10% do uso; Business maior entre US$ 500/mês e 10% do uso (inclui 2,5 M Actions); Enterprise/Mission Critical sob cotação.
- Para volumes pequenos o Cloud é barato, mas envia metadados/payloads a um SaaS externo; adequação à política da Dell: [DELL-NAO-CONFIRMADO] (provavelmente exige aprovação de segurança) `[HIPOTESE]`.
- Mudanças de licença: o servidor permanece MIT na verificação feita. Não encontrei histórico de relicenciamento (não verificado em profundidade).

## Complexidade operacional e é excessivo para o CX Expert?

`[INFERENCIA]`, a validar contra volume real:

- A favor: exige de fato os requisitos centrais (sobreviver a queda de pod sem perder progresso, cancelamento gracioso, schedules com overlap policy e timezone, signals/queries/updates, UI pronta).
- Contra: novo paradigma (determinismo, versionamento de workflow, sandbox), cluster de 4 serviços + banco **fora do SQL Server**, e operação de upgrades de schema. Prioridade e concorrência por tipo exigem desenho (Task Queues por tipo, fairness).
- Veredito preliminar: **merece shortlist** se a Dell já tiver Temporal/Postgres ou aceitar Temporal Cloud; **excessivo** se o objetivo for só uma fila com prioridade/limites e cron, caso em que [[Hatchet]] (só Postgres) ou uma fila de tarefas (ver [[Comparativo-Task-Queues]]) é mais proporcional.

## Limitações e pontos negativos

- Banco adicional obrigatório (SQL Server não suportado); Cassandra/Elasticsearch aumentam custo se escolhidos.
- Curva de aprendizado e regras de determinismo; mudanças de código exigem versionamento de workflows em execução.
- Concorrência por tipo de job não é nativa; prioridade/fairness são "best-effort".
- Workflow Pause é recente (1.30+), atrás de flag e pré-release no Cloud.
- Cancelar activity em execução exige heartbeat.
- Guia oficial FastAPI inexistente.
- Limites de tamanho de histórico/payload.

## Classificação resumida (para [[Matriz-Comparativa]])

| Requisito | Classe | Observação |
|---|---|---|
| Persistência | Nativo | Histórico de eventos em Postgres/MySQL/Cassandra |
| Prioridade | Configurável | Priority keys; best-effort |
| Concorrência global | Configurável | Slots por worker; soma na Task Queue |
| Concorrência por tipo | Parcial | Task Queues separadas ou semáforo no código |
| Cron/schedule + timezone | Nativo | Schedules com overlap policy |
| Retry/backoff/timeout | Nativo | Política por activity |
| Pausa | Nativo (recente) | Workflow Pause 1.30+; Schedule pause; pausa de fila não nativa |
| Cancelamento em execução | Nativo | Cancel gracioso; heartbeat necessário na activity |
| Status/progresso | Nativo | Describe/Query |
| UI/Prometheus | Nativo/Configurável | UI nativa; métricas exigem configuração |
| Licença | Nativo (MIT) | Cloud pago |

Validação cruzada 2026-11-17: confirmados servidor v1.32.2 e SDK Python 1.36.1 (PyPI), licença MIT, Workflow Pause (1.30+, flag, CLI 1.6.0+, UI 2.47.2+, Cloud só por convite), cancel (SIGTERM, requer heartbeat) vs terminate (kill), overlap policies (Skip padrão), Catchup Window (1 ano/10 s) e timezone só por SDK/API. Preenchidos os nomes dos parâmetros Python de concorrência. Pausa de Task Queue e Workflow ID reuse policy seguem não verificados. Ver [[Validacao-Cruzada]].
