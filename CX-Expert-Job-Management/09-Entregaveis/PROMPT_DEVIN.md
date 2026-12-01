---
title: Prompt para o Devin
type: reference
category: migration
status: pending-validation
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - devin
  - prompt
sources:
  - "[[Instrucoes-Originais]] (seções 13 e 19)"
---

# Prompt para o Devin

Metodologia de origem: [[Avaliacao-Devin]]. Contexto: [[Plano-de-Migracao]], [[Impactos-no-Backend]], [[Riscos]], [[Shortlist]], [[Recomendacao-Arquitetural]], [[Arquitetura-Proposta]], [[Idempotencia]], [[Cenarios-de-Falha]], [[Pendencias-Infraestrutura]].

Como usar: preencher os campos `<...>` (repositório, branch base) e copiar **todo** o bloco abaixo. O prompt é autocontido e usa um bloco de quatro crases por conter blocos de código internos.

````markdown
# Tarefa: avaliar a complexidade de migração do gerenciamento de jobs do CX Expert

## 1. Contexto

O CX Expert é uma aplicação cujo backend usa FastAPI e SQL Server e roda em Kubernetes (ambiente chamado KOB). Pelo briefing, o próprio processo do backend é responsável por: enfileirar análises, agendar análises automáticas (por exemplo, a análise executada no fim do dia), controlar a concorrência, gerenciar o estado dos jobs e controlar o ciclo de vida das tarefas em execução.

Limitações conhecidas do desenho atual: dificuldade de escalar para múltiplas réplicas; possibilidade de perder jobs em restart ou queda de pod; dificuldade de monitorar tarefas; ausência de mecanismo centralizado de gerenciamento; retry, timeout e cancelamento pouco consistentes; acoplamento entre a API e a execução das análises.

Uma pesquisa prévia (sem acesso ao código) selecionou três soluções candidatas para substituir o gerenciamento em processo. **Você é a primeira pessoa a olhar o código real.** Tudo o que a pesquisa disse sobre o código é hipótese; seu trabalho é confirmar ou refutar com evidência.

### As 3 soluções a avaliar

- **S1. Celery + RabbitMQ + catálogo de jobs no SQL Server** (arquitetura "catalog-first"): uma tabela `job` no SQL Server é a fonte da verdade (estado, idempotência por chave única, lease/heartbeat, progresso, flags de cancelamento e pausa, prioridade, tentativas). Um dispatcher publica no RabbitMQ (quorum queues) apenas o que pode rodar, respeitando limite global e por tipo; workers Celery (Deployment separado) fazem claim com fencing por tentativa, executam por etapas com checkpoint e atualizam progresso; um reaper/reconciliador reenfileira jobs com lease vencido; agendamentos por CronJob do Kubernetes (ou um único Beat) que apenas inserem jobs com chave de disparo única (por exemplo, `eod:{data}`); efeitos externos via outbox.
- **S2. Fila própria sobre SQL Server + CronJob do Kubernetes**: mesma tabela de jobs, sem broker; workers em Deployment próprio fazem claim com `UPDLOCK, READPAST`, lease e heartbeat, reaper; retry, backoff, timeout e despacho são código próprio; CronJob (`concurrencyPolicy: Forbid`, `timeZone`) insere os disparos periódicos.
- **S3. Temporal (self-hosted)**: workflows e Activities em Python (SDK do Temporal), Schedules para agendamento, retry e timeouts nativos, cancelamento com heartbeat; o Temporal **não** suporta SQL Server como persistência (exige PostgreSQL ou MySQL), então há um banco novo; o SQL Server manteria no máximo um espelho de status para a API.

Alternativas fora desta avaliação (não analisar): Procrastinate e Hatchet.

## 2. Objetivo

Produzir **um documento Markdown** com: (a) inventário do gerenciamento de jobs atual, com evidência; (b) avaliação de complexidade de migração de S1, S2 e S3 com a metodologia e a escala abaixo; (c) riscos; (d) perguntas em aberto.

## 3. Restrições (obrigatórias)

