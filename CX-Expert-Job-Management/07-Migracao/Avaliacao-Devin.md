---
title: Avaliação de Complexidade com Devin
type: research
category: migration
status: partial
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - devin
  - complexidade
  - metodologia
sources:
  - "[[Instrucoes-Originais]] (seção 13)"
---

# Avaliação de Complexidade com Devin (seção 13)

Parte de [[Plano-de-Migracao]] · Ver [[Impactos-no-Backend]], [[Riscos]], [[Shortlist]], [[Recomendacao-Arquitetural]], [[Arquitetura-Proposta]], [[Idempotencia]], [[Cenarios-de-Falha]], [[Pendencias-Infraestrutura]]. Prompt pronto: [[PROMPT_DEVIN]].

> [!info] Atualização pós-análise do código (2026-11-17): já executada
> O [[PROMPT_DEVIN]] foi executado e o resultado está em [[AVALIACAO_MIGRACAO_JOBS]] (status `executed`). Resumo do resultado, limitações e recomendações para uma segunda rodada: seção 13 no fim desta nota. O texto das seções 1 a 12 é a **metodologia original** e foi preservado.

> [!warning] Status original (rodada 1): sem acesso ao código
> O repositório do CX Expert não foi lido na rodada 1. Esta nota **não estima** arquivos, linhas ou horas. Ela define o que investigar, como medir e como pontuar. Estado atual conhecido só pelo briefing: FastAPI + SQL Server, com fila, scheduler, concorrência e estado dos jobs dentro do processo `[DELL-NAO-CONFIRMADO]`. Limiares das bandas são **valores padrão propostos** `[HIPOTESE]`, calibráveis pela equipe antes da execução.

## 1. Soluções avaliadas

Escolhidas pelas maiores pontuações/relevância da [[Shortlist]] (ver justificativa em [[Plano-de-Migracao]] seção 8):

| Id | Solução | Resumo |
|---|---|---|
| S1 | Celery + RabbitMQ + catálogo de jobs no SQL Server | Arquitetura catalog-first recomendada ([[Celery]], [[Arquitetura-Proposta]]) |
| S2 | Fila própria sobre SQL Server + CronJob do Kubernetes | Sem serviço novo de estado; piso de viabilidade |
| S3 | Temporal (self-hosted) | Execução durável; banco novo (PostgreSQL/MySQL) ([[Temporal]]) |

Alternativas condicionais **fora desta avaliação**: Procrastinate (exige PostgreSQL) e Hatchet (0.x). Voltam se a Dell só oferecer PostgreSQL ou se S3 for descartado.

## 2. Aspectos do código a investigar

1. **Onde vive a fila**: estrutura de dados, quem enfileira, quem consome, se persiste em disco/banco ou só em memória.
2. **Scheduler**: biblioteca ou laço próprio; como dispara a análise de fim do dia; timezone; como evita duplicar com várias réplicas (ou se não evita).
3. **Concorrência**: semáforos, pools de threads/processos, `asyncio`, limites globais/por tipo; configuração.
4. **Estado dos jobs**: onde é mantido (memória, tabela, ambos), vocabulário de estados, transições, quem escreve.
5. **Ciclo de vida**: cancelar, pausar, excluir, retry, timeout; como o código reage a restart e a SIGTERM; o que acontece com jobs em voo.
6. **Tipos de job** e a lógica de análise: acoplamento a objetos da API (sessões, request context), duração, chamadas externas (LLM, e-mail).
7. **Contratos externos**: rotas HTTP de jobs, schemas, tabelas/colunas lidas pelo frontend ou por terceiros.
8. **Persistência**: ORM, driver, isolamento (`READ_COMMITTED_SNAPSHOT`), migrations, tabelas de análises/jobs existentes.
9. **Configuração e deploy**: variáveis de ambiente, Dockerfile, manifestos, número de réplicas, probes, `terminationGracePeriodSeconds`.
10. **Testes**: o que cobre o ciclo de vida, mocks do motor, tipos de teste, CI.
11. **Observabilidade**: logs, métricas, tracing existentes e correlação por job.

