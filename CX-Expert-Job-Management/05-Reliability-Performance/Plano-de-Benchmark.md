---
title: Plano de Benchmark Controlado
type: research
category: reliability
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - benchmark
  - chaos
  - k6
  - locust
sources:
  - https://github.com/steventen/python_queue_benchmark
  - https://temporal.io/blog/benchmarking-latency-temporal-cloud-vs-self-hosted-temporal
  - https://docs.celeryq.dev/en/stable/userguide/configuration.html
  - https://www.rabbitmq.com/docs/quorum-queues
---

# Plano de Benchmark Controlado e Reproduzível

Relacionadas: [[Metricas]], [[Benchmarks]], [[Cenarios-de-Falha]], [[Garantias-de-Execucao]], [[Idempotencia]], [[Recuperacao-de-Falhas]], [[Retry-e-Backoff]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]].

Este é um **plano** (hipótese de trabalho, [INFERENCIA]); nada aqui foi executado. Nenhum resultado foi medido por este agente. Os trabalhos publicados usados como ponto de partida estão em [[Benchmarks]] (repositório steventen/python_queue_benchmark; framework `temporalio/benchmark-latency` com Omes do Temporal [OFICIAL]). [DELL-NAO-CONFIRMADO] Disponibilidade de Chaos Mesh/permissões de `kubectl delete` e de brokers no KOB/DDC.

## 1. Objetivo e candidatas

Comparar, com o mesmo workload e a mesma infraestrutura, as finalistas (propor reduzir a 4 a 5 após a [[Matriz-Comparativa]]): Celery+RabbitMQ (quorum, acks_late), Celery+Redis, Dramatiq+RabbitMQ, RQ+Redis, Temporal, e uma baseline "K8s Job/CronJob" ou Argo. Prefect e Airflow entram só se a recomendação indicar orquestração de DAGs.

## 2. Ambiente

- Cluster de teste (kind/k3d local para dry-run; namespace dedicado no KOB para a medição real [DELL-NAO-CONFIRMADO]).
- Mesmos `requests/limits` de CPU/memória por worker (ex.: 1 vCPU / 1 GiB), mesma imagem Python, mesmo número de threads/processos por worker (variável controlada).
- Broker/DB com recursos fixos e **HA configurada como será em produção** (RabbitMQ 3 nós quorum; Redis com AOF `everysec`; Temporal com PostgreSQL). Registrar versões exatas (Celery, Dramatiq, RQ, RabbitMQ, Redis, Temporal server/SDK, Python, K8s).
- SQL Server real ou contêiner equivalente para os efeitos sintéticos; o destino de efeitos é o mesmo para todas.
- Observabilidade: Prometheus + Grafana, kube-state-metrics, métricas nativas de cada ferramenta; relógio sincronizado (usar `SYSUTCDATETIME()` do banco para todos os timestamps).

## 3. Workload sintético semelhante às análises do CX Expert [HIPOTESE de domínio]

Sem acesso ao código nem a dados reais; os perfis abaixo precisam ser calibrados com tempos reais das análises.

Tarefa `analysis(job_id, tipo, duracao)` com fases:
1. Leitura de dados no SQL Server (consulta com `WAITFOR`/leitura sintética de N linhas).
2. "Processamento" (CPU burn curto ou `sleep` conforme perfil).
3. Chamada a serviço externo simulado (HTTP mock com latência, 5% de erros 503 transitórios).
4. **Efeito**: `INSERT` em `effects(job_id, attempt_id, written_at)` e `UPSERT` do resultado; transação única. Efeito exposto a duplicidade (sem idempotência no perfil "ingênuo"; com idempotência no perfil "correto").
5. Atualização de estado `done`.

Perfis de duração:
| Perfil | Duração | Uso |
|---|---|---|
| P0 noop | ~0 s | Overhead puro (como o benchmark naive de [[Benchmarks]]) |
| P1 curta | 2 s | Análise leve sob demanda |
| P2 média | 30 s | Típica [HIPOTESE] |
| P3 longa | 5 a 10 min | Análise de fim de dia por cliente; testa timeouts, heartbeat e visibility timeout |