1. **Somente leitura**: não altere nenhum arquivo do código, dos testes, da infraestrutura nem das migrations. Não rode migrations, não suba o app contra bancos reais, não chame serviços externos, não execute jobs. Rodar comandos de leitura (`git`, `grep`, `find`, `wc`, scripts de análise estática) é permitido. Rodar a suíte de testes só é permitido se for local, sem rede e sem tocar em bancos ou serviços reais; se tiver dúvida, não rode e registre.
2. **Não invente**: se não encontrou, escreva "não encontrado" e mostre o comando de busca usado. Se não mediu, escreva "não medido" e use a pior nota da banda do critério, marcando `[SEM-EVIDENCIA]`.
3. **Cite evidência** como `caminho/arquivo.py:linha` (ou `caminho:linha-linha`) para toda afirmação sobre o código. Valores derivados de analogia ou extrapolação devem levar o rótulo `[ESTIMATIVA]` e explicar a analogia. Não estime horas.
4. **Não pressuponha a estrutura do repositório**: descubra-a primeiro (passo 0). Os termos de busca abaixo são genéricos; amplie-os se o repo usar outro vocabulário.
5. **Informações sobre a infraestrutura Dell (KOB, brokers aprovados, imagens, PostgreSQL, CRDs, políticas) não são conhecidas**: marque como `[DELL-NAO-CONFIRMADO]` e não afirme disponibilidade.
6. **Git**: trabalhe em uma **branch própria** criada a partir de `<branch-base>` (por exemplo, `devin/avaliacao-migracao-jobs`). Faça commit **apenas** do documento de saída. **Não faça push para a branch principal** (`main`/`master`/`develop` ou equivalente) e **não use `--force`/`--force-with-lease`** em nenhuma circunstância. Pode dar push somente da sua branch própria. Não abra merge automático.
7. Não exponha segredos: se encontrar credenciais no código, relate apenas o caminho e a linha, sem copiar o valor.

## 4. Entradas

- Repositório: `<URL ou caminho do repositório do CX Expert>`
- Branch base: `<branch-base>`
- Branch de saída: `<branch-de-saida, ex.: devin/avaliacao-migracao-jobs>`
- Caminho do documento de saída: `docs/avaliacao-migracao-jobs.md` (ajuste se o repo tiver outra convenção de docs)
- Contexto adicional opcional: `<links, tickets ou observações do time>`

## 5. Passos de investigação

**Passo 0. Descobrir a estrutura.**

```bash
git rev-parse --show-toplevel && git log -1 --format=%H
git ls-files | wc -l
git ls-files | sed -E 's/.*\.//' | sort | uniq -c | sort -rn | head -20
git ls-files | grep -Ei '(requirements|pyproject|poetry|Pipfile|setup\.(py|cfg)|Dockerfile|docker-compose|\.ya?ml|alembic|migrat)'
grep -rIn "FastAPI(" --include=*.py .
```

Registre: pasta do código da aplicação, pasta de testes, ponto de entrada, gerenciador de dependências, versão de Python, ORM e driver do SQL Server, ferramenta de migrations. Defina **N_app** = número de arquivos de código de aplicação (excluindo testes, migrations geradas e vendor): `git ls-files '<pasta-app>' | grep '\.py$' | wc -l` (ajuste).

**Passo 1. Inventário do gerenciamento atual (footprint F).**

```bash
grep -rIlEi "queue|scheduler|schedule|cron|apscheduler|BackgroundTasks|create_task|ThreadPool|ProcessPool|Semaphore|threading|multiprocessing|asyncio\.(Queue|gather)|worker|concurren|job|lifespan|on_event|startup" --include=*.py . | sort
```

Leia os candidatos e **separe o que realmente gerencia jobs**. Defina **F** = esses arquivos (um caminho relativo por linha, salve em `footprint.txt` **fora do repositório**, por exemplo em `/tmp`). Para cada capacidade abaixo, registre `arquivo:linha` ou "não encontrado": enfileirar; consumir; agendar (inclusive fim do dia e timezone); evitar agendamento duplicado com várias réplicas; limite de concorrência global e por tipo; prioridade; manter estado; pausar/retomar (fila, agendamento, execução em curso); cancelar pendente; cancelar em execução; excluir; consultar/alterar estado; retry/backoff; timeout; comportamento em restart/SIGTERM; recuperação de jobs em voo.

**Passo 2. Estado e persistência.** Onde o estado do job vive (memória, tabelas, ambos)? Vocabulário de estados e transições; quem escreve; tabelas/colunas envolvidas; nível de isolamento do banco (procure `READ_COMMITTED_SNAPSHOT` ou configuração equivalente); migrations existentes.

```bash
grep -rInE "status|state|PENDING|RUNNING|QUEUED|FAILED|CANCEL" --include=*.py <arquivos de F>
grep -rInE "Table\(|__tablename__|CREATE TABLE|Column\(" --include=*.py --include=*.sql .
```

**Passo 3. Contratos externos.** Liste rotas relacionadas a jobs/análises, schemas de entrada e saída, códigos de resposta, e tabelas/colunas que outros consumidores (frontend, relatórios) possam ler.