## 3. Componentes que provavelmente mudarão (hipóteses, por solução)

Ver detalhe em [[Impactos-no-Backend]]. Resumo `[HIPOTESE]`: routers de jobs, serviços de enfileiramento/scheduler, repositórios e modelos de estado, configuração, Dockerfile e manifestos, migrations, testes, pipeline. A intensidade varia: S1 e S2 concentram esforço em catálogo e dispatcher; S3 em reescrita de orquestração (workflows e Activities) e infraestrutura.

## 4. Integrações novas

| Solução | Integrações novas (hipóteses) |
|---|---|
| S1 | Cliente/worker Celery; RabbitMQ (quorum queues, DLQ); dispatcher, reaper e outbox publisher; Flower/Prometheus; CronJob ou Beat |
| S2 | Worker próprio com claim `READPAST`, lease e heartbeat; CronJob; métricas próprias |
| S3 | SDK Python do Temporal (cliente + worker); cluster Temporal e seu banco; Schedules; espelho de status no SQL Server |

## 5. Funcionalidades a remover (a confirmar)

Fila em memória, scheduler em processo, controle de concorrência em processo, estado em memória dos jobs, rotinas de retomada no startup, threads/tarefas `asyncio` de execução dentro da API. **O Devin deve listar o que existe** com `arquivo:linha`.

## 6. Funcionalidades a preservar

Contratos HTTP e DB usados pelo frontend; vocabulário e semântica de status; regras de negócio da análise; horários do fim do dia e timezone; auditoria e permissões; logs/métricas existentes; comportamento de prioridade e limite de concorrência, se existir e for observável.

## 7. Riscos que podem complicar a migração

Ver [[Riscos]]. Os que mais afetam a pontuação: acoplamento da análise à API (R16), ausência de testes (R23), estado só em memória (R2), contratos externos (R15), isolamento do banco (R12), dependências Dell não confirmadas (R1).

## 8. Metodologia de comparação

### 8.1 Princípios

1. **Somente leitura**: o Devin não altera o código; produz um **plano de mudança hipotético** por solução (lista de arquivos a tocar/criar/remover) e mede sobre ele.
2. **Evidência obrigatória**: cada número vem de comando reproduzível ou de `arquivo:linha`; sem evidência, a nota é "não medido" e recebe a **pior nota da banda** daquele critério (ou 5) com a marca `[SEM-EVIDENCIA]`.
3. **Sem pressupor estrutura**: a primeira etapa descobre a estrutura (seção 9, passo 0). Os termos de busca são genéricos; o Devin deve ampliá-los se o repo usar outro vocabulário.
4. **Mesma linha de base para as três**: o **footprint legado** (conjunto F de arquivos do gerenciamento atual) é definido uma vez e reutilizado.
5. **Rotular estimativas**: qualquer valor derivado de analogia (por exemplo, "o módulo X tem tamanho parecido") leva `[ESTIMATIVA]` e a analogia usada.

### 8.2 Definições

- **N_app**: número de arquivos de código de aplicação (excluindo testes, migrations geradas, vendor).
- **F**: footprint legado = arquivos do gerenciamento atual (fila, scheduler, concorrência, estado, ciclo de vida) mais os que os importam diretamente.
- **Plano de mudança Pk** (k = S1, S2, S3): conjuntos `M` (modificados), `C` (criados), `D` (removidos) para a solução k.
- **A_k** = |M ∪ C ∪ D| sobre arquivos de aplicação e de infraestrutura (Dockerfile, manifestos, pipelines), contados separadamente em A_app e A_infra.

### 8.3 Critérios, como medir e bandas (escala 1 a 5)

Escala geral: 1 = muito baixa complexidade, 2 = baixa, 3 = média, 4 = alta, 5 = muito alta. Ajustes de +1 têm teto 5.

#### C1. Arquivos afetados (peso 10)

