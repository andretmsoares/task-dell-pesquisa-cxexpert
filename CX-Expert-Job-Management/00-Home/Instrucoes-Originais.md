---
title: Instruções Originais da Task
type: reference
category: meta
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - briefing
sources:
  - Instruções.md (briefing do usuário, cópia preservada sem alterações abaixo)
---

## 1. Seu papel

Atue como um **Arquiteto de Software Sênior e Pesquisador Técnico especializado em sistemas distribuídos, processamento assíncrono, filas de mensagens e orquestração de workflows**.

Sua missão é realizar uma pesquisa técnica aprofundada sobre ferramentas, bibliotecas, frameworks e arquiteturas que possam assumir o gerenciamento de jobs do backend do CX Expert.

Não quero apenas uma explicação superficial das ferramentas. Quero uma investigação baseada em documentação oficial, artigos técnicos, benchmarks, experiências reais de utilização e evidências que permitam tomar uma decisão arquitetural fundamentada.

Você deve pesquisar na web, consultar documentação oficial, GitHub, artigos de engenharia, benchmarks e, quando houver acesso, fontes internas da Dell, como Digital Cloud Dell (DDC), KOB e Confluence.

Ao final, produza um documento Markdown (`.md`) completo, organizado e tecnicamente fundamentado, que servirá como material de estudo e apoio à decisão da equipe.

---

## 2. Contexto do problema

Atualmente, o backend do CX Expert utiliza FastAPI e SQL Server e está hospedado no ambiente KOB.

O próprio processo da aplicação é responsável por:

- Enfileirar análises.
    
- Agendar análises automáticas, como a análise executada no final do dia.
    
- Controlar a concorrência de execução.
    
- Gerenciar o estado dos jobs.
    
- Controlar o ciclo de vida das tarefas em execução.
    

Essa abordagem apresenta limitações importantes:

- Dificuldade de escalar horizontalmente para múltiplas réplicas.
    
- Possibilidade de perda de jobs em reinicializações ou quedas de pods.
    
- Dificuldade de controlar e monitorar tarefas distribuídas.
    
- Ausência de um mecanismo centralizado e robusto de gerenciamento.
    
- Dificuldade de implementar políticas consistentes de retry, timeout e cancelamento.
    
- Acoplamento entre a API e a infraestrutura responsável pela execução das análises.
    

O objetivo é identificar uma solução robusta que assuma a responsabilidade pelo gerenciamento e pela execução dos jobs, permitindo que a API FastAPI atue principalmente como interface de comunicação e controle.

## 3. Requisitos funcionais e não funcionais

Investigue soluções que atendam aos seguintes requisitos:

### Gerenciamento de filas

- Enfileiramento de jobs.
    
- Suporte a prioridades.
    
- Limite de concorrência global.
    
- Limite de concorrência por tipo de job.
    
- Possibilidade de múltiplos workers e múltiplas réplicas.
    
- Distribuição de tarefas entre workers.
    

### Agendamento

- Execução sob demanda.
    
- Agendamento recorrente utilizando expressões cron.
    
- Agendamento para datas e horários específicos.
    
- Suporte a timezone.
    
- Garantia de que agendamentos não sejam executados indevidamente em duplicidade.
    

### Controle do ciclo de vida

- Pause e resume de jobs.
    
- Cancelamento de jobs pendentes.
    
- Cancelamento de jobs em execução.
    
- Exclusão de jobs.
    
- Possibilidade de consultar e alterar o estado de execução.
    
- Comportamento quando um worker é interrompido durante uma execução.
    

Diferencie claramente as operações de pausar uma fila, pausar um worker, suspender um workflow e cancelar uma execução. Não considere essas funcionalidades equivalentes.

### Confiabilidade

- Persistência do estado dos jobs.
    
- Recuperação após reinicialização ou queda de pod.
    
- Retry automático.
    
- Backoff exponencial.
    
- Timeout.
    
- Tratamento de falhas.
    
- Prevenção de perda de mensagens.
    
- Garantias de entrega e execução: at-most-once, at-least-once e, quando aplicável, exactly-once.
    
- Idempotência e prevenção de efeitos duplicados.
    
- Recuperação de tarefas interrompidas.
    
- Tratamento de jobs que ficam presos em estado de execução.
    

Investigue especialmente o que cada ferramenta realmente garante e o que depende de implementação adicional.

### API e integração

- Integração com Python.
    
- Compatibilidade com FastAPI.
    
- API para submissão e gerenciamento de jobs.
    
- Consulta de status e progresso.
    
- Possibilidade de disponibilizar informações para o frontend.
    
- Integração com SQL Server, quando relevante.
    
- Possibilidade de separar a API dos workers.
    

### Infraestrutura

- Execução no Kubernetes (KOB).
    
- Possibilidade de utilizar serviços já disponibilizados no Dell Digital Cloud (DDC).
    
- Compatibilidade com Docker.
    
- Facilidade de implantação e manutenção.
    
- Dependências de infraestrutura, como Redis, RabbitMQ ou PostgreSQL.
    
- Custos de infraestrutura e operação.
    
- Licenciamento e restrições de uso.
    

### Observabilidade

- Dashboard ou interface web.
    
- Consulta de jobs pendentes, em execução, concluídos e com falha.
    
- Visualização de progresso.
    
