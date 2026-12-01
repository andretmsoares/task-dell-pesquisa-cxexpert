# Scripts da rodada 2

Somente leitura sobre o repositorio analisado. Nenhum toca banco, rede ou testes.

- verify_cites.py <doc.md> <repo> <commit_antigo> <commit_novo>: reverifica citacoes arquivo:linha com git show.
- static_cov2.py <raiz_extraida> <arquivos de F...>: faixa ESTATICA (piso/teto) de cobertura; nao executa nada.
- sem_order2.py: reproduz o laco de espera de AnalysisJobRunner.run (jobs.py:362-369) so com a stdlib.
- cancel_demo.py: importa app.services.jobs de uma copia extraida com git archive (variavel GDA_SRC) e substitui repo/session_scope por falsos em memoria; mostra o cancel entre instancias.
