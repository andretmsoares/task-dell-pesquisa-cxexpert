---
title: Pendências de Infraestrutura (perguntas para as equipes Dell)
type: pending-validation
category: infra-dell
status: partially-answered
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - pendencias
  - dell
sources:
  - https://docs.temporal.io/self-hosted-guide/visibility
  - https://airflow.apache.org/docs/apache-airflow/stable/howto/set-up-database.html
  - https://argo-workflows.readthedocs.io/en/latest/installation/
  - "repositório genesys-data-analysis @ 23ee842b (Dockerfile, k8s/*, docs/feature-ci-cd.md, .gitlab-ci.yml)"
---

# Pendências de Infraestrutura

Perguntas objetivas para as equipes do KOB, DDC e segurança. Em 2026-11-17 parte delas foi respondida **a partir do código e da documentação do próprio backend** (repositório `genesys-data-analysis`, commit `23ee842b`, ver [[AVALIACAO_MIGRACAO_JOBS]]). Isso mostra o que o CX Expert **já usa hoje** na Dell, não o que a Dell **permite** instalar de novo. Respostas marcam a fonte como `arquivo:linha`. O que o repositório não responde continua `[DELL-NAO-CONFIRMADO]` e precisa das equipes (ver [[KOB]], [[DDC]]).

Legenda da coluna de resposta: **Respondido** (evidência direta), **Parcial** (evidência do que existe hoje, não da política) ou **Em aberto**.

## A. Itens da seção 6 das instruções