- Logs estruturados.
    
- Métricas.
    
- Integração com Prometheus e Grafana.
    
- Rastreamento distribuído.
    
- Alertas e monitoramento de falhas.
    

---

## 4. Ferramentas obrigatórias para avaliação

Investigue detalhadamente as seguintes alternativas:

### 4.1 Celery + RabbitMQ

Pesquise:

- Celery.
    
- RabbitMQ como broker.
    
- Celery Beat para agendamento.
    
- Celery Flower para monitoramento.
    
- Persistência e configuração de filas.
    
- Acknowledgements, visibility timeout e recuperação de workers.
    
- Prioridades.
    
- Controle de concorrência.
    
- Revogação e cancelamento de tarefas.
    
- Limitações de pause/resume.
    
- Integração com FastAPI.
    

Não trate RabbitMQ isoladamente como um gerenciador de jobs. Explique a responsabilidade de cada componente.

### 4.2 Celery + Redis

Investigue as diferenças em relação ao RabbitMQ:

- Persistência.
    
- Garantias de entrega.
    
- Recuperação.
    
- Performance.
    
- Concorrência.
    
- Limitações.
    
- Custos operacionais.
    

### 4.3 Dramatiq

Pesquise:

- Arquitetura.
    
- Brokers disponíveis.
    
- Middleware.
    
- Retry e backoff.
    
- Priorização.
    
- Agendamento.
    
- Monitoramento.
    
- Cancelamento.
    
- Limitações em comparação ao Celery.
    

### 4.4 RQ (Redis Queue)

Pesquise:

- Redis como backend.
    
- RQ Scheduler.
    
- RQ Dashboard.
    
- Retry.
    
- Priorização.
    
- Cancelamento.
    
- Concorrência.
    
- Limitações para cenários distribuídos mais complexos.
    

### 4.5 Temporal

Dê atenção especial a essa alternativa.

Pesquise:

- Durable Execution.
    
- Workflows e Activities.
    
- Persistência de estado.
    
- Recuperação após falhas.
    
- Retry e timeout.
    
- Schedules.
    
- Signals e Queries.
    
- Cancelamento e pausa de workflows.
    
- Task Queues.
    
- Worker management.
    
- Visibilidade e UI.
    
- Integração com Python.
    
- Temporal Server e Temporal Cloud.
    
- Necessidade de infraestrutura adicional.
    

Avalie se o Temporal seria excessivamente complexo para o problema atual ou se oferece vantagens relevantes para o CX Expert.

### 4.6 Prefect

Investigue:

- Flows e Tasks.
    
- Deployments.
    
- Work Pools e Workers.
    
- Schedules.
    
- Retry.
    
- Concurrency Limits.
    
- Cancelamento.
    
- Persistência.
    
- Observabilidade.
    
- Prefect Server e Prefect Cloud.
    
- Licenciamento e funcionalidades disponíveis nas versões open source e comerciais.
    

### 4.7 Apache Airflow

Investigue:

- DAGs.
    
- Scheduler.
    
- Executor.
    
- Workers.
    
- CeleryExecutor e KubernetesExecutor.
    
- Pools e controle de concorrência.
    
- Retry.
    
- Agendamento.
    
- Interface web.
    
- Cancelamento e controle de execução.
    
- Persistência e escalabilidade.
    

Avalie se Airflow é adequado para gerenciamento de jobs operacionais sob demanda ou se é mais indicado para pipelines de dados e workflows agendados.

### 4.8 Kubernetes Jobs/CronJobs

Pesquise:

- Jobs.
    
- CronJobs.
    
- Concurrency Policy.
    
- BackoffLimit.
    
- ActiveDeadlineSeconds.
    
- TTL.
    
- Parallelism.
    
- Completions.
    
- Suspensão de Jobs.
    
- Cancelamento.
    
- Recuperação após falhas.
    
- Persistência do estado.
    
- Limitações de gerenciamento de filas e prioridades.
    

Avalie se os recursos nativos do Kubernetes seriam suficientes ou se exigiriam a implementação de uma camada adicional.

### 4.9 Argo Workflows

Investigue:

- Workflows.
    
- WorkflowTemplates.
    
- CronWorkflows.
    
- DAGs.
    
- Retry.
    
- Parallelism.
    
- Synchronization.
    
- Mutex e Semaphores.
    
- Cancelamento.
    
- Suspensão.
    
- UI.
    
- Persistência.
    
- Integração com Kubernetes.
    
- Complexidade de operação.
    

Avalie sua adequação ao contexto do CX Expert.

---

## 5. Pesquisa de alternativas adicionais

Não se limite às ferramentas listadas.

Pesquise outras bibliotecas e soluções que possam ser relevantes, especialmente:

- Taskiq.
    
- Procrastinate.
    
- Huey.
    
- APScheduler.
    
- SAQ.
    
- Hatchet.
    
- Restate.
    
- BullMQ, caso exista alguma vantagem arquitetural que justifique sua avaliação, mesmo não sendo uma solução Python nativa.
    
- Outras soluções relevantes identificadas durante a pesquisa.
    

Para cada alternativa adicional, apresente:

1. O que é.
    
2. Qual problema resolve.
    
3. Integração com Python/FastAPI.
    
4. Requisitos de infraestrutura.
    
5. Principais funcionalidades.
    
