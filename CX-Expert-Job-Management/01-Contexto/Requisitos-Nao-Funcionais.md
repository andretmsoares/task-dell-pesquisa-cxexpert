---
title: Requisitos Não Funcionais
type: research
category: context
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - requisitos
sources:
  - "[[Instrucoes-Originais]] (seção 3)"
---

# Requisitos Não Funcionais

Parte de [[Home]] · Ver também [[Requisitos-Funcionais]], [[Metricas]], [[Garantias-de-Execucao]].

## Confiabilidade
- Persistência do estado dos jobs; recuperação após reinício ou queda de pod.
- Retry automático com backoff exponencial; timeout; tratamento de falhas.
- Prevenção de perda de mensagens; recuperação de tarefas interrompidas; tratamento de jobs presos em "running".
- Garantias at-most-once / at-least-once / exactly-once (o que a ferramenta garante e o que exige implementação adicional). Ver [[Garantias-de-Execucao]] e [[Idempotencia]].

## Infraestrutura
- Rodar no Kubernetes (KOB) e/ou usar serviços do Dell Digital Cloud (DDC).
- Docker; facilidade de implantação e manutenção.
- Dependências externas (Redis, RabbitMQ, PostgreSQL...), custos e licenciamento. Ver [[Licencas-e-Custos]] e [[Pendencias-Infraestrutura]].

## Observabilidade
- Dashboard/UI; consulta por estado; progresso.
- Logs estruturados; métricas; Prometheus/Grafana; tracing distribuído; alertas.

## Critérios de decisão (resumo)
Atendimento aos requisitos, confiabilidade, complexidade operacional, compatibilidade com a Dell, custo, facilidade de migração e manutenibilidade. Detalhes em [[Criterios-de-Decisao]].