```bash
grep -rInE "@(app|router)\.(get|post|put|patch|delete)|APIRouter\(" --include=*.py .
```

**Passo 4. Acoplamento e fan-in.** Verifique se a lógica de análise depende de objetos da API (sessão de banco da requisição, request context, estado global). Calcule o fan-in com o script do Anexo A.

**Passo 5. Infraestrutura.**

```bash
git ls-files | grep -Ei 'Dockerfile|docker-compose|k8s|kubernetes|helm|charts|deploy|manifest|\.github|azure-pipelines|Jenkinsfile|\.gitlab-ci'
```

Registre: número de réplicas, probes, `terminationGracePeriodSeconds`, variáveis de ambiente, imagem base, pipeline de build/deploy, onde o horário do agendamento é configurado.

**Passo 6. Testes.**

```bash
git ls-files | grep -Ei '(^|/)(tests?|spec)(/|_)|test_.*\.py|.*_test\.py'
grep -rlE "<símbolos exportados por F, separados por |>" <pasta de testes>
```

Meça **T_tot** (arquivos de teste) e **T_afet** (arquivos de teste que referenciam símbolos de F). Liste categorias existentes (unitário, integração, e2e, carga, resiliência) e se há medição de cobertura.

**Passo 7. Plano de mudança hipotético por solução.** Para S1, S2 e S3, liste os arquivos a **modificar (M)**, **criar (C)** e **remover (D)**, com justificativa de uma linha e evidência do ponto de mudança. Não altere nada: é só uma lista. Considere a estratégia de migração incremental: gateway de jobs com feature flag `legacy|shadow|new` por tipo de job, dual-write para o catálogo, drenagem da fila antiga, reconciliação por chave de idempotência.

**Passo 8. Medição dos critérios** (seção 6) e cálculo do score.

**Passo 9. Riscos e perguntas** (seção 8).

**Passo 10. Entrega** (seção 9).

## 6. Metodologia e escala (1 a 5)

Notas: 1 = muito baixa complexidade; 2 = baixa; 3 = média; 4 = alta; 5 = muito alta. Ajustes de +1 têm teto 5. Os limiares abaixo são padrões propostos; se algum for claramente inadequado ao tamanho do repo, informe, mas **calcule também com o padrão**.

Definições: **N_app** (passo 0), **F** (passo 1), **A_app** = |M ∪ C ∪ D| de arquivos de aplicação e **A_infra** = o mesmo para infraestrutura, por solução.