6. Limitações.
    
7. Por que merece ou não entrar na shortlist.
    

Não é necessário aprofundar todas com a mesma intensidade. Priorize as que tenham potencial real de atender aos requisitos.

---

## 6. Pesquisa específica sobre o ambiente Dell

Essa etapa é extremamente importante.

Investigue a possibilidade de utilizar as ferramentas no ambiente corporativo da Dell.

Consulte, quando houver acesso:

- Dell Digital Cloud (DDC).
    
- Kubernetes on KOB.
    
- Documentação interna disponível.
    
- Confluence.
    
- Catálogos de serviços.
    
- Repositórios internos de imagens Docker aprovadas.
    
- Documentação de infraestrutura.
    
- Catálogos de serviços gerenciados.
    
- Políticas de segurança e deployment.
    

Procure identificar:

1. Quais dessas ferramentas já possuem imagens Docker aprovadas.
    
2. Quais já estão disponíveis como serviços gerenciados no DDC.
    
3. Se existe Redis gerenciado.
    
4. Se existe RabbitMQ gerenciado.
    
5. Se existe PostgreSQL gerenciado.
    
6. Se existe Temporal ou alguma alternativa de orquestração disponibilizada internamente.
    
7. Se é possível instalar essas ferramentas diretamente no KOB.
    
8. Quais permissões ou aprovações seriam necessárias.
    
9. Quais são as restrições de rede, armazenamento e persistência.
    
10. Se existem custos associados à utilização.
    
11. Se há licenças comerciais necessárias.
    
12. Se existem limitações de uso em ambiente corporativo.
    

**Importante:** não invente informações sobre a infraestrutura Dell.

Para cada informação encontrada, identifique:

- Fonte.
    
- Link ou localização do documento.
    
- Data da informação, quando disponível.
    
- Grau de confiabilidade.
    
- Se é uma informação confirmada ou uma hipótese que precisa ser validada com a equipe de infraestrutura.
    

Caso não tenha acesso ao Confluence, DDC ou KOB, deixe isso explícito e apresente uma lista objetiva de perguntas que precisam ser direcionadas aos responsáveis por essas plataformas.

Separe claramente:

- Disponibilidade confirmada na Dell.
    
- Disponibilidade documentada publicamente.
    
- Possibilidade técnica de implantação.
    
- Disponibilidade ainda não confirmada.
    

---

## 7. Métricas para auxiliar a tomada de decisão

Quero uma seção específica sobre métricas quantitativas e qualitativas que permitam comparar as ferramentas.

Não avalie somente funcionalidades. Precisamos de critérios objetivos para justificar a escolha.

Pesquise benchmarks e proponha métricas para os seguintes grupos:

### 7.1 Performance

- Throughput: jobs processados por segundo ou minuto.
    
- Latência de enfileiramento.
    
- Latência entre submissão e início da execução.
    
- Tempo de processamento.
    
- Latência de recuperação após falha.
    
- Overhead introduzido pela ferramenta.
    
- Consumo de CPU e memória.
    

### 7.2 Confiabilidade

- Taxa de jobs perdidos.
    
- Taxa de execução duplicada.
    
- Taxa de sucesso.
    
- Taxa de falhas.
    
- Taxa de retry.
    
- Tempo médio de recuperação.
    
- Capacidade de recuperar jobs após reinicialização de pod.
    
- Comportamento diante de indisponibilidade do broker ou banco.
    

### 7.3 Escalabilidade

- Throughput com 1, 2, 4 e 8 workers.
    
- Ganho de performance com aumento de workers.
    
- Capacidade de processar múltiplas filas.
    
- Comportamento sob aumento de carga.
    
- Limite de concorrência global e por tipo de job.
    

### 7.4 Operação e manutenção

- Complexidade de implantação.
    
- Número de componentes adicionais.
    
- Quantidade de serviços necessários.
    
- Complexidade de configuração.
    
- Facilidade de atualização.
    
- Necessidade de intervenção manual.
    
- Facilidade de troubleshooting.
    
- Maturidade da comunidade.
    
- Qualidade da documentação.
    

### 7.5 Experiência de desenvolvimento

- Facilidade de integração com FastAPI.
    
- Curva de aprendizado.
    
- Complexidade da implementação.
    
- Facilidade de testes.
    
- Facilidade de implementar novas funcionalidades.
    
- Disponibilidade de bibliotecas e SDKs.
    

### 7.6 Custo

- Infraestrutura necessária.
    
- Consumo estimado de recursos.
    
- Licenciamento.
    
- Custos de serviços gerenciados.
    
- Custo operacional de manutenção.
    

Para cada métrica:

- Explique o que ela mede.
    
- Explique por que é importante.
    
- Apresente uma forma de medi-la.
    
- Indique quais ferramentas podem ser avaliadas por ela.
    
- Quando possível, encontre benchmarks publicados e seus resultados.
    
- Diferencie resultados de benchmarks oficiais de estimativas e hipóteses.
    

Proponha também um cenário de benchmark controlado para comparar as principais alternativas utilizando workloads semelhantes.

---

## 8. Análise de confiabilidade e cenários de falha

Crie uma análise específica dos seguintes cenários:

1. O pod do worker morre durante a execução.
    
2. O pod da API é reiniciado.
    
3. O broker fica indisponível temporariamente.
    
