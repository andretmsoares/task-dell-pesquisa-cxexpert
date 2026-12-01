---
title: Prompt para o agente com acesso interno Dell
type: pending-validation
category: infra-dell
status: pending-validation
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - infra-dell
  - prompt
sources: []
---

# Prompt para o agente com acesso interno Dell

Usar em um agente que tenha acesso ao Confluence, ao DDC e ao KOB (por exemplo, rodando na VDI). O resultado volta por branch Git e é verificado em [[Pendencias-Infraestrutura]]. Contexto: [[KOB]], [[DDC]], [[Servicos-Gerenciados]], [[Imagens-Aprovadas]], [[Licencas-e-Custos]].

Substitua os campos `<...>` antes de usar.

````text
Você é um pesquisador técnico com acesso aos sistemas internos da Dell (Confluence, Digital Cloud Dell / DDC, documentação do KOB). Sua tarefa é APENAS levantar e documentar informações. Não implante nada, não altere nenhum recurso e não execute comandos que modifiquem clusters ou serviços.

## Contexto
O backend do CX Expert (FastAPI + SQL Server, hospedado no KOB, o Kubernetes da Dell) hoje enfileira análises, agenda a análise de fim do dia, limita concorrência e controla o estado dos jobs dentro do próprio processo. Estamos avaliando uma ferramenta externa para assumir isso. Candidatas: Celery (+RabbitMQ ou Redis) + Celery Beat, Dramatiq, RQ, Taskiq, Procrastinate, Temporal, Prefect, Apache Airflow, Kubernetes Jobs/CronJobs (com Kueue), Argo Workflows, Hatchet, Restate. Preciso saber o que é realmente possível no ambiente Dell.

## O que levantar (responda cada item; se não achar, escreva "não encontrado" e diga onde procurou)
1. Serviços gerenciados no DDC: existe Redis? RabbitMQ? PostgreSQL? MySQL? Kafka? Elasticsearch/OpenSearch? Há algum Temporal, Airflow, Prefect, Argo ou outro orquestrador/scheduler de jobs oferecido internamente? Para cada um: versão, como solicitar, SLA, custo, limites.
2. KOB: versão e distribuição do Kubernetes; é possível instalar via Helm? CRDs e operadores (Argo Workflows, Kueue, RabbitMQ Cluster Operator, Temporal, Prefect) são permitidos? Quem aprova? Existem restrições de namespace, quotas, PodSecurity/PSA, NetworkPolicy, egress para a internet, ingress?
3. Imagens Docker: qual o registry/catálogo de imagens aprovadas? Estão aprovadas as imagens de: redis (ou valkey), rabbitmq, postgres, temporalio/*, prefecthq/prefect, apache/airflow, argoproj/*, python base? Qual o processo para aprovar uma imagem nova e o prazo típico?
4. Armazenamento: StorageClasses disponíveis, suporte a PVC, backup/retenção, volumes persistentes para brokers/bancos.
5. Persistência/banco: o SQL Server do CX Expert pode hospedar tabelas de job/estado? Há política contra criar novos bancos? Quem provisiona PostgreSQL?
6. Licenças e política: existem restrições de licença na Dell para AGPL, SSPL, RSALv2, BSL? (Relevante para Redis 7.4+/8, Temporal, Prefect, Airflow etc.) Existe lista de licenças permitidas/proibidas? Uso de SaaS externo (Temporal Cloud, Prefect Cloud) é permitido?
7. Segurança e deployment: pipelines/CI-CD obrigatórios, scanners de imagem, requisitos de TLS/mTLS, gestão de segredos, SSO para UIs (Flower, Temporal UI, Argo UI, Airflow).
8. Observabilidade: existe Prometheus/Grafana/Datadog/Splunk/OpenTelemetry corporativo? Como expor métricas e logs de uma aplicação no KOB?
9. Custos: modelo de cobrança (chargeback) para CPU, memória, storage e serviços gerenciados.
10. Referências de uso: algum time Dell já roda Celery, Temporal, Airflow, Argo, Prefect ou RabbitMQ em produção no KOB/DDC? Quais páginas, owners ou canais?
11. Prazos e processo: passos, aprovações e contatos para solicitar um serviço gerenciado ou instalar uma ferramenta no KOB.

## Regras de evidência (obrigatórias)
- NÃO invente nada. Cada fato deve ter fonte: título da página, URL ou caminho, space/ID do Confluence, autor/owner, data da última atualização e data em que você acessou.
- Classifique cada achado em um destes rótulos: `CONFIRMADO-INTERNO` (você leu em fonte interna), `DOCUMENTADO-PUBLICAMENTE`, `HIPOTESE-TECNICA`, `PENDENTE-VALIDACAO`.
- Informe o grau de confiança (alto/médio/baixo) e se a página parece desatualizada.
- Se uma página contradiz outra, registre as duas e a divergência.
- NÃO copie segredos, tokens, senhas, strings de conexão, IPs/hostnames sensíveis, nomes de clientes ou dados pessoais. Cite apenas o título e o link da página e resuma o conteúdo com suas palavras.
- Se não tiver acesso a algum sistema, diga isso explicitamente em vez de supor.

## Entregável
Crie UM arquivo Markdown chamado `LEVANTAMENTO_DELL_INTERNO.md`, em português brasileiro, com:
1. Resumo executivo (máx. 15 linhas).
2. Acessos que você teve e os que não teve.
3. Uma seção por item acima (1 a 11), cada uma com uma tabela: Achado | Rótulo | Fonte (título, URL/ID) | Data da fonte | Confiança | Observações.
4. Tabela resumo de disponibilidade por ferramenta candidata: Celery, RabbitMQ, Redis/Valkey, PostgreSQL, Dramatiq, RQ, Temporal, Prefect, Airflow, Kubernetes Jobs/CronJobs, Argo Workflows, Kueue. Colunas: disponível como serviço gerenciado | imagem aprovada | instalável no KOB | licença permitida | custo | observações. Preencha só com o que tiver fonte; o resto fica "não confirmado".
5. Perguntas que continuam sem resposta e com quem confirmar (nome do time/canal, não pessoas).
6. Lista de todas as fontes consultadas.

## Entrega via Git
1. Repositório: `<URL ou caminho do repositório>`.
2. Crie a branch `<nome-da-branch, por exemplo research/levantamento-dell-interno>` a partir de `<branch base, por exemplo master>`.
3. Adicione o arquivo em `<pasta no repositório>/LEVANTAMENTO_DELL_INTERNO.md` e mais nada.
4. Faça commit com a mensagem "docs: levantamento interno Dell para gerenciamento de jobs" e dê push SOMENTE dessa branch.
5. NÃO faça push para a branch principal, NÃO use force push, NÃO abra nem faça merge de pull request.
6. Ao terminar, responda com o nome da branch, o hash do commit e um resumo de 10 linhas com o que ficou sem resposta.
````