Mix: 80% P1/P2 sob demanda (chegada Poisson), rajadas de fim de dia (P3, N=200) em horário agendado por cron. Prioridades: 2 níveis (interativa > batch). Limites: concorrência global=W e por tipo (ex.: 2 simultâneas do tipo "pesada").

## 4. Experimentos

### Experimento A: Overhead e throughput (P0)
M=20.000 jobs P0; N workers em {1, 2, 4, 8}; repetir 5 vezes; descartar warm-up. Métricas: throughput, enqueue time, queue-wait p50/p95/p99, CPU/mem por componente, eficiência de escala. Variar: com/sem publisher confirms; Celery prefetch 1 vs 4.

### Experimento B: Escalabilidade com carga realista (P1/P2 + mix)
N in {1,2,4,8} workers; chegada em rampa até saturação (k6 ou Locust no endpoint FastAPI `POST /analyses`). Métricas: latência de submissão da API, queue-wait, jobs/min, cap de concorrência respeitado (máx `running` simultâneo <= cap), starvation da fila batch.

### Experimento C: Falhas de worker (cenários 1, 5, 6, 7 de [[Cenarios-de-Falha]])
Durante carga P2/P3 constante, injetar:
- C1 `kubectl delete pod <worker> --grace-period=0 --force` no meio de jobs.
- C2 `SIGKILL` do processo filho (OOM simulado) com `kubectl exec ... kill -9`.
- C3 Kill **após o efeito e antes do ack** (gancho no código: flag que mata o processo logo depois do `INSERT effects`).
- C4 Kill antes de iniciar (logo após receber).
- C5 Partição de rede worker↔broker/DB (Chaos Mesh `NetworkChaos`) por 30-120 s para provocar "dois workers no mesmo job" (visibility timeout curto configurado de propósito).
Ferramentas: `kubectl`, Chaos Mesh `PodChaos`/`NetworkChaos`/`StressChaos` (ou Litmus), ou script próprio com `kubectl delete pod` aleatório. Repetir 10 vezes por configuração.

### Experimento D: Falhas de infraestrutura (cenários 3, 4)
- D1 Broker indisponível 60 s (delete pod do broker / bloqueio de rede) enquanto API submete jobs: contar submissões que falham vs aceitas e perdidas.
- D2 Banco (SQL Server de negócio e DB do Temporal/Prefect/Airflow quando aplicável) indisponível 60 s.
- D3 Reinício rolling de API (cenário 2) e de workers (cenário 11) com `kubectl rollout restart` durante carga; testar `terminationGracePeriodSeconds` curto vs longo.

### Experimento E: Agendamento e duplicidade (cenários 9, 10)
Cron a cada minuto com job P2 de 90 s (sobreposição deliberada); 2 e 3 réplicas do agendador/API. Medir execuções por janela de agendamento (esperado: 1), sobreposição, disparos perdidos após parar o agendador por 5 min.

### Experimento F: Cancelamento e timeout (cenários 8, 12)
Cancelar 50 jobs em execução e 50 pendentes; medir tempo até parar, efeitos parciais deixados. Jobs com timeout soft/hard configurado; medir comportamento (retry? DLQ?) e se o estado final é consistente.

### Experimento G (opcional): Jobs presos
Desligar o heartbeat/lease de propósito e medir tempo até o reaper/ferramenta marcar o job (ver [[Recuperacao-de-Falhas]]).

## 5. Métricas coletadas (ver [[Metricas]])

Por experimento e por ferramenta: throughput; latência de submissão/queue-wait/processamento p50/p95/p99; CPU/mem; **perdidos** (`submitted - terminais`); **duplicados** (execuções por job_id e linhas em `effects` por job_id); retries; MTTR (kill -> próximo `started_at`); jobs presos > limiar; tamanho de DLQ; esforço manual (nº de intervenções) e tempo de diagnóstico.