4. O banco de persistência fica indisponível.
    
5. O worker recebe um job e morre antes de iniciar o processamento.
    
6. O worker morre após executar a análise, mas antes de confirmar a conclusão.
    
7. Dois workers tentam executar o mesmo job.
    
8. Um usuário cancela um job que está em execução.
    
9. Uma análise automática agendada é disparada enquanto a anterior ainda está executando.
    
10. O sistema possui múltiplas réplicas da API e dos workers.
    
11. Ocorre uma atualização ou rollout dos deployments no Kubernetes.
    
12. Um job ultrapassa seu timeout.
    

Monte uma tabela indicando o comportamento esperado de cada ferramenta, os mecanismos utilizados e as possíveis limitações.

Destaque a diferença entre:

- Garantia de entrega da mensagem.
    
- Garantia de execução da tarefa.
    
- Garantia de efeito único no sistema de negócio.
    

Explique por que idempotência continua sendo importante mesmo utilizando ferramentas com mecanismos de persistência e recuperação.

---

## 9. Matriz comparativa obrigatória

Construa uma tabela comparando todas as alternativas relevantes pelos seguintes critérios:

|Critério|Celery + RabbitMQ|Celery + Redis|Dramatiq|RQ|Temporal|Prefect|Airflow|Kubernetes Jobs/CronJobs|Argo Workflows|
|---|---|---|---|---|---|---|---|---|---|
|Integração Python||||||||||
|Integração FastAPI||||||||||
|Persistência de jobs||||||||||
|Prioridade||||||||||
|Concorrência global||||||||||
|Concorrência por tipo||||||||||
|Agendamento cron||||||||||
|Execução sob demanda||||||||||
|Retry/backoff||||||||||
|Timeout||||||||||
|Pause/resume||||||||||
|Cancelamento em execução||||||||||
|Exclusão de jobs||||||||||
|Consulta de status||||||||||
|Progresso customizado||||||||||
|Recuperação após falhas||||||||||
|Escalabilidade horizontal||||||||||
|UI/Dashboard||||||||||
|Prometheus/Grafana||||||||||
|Logs e tracing||||||||||
|Compatibilidade Kubernetes||||||||||
|Dependências externas||||||||||
|Complexidade operacional||||||||||
|Licenciamento||||||||||

Use as seguintes classificações:

- Nativo: funcionalidade oferecida diretamente.
    
- Configurável: exige configuração ou componente adicional.
    
- Implementação adicional: exige desenvolvimento próprio.
    
- Parcial: atende apenas parte do requisito.
    
- Não suportado: não oferece suporte adequado.
    

Inclua observações para explicar as classificações. Não use apenas checkmarks sem justificativa.

---

## 10. Licenciamento, maturidade e ecossistema

Para cada solução, investigue:

- Licença atual.
    
- Possíveis restrições comerciais.
    
- Diferenças entre versões open source e enterprise/cloud.
    
- Atividade do repositório GitHub.
    
- Frequência de releases.
    
- Quantidade e qualidade de contribuidores.
    
- Comunidade.
    
- Documentação.
    
- Maturidade para produção.
    
- Histórico de mudanças relevantes de licenciamento.
    

Utilize fontes oficiais sempre que possível.

Não assuma que uma ferramenta é gratuita em todos os cenários apenas por possuir uma versão open source.

---

## 11. Shortlist e recomendação arquitetural

Após a pesquisa, selecione as 3 a 5 soluções mais promissoras para o CX Expert.

Para cada uma, explique:

- Por que foi selecionada.
    
- Quais requisitos atende bem.
    
- Quais requisitos exigiriam implementação adicional.
    
- Principais riscos.
    
- Componentes de infraestrutura necessários.
    
- Complexidade de adoção.
    
- Vantagens e desvantagens.
    
- Adequação ao ambiente Dell.
    

Depois, apresente uma recomendação técnica fundamentada.

Não escolha automaticamente a ferramenta mais completa. Considere o equilíbrio entre:

1. Atendimento aos requisitos.
    
2. Confiabilidade.
    
3. Complexidade operacional.
    
4. Compatibilidade com a Dell.
    
5. Custo.
    
6. Facilidade de migração.
    
7. Manutenibilidade.
    

Se nenhuma alternativa atender a todos os requisitos nativamente, indique qual combinação de componentes seria necessária.

Apresente também uma arquitetura de referência para a solução recomendada, mostrando:

- FastAPI.
    
- Broker ou serviço de persistência.
    
- Scheduler.
    
- Workers.
    
- Banco de dados.
    
- Interface de consulta de status.
    
- Observabilidade.
    
- Integração com o frontend.
    

Inclua um diagrama Mermaid da arquitetura proposta.

---

## 12. Plano de migração do CX Expert

Considere que já existe uma implementação funcional de gerenciamento de jobs dentro do backend.

Proponha um plano incremental de migração:

1. Identificação e documentação do gerenciamento atual.
    
2. Definição do modelo de dados dos jobs.
    
3. Escolha e implantação da infraestrutura.
    
4. Implementação da integração com FastAPI.
    
5. Migração do processamento para workers externos.
    
6. Migração dos agendamentos.
    
7. Implementação de status e progresso.
    
8. Implementação de retry, timeout e cancelamento.
    
9. Testes de falha e recuperação.
    
