---
title: Requisitos Funcionais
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

# Requisitos Funcionais

Parte de [[Home]] · Ver também [[Requisitos-Nao-Funcionais]], [[Problema-Atual]], [[Matriz-Comparativa]].

## Gerenciamento de filas
- Enfileiramento de jobs.
- Prioridades.
- Limite de concorrência **global** e **por tipo de job**.
- Múltiplos workers e múltiplas réplicas; distribuição de tarefas entre workers.

## Agendamento
- Execução sob demanda.
- Recorrência com cron.
- Data/hora específica.
- Timezone.
- Garantia de que um agendamento não rode em duplicidade.

## Controle do ciclo de vida
- Pause / resume.
- Cancelar job pendente e job **em execução**.
- Excluir job.
- Consultar e alterar estado.
- Comportamento quando um worker é interrompido durante a execução.

**Definição de "pause" (decisão do usuário, 2026-11-17):** a pausa deve pausar o **job em execução** e o **agendamento**. Detalhes e subquestões abertas em [[Decisao-Definicao-de-Pause]].

Operações distintas, que **não** são equivalentes: pausar uma **fila**, pausar um **worker**, suspender um **workflow** e cancelar uma **execução**. Ver [[Glossary]].

## API e integração
- Python / FastAPI.
- API para submeter e gerenciar jobs.
- Status e progresso consultáveis (para o frontend).
- Integração com SQL Server quando relevante.
- API separada dos workers.

## Observabilidade (funcional)
- Visão de jobs pendentes, em execução, concluídos e com falha.
- Visualização de progresso.