- **Medir**: `git ls-files` para N_app; `A_app` a partir do plano de mudança; criticidade: contar quantos arquivos de A estão em caminho crítico (inicialização da app, injeção de dependências, routers de jobs, módulos com fan-in alto, ver C8).
- **Banda por r = A_app / N_app**: ≤2% → 1; >2% a 5% → 2; >5% a 10% → 3; >10% a 20% → 4; >20% → 5.
- **Ajuste**: +1 se ≥30% de A_app estiver em caminho crítico.

#### C2. Componentes alterados (peso 10)

- **Medir**: agrupe A em componentes lógicos (pacote/diretório de primeiro nível relevante; categorias: routers, services, models/repositories, schemas, configuração, startup/lifespan, middleware, tarefas). K = número de componentes distintos tocados. Listar nomes reais encontrados.
- **Banda**: K ≤2 → 1; 3 a 4 → 2; 5 a 6 → 3; 7 a 9 → 4; ≥10 → 5.

#### C3. Código removido (peso 5)

Mede o **risco e esforço de remover com segurança**, não o benefício (reportar também o LOC removido como informação).
- **Medir**: `S_ext` = número de pontos de uso (chamadas, imports, referências) **fora de F** a símbolos removidos (AST ou grep por nome do símbolo); LOC de D com `wc -l`.
- **Banda por S_ext**: 0 a 2 → 1; 3 a 5 → 2; 6 a 10 → 3; 11 a 20 → 4; >20 → 5.
- **Ajuste**: +1 se parte do código removido não tem teste (cobertura 0 nos arquivos de D).

#### C4. Código novo (peso 15)

- **Medir**: `N_novo` = número de componentes novos distintos (itens de checklist: gateway/abstração, modelos e repositórios novos, dispatcher, reaper/reconciliador, outbox, entrypoint do worker, tarefas/atividades, definição de workflows, trigger de agendamento, métricas/health, configuração) **mais** o número de integrações externas novas (broker, banco, SDK). LOC novas só como `[ESTIMATIVA]` com analogia a módulo existente de tamanho medido.
- **Banda**: N_novo ≤4 → 1; 5 a 7 → 2; 8 a 10 → 3; 11 a 14 → 4; ≥15 → 5.
- **Ajuste**: +1 se a lógica de análise precisar ser extraída de um acoplamento com a API (sessão, request context, estado global) em mais de 3 arquivos.

#### C5. Mudanças de infraestrutura (peso 15)

- **Medir**: pontuar itens a partir dos manifestos/Dockerfile e do desenho da solução: Deployment/CronJob/Job novo = 1 ponto; serviço **com estado** novo (broker, banco, cluster Temporal) = 3; recurso cluster-scoped/CRD = 3; imagem/pipeline novo = 1; segredo/config novo relevante = 1 (agrupar por serviço). Soma = I.
- **Banda**: I ≤2 → 1; 3 a 5 → 2; 6 a 9 → 3; 10 a 14 → 4; ≥15 → 5.
- Itens dependentes da Dell não confirmada devem ser listados e marcados `[DELL-NAO-CONFIRMADO]`; não alteram a nota, mas entram na coluna de condicionantes.

#### C6. Alterações no banco (peso 10)

- **Medir**: pontos: tabela nova = 1; coluna nova em tabela existente = 1; alteração destrutiva ou de compatibilidade (alter type, rename, drop, constraint nova em tabela com dados) = 3; índice novo = 0,5; **novo motor de banco** (por exemplo, PostgreSQL para o Temporal) = 5. Soma = B.
- **Banda**: B ≤2 → 1; >2 a 5 → 2; >5 a 9 → 3; >9 a 14 → 4; >14 → 5. Novo motor de banco força mínimo 4.

#### C7. Testes (peso 10)