10. Desativação do gerenciamento antigo.
    

Considere a necessidade de evitar perda de jobs durante a transição.

Identifique também quais funcionalidades atuais provavelmente precisarão ser reimplementadas e quais poderão ser delegadas diretamente à ferramenta.

---

## 13. Avaliação de complexidade utilizando Devin

O entregável também será utilizado para orientar uma avaliação prática com Devin.

Prepare uma seção específica contendo:

- Quais aspectos do código atual precisam ser investigados.
    
- Quais componentes provavelmente precisarão ser alterados.
    
- Quais integrações novas precisarão ser implementadas.
    
- Quais funcionalidades podem ser removidas do backend atual.
    
- Quais funcionalidades precisam ser preservadas.
    
- Quais riscos podem tornar a migração complexa.
    

Proponha uma metodologia para comparar a complexidade de migração das 3 principais soluções.

Utilize critérios como:

|Critério|Descrição|
|---|---|
|Arquivos afetados|Quantidade e relevância dos arquivos que precisam mudar|
|Componentes alterados|Serviços, routers, models, repositories e configurações|
|Código removido|Código de gerenciamento que deixará de existir|
|Código novo|Integrações, workers, scheduler e monitoramento|
|Mudanças de infraestrutura|Novos deployments, serviços e configurações|
|Alterações no banco|Novas tabelas ou mudanças de schema|
|Testes|Testes unitários, integração e resiliência|
|Risco de regressão|Possibilidade de afetar o comportamento atual|
|Complexidade operacional|Esforço de implantação e manutenção|

Crie uma escala de complexidade de 1 a 5 e explique como calcular a pontuação.

Não invente estimativas de arquivos ou horas sem analisar o repositório. Se não tiver acesso ao código do CX Expert, produza um roteiro de investigação para o Devin.

Ao final, escreva um prompt separado que possa ser fornecido diretamente ao Devin para analisar o repositório do CX Expert e avaliar a complexidade de migração para as 3 soluções mais promissoras identificadas na pesquisa.

---

## 14. Fontes e referências

A pesquisa deve ser baseada em fontes verificáveis.

Priorize:

1. Documentação oficial.
    
2. Repositórios oficiais do GitHub.
    
3. Documentação de arquitetura.
    
4. Artigos técnicos de engenharia.
    
5. Benchmarks independentes.
    
6. Estudos de caso de empresas.
    
7. Discussões técnicas de comunidades, como Reddit e Stack Overflow, quando agregarem experiências práticas.
    

Para cada afirmação técnica importante, inclua uma referência com link.

Procure especialmente artigos que abordem:

- Distributed task queues.
    
- Durable execution.
    
- Reliable background jobs.
    
- Exactly-once vs at-least-once processing.
    
- Task orchestration.
    
- Job scheduling in Kubernetes.
    
- Celery vs Temporal.
    
- Celery vs Dramatiq.
    
- Temporal vs Prefect.
    
- Distributed workers and fault tolerance.
    
- Idempotent task execution.
    

Não invente benchmarks, resultados ou informações de disponibilidade na Dell.

Registre a data de acesso e, quando possível, a data de publicação ou atualização das fontes.

---

## 15. Entregável: documento Markdown

Gere um arquivo chamado:

`ANALISE_GERENCIAMENTO_JOBS_CX_EXPERT.md`

O documento deve conter:

1. Resumo executivo.
    
2. Contextualização do problema.
    
3. Requisitos técnicos.
    
4. Conceitos fundamentais.
    
5. Análise individual de cada ferramenta.
    
6. Alternativas adicionais.
    
7. Disponibilidade no ambiente Dell.
    
8. Matriz comparativa completa.
    
9. Métricas de avaliação.
    
10. Proposta de benchmark.
    
11. Análise de cenários de falha.
    
12. Licenciamento e maturidade.
    
13. Shortlist.
    
14. Recomendação arquitetural.
    
15. Diagrama Mermaid.
    
16. Plano de migração.
    
17. Avaliação de complexidade com Devin.
    
18. Prompt pronto para o Devin.
    
19. Dúvidas pendentes para a equipe Dell.
    
20. Referências bibliográficas e links.
    

### Orientações de escrita

- Escreva em português brasileiro.
    
- Utilize linguagem técnica, clara e objetiva.
    
- Explique os conceitos necessários para que alguém que ainda não conhece todas as ferramentas consiga compreender a análise.
    
- Utilize tabelas sempre que facilitarem a comparação.
    
- Utilize diagramas Mermaid quando ajudarem a explicar arquiteturas ou fluxos.
    
- Inclua links clicáveis para documentação, artigos e repositórios.
    
- Separe fatos confirmados de hipóteses.
    
- Destaque as limitações e os trade-offs.
    
- Evite recomendações baseadas apenas em popularidade.
    
- Não omita informações negativas sobre ferramentas.
    
- Não invente informações internas da Dell.
    
- Dê preferência a informações atualizadas em novembro de 2026.
    

**Importante:** não encerre a atividade apenas apresentando um resumo na conversa. O principal entregável é o arquivo `.md`, completo e bem estruturado, que deverá ser criado no diretório de trabalho atual.

Ao terminar, apresente:

1. O caminho do arquivo gerado.
    
2. Um resumo das principais descobertas.
    