| Critério | Peso | Como medir | Bandas |
|---|---|---|---|
| C1 Arquivos afetados | 10 | r = A_app / N_app; criticidade: arquivos de A em caminho crítico (inicialização, injeção de dependências, routers de jobs, alto fan-in) | r ≤2% → 1; >2 a 5% → 2; >5 a 10% → 3; >10 a 20% → 4; >20% → 5. +1 se ≥30% de A_app em caminho crítico |
| C2 Componentes alterados | 10 | K = componentes lógicos distintos tocados (routers, services, models/repositories, schemas, configuração, startup, middleware, tarefas); listar nomes reais | K ≤2 → 1; 3 a 4 → 2; 5 a 6 → 3; 7 a 9 → 4; ≥10 → 5 |
| C3 Código removido | 5 | S_ext = usos (imports, chamadas, referências) fora de F a símbolos removidos; relatar também LOC de D com `wc -l`. Mede risco/esforço de remover, não benefício | S_ext 0 a 2 → 1; 3 a 5 → 2; 6 a 10 → 3; 11 a 20 → 4; >20 → 5. +1 se D não tem nenhum teste |
| C4 Código novo | 15 | N_novo = componentes novos (gateway, modelos/repositórios, dispatcher, reaper, outbox, entrypoint do worker, tarefas/atividades/workflows, trigger de agendamento, métricas/health, configuração) + integrações externas novas (broker, banco, SDK) | N_novo ≤4 → 1; 5 a 7 → 2; 8 a 10 → 3; 11 a 14 → 4; ≥15 → 5. +1 se extrair a análise do acoplamento com a API exigir mexer em >3 arquivos. LOC só como `[ESTIMATIVA]` |
| C5 Mudanças de infraestrutura | 15 | I = Deployment/CronJob/Job novo (1) + serviço com estado novo: broker, banco, cluster Temporal (3) + recurso cluster-scoped/CRD (3) + imagem/pipeline novo (1) + segredo/config relevante por serviço (1) | I ≤2 → 1; 3 a 5 → 2; 6 a 9 → 3; 10 a 14 → 4; ≥15 → 5 |
| C6 Alterações no banco | 10 | B = tabela nova (1) + coluna nova em tabela existente (1) + alteração destrutiva/de compatibilidade (3) + índice novo (0,5) + novo motor de banco (5) | B ≤2 → 1; >2 a 5 → 2; >5 a 9 → 3; >9 a 14 → 4; >14 → 5. Novo motor de banco força mínimo 4 |
| C7 Testes | 10 | T_afet / T_tot; categorias novas necessárias que hoje não existem (integração com serviço externo, concorrência no banco, resiliência/falha, contrato de API, replay/determinismo para S3) | ≤5% → 1; >5 a 10% → 2; >10 a 20% → 3; >20 a 40% → 4; >40% → 5. +1 se exigir categoria nova. Nota 5 se nenhum teste cobre F |
| C8 Risco de regressão | 15 | Média arredondada de (a) fan-in (módulos fora de F que importam F), (b) contratos externos alterados de forma incompatível (após considerar camada de compatibilidade), (c) cobertura de testes sobre F | (a) ≤3 → 1; 4-8 → 2; 9-15 → 3; 16-30 → 4; >30 → 5. (b) 0 → 1; 1 → 2; 2-3 → 3; 4-6 → 4; ≥7 → 5. (c) ≥80% → 1; 60-79% → 2; 40-59% → 3; 20-39% → 4; <20% ou não medida → 5. +1 se jobs só em memória puderem se perder na troca sem drenagem simples |
| C9 Complexidade operacional | 10 | O = componentes permanentes novos a operar (Deployments de longa duração, brokers, bancos, serviços Temporal; CronJob conta 0,5); runbooks novos | O ≤1 → 1; >1 a 2 → 2; >2 a 4 → 3; >4 a 6 → 4; >6 → 5. +1 se houver serviço com estado novo sem oferta gerenciada confirmada `[DELL-NAO-CONFIRMADO]` |

**Fórmula**: `Score = (10*C1 + 10*C2 + 5*C3 + 15*C4 + 15*C5 + 10*C6 + 10*C7 + 15*C8 + 10*C9) / 100`, resultado de 1,00 a 5,00.

**Faixas**: 1,00 a 1,80 muito baixa; 1,81 a 2,60 baixa; 2,61 a 3,40 média; 3,41 a 4,20 alta; 4,21 a 5,00 muito alta.

**Regras**: diferença menor que 0,30 entre soluções = empate técnico (desempate por C8 e depois C9). Marque como **flag de veto** qualquer C5, C6 ou C8 igual a 5 (com justificativa). Faça uma **análise de sensibilidade** recalculando com pesos (i) uniformes, (ii) em foco de código (C1, C2, C4, C7 dobrados, renormalizar), (iii) em foco de operação (C5, C8, C9 dobrados, renormalizar), e diga se a ordem muda. Itens que dependem da Dell entram numa coluna "Condicionantes `[DELL-NAO-CONFIRMADO]`" e não alteram a nota.

## 7. Funcionalidades a classificar

Para cada capacidade do passo 1, classifique: **preservar**, **remover do backend** (delegar à ferramenta) ou **reimplementar** (por solução). Hipóteses de partida, a confirmar: remover fila em memória, scheduler em processo, controle de concorrência em processo, estado em memória e retomada no startup; preservar contratos HTTP/DB do frontend, semântica de status, regras de negócio da análise, horário/timezone do fim do dia, auditoria e logs. Distinga pausar **fila**, pausar **worker**, suspender **workflow** e cancelar **execução**; distinga garantia de **entrega**, de **execução** e de **efeito único**.

## 8. Riscos e perguntas

Relate riscos com evidência, usando esta lista como checklist: jobs só em memória perdidos na troca; jobs duplicados (at-least-once, CronJob que dispara 0 ou 2 vezes, Beat duplicado); efeito externo duplicado (chamada a LLM, e-mail); cancelamento cooperativo que não interrompe análises longas; pause de execução em curso como requisito; acoplamento da análise com a API; isolamento do banco incompatível com `READPAST`; carga de polling no SQL Server; contratos externos; ausência de testes; fuso horário e DST do agendamento; vendor lock-in e licenças; dependências Dell não confirmadas; rollout derrubando job longo.

Devolva também perguntas que o código não responde: volumes e picos reais, SLA da análise de fim do dia, tipos de job em produção e duração de cada um, política da Dell para broker/PostgreSQL/CRDs/imagens, se o pause é de fila, de agendamento ou de execução.