- **Medir**: `T_tot` = total de arquivos de teste; `T_afet` = arquivos de teste que referenciam símbolos de F (grep/AST); categorias novas necessárias não existentes hoje (integração com serviço externo, concorrência no banco, resiliência/falha, contrato de API, determinismo/replay no caso de S3).
- **Banda por T_afet/T_tot**: ≤5% → 1; >5% a 10% → 2; >10% a 20% → 3; >20% a 40% → 4; >40% → 5.
- **Ajustes**: +1 se exigir ≥1 categoria nova inexistente hoje; **nota 5** se não houver nenhum teste cobrindo F (exige testes de caracterização antes).

#### C8. Risco de regressão (peso 15)

Média arredondada de três sub-notas:
- **(a) fan-in**: número de módulos **fora de F** que importam F. Medir com o script da seção 10. Banda: ≤3 → 1; 4 a 8 → 2; 9 a 15 → 3; 16 a 30 → 4; >30 → 5.
- **(b) contratos externos alterados de modo incompatível** (rotas, schemas de resposta, tabelas/colunas lidas por outros consumidores, mensagens), **após** considerar uma camada de compatibilidade: 0 → 1; 1 → 2; 2 a 3 → 3; 4 a 6 → 4; ≥7 → 5.
- **(c) cobertura de testes sobre F**: ≥80% → 1; 60 a 79% → 2; 40 a 59% → 3; 20 a 39% → 4; <20% ou não medida → 5. Medir com a ferramenta de cobertura do repo (por exemplo, `coverage`/`pytest-cov`) se rodar em somente leitura; caso contrário, usar a proporção de arquivos de F importados por algum teste e rotular `[ESTIMATIVA]`.
- **Ajuste**: +1 se o estado em voo (jobs só em memória) puder ser perdido durante a troca e a solução não oferecer drenagem simples.

#### C9. Complexidade operacional (peso 10)

- **Medir**: `O` = número de componentes permanentes novos a operar/monitorar/atualizar (Deployments de longa duração, brokers, bancos, serviços Temporal; CronJob conta 0,5). Contar também runbooks novos necessários.
- **Banda**: O ≤1 → 1; >1 a 2 → 2; >2 a 4 → 3; >4 a 6 → 4; >6 → 5.
- **Ajuste**: +1 se houver serviço com estado novo sem oferta gerenciada confirmada pela Dell (exige backup/HA/upgrade próprios) `[DELL-NAO-CONFIRMADO]`.

### 8.4 Fórmula do score total

```
Score_k = ( 10*C1 + 10*C2 + 5*C3 + 15*C4 + 15*C5 + 10*C6 + 10*C7 + 15*C8 + 10*C9 ) / 100
```

Pesos somam 100. Resultado entre 1,00 e 5,00.

| Faixa do score | Leitura |
|---|---|
| 1,00 a 1,80 | Muito baixa complexidade |
| 1,81 a 2,60 | Baixa |
| 2,61 a 3,40 | Média |
| 3,41 a 4,20 | Alta |
| 4,21 a 5,00 | Muito alta |

Regras de interpretação:
- Diferença menor que **0,30** entre duas soluções = empate técnico; desempatar por C8 e C9.
- **Flag de veto**: qualquer C5, C6 ou C8 igual a 5 é destacada ao lado do score; não zera a solução, mas obriga a justificativa.
- **Sensibilidade**: recalcular com três conjuntos de pesos alternativos e informar se a ordem muda: (i) uniforme (11,1 para todos, usar média simples); (ii) foco em código (C1, C2, C4, C7 dobrados, renormalizar); (iii) foco em operação (C5, C8, C9 dobrados, renormalizar).
- A complexidade de migração é **uma** das entradas da decisão; não substitui a [[Matriz-Ponderada]], que considera requisitos, confiabilidade e adequação à Dell.
- Condicionantes Dell (`[DELL-NAO-CONFIRMADO]`) acompanham o resultado como coluna própria; uma solução com score baixo mas infraestrutura não aprovável não é viável.

### 8.5 Template de tabela de resultado (um por solução e um comparativo)

Tabela por solução (S1, S2 ou S3):