3. As 3 soluções que mais merecem investigação.
    
4. As principais informações que ainda dependem de confirmação interna na Dell.
    
5. As limitações encontradas durante a pesquisa.

# 16. Execução obrigatória utilizando Multiagentes

A atividade deverá ser executada utilizando uma arquitetura de **Multi-Agent Research**, com agentes especializados trabalhando em paralelo e um agente coordenador responsável por consolidar os resultados.

Não concentre toda a pesquisa em um único agente.

O objetivo é dividir a investigação por especialidade, permitindo pesquisas mais profundas, validação cruzada das informações e redução de vieses na recomendação final.

## 16.1. Agente coordenador — Research Lead / Software Architect

Responsabilidades:

- Coordenar todos os agentes.
    
- Distribuir as atividades de pesquisa.
    
- Definir os critérios de avaliação comuns.
    
- Garantir que todos utilizem os mesmos conceitos e classificações.
    
- Identificar sobreposições e contradições entre as pesquisas.
    
- Solicitar aprofundamento quando houver informações insuficientes.
    
- Consolidar as descobertas.
    
- Comparar as recomendações dos agentes.
    
- Elaborar a recomendação arquitetural final.
    
- Garantir a qualidade e a consistência dos documentos no Obsidian.
    

O coordenador não deve aceitar conclusões sem referências verificáveis.

## 16.2. Agente 1 — Task Queues Specialist

Foco: ferramentas de processamento assíncrono e gerenciamento de filas.

Investigar profundamente:

- Celery + RabbitMQ.
    
- Celery + Redis.
    
- Dramatiq.
    
- RQ.
    
- Taskiq.
    
- Procrastinate.
    
- Huey.
    
- APScheduler.
    
- SAQ.
    

Responsabilidades:

- Comparar arquitetura e funcionamento.
    
- Investigar prioridades e concorrência.
    
- Analisar retry, timeout e backoff.
    
- Investigar pause, resume e cancelamento.
    
- Analisar persistência e recuperação de jobs.
    
- Comparar integração com FastAPI.
    
- Identificar limitações de cada biblioteca.
    
- Investigar dashboards e observabilidade.
    

Entregável: documento comparativo das bibliotecas de filas e processamento assíncrono.

## 16.3. Agente 2 — Workflow Orchestration Specialist

Foco: orquestração de workflows e execução durável.

Investigar:

- Temporal.
    
- Prefect.
    
- Apache Airflow.
    
- Argo Workflows.
    
- Hatchet.
    
- Restate.
    

Responsabilidades:

- Explicar o modelo de execução de cada ferramenta.
    
- Investigar Durable Execution.
    
- Comparar workflows e tarefas tradicionais.
    
- Avaliar persistência de estado.
    
- Analisar recuperação após falhas.
    
- Investigar agendamento e execução sob demanda.
    
- Analisar controle de concorrência.
    
- Investigar cancelamento e pausa.
    
- Comparar UI, logs e métricas.
    
- Avaliar complexidade operacional.
    

Entregável: análise comparativa das soluções de orquestração.

## 16.4. Agente 3 — Kubernetes & Dell Infrastructure Specialist

Foco: viabilidade de implantação no ambiente corporativo.

Investigar:

- Kubernetes Jobs e CronJobs.
    
- KOB.
    
- Dell Digital Cloud (DDC).
    
- Imagens Docker aprovadas.
    
- Serviços gerenciados.
    
- Redis, RabbitMQ e PostgreSQL.
    
- Armazenamento persistente.
    
- Políticas de deployment.
    
- Segurança e permissões.
    
- Custos de infraestrutura.
    
- Licenciamento.
    

Consultar documentação interna disponível, Confluence e Digital Cloud Dell, quando houver acesso.

Responsabilidades:

- Identificar soluções já disponíveis na Dell.
    
- Identificar serviços que podem ser utilizados.
    
- Verificar imagens aprovadas.
    
- Identificar limitações do KOB.
    
- Avaliar necessidade de infraestrutura adicional.
    
- Documentar custos e licenças.
    
- Identificar dependências de aprovação da equipe de infraestrutura.
    

**Regra importante:** não inventar informações sobre o ambiente Dell. Classificar cada descoberta como confirmada, documentada publicamente, hipótese técnica ou pendente de validação interna.

Entregável: relatório de viabilidade de infraestrutura e disponibilidade no ambiente Dell.

## 16.5. Agente 4 — Reliability & Performance Engineer

Foco: confiabilidade, desempenho e métricas quantitativas.

Responsabilidades:

- Pesquisar benchmarks publicados.
    
- Comparar throughput.
    
- Avaliar latência de submissão e execução.
    
- Analisar escalabilidade horizontal.
    
- Avaliar consumo de CPU e memória.
    
- Investigar garantias de entrega e execução.
    
- Analisar idempotência.
    
- Investigar recuperação após falhas.
    
- Avaliar mecanismos de retry e backoff.
    
- Construir cenários de testes de resiliência.
    
- Propor métricas para a tomada de decisão.
    

Deve investigar especialmente os cenários de falha descritos anteriormente.

Entregável: relatório de confiabilidade, performance, métricas e proposta de benchmark.

## 16.6. Agente 5 — Architecture & Decision Analyst

Foco: análise comparativa e tomada de decisão.

