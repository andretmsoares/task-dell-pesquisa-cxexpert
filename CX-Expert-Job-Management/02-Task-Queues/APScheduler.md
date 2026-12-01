---
title: APScheduler
type: technology
category: task-queue
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - scheduler
  - apscheduler
sources:
  - https://apscheduler.readthedocs.io/en/3.x/userguide.html
  - https://github.com/agronholm/apscheduler
  - https://api.github.com/repos/agronholm/apscheduler
  - https://github.com/agronholm/apscheduler/blob/master/docs/versionhistory.rst
  - https://github.com/agronholm/apscheduler/blob/master/docs/userguide.rst
  - https://dramatiq.io/cookbook.html
---

# APScheduler

Ver [[Comparativo-Task-Queues]], [[Dramatiq]], [[Celery]], [[Garantias-de-Execucao]], [[Recuperacao-de-Falhas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]].

## 1. O que é

Biblioteca de **agendamento** (triggers cron/intervalo/data), não uma fila distribuída de execução no modelo 3.x. Útil como **gatilho** que enfileira em outra ferramenta (a doc do Dramatiq a recomenda: "APScheduler is the recommended scheduler to use with Dramatiq", [OFICIAL] https://dramatiq.io/cookbook.html). Seria o equivalente mais próximo do "scheduler dentro do processo" atual do backend [INFERENCIA; não se conhece a implementação real do CX Expert].

## 2. Atividade (verificado em 2026-11-17)

| Item                      | Valor                                                                                                                                                                                                                                                                                                                                   | Fonte                                                                 |
| ------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| Estável                   | **3.11.3** (2026-06-28); 3.11.2 (2025-12-22); 3.11.1 (2025-10-31)                                                                                                                                                                                                                                                                       | [OFICIAL] https://api.github.com/repos/agronholm/apscheduler/releases |
| Série 4.x                 | Apenas pré-releases: última **4.0.0a6 (2025-04-27)**. README do master: "The v4.0 series is provided as a pre-release and may change in a backwards incompatible fashion without any migration pathway, so do NOT use this release in production!" O changelog tem seção UNRELEASED com correções recentes, mostrando trabalho contínuo | [OFICIAL] README e versionhistory.rst                                 |
| Último push               | 2026-10-26                                                                                                                                                                                                                                                                                                                              | API GitHub                                                            |
| Estrelas / contribuidores | ~7,7 mil / ~74                                                                                                                                                                                                                                                                                                                          | API GitHub                                                            |
| Licença                   | MIT                                                                                                                                                                                                                                                                                                                                     | API GitHub                                                            |

## 3. APScheduler 3.x (estável)

Quatro componentes: triggers (stateless), job stores, executors (pool de threads/processos), schedulers. [OFICIAL] https://apscheduler.readthedocs.io/en/3.x/userguide.html

- Persistência: `MemoryJobStore` (padrão, volátil), `SQLAlchemyJobStore` (recomendado em PostgreSQL), MongoDB, etc. Se persistente, **definir `id` explícito e `replace_existing=True`**, ou cada restart duplica o job. Suporte específico a SQL Server **não verificado** (a doc aponta para a API dos job stores; SQLAlchemy abstrai bancos, mas não foi testado) [HIPOTESE].
- **"Job stores must never be shared between schedulers."** A doc não trata de múltiplos processos/réplicas: com N réplicas cada uma teria seu scheduler e **o mesmo cron dispararia N vezes**, a menos que haja lock/eleição de líder externo [INFERENCIA fundamentada nesse aviso].
- `misfire_grace_time`, `coalesce`, `max_instances` (padrão 1 instância simultânea por job; run sobreposto conta como misfire e é pulado) tratam atrasos e **sobreposição** da análise do fim do dia no mesmo processo. [OFICIAL]
- Pause/resume: `pause_job`/`resume_job`, `scheduler.pause()/resume()`: pausa **o agendamento** (gatilhos), não a execução em curso.
- Timezone: opção `timezone` do scheduler (a doc lida não detalha DST).
- `AsyncIOScheduler` para asyncio (comumente iniciado no lifespan do FastAPI; doc não menciona FastAPI).
- Sem retry/backoff, sem prioridade, sem fila, sem status por execução além de eventos, sem cancelamento de execução em curso (executors de thread/processo).

## 4. APScheduler 4.x (pré-release)

[OFICIAL] README master: "task scheduler and task queue system" que pode ser usado só como fila; **múltiplos schedulers e workers** compartilhando um data store para HA e escala; data stores built-in: **PostgreSQL, MySQL e derivados, SQLite, MongoDB** (SQL Server **não listado**); event brokers: PostgreSQL, Redis, MQTT; triggers cron, intervalo, calendário; versões sync e async; docs de integração com ASGI. O guia tem seção "Using multiple schedulers" com **leases** (schedules adquiridos por um scheduler; se o dono morre, a limpeza libera os schedules cujo lease expirou, correção listada como UNRELEASED). Útil conceitualmente para "sem duplicar agendamento entre réplicas", mas **o aviso de não usar em produção** o desqualifica hoje.

## 5. Papel recomendado no estudo

| Opção | Avaliação |
|---|---|
| APScheduler 3.x como único mecanismo | Não resolve duplicação entre réplicas, nem retry, nem persistência confiável de execução. Equivale ao que o backend já faz em processo |
| APScheduler 3.x + fila (Dramatiq/Celery/Taskiq...) | Funciona se exatamente uma instância (ou líder com lock) agenda; ver riscos de réplica única/pod efêmero |
| APScheduler 4.x | Promissor, mas pré-release; reavaliar quando estabilizar |

## 6. Limitações

Sem coordenação multi-réplica na 3.x; 4.x instável; sem SQL Server confirmado; não é fila; sem retry, prioridade, cancelamento em execução; observabilidade só via eventos/listeners; sem UI.

## 7. Disponibilidade na Dell

Biblioteca Python embutida; não exige serviço novo (3.x com memory store). Persistência/PostgreSQL: [DELL-NAO-CONFIRMADO].

Validação cruzada 2026-11-17: 3.11.3 (2026-06-28) e MIT confirmados; no PyPI a série 4.x continua em 4.0.0a6 (alfa). Ver [[Validacao-Cruzada]].