| Critério | Peso | Medida bruta (valor e unidade) | Comando/evidência (`arquivo:linha`) | Nota 1 a 5 | Nota ponderada | Observações / `[ESTIMATIVA]` |
|---|---|---|---|---|---|---|
| C1 Arquivos afetados | 10 | | | | | |
| C2 Componentes alterados | 10 | | | | | |
| C3 Código removido | 5 | | | | | |
| C4 Código novo | 15 | | | | | |
| C5 Infraestrutura | 15 | | | | | |
| C6 Banco | 10 | | | | | |
| C7 Testes | 10 | | | | | |
| C8 Regressão | 15 | | | | | |
| C9 Operacional | 10 | | | | | |
| **Score_k** | 100 | | | | | |

Comparativo final:

| Critério | S1 Celery+RabbitMQ+catálogo | S2 Fila própria+CronJob | S3 Temporal |
|---|---|---|---|
| C1 a C9 (notas) | | | |
| Score total | | | |
| Flags de veto | | | |
| Condicionantes Dell | | | |
| Sensibilidade (ordem muda?) | | | |
| Confiança (alta/média/baixa) | | | |

## 9. Roteiro de investigação (passos)

**Passo 0. Descoberta da estrutura (não presumir).**
```bash
git rev-parse --show-toplevel && git log -1 --format=%H
git ls-files | wc -l
git ls-files | sed -E 's/.*\.//' | sort | uniq -c | sort -rn | head -20
git ls-files | grep -Ei '(requirements|pyproject|poetry|Pipfile|setup\.(py|cfg)|Dockerfile|docker-compose|\.ya?ml|alembic|migrat)'
```
Identifique a pasta do código da aplicação, a pasta de testes e o ponto de entrada (`grep -rIn "FastAPI(" --include=*.py .`).

**Passo 1. Inventário do gerenciamento atual (footprint F).**
```bash
grep -rIlEi "queue|scheduler|schedule|cron|apscheduler|BackgroundTasks|create_task|ThreadPool|ProcessPool|Semaphore|threading|multiprocessing|asyncio\.(Queue|gather)|worker|concurren|job|lifespan|on_event|startup" --include=*.py . | sort
```
Refine por leitura: separar o que realmente gerencia jobs. Salvar a lista final em F (um caminho por linha). Para cada capacidade (enfileirar, agendar, limitar concorrência, manter estado, cancelar, pausar, excluir, retry, timeout, recuperar no restart) registrar `arquivo:linha` ou "não encontrado".

**Passo 2. Estado e persistência.**
```bash
grep -rInE "status|state|PENDING|RUNNING|QUEUED|FAILED|CANCEL" --include=*.py <arquivos de F>
grep -rInE "Table\(|__tablename__|CREATE TABLE|Column\(" --include=*.py --include=*.sql .
git ls-files | grep -Ei 'alembic|migrat|\.sql$'
```
Descobrir se o estado é só memória ou também persistido; tabelas e colunas; vocabulário de estados.

**Passo 3. Contratos externos.**
```bash
grep -rInE "@(app|router)\.(get|post|put|patch|delete)|APIRouter\(" --include=*.py .
```
Listar rotas relacionadas a jobs/análises, schemas de entrada/saída e códigos de resposta.

**Passo 4. Fan-in e acoplamento** com o script da seção 10; verificar se a lógica de análise depende de objetos da API.

**Passo 5. Infra.**
```bash
git ls-files | grep -Ei 'Dockerfile|docker-compose|k8s|kubernetes|helm|charts|deploy|manifest|\.github|azure-pipelines|Jenkinsfile|\.gitlab-ci'
```
Réplicas, probes, `terminationGracePeriodSeconds`, variáveis de ambiente, pipeline.

**Passo 6. Testes.**
```bash
git ls-files | grep -Ei '(^|/)(tests?|spec)(/|_)|test_.*\.py|.*_test\.py'
grep -rlE "<símbolos de F>" <pasta de testes>
```
Contagem de T_tot e T_afet; categorias existentes (unit, integração, e2e, carga).