Esse agente deverá receber os resultados dos demais agentes e realizar uma avaliação independente.

Responsabilidades:

- Consolidar os requisitos.
    
- Construir uma matriz de aderência.
    
- Identificar os principais trade-offs.
    
- Comparar complexidade operacional.
    
- Avaliar custo e licenciamento.
    
- Comparar as soluções quanto à adequação ao CX Expert.
    
- Identificar as 3 a 5 melhores alternativas.
    
- Construir uma matriz de decisão ponderada.
    
- Elaborar uma recomendação técnica fundamentada.
    

Não deve escolher uma ferramenta apenas por ser mais completa ou popular.

A recomendação deverá considerar principalmente a viabilidade de utilização na Dell.

Entregável: matriz de decisão, shortlist e recomendação arquitetural.

## 16.7. Agente 6 — Technical Writer & Knowledge Manager

Foco: documentação e organização do conhecimento.

Responsabilidades:

- Receber os documentos produzidos pelos demais agentes.
    
- Padronizar a estrutura das notas.
    
- Organizar os materiais no Obsidian.
    
- Criar links internos entre as notas.
    
- Criar índice principal.
    
- Organizar referências bibliográficas.
    
- Identificar informações duplicadas.
    
- Preservar as fontes originais.
    
- Produzir o documento consolidado.
    
- Garantir que todas as conclusões estejam relacionadas às evidências.
    

O agente não deve remover informações relevantes apenas para reduzir o tamanho dos documentos.

---

# 17. Coordenação e colaboração entre agentes

Os agentes deverão trabalhar em paralelo sempre que suas atividades forem independentes.

O Research Lead deverá:

1. Criar a estrutura inicial do projeto.
    
2. Distribuir as tarefas.
    
3. Definir um padrão de documentação.
    
4. Permitir que os agentes realizem pesquisas independentes.
    
5. Consolidar os resultados individuais.
    
6. Identificar contradições.
    
7. Solicitar validação cruzada.
    
8. Consolidar a recomendação final.
    

### Validação cruzada obrigatória

Algumas conclusões deverão ser revisadas por mais de um agente.

Exemplos:

- O Task Queues Specialist deve validar as funcionalidades atribuídas ao Celery pelo Architecture Analyst.
    
- O Reliability Engineer deve revisar as garantias de persistência e recuperação descritas pelos especialistas.
    
- O Kubernetes Specialist deve validar a viabilidade de implantação das soluções selecionadas.
    
- O Architecture Analyst deve verificar se a shortlist realmente atende aos requisitos prioritários.
    

Se houver divergências, documente:

- Qual é a divergência.
    
- Quais agentes chegaram a cada conclusão.
    
- Quais evidências sustentam cada posição.
    
- Qual conclusão foi adotada e por quê.
    

Não esconda divergências técnicas relevantes.

---

# 18. Organização obrigatória utilizando Obsidian

Utilize o **Obsidian como ambiente central de organização da pesquisa e documentação**.

Não quero apenas arquivos Markdown soltos em uma pasta.

A pesquisa deverá ser organizada como um Vault do Obsidian, aproveitando:

- Notas Markdown.
    
- Links internos `[[Nome da Nota]]`.
    
- Backlinks.
    
- Tags.
    
- Frontmatter YAML.
    
- Índices (MOCs — Maps of Content).
    
- Referências cruzadas.
    
- Diagramas Mermaid.
    
- Tabelas comparativas.
    

O objetivo é criar uma base de conhecimento que permita estudar cada tecnologia individualmente e entender como as descobertas se relacionam com a decisão arquitetural do CX Expert.

## 18.1. Estrutura do Vault

Crie a seguinte estrutura de diretórios:

```
CX-Expert-Job-Management/
│
├── 00-Home/
│   ├── Home.md
│   ├── Research-Overview.md
│   └── Glossary.md
│
├── 01-Contexto/
│   ├── Problema-Atual.md
│   ├── Requisitos-Funcionais.md
│   ├── Requisitos-Nao-Funcionais.md
│   └── Arquitetura-Atual-CX-Expert.md
│
├── 02-Task-Queues/
│   ├── Celery.md
│   ├── Celery-RabbitMQ.md
│   ├── Celery-Redis.md
│   ├── Dramatiq.md
│   ├── RQ.md
│   ├── Taskiq.md
│   ├── Procrastinate.md
│   ├── Huey.md
│   └── Comparativo-Task-Queues.md
│
├── 03-Workflow-Orchestration/
│   ├── Temporal.md
│   ├── Prefect.md
│   ├── Airflow.md
│   ├── Argo-Workflows.md
│   ├── Kubernetes-Jobs.md
│   ├── Hatchet.md
│   ├── Restate.md
│   └── Comparativo-Orchestrators.md
│
├── 04-Infraestrutura-Dell/
│   ├── KOB.md
│   ├── DDC.md
│   ├── Imagens-Aprovadas.md
│   ├── Servicos-Gerenciados.md
│   ├── Licencas-e-Custos.md
│   └── Pendencias-Infraestrutura.md
│
├── 05-Reliability-Performance/
│   ├── Garantias-de-Execucao.md
│   ├── Idempotencia.md
│   ├── Retry-e-Backoff.md
│   ├── Recuperacao-de-Falhas.md
│   ├── Metricas.md
│   ├── Benchmarks.md
│   ├── Cenarios-de-Falha.md
│   └── Plano-de-Benchmark.md
│
├── 06-Decision/
│   ├── Matriz-Comparativa.md
│   ├── Criterios-de-Decisao.md
│   ├── Matriz-Ponderada.md
│   ├── Shortlist.md
│   ├── Recomendacao-Arquitetural.md
│   └── Arquitetura-Proposta.md
│
├── 07-Migracao/
│   ├── Plano-de-Migracao.md
│   ├── Impactos-no-Backend.md
│   ├── Riscos.md
│   └── Avaliacao-Devin.md
│
├── 08-Referencias/
│   ├── Bibliografia.md
│   ├── Documentacoes-Oficiais.md
│   ├── Artigos-Tecnicos.md
│   └── Repositorios-GitHub.md
│
└── 09-Entregaveis/
    ├── ANALISE_GERENCIAMENTO_JOBS_CX_EXPERT.md
    └── PROMPT_DEVIN.md
```