| # | Pergunta | Equipe | Prioridade | Resposta / fonte / data |
|---|---|---|---|---|
| 1 | Quais imagens Docker são aprovadas (Redis, RabbitMQ, PostgreSQL, Temporal, Airflow, Argo, imagem base Python)? Qual registry/espelho e quais regras (digest, scan, non-root)? | Segurança / KOB | Alta | **Parcial.** Base Python aprovada em uso: `harbor.dell.com/devops-images/debian-12/python-3.11:latest` (`Dockerfile`); Dynatrace OneAgent via `harbor.dell.com/observability-monitoring/dynatrace/oneagent-codemodules`. Registry de saída: Artifactory `cxexp-1020287-oci-dev-local` (não-prod) e `cxexp-1020287-oci-prd-local` (prod); o cluster baixa sem `imagePullSecrets` (`docs/feature-ci-cd.md:28-35,160-163`). Regras aplicadas: não-root UID 1001, `seccompProfile: RuntimeDefault`, `capabilities.drop: ALL`, scan CSX/Snyk, Xray, SBOM (`k8s/prd/deployment.yaml:28-34,41-44`; `feature-ci-cd.md:16,142-146`). Runners aceitam só imagens de `harbor.dell.com/devops-images` e `cicd-1003184-oci-*`; imagem nova exige "New DevOps Image" no DevOps360 (`feature-ci-cd.md:114-118`, exemplo do SQL Server). Imagens de Redis, RabbitMQ, PostgreSQL, Temporal, Airflow, Argo: **não encontrado** (`[DELL-NAO-CONFIRMADO]`). Digest obrigatório: não encontrado (a tag usa `<VERSION>-<sha>`, `feature-ci-cd.md:28`). 2026-11-17 |
| 2 | Quais serviços gerenciados existem no DDC hoje (catálogo)? | DDC | Alta | **Parcial.** O que o projeto já consome: SQL Server compartilhado (`DATABASE_URL` no Vault, schema por ambiente), Vault via DevOps360, Artifactory, SonarQube, Ingress Controller `kob-ingress-cx-expert[-np]` provisionado pelo DDC, acesso ao cluster por "DDC → Manage Access" (`feature-ci-cd.md:75-83,160-170`). Gateway GenAI interno (`aia.gateway.dell.com`, `k8s/prd/configmap.yaml:21`). Catálogo completo: **em aberto** |
| 3 | Existe Redis gerenciado? Versão, licença (RSAL/SSPL/AGPL ou Valkey), HA, persistência (AOF/RDB), TLS, SLA? | DDC | Alta | **Em aberto.** Nenhuma referência a Redis no código (`requirements.txt`, `k8s/*`, `docs/`). `[DELL-NAO-CONFIRMADO]` |
| 4 | Existe RabbitMQ gerenciado? Versão, filas quorum, HA, plugins (management, Prometheus), vhost por app? | DDC | Alta | **Em aberto.** Nenhuma referência a RabbitMQ no código. `[DELL-NAO-CONFIRMADO]` |
| 5 | Existe PostgreSQL gerenciado? Versão, backup, quem administra, pode hospedar metadados de Temporal/Airflow/Prefect? | DDC | Alta | **Em aberto.** O backend usa **SQL Server** (pyodbc, ODBC 18), nunca PostgreSQL (`requirements.txt`, `Dockerfile`; a imagem foi adaptada "instead of PostgreSQL"). A base de referência `ifd-bms-processor` do Dockerfile usava PostgreSQL, o que sugere que a Dell tem PostgreSQL em algum projeto, mas **não** que esteja disponível aqui. `[DELL-NAO-CONFIRMADO]` |
| 6 | Existe Temporal (ou outro orquestrador: Airflow, Argo, Control-M, etc.) disponibilizado internamente? Existe plataforma de jobs corporativa que devemos usar? | DDC / Arquitetura | Alta | **Em aberto.** Nada no repositório. Único mecanismo corporativo visível é o pipeline GitLab (`devops/job-templates v3.0.0`, `.gitlab-ci.yml`), que é CI/CD, não execução de jobs de aplicação |
| 7 | É permitido instalar essas ferramentas diretamente no KOB (autohospedadas pela equipe)? | KOB | Alta | **Parcial.** A equipe tem role **admin no namespace** (conta `svc_npcxaccount`, aprovada pelo App Owner no DDC, `feature-ci-cd.md:160-163`) e o deploy hoje aplica só `secret, configmap, deployment, service` (`feature-ci-cd.md:54`; ordem de `TARGET_K8S_OBJECTS`). StatefulSet, CronJob, PVC e CRD **não foram testados**. A política de auto-hospedar produtos de terceiros: em aberto |
| 8 | Quais permissões/aprovações são necessárias (change, revisão de segurança, arquitetura, FinOps)? Prazo típico? | KOB / Segurança | Alta | **Parcial.** Hoje: RFC ServiceNow automatizado (`.create-rfc-standard`, `standard-change.json`) com **aprovação manual** em produção e primeiro RFC de produção manual; gates de SonarQube, Snyk Code/SCA, Secret Sprawl, Xray, malware, CSX, DAST (`feature-ci-cd.md:12-25,170-172`). Para um **novo componente** (broker, banco, Temporal): revisão de segurança/arquitetura/FinOps e prazos **não encontrados** |
| 9 | Restrições de rede (NetworkPolicy, egress, portas), armazenamento (StorageClass, PVC, RWX), persistência e backup? | KOB | Alta | **Respondido em parte.** Rede: a conta do KOB **não pode criar NetworkPolicy** (nem Calico); o namespace tem a policy `allow-ingress-egress-nginx` (entrada só do próprio namespace e dos namespaces de sistema, **saída livre**) (`feature-ci-cd.md:66-69`). Logo, comunicação worker↔broker dentro do namespace é permitida. Egress para Genesys passa por `http://proxy.ins.dell.com:80` (`k8s/prd/configmap.yaml:31`). Armazenamento: hoje `emptyDir` (data 10 Gi, models 2 Gi); PVC comentado "once the namespace has a storage class" (`k8s/prd/deployment.yaml:93-99`) e "PVC para `/app/data` em produção" listado como pendência (`feature-ci-cd.md:177`) ⇒ **StorageClass não confirmada** no namespace. RWX e backup: **em aberto**. Isto é crítico para broker/PostgreSQL com estado próprio |
| 10 | Existe custo (chargeback) por CPU/memória/serviço gerenciado? Como estimar? | DDC / FinOps | Média | **Parcial.** Base de dimensionamento atual do pod de produção: requests 1 CPU/4 Gi, limits 4 CPU/8 Gi (`k8s/prd/deployment.yaml:68-74`). Existência de chargeback: **em aberto** |
| 11 | Há licenças comerciais necessárias (Tanzu RabbitMQ, Redis Enterprise, Astronomer, Temporal Cloud)? Existe contrato corporativo? | Jurídico / Compras | Média | **Em aberto.** Nada no repositório |
| 12 | Limitações corporativas: AGPL/SSPL/RSAL permitidas? SaaS externo (Temporal/Prefect Cloud) é proibido? Dados de clientes podem sair? | Segurança / Jurídico | Alta | **Parcial (indício, não política).** O backend processa transcrições de chamadas de clientes e as envia apenas ao **gateway GenAI interno da Dell** (`aia.gateway.dell.com`) e consulta o **Genesys Cloud** (SaaS, `api.mypurecloud.com`) via proxy corporativo (`k8s/prd/configmap.yaml:21,29-31`). Isso indica que SaaS contratado e aprovado existe, mas **não** autoriza SaaS novo; Temporal/Prefect Cloud e as licenças AGPL/SSPL/RSAL: **em aberto**. Dado de cliente em novo SaaS: tratar como proibido até confirmação |