**Passo 7. Plano de mudança por solução.** Para S1, S2 e S3, listar M, C e D, apoiado em [[Arquitetura-Proposta]] e [[Impactos-no-Backend]], e medir C1 a C9 conforme a seção 8.3.

**Passo 8. Riscos e perguntas.** Relatar riscos observados (usar [[Riscos]] como checklist) e perguntas que o código não responde (volumes, SLA, tipos de job em produção, política Dell).

**Passo 9. Consolidar** em um documento Markdown com o template da seção 8.5.

## 10. Script de apoio: fan-in por AST (somente leitura)

Ajuste a raiz para o diretório que contém o pacote importável (por exemplo, o pai de `app/` ou `src/`). `footprint.txt` lista caminhos relativos a essa raiz, um por linha.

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

Se o repo não for Python em partes relevantes (por exemplo, scripts de infraestrutura), medir fan-in com `grep -rIlE "<símbolo>"`.

## 11. Perguntas que o Devin deve devolver

- O estado dos jobs sobrevive a restart hoje? Como?
- Há mais de uma réplica em produção e como o scheduler evita duplicar?
- Quais tipos de job existem e qual a duração e a granularidade de cada análise (divisível em etapas)?
- Qual o isolamento do banco e a ferramenta de migrations?
- O pause é de fila, de agendamento ou de execução em curso (como o código implementa hoje)?
- Há dependências do código a bibliotecas que conflitam com Celery/Temporal SDK?

## 12. Limitações

Bandas são padrões propostos e não foram calibradas com dados do repo; revisar após o passo 0. A nota mede **complexidade de migração**, não a qualidade da ferramenta. Itens dependentes da Dell permanecem `[DELL-NAO-CONFIRMADO]` ([[Pendencias-Infraestrutura]]).

## 13. Atualização pós-análise do código (2026-11-17): resultado da execução

Fonte: [[AVALIACAO_MIGRACAO_JOBS]]. Rótulo: `[fonte: AVALIACAO_MIGRACAO_JOBS]`; documento **interno, escrito por outro agente; citações de arquivo e linha não reverificadas neste vault**.

### 13.1 Resultado

- **Commit analisado**: `23ee842b76fb99db4fb04f771a89d83f21fe5643` (`origin/develop`, 2026-11-17), repositório `genesys-data-analysis` (serviço "CX Expert backend"). Análise **somente leitura** sobre `git archive`; nada executado (nem suíte, nem job, nem migration).
- **N_app = 111**, **T_tot = 70**, footprint F = 4 arquivos, 2.527 LOC (`jobs.py` 1.773, `scheduler.py` 506, `persistence.py` 161, `transcription_progress.py` 87). T_afet = 9; fan-in = 13 (5 só de produção); S_ext = 25.
- **Scores de complexidade de migração** (1 = muito baixa, 5 = muito alta):

| Solução | Score | Faixa | Notas |
|---|---|---|---|
| S2 Fila própria sobre SQL Server + CronJob | **3,40** | Média (limite superior) | A_app = 16; N_novo = 9; I = 4; B = 3,5; O = 1,5 |
| S1 Celery + RabbitMQ + catálogo | **3,90** | Alta | A_app = 18; N_novo = 12; I = 8; B = 5; O = 3,5 (+1) |
| S3 Temporal self-hosted | **4,35** | Muito alta | A_app = 18; N_novo = 11; I = 12; B = 6 (mín. 4); O = 6 (+1) |

