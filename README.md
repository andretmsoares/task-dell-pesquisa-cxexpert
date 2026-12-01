# Pesquisar ferramenta de jobs e agendamento para substituir o scheduler do backend

## Contexto

Hoje o backend do CX Expert (FastAPI + SQL Server, no KOB) faz tudo sozinho, dentro do próprio processo: enfileira as análises, agenda a análise automática do fim do dia, limita a concorrência e controla o estado dos jobs. Isso dificulta escalar para mais de uma réplica, sobreviver a reinícios do pod e dar controle sobre os jobs em execução.

## Objetivo

Escolher uma ferramenta robusta que assuma essa responsabilidade.

## Requisitos

- Jobs em fila, com prioridade e limite de concorrência (global e por tipo de job)
- Agendamento recorrente (cron) e sob demanda
- Pause / resume / cancel / delete de jobs, inclusive jobs em execução
- Retry com backoff, timeout e sobrevivência a reinício ou queda do pod, sem perder nem duplicar job
- Status e progresso consultáveis pela API, para mostrar no frontend
- Integração com Python (FastAPI)
- Roda no KOB, ou como serviço disponível no DDC
- Observabilidade: UI ou painel, logs e métricas

## Opções a avaliar

- Celery (com RabbitMQ ou Redis como broker) + Celery Beat
- Dramatiq / RQ (alternativas mais simples ao Celery)
- Temporal (orquestração durável de workflows)
- Prefect / Airflow (orquestração de pipelines de dados)
- Kubernetes Jobs/CronJobs e Argo Workflows (nativos do cluster)

> O RabbitMQ sozinho é só um broker de mensagens, não um gerenciador de jobs. Ele não faz agendamento, pause ou cancel. Ele entra como peça de uma solução como Celery ou Dramatiq.

## Entregável

Uma tabela comparando as opções em cada requisito acima, incluindo a disponibilidade na Dell (DDC/KOB, imagens aprovadas). Aqui podemos conversar, pesquisar no Digital Cloud Dell e no Confluence, inclusive para entender se há custo e licença.

**Plus:** utilizar o Devin para avaliar, das melhores opções encontradas, qual o nível de complexidade para a mudança.

## Status

- [ ] Pesquisar disponibilidade na Dell (DDC/KOB, imagens aprovadas, custo e licença)
- [ ] Montar a tabela comparativa por requisito
- [ ] Avaliar a complexidade de migração das melhores opções com o Devin
- [ ] Recomendação final
