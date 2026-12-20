# PERF-007 — Varredura da biblioteca em segundo plano

PERF-006 aprovada pelo usuário. Base f034794fc4c6601f657a3386b2b6d12afbaf4122. PERF-007 em validação no Windows.

Extraia a revisão em uma pasta nova. Execute TESTAR_211_WINDOWS.bat com Python 3.12 x64 e internet. O teste gera 3.000 entradas temporárias e salva os resultados em %LOCALAPPDATA%\ReaderComix-211-Lab\scan007.txt.

- [ ] Abra uma biblioteca grande no HD e mova a janela enquanto a estante carrega. Confira se a interface responde e se a contagem final está correta.
- [ ] Atualize a pasta A e selecione imediatamente outra pasta B. Aguarde 15 segundos. Somente os livros de B devem aparecer.
- [ ] Atualize uma pasta com subpastas e use a busca. Confira a ordem de 2.cbz e 10.cbz e a prioridade das capas visíveis.
- [ ] Abra uma HQ durante a atualização da mesma pasta, avance páginas e retorne à estante. Verifique progresso, seleção e miniaturas.
- [ ] Feche durante a varredura. Confira o encerramento do processo e reabra a biblioteca. Repita no SSD.

Registre disco, quantidade de títulos, etapas e tempo aproximado de qualquer pausa. O cancelamento é cooperativo. Uma chamada ao sistema de arquivos já iniciada pode demorar a retornar. A cópia de arquivos na importação e a geração de capas PDF/EPUB continuam síncronas. A medição cobre a varredura e leituras de bytes de CBZ intercaladas, sem renderização completa.

Os 62 testes selecionados passaram no Linux com Qt offscreen. Para dois testes de leitura remota, foram usados PDF e CBZ sintéticos de seis páginas porque as amostras originais estavam ausentes da cópia local.