- Diferenças > 0,30: sem empate técnico; ordem estável nos 3 cenários de sensibilidade (pesos uniformes, foco em código, foco em operação). **Nenhuma flag de veto** (C5, C6 ou C8 = 5). Diferenciadores reais: C4, C5, C6 e C9.
- **Premissa do briefing parcialmente refutada**: jobs persistidos em `jobs` (`owner_id`, `heartbeat_at`), `recover_interrupted`, retomada por checkpoint, trava única de agendamento. Lacunas reais: 1 réplica/1 worker forçado; pause/cancel em memória só na instância dona (cancel cross-instance só muda o banco); semáforo e limite de concorrência por processo; sem timeout nem prioridade; sem drenagem em SIGTERM; RPM do LLM por processo (45); Whisper no mesmo processo (pod 4-8 Gi); RCSI desligado; topic runs não retomam. Ver [[Arquitetura-Atual-CX-Expert]], [[Problema-Atual]], [[Riscos]] (R27-R32).
- **Uso na decisão**: entrada e desempate, não a decisão ([[Matriz-Ponderada]] seção 7.7). S0 (endurecer o código atual, [[Opcao-Endurecer-Codigo-Atual]]) **não foi pontuado** pelo Devin; é subconjunto das mudanças de S2 (`[ESTIMATIVA]` qualitativa, não medida).

### 13.2 Limitações da execução (declaradas pela própria avaliação)

1. **Confiança média-baixa.**
2. **C1, C2 e C3 saturam em 5 nas três soluções**: baixo poder de discriminação; as bandas padrão (`[HIPOTESE]`, não calibradas) saturam num repositório de 111 arquivos com 25 pontos de uso externos.
3. **C8(c): cobertura de testes sobre F não medida** `[SEM-EVIDENCIA]` (o CI roda `pytest --cov`, mas o valor não foi obtido); recebeu a pior nota da banda (5). Se a cobertura estivesse entre 60% e 79%, C8 cairia para 2 em S1/S2 (-0,15 cada) e a ordem se manteria.
4. **Listas M/C/D hipotéticas**: C4 a C6 dependem de conjuntos de arquivos a modificar, criar e remover **imaginados**, não de uma implementação; o conjunto C é `[ESTIMATIVA]` por analogia.
5. **Nada executado**: sem rodar a suíte (exige SQL Server real), sem medir duração/volume de jobs, sem varredura completa de segredos.
6. **Dell não confirmada** `[DELL-NAO-CONFIRMADO]`: RabbitMQ, PostgreSQL, CRDs, imagens e operação ficam como condicionantes, sem alterar as notas.
7. **Citações não reverificadas** neste vault; o documento foi gravado no vault e não em `docs/` do repositório analisado (para não alterar o código).
8. Sem estimativa de horas.

### 13.3 Recomendações para uma segunda rodada

1. **Reverificar as citações** `arquivo:linha` mais críticas por outra pessoa/agente (`jobs.py:58-92, 244-348, 354-388`, `scheduler.py:303-341`, `models.py:390-413`, `Dockerfile`, `k8s/prd/*`).
2. **Medir a cobertura** de testes sobre os 4 arquivos de F com `pytest --cov` (ambiente com SQL Server descartável) e **executar a suíte**; recalcular C8(c).
3. **Medir volume e duração reais** (conversas/dia, duração do job de fim do dia, picos, `~25k` calls citado em comentários) e obter o **SLA** da análise de fim do dia.
4. **Pontuar S0 e a variante faseada** com o mesmo método (listas M/C/D explícitas), para comparar S0 x S2 x S1 sem estimativa por analogia; e, se fizer sentido, Procrastinate e Hatchet.
5. **Calibrar as bandas** de C1 a C3 para o tamanho do repositório (ou substituir por medidas de esforço mais discriminantes) e **medir o uso de `session_scope()`**, singletons e fan-in também em `topic_discovery`.
6. **Protótipo/PoC** de claim com `UPDLOCK, READPAST, ROWLOCK` e `OUTPUT` com SQL Server real, de cancel cross-instance, de limitador de RPM e de drenagem em SIGTERM ([[Plano-de-Benchmark]], [[Cenarios-de-Falha]]).
7. Registrar com o produto o **escopo** (a definição de pause já foi decidida: job em execução e agendamento, [[Decisao-Definicao-de-Pause]]; verificar no código as subquestões 4 e 5 dessa nota e se já existe "pausar agendamento"), incluindo o escopo (topic runs, mix de áudio, data tables).