## B. Perguntas gerais sobre o KOB

| Pergunta | Resposta / fonte |
|---|---|
| Distribuição e versão do Kubernetes (Airflow chart 1.22.0 exige >= 1.30.13; ver [[Imagens-Aprovadas]]) | **Em aberto.** Cluster não-prod `api-a4-np.kob.dell.com` (`feature-ci-cd.md:160-161`); versão não encontrada. Obtenha com `kubectl version` na conta de deploy (somente leitura) |
| Quem tem cluster-admin? Equipes podem criar CRDs, ClusterRoles, operadores? Admission controllers (OPA/Kyverno/PSA)? | **Parcial.** A equipe tem **admin do namespace**, não de cluster; NetworkPolicy é bloqueada para a conta (`feature-ci-cd.md:66`), o que indica restrição de RBAC. Os manifestos já seguem um perfil restritivo (`runAsNonRoot`, `seccompProfile: RuntimeDefault`, drop de todas as capabilities, `automountServiceAccountToken: false`, `deployment.yaml:27-44`), compatível com PSA `restricted` `[ESTIMATIVA]`: não há confirmação de que ele seja imposto. CRDs/operadores: **provável bloqueio** (RBAC de namespace), a confirmar com o KOB |
| Quotas de namespace, limites de pods, nós dedicados, PriorityClass | **Em aberto.** O pod atual pede 1 CPU/4 Gi e vai a 4 CPU/8 Gi; não há `PriorityClass` nem seletor de nó nos manifestos (`deployment.yaml`) |
| CronJob e Job (`batch/v1`) estão liberados? Política contra pods run-to-completion? | **Em aberto.** Nenhum CronJob/Job existe no repositório (`grep` em `k8s/` e `docs/`). Também o `devops-k8s-cli` só aplica os 4 tipos de objeto listados em `TARGET_K8S_OBJECTS`; incluir CronJob exige alterar o job de deploy (S1/S2) |
| Rollout (`terminationGracePeriodSeconds`, PodDisruptionBudget) para workers de longa duração | **Respondido para o backend atual.** `strategy: Recreate`, `replicas: 1`, `terminationGracePeriodSeconds: 60`, **sem PDB** (`k8s/prd/deployment.yaml:13-26`). Um worker de longa duração precisaria de grace maior ou de checkpoint em SIGTERM (hoje não há handler; ver [[AVALIACAO_MIGRACAO_JOBS]] §4 e [[Cenarios-de-Falha]]) |
| Prometheus/Grafana, tracing e logs padrão do KOB; como expor métricas | **Parcial.** Dynatrace OneAgent é injetado na imagem (`Dockerfile`, `LD_PRELOAD=...liboneagentproc.so`). Logs vão para stdout via `logging.basicConfig` (`app/main.py:34-37`). Prometheus/Grafana/tracing do KOB: **não encontrado**; não há endpoint `/metrics` no backend |
| Ingress/SSO corporativo para expor UIs (Flower, Temporal UI, Argo UI, Airflow) | **Parcial.** Ingress Controller é o **F5 NGINX**, que não junta dois Ingress com o mesmo host; o host público pertence ao Ingress do **frontend** e o backend não tem Ingress (`feature-ci-cd.md:59-64`). Há controllers por ambiente (`kob-ingress-cx-expert-np`, `kob-ingress-cx-expert`) e wildcard `*.cx-expert-a4-np.kob.dell.com` (`feature-ci-cd.md:167-171`). Uma UI nova exigiria **host próprio** (subdomínio do wildcard) e Ingress dedicado, ou ficar só interna via `kubectl port-forward`. SSO corporativo para UIs: o backend implementa Okta OIDC próprio, **desligado** (`OIDC_ENABLED: "false"`, `k8s/prd/configmap.yaml:47-48`); para UIs de terceiros, **em aberto** |
| O SQL Server é acessível a partir de pods novos (firewall, credenciais, Key Vault/secrets) | **Respondido em parte.** Os pods atuais acessam o SQL Server com `DATABASE_URL` vinda do Vault (`kv/CX-EXPERT/{DEV,HML,PROD}`) e login impessoal por ambiente (`svc_cx_expert_dev/hml`; `svc_cx_expert_prd` ainda **a criar**) com schema próprio e `DENY` nos demais (`feature-ci-cd.md:75-100`). Egress é livre no namespace, então um worker em outro Deployment do mesmo namespace chega ao banco com o mesmo Secret. Segredos por serviço novo: criar chaves no Vault e no `secret.yaml` (`_FLAT_SECRET`, `feature-ci-cd.md:51-52`). Observação: o `DB_EXPECTED_SCHEMA` impede o backend de subir em schema errado; um worker precisa da mesma checagem |