Instrumentação neutra: tabela `job_event` e `effects` no SQL Server, não os registros internos da ferramenta (para evitar viés).

## 6. Ferramentas

- Geração de carga: **k6** (HTTP, cenários de chegada constante/rampa; bom para a API FastAPI) ou **Locust** (Python, permite reutilizar clientes); para submissão direta ao broker, script Python com `asyncio`.
- Falhas: **Chaos Mesh** (PodChaos, NetworkChaos, StressChaos) ou LitmusChaos; fallback: `kubectl delete pod`/`kubectl exec kill -9`/NetworkPolicy.
- Orquestração do experimento: script/Makefile versionado + Helm values por ferramenta; resultados em CSV/Parquet + dashboards.
- Referências de partida: repositório steventen/python_queue_benchmark (jobs triviais; mede enqueue/total) e `temporalio/benchmark-latency` + Omes (Temporal) [OFICIAL].

## 7. Critérios de sucesso (propostos [HIPOTESE]; ajustar com stakeholders)

| Critério | Meta |
|---|---|
| Jobs perdidos em C1 a C5 e D1/D2 | 0 |
| Efeito duplicado no negócio com idempotência implementada | 0 |
| Execuções duplicadas (X) | Quantificadas; sem exigência de 0 |
| MTTR de worker morto | <= 2 min (ajustar) |
| Cap de concorrência global/por tipo | Nunca excedido |
| Cron sem sobreposição/duplicidade com 2-3 réplicas | 1 execução por janela, 100% |
| Queue-wait p95 da fila interativa sob carga | < alvo de UX (definir; ex.: 5 s) |
| Escala 1->8 workers | Eficiência >= 70% até saturar o gargalo externo (SQL Server/LLM) |
| Intervenção manual necessária | 0 em falhas de worker |
| Overhead por job (P0) | Reportar; não é eliminatório se << duração das análises |

Critérios eliminatórios sugeridos: perda de jobs em C1/D1 sem mitigação razoável; impossibilidade de impor cap por tipo; duplicidade de cron sem solução limpa.

## 8. Variáveis de controle e ameaças à validade

Mesma imagem, mesmos recursos, mesma versão de Python/SQL Server; ordem aleatória dos tratamentos; 5 a 10 repetições com mediana e IQR; aquecimento; evitar contenção do broker/DB como gargalo oculto (monitorar). Riscos: noisy neighbor no KOB [DELL-NAO-CONFIRMADO]; configuração ruim de uma ferramenta enviesa resultado (fazer configuração "recomendada pela doc" com revisão cruzada); workload sintético distante do real.

## 9. Template de resultados

**Tabela 1: Throughput e latência (Experimento A/B)**

| Ferramenta (versão, broker) | Workers | Perfil | Throughput (jobs/s) | Enqueue p95 (ms) | Queue-wait p50/p95/p99 (s) | CPU total (cores) | Mem total (GiB) | Execuções (n) |
|---|---|---|---|---|---|---|---|---|
| Celery 5.x + RabbitMQ | 1 | P0 | | | | | | |
| ... | 2/4/8 | | | | | | | |

**Tabela 2: Escalabilidade**

| Ferramenta | T(1) | T(2) | T(4) | T(8) | Eficiência 8 | Gargalo observado |
|---|---|---|---|---|---|---|

**Tabela 3: Resiliência (Experimentos C/D/E/F)**

| Ferramenta | Cenário | Jobs enviados | Perdidos | Execuções duplicadas | Efeitos duplicados | MTTR médio (s) | Preso > X min | Intervenção manual | Observações |
|---|---|---|---|---|---|---|---|---|---|

**Tabela 4: Agendamento e controle**

| Ferramenta | Disparos esperados | Executados | Duplicados | Perdidos após downtime | Sobreposição | Cap global respeitado | Cap por tipo respeitado | Cancelamento (s até parar) |
|---|---|---|---|---|---|---|---|---|

**Tabela 5: Operação (qualitativa)**

| Ferramenta | Componentes extras | Passos de deploy | Horas p/ implementar workload | Dificuldade de diagnóstico (1-5) | Notas |
|---|---|---|---|---|---|