## 18.2. Padrão das notas

Todas as notas deverão possuir um frontmatter YAML consistente.

Exemplo:

```
---
title: Temporal
type: technology
category: workflow-orchestration
status: researched
research_date: 2026-11-17
tags:
  - cx-expert
  - job-management
  - orchestration
  - durable-execution
sources:
  - https://docs.temporal.io/
---
```

Utilize tipos apropriados para cada nota:

- `technology`
    
- `comparison`
    
- `metric`
    
- `architecture`
    
- `research`
    
- `decision`
    
- `reference`
    
- `pending-validation`
    

## 18.3. Links internos

As notas deverão estar interligadas.

Exemplo:

Na nota `Temporal.md`, referencie:

- [[Comparativo-Orchestrators]]
    
- [[Garantias-de-Execucao]]
    
- [[Recuperacao-de-Falhas]]
    
- [[Metricas]]
    
- [[Matriz-Comparativa]]
    
- [[Recomendacao-Arquitetural]]
    

Na nota `Celery.md`, referencie:

- [[Celery-RabbitMQ]]
    
- [[Celery-Redis]]
    
- [[Retry-e-Backoff]]
    
- [[Idempotencia]]
    
- [[Comparativo-Task-Queues]]
    

Evite notas isoladas. O conhecimento deve ser navegável.

## 18.4. Home e MOCs

O arquivo `00-Home/Home.md` será o ponto de entrada do Vault.

Deverá apresentar:

- Objetivo da pesquisa.
    
- Contexto do CX Expert.
    
- Status da investigação.
    
- Agentes envolvidos.
    
- Links para as principais notas.
    
- Principais tecnologias investigadas.
    
- Shortlist atual.
    
- Pendências.
    
- Próximos passos.
    

Crie também um mapa de conhecimento com links para todas as áreas.

## 18.5. Referências e rastreabilidade

Toda informação técnica importante deverá possuir uma referência.

Adote um padrão para cada fonte:

- Título.
    
- Autor ou organização.
    
- Data de publicação ou atualização.
    
- Data de acesso.
    
- URL.
    
- Tipo de fonte.
    
- Afirmações sustentadas pela fonte.
    

As referências deverão estar próximas das informações que sustentam.

Diferencie claramente:

- Informação oficial.
    
- Benchmark independente.
    
- Experiência de comunidade.
    
- Inferência técnica.
    
- Hipótese.
    
- Informação interna não confirmada.
    

Não crie links ou referências fictícias.

---

# 19. Documento consolidado

Além das notas individuais, gere obrigatoriamente:

`09-Entregaveis/ANALISE_GERENCIAMENTO_JOBS_CX_EXPERT.md`

Esse será o documento principal para leitura, compartilhamento e apresentação da pesquisa.

Ele deverá consolidar os resultados dos agentes, sem exigir que o leitor navegue pelo Vault inteiro.

Inclua links relativos para as notas complementares sempre que necessário.

Gere também:

`09-Entregaveis/PROMPT_DEVIN.md`

Com o prompt pronto para analisar o repositório real do CX Expert e avaliar a complexidade de migração das três melhores alternativas.

---

# 20. Controle de qualidade e conclusão

Antes de encerrar:

- Verifique se todos os agentes concluíram suas atividades.
    
- Verifique se as fontes existem e são acessíveis.
    
- Confira se os links internos do Obsidian apontam para notas existentes.
    
- Confira se os arquivos Markdown estão organizados.
    
- Verifique se não existem conclusões contraditórias sem explicação.
    
- Confira se a matriz comparativa está completa.
    
- Verifique se a recomendação considera as limitações da Dell.
    
- Confira se as métricas propostas podem realmente ser medidas.
    
- Verifique se o prompt do Devin está pronto para uso.
    

Não declare uma pesquisa concluída se alguma atividade importante estiver pendente.

Se não houver acesso ao ambiente interno Dell ou ao repositório CX Expert, registre explicitamente as limitações.

**Resultado esperado:** um Vault Obsidian completo, organizado e navegável, contendo a pesquisa individual dos agentes, referências, comparações, análises técnicas, métricas e uma recomendação arquitetural consolidada.

O Vault deverá ser utilizável posteriormente como material de estudo e como documentação de referência para futuras decisões sobre o gerenciamento de jobs do CX Expert.