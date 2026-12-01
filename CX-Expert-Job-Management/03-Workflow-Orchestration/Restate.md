---
title: Restate
type: technology
category: workflow-orchestration
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - orchestration
  - restate
  - durable-execution
sources:
  - https://github.com/restatedev/restate
  - https://api.github.com/repos/restatedev/restate/releases/latest
  - https://raw.githubusercontent.com/restatedev/restate/main/LICENSE
  - https://docs.restate.dev/
  - https://docs.restate.dev/services/invocation/
  - https://docs.restate.dev/services/invocation/managing-invocations
  - https://docs.restate.dev/server/deploy/kubernetes
  - https://docs.restate.dev/develop/python/services
  - https://docs.restate.dev/guides/cron
---

# Restate

Parte de [[Comparativo-Orchestrators]]. Relacionadas: [[Temporal]], [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]].

## Resumo

Runtime de **durable execution** leve: um servidor Restate fica entre os clientes e seus serviços HTTP, persiste um journal de cada invocação e a retoma de onde parou. Em vez de workers que fazem polling, o Restate **chama** os serviços (push por HTTP). Interessante por ser um binário único, mas é **jovem, com licença BUSL** e com lacunas para o nosso caso (cron e prioridade não nativos).

- Versão verificada: **v1.8.1**, publicada em 2026-10-21 `[OFICIAL]` (https://api.github.com/repos/restatedev/restate/releases/latest, acesso 2026-11-17).
- ~4,7 mil estrelas; SDKs TypeScript, Java/Kotlin, Python, Go, Rust `[OFICIAL]` (https://github.com/restatedev/restate).
- **Licença: Business Source License 1.1** (não é open source): a "Additional Use Grant" proíbe oferecer um "Public Restate Platform Service" (serviço gerenciado para terceiros); após 4 anos de cada versão converte a Apache 2.0 `[OFICIAL]` (https://raw.githubusercontent.com/restatedev/restate/main/LICENSE, acesso 2026-11-17). Uso interno em uma empresa é permitido pelo grant `[INFERENCIA]`, mas exige revisão jurídica ([DELL-NAO-CONFIRMADO]).

## Modelo de execução

- Tipos de serviço (Python): `Service`, `VirtualObject` (estado por chave, handlers exclusivos/compartilhados), `Workflow` (um `main` por ID, executa uma vez) `[OFICIAL]` (https://docs.restate.dev/develop/python/services). Python 3.11+.
- Passos duráveis são persistidos; após falha, o código é retomado. Estado embutido consistente (K/V) `[OFICIAL]` (https://docs.restate.dev/).
- Integração FastAPI: `restate.app([...])` produz uma app ASGI; integração específica com FastAPI **não coberta** na página aberta; não verificado.

## Persistência e infraestrutura

- Servidor com RocksDB, log e partições próprios; no Kubernetes: operador (recomendado) ou Helm; StatefulSet com volume persistente; modo cluster exige **snapshots em S3** (ou compatível, como MinIO, que só serve a snapshots), sem os quais cluster não é recomendado em produção `[OFICIAL]` (https://docs.restate.dev/server/deploy/kubernetes). Operador exige permissão para criar namespaces e CRDs.
- Sem banco externo (SQL/Postgres) para estado; **S3-like** é a dependência opcional/recomendada. Dell: [DELL-NAO-CONFIRMADO].

## Retry, timeout, idempotência

- Retries automáticos de invocações; pausa automática após muitas falhas `[OFICIAL]` (https://docs.restate.dev/services/invocation/managing-invocations). Política exata de backoff e timeouts: **não verificada** (página Python não cobre). Ver [[Retry-e-Backoff]].
- `Idempotency-Key` no ingress: resposta guardada por 24 h por padrão; workflows só rodam uma vez por ID; a partir da 1.7 chaves internas para retries seguros `[OFICIAL]` (https://docs.restate.dev/services/invocation/). Isso entrega deduplicação de ingresso, mas efeitos externos continuam exigindo [[Idempotencia]].

## Agendamento e sob demanda

- Sob demanda: HTTP `call` (espera) ou `send` (devolve `invocation id`), com parâmetro `delay` para envio atrasado (ISO8601/humantime) `[OFICIAL]` (invocation).
- **Sem cron nativo**: o guia oficial mostra como montar um scheduler com serviço + virtual object + delayed send; fuso horário tratado manualmente; padrão disponível em TypeScript, Java e Go (**não Python**) `[OFICIAL]` (https://docs.restate.dev/guides/cron). Classificação: **Implementação adicional**.

## Concorrência e prioridade

- A página inicial cita "flow control" com limites de concorrência por escopo; a página de concorrência retornou 404 e **detalhes, prioridade e status (estável/experimental) não foram verificados**. Virtual Objects serializam por chave (garantia de exclusividade por chave) `[OFICIAL, parcial]`.

## Cancelamento e pausa

| Operação | Semântica | 
|---|---|
| **Cancel** | Gracioso: o handler recebe erro terminal no próximo ponto de espera para fazer rollback/compensação |
| **Kill** | Imediato em toda a árvore de chamadas, sem compensação; último recurso |
| **Pause / Resume** | Suspende manualmente (ou automaticamente após falhas); retoma, podendo mudar de deployment |
| **Purge** | Remove registro de invocação concluída |

Fonte: https://docs.restate.dev/services/invocation/managing-invocations (acesso 2026-11-17). Cancel/kill não alcançam chamadas `send` e delayed detached. Observação: é o conjunto de operações **mais completo e bem distinguido** entre as ferramentas, junto com [[Temporal]].

## UI, logs, métricas

UI de introspecção (jobs de cron aparecem e estado é visível) `[OFICIAL, parcial]`; métricas Prometheus: não verificadas.

## Limitações e pontos negativos

- BUSL 1.1; projeto jovem; comunidade menor.
- Sem cron nativo, sem prioridade de fila verificada, concorrência por tipo não verificada.
- Modelo push HTTP: serviços precisam ser alcançáveis pelo servidor e **versionamento de deployments** cuidadoso; cluster exige S3.
- Persistência local em volume (StatefulSet): operação de storage no KOB [DELL-NAO-CONFIRMADO].

## Classificação resumida

| Requisito | Classe | Observação |
|---|---|---|
| Persistência | Nativo | Journal próprio (RocksDB) |
| Cron | Implementação adicional | Padrão em guia, sem Python |
| Sob demanda | Nativo | call/send/delay |
| Cancelamento/pausa | Nativo | cancel/kill/pause/resume |
| Prioridade/concorrência por tipo | Não verificado | |
| Licença | Parcial | BUSL 1.1 |

Validação cruzada 2026-11-17: v1.8.1 (2026-10-21) confirmada; LICENSE confirma Business Source License 1.1 com Additional Use Grant que proíbe apenas "Public Restate Platform Service" e permite explicitamente produção e plataformas internas. Ver [[Validacao-Cruzada]].