## C. Por ferramenta

| Ferramenta | Perguntas específicas | Base técnica (pública) | Resposta (2026-11-17) |
|---|---|---|---|
| Celery + RabbitMQ | Pode haver vhost/usuário dedicado? Quorum queues? Operador do RabbitMQ (CRDs) permitido? Plugin de management e métricas Prometheus? | RabbitMQ MPL 2.0; operador usa CRDs | **Em aberto.** Pelo B, CRD/operador tende a ser bloqueado; broker em StatefulSet simples exigiria PVC/StorageClass (item 9), não confirmada |
| Celery + Redis / RQ | Qual versão/licença do Redis? Valkey aceito? Persistência AOF e política de eviction (`noeviction`)? Sentinel/Cluster? | [[Licencas-e-Custos]] | **Em aberto** |
| Dramatiq / Taskiq | Mesmos de Redis/RabbitMQ; bibliotecas PyPI liberadas no build? Mirror PyPI interno? | | **Parcial.** O build instala de PyPI com `pip install -r requirements.txt` no Dockerfile e passa por SCA/Xray/SBOM (`feature-ci-cd.md:16,130-133`): pacotes novos são viáveis, desde que sem CVE crítica/alta. Mirror interno: não encontrado |
| Temporal | PostgreSQL/MySQL e Elasticsearch/OpenSearch disponíveis? SQL Server não suportado | [visibilidade](https://docs.temporal.io/self-hosted-guide/visibility) | **Em aberto** (ver itens 5 e 6). Confirmado pelo código que o banco da aplicação é SQL Server, então haveria banco novo |
| Prefect | Pode-se usar o Prefect Cloud (SaaS)? Se não, Postgres para o Server? | pricing público | **Em aberto** (item 12) |
| Airflow | PostgreSQL disponível? Airflow não suporta SQL Server desde o 2.9.0; Helm chart oficial é permitido? | [doc](https://airflow.apache.org/docs/apache-airflow/stable/howto/set-up-database.html) | **Em aberto.** O pipeline só aplica manifestos YAML (`devops-k8s-cli`); Helm não aparece no repositório |
| K8s Jobs/CronJobs | RBAC para a API criar Jobs? `ttlSecondsAfterFinished` e `suspend` na versão? Kueue? | [[Kubernetes-Jobs]] | **Parcial.** Hoje `automountServiceAccountToken: false` em todos os deployments (`deployment.yaml:27`), ou seja, **o backend não tem ServiceAccount com permissões**; criar Jobs pela API exigiria Role/RoleBinding e token montado (e permissão do KOB). CronJob declarativo (sem a API criar Jobs) evita isso. Versão do K8s, `suspend`, Kueue: em aberto |
| Argo Workflows | CRDs e instalação por namespace aceitos? Persistência em Postgres/MySQL? | [instalação](https://argo-workflows.readthedocs.io/en/latest/installation/) | **Em aberto** (CRD tende a ser bloqueado, ver B) |
| Todas | Existe aprovação prévia de algum desses produtos por outro time (reuso)? | | **Em aberto.** Nada no repositório |

## D. Efeitos nas soluções avaliadas

Com as respostas acima, os condicionantes `[DELL-NAO-CONFIRMADO]` de [[AVALIACAO_MIGRACAO_JOBS]] mudam assim (notas de complexidade não foram alteradas):

- **S2 (fila própria no SQL Server + CronJob)**: usa só o que **já está provado** no namespace (SQL Server, Vault, mesmo Deployment/imagem, egress livre). Pendências restantes: liberar `CronJob` e um segundo Deployment no `devops-k8s-cli`, e DBA sobre `READ_COMMITTED_SNAPSHOT` (ainda OFF, `docs/feature-ingestion-pipeline.md:218-223`).
- **S1 (Celery + RabbitMQ)**: depende de itens 1, 4, 7 e 9. A ausência de StorageClass confirmada e a provável restrição a CRDs são os maiores riscos de infraestrutura.
- **S3 (Temporal)**: depende de itens 1, 5, 6, 7, 9 e do banco novo; é o mais exposto às mesmas restrições de armazenamento e RBAC.
- Qualquer solução com worker separado precisa de **`terminationGracePeriodSeconds` maior e tratamento de SIGTERM**, além de segredos adicionais no Vault.

## E. Como obter o restante das respostas
1. Autenticar o MCP do Atlassian (login interativo do usuário) e buscar no Confluence por KOB, DDC, "service catalog", RabbitMQ, Redis, Temporal. As páginas já citadas no repositório são ponto de partida: "How to use DevOps K8s-CLI", "Configuring kubectl deployment", "Harbor To Artifactory Migration", "CSX-Scan – Latest Required Changes", "RFC Automated Change Requests" (`feature-ci-cd.md:7-10`).
2. Opcional, só com autorização do usuário: abrir o catálogo DDC no Chrome com a sessão Dell.
3. Comandos somente leitura que o próprio time pode rodar na conta do namespace para fechar B: `kubectl version`, `kubectl get storageclass`, `kubectl get resourcequota,limitrange -n <ns>`, `kubectl auth can-i create cronjobs|statefulsets|persistentvolumeclaims|customresourcedefinitions -n <ns>`.
4. Abrir chamado/pergunta nos canais das equipes KOB, DDC e segurança com os itens que permanecem em aberto (1 para Redis/RabbitMQ/PostgreSQL/Temporal, 2, 4 a 6, 8, 11, 12 e a política de CRDs).

Relacionadas: [[KOB]], [[DDC]], [[Imagens-Aprovadas]], [[Servicos-Gerenciados]], [[Licencas-e-Custos]], [[Recomendacao-Arquitetural]], [[Comparativo-Task-Queues]], [[Comparativo-Orchestrators]], [[AVALIACAO_MIGRACAO_JOBS]]

Validação cruzada 2026-11-17: as respostas "Parcial/Respondido" vêm do repositório do backend (não de fonte oficial de política da Dell). Nada sobre disponibilidade de Redis, RabbitMQ, PostgreSQL, Temporal, CRDs, StorageClass ou licenças foi confirmado; permanecem [DELL-NAO-CONFIRMADO]. Ver [[Validacao-Cruzada]].