## 9. Formato de saída

Entregue **um único documento Markdown** (`docs/avaliacao-migracao-jobs.md`) com as seções, nesta ordem:

1. **Resumo executivo** (máx. 15 linhas): resultado, ordem das soluções por score, flags de veto, nível de confiança, principais bloqueios.
2. **Metodologia e premissas**: commit analisado (hash), data, comandos usados, limitações, o que não foi possível medir.
3. **Estrutura do repositório** (passo 0).
4. **Inventário do gerenciamento atual**: tabela `Capacidade | Existe? | Onde (arquivo:linha) | Como funciona | Observações` para cada capacidade do passo 1; diagrama simples (Mermaid) do fluxo atual enfileirar, agendar, executar, estado.
5. **Contratos externos e dados**: rotas, schemas, tabelas e estados.
6. **Funcionalidades a remover, preservar e reimplementar** (seção 7).
7. **Avaliação por solução (S1, S2, S3)**: para cada uma, o plano de mudança (M, C, D) e a tabela:

| Critério | Peso | Medida bruta | Comando/evidência (`arquivo:linha`) | Nota 1-5 | Nota ponderada | Observações |
|---|---|---|---|---|---|---|

   terminando com a linha **Score**.
8. **Comparativo**: tabela com C1 a C9, Score, flags de veto, condicionantes Dell, resultado da sensibilidade, confiança (alta/média/baixa) e por quê.
9. **Riscos**: tabela `Risco | Evidência | Probabilidade | Impacto | Solução afetada | Mitigação sugerida`.
10. **Perguntas em aberto** e **itens não medidos** (`[SEM-EVIDENCIA]`).
11. **Anexos**: listas M/C/D completas, `footprint.txt`, saídas dos comandos relevantes (truncadas com indicação).

## 10. Entrega em branch própria

```bash
git fetch origin
git switch -c <branch-de-saida> origin/<branch-base>
# criar apenas o documento de saída
git add docs/avaliacao-migracao-jobs.md
git commit -m "docs: avaliacao de complexidade de migracao do gerenciamento de jobs"
git push -u origin <branch-de-saida>
```

Regras finais: não faça push para a branch principal, não use force push, não altere outros arquivos e não faça merge. Ao terminar, informe o hash do commit e o caminho do documento.

## Anexo A. Script de fan-in (somente leitura)

Rode com a raiz do pacote importável (por exemplo, o pai da pasta `app/` ou `src/`) e o `footprint.txt` com caminhos relativos a essa raiz:
`python3 -I fanin.py <raiz> /tmp/footprint.txt`. Salve o script fora do repositório (por exemplo, em `/tmp/fanin.py`).

```python
#!/usr/bin/env python3
import ast, sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
fp = {l.strip().replace("\\", "/") for l in open(sys.argv[2], encoding="utf-8") if l.strip()}

def modname(p: Path) -> str:
    parts = list(p.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)

fp_mods = {modname(Path(p)): p for p in fp if p.endswith(".py")}
fanin = {m: set() for m in fp_mods}

for f in root.rglob("*.py"):
    rel = f.relative_to(root)
    rels = str(rel).replace("\\", "/")
    if rels in fp:
        continue
    try:
        tree = ast.parse(f.read_text(encoding="utf-8"))
    except Exception:
        continue
    pkg = modname(rel).split(".")
    if rel.name != "__init__.py":
        pkg = pkg[:-1]
    for n in ast.walk(tree):
        names = []
        if isinstance(n, ast.Import):
            names = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            base = n.module or ""
            if n.level:
                up = pkg[: max(len(pkg) - (n.level - 1), 0)]
                base = ".".join(up + ([base] if base else []))
            names = [base] + [base + "." + a.name for a in n.names]
        for nm in names:
            for m in fp_mods:
                if nm == m or nm.startswith(m + "."):
                    fanin[m].add(rels)

all_importers = set().union(*fanin.values()) if fanin else set()
print("modulos de F com importadores externos:", sum(1 for v in fanin.values() if v))
print("importadores externos distintos (fan-in total):", len(all_importers))
for m, v in sorted(fanin.items(), key=lambda kv: -len(kv[1])):
    print(len(v), m, sorted(v)[:5])
```
````

## Notas de uso

- Rever as bandas de [[Avaliacao-Devin]] antes de enviar, caso a equipe queira calibrá-las.
- Depois do relatório, comparar com a [[Matriz-Ponderada]]: complexidade de migração é uma entrada, não a decisão.