Preencher com origem do dado: [MEDIDO neste benchmark] vs [PUBLICADO] vs [ESTIMATIVA].

## 9. Cronograma sugerido [ESTIMATIVA]

Dia 1-2: ambiente e instrumentação; dia 3-4: workload + adaptadores por ferramenta; dia 5: A/B; dia 6-7: C/D/E/F; dia 8: análise e relatório para [[Recomendacao-Arquitetural]].

Validação cruzada 2026-11-17: plano não depende de afirmações externas; parâmetros de Celery/RabbitMQ/K8s citados conferem com a documentação oficial. Ver [[Validacao-Cruzada]].

## Experimento adicional: pausa de job e de agendamento (pós-decisão de 2026-11-17)

Origem: [[Decisao-Definicao-de-Pause]] (a pausa deve pausar o job em execução e o agendamento). Cenários a incluir na PoC, em cada solução candidata:

1. Pausar durante a execução com 2 ou mais réplicas e **pausar de uma réplica que não é a dona** do job; medir a latência até o job parar em um ponto seguro.
2. Pausar e **reiniciar o pod** durante a pausa; o job `paused` não deve ser relançado pela recuperação do startup. Retomar e confirmar que continua do checkpoint, sem reprocessar conversas já persistidas.
3. **Critério de aceite (decisão do usuário: o job pausado libera o slot):** pausar o único job em execução e provar que um segundo job manual começa a rodar sem esperar a retomada; medir também o que foi liberado (threads, executores, memória do modelo, consumo de RPM).
4. **Critério de aceite (decisão do usuário: dias perdidos são descartados):** pausar o agendamento com o dia de negócio vencido e retomar depois de 1 e de 3 dias; confirmar que **nenhum** dia perdido é disparado e que cada dia descartado fica registrado. Repetir em dia de horário de verão (23 h e 25 h) no fuso `America/Chicago`.
6. **Volume como distribuição:** rodar os cenários com carga de dia típico, dia de pico e máximo observado (mediana, p95 e máximo por dia de negócio), e não com um valor único, conforme [[Decisao-Definicao-de-Pause]].
5. Pausar o agendamento com um job agendado em execução: verificar se a execução também pausa (subquestão 3 da decisão).

Métrica: tempo entre o pedido e o estado efetivo `paused`; número de efeitos duplicados após a retomada; slots retidos. Rótulo: experimento proposto, **não executado**.
7. **Escopo do comando de pausa (decisão do usuário):** pausar um job **manual** com o agendamento ativo e confirmar que o agendamento **não** é afetado; pausar o job **agendado** e confirmar que job e agendamento pausam na mesma transação; retomar e confirmar que o estado anterior do agendamento é **restaurado** (um agendamento que já estava desabilitado não deve ser reabilitado). Ver [[Decisao-Definicao-de-Pause]].
8. **Ordem ao retomar (decisão do usuário: agendado tem prioridade, aging configurável, sem preempção):** (a) pausar o job A com B e C na fila, retomar A e confirmar que A roda logo depois do job atual; (b) carga contínua de jobs agendados de prioridade mais alta e confirmar que um job manual ainda roda após o tempo definido pelo aging; (c) job agendado chegando às 03:00 com um manual em execução: o agendado fica primeiro na fila e **não** preempta; (d) alerta de espera dispara quando um retomado excede T. Ver [[Decisao-Definicao-de-Pause]].
9. **Pausar o agendamento sem job em execução (decisão do usuário):** (a) pausar às 02:00 sem job em execução e confirmar que nada roda às 03:00 e que o dia fica registrado como descartado; (b) pausar às 02:00 e retomar às 02:30, antes das 03:00: o job do dia deve rodar normalmente; (c) pausar após o término da análise do dia e retomar no dia seguinte antes das 03:00: nada é descartado; (d) reiniciar o pod durante a pausa: o estado deve persistir. Ver [[Decisao-Definicao-de-Pause]].
