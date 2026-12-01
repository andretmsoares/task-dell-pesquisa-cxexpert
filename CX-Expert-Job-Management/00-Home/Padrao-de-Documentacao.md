---
title: Padrão de Documentação
type: research
category: meta
status: active
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - meta
sources: []
---

# Padrão de Documentação do Vault

Todos os agentes DEVEM seguir este padrão. Voltar: [[Home]].

## Frontmatter obrigatório

```yaml
---
title: <nome da nota>
type: technology | comparison | metric | architecture | research | decision | reference | pending-validation
category: task-queue | workflow-orchestration | infra-dell | reliability | decision | migration | reference
status: researched | partial | pending-validation
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - <tags específicas>
sources:
  - <URLs realmente consultadas>
---
```

## Classificação de funcionalidades (matriz)

- **Nativo**: oferecido diretamente.
- **Configurável**: exige configuração ou componente adicional.
- **Implementação adicional**: exige desenvolvimento próprio.
- **Parcial**: atende só parte do requisito.
- **Não suportado**: sem suporte adequado.

Sempre acompanhar a classificação de uma observação curta explicando o porquê.

## Rótulos de evidência (usar em toda afirmação importante)

- `[OFICIAL]` documentação ou repositório oficial.
- `[BENCHMARK-INDEP]` benchmark independente.
- `[COMUNIDADE]` Reddit, StackOverflow, blogs de experiência.
- `[INFERENCIA]` inferência técnica do agente.
- `[HIPOTESE]` hipótese a validar.
- `[DELL-NAO-CONFIRMADO]` informação sobre a Dell não confirmada.

## Rótulos de disponibilidade Dell

- **Confirmada na Dell** (só com fonte interna acessada de fato).
- **Documentada publicamente**.
- **Possibilidade técnica de implantação**.
- **Não confirmada / pendente de validação interna**.

## Referências

Cada fonte: Título, Autor/organização, Data de publicação/atualização, Data de acesso (2026-11-17 ou a data real do acesso), URL, Tipo de fonte, Afirmações sustentadas. Colocar referências perto da afirmação. **NUNCA inventar links, benchmarks ou dados da Dell.** Se não conseguir verificar, escrever "não verificado".

## Links internos

Usar `[[Nome-Da-Nota]]` (sem pasta). Cada nota deve linkar para as notas relacionadas (comparativo da sua pasta, [[Garantias-de-Execucao]], [[Idempotencia]], [[Retry-e-Backoff]], [[Recuperacao-de-Falhas]], [[Metricas]], [[Matriz-Comparativa]], [[Recomendacao-Arquitetural]]). Evitar notas isoladas.

## Conceitos que não podem ser confundidos

Pausar uma **fila**, pausar um **worker**, suspender um **workflow** e cancelar uma **execução** são operações diferentes. Distinguir sempre: garantia de **entrega** da mensagem, garantia de **execução** da tarefa e garantia de **efeito único** no sistema de negócio.

## Escrita

Português brasileiro, técnico, claro. Incluir pontos negativos e limitações. Preferir informação atualizada de novembro de 2026 (verificar versões atuais na web). Não omitir divergências entre fontes.
