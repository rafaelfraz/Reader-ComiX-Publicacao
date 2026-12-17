# Reader Comix 2.1.1 — QA de CBZ e CBR

PERF-005 aprovada pelo usuário. PERF-006 em validação. Base 21a0e4bf750de007bac26b46f014b3c0aa05a721.

Extraia o ZIP em outra pasta. Com Python 3.12 x64 e internet, execute TESTAR_211_WINDOWS.bat. O laboratório cria um CBZ de cerca de 57 MB e grava archive006.json e rar006.txt em %LOCALAPPDATA%\ReaderComix-211-Lab. Os testes sintéticos medem acesso aos dados das imagens. A medição do CBR sem compressão não exercita o 7-Zip.

- [ ] Abra o CBZ gerado. Avance 30 páginas e confira a numeração e a ordem.
- [ ] Alterne entre 10, 11 e 12 dez vezes. Salte para 250 e volte. Confira a imagem e o contador, inclusive em página dupla.
- [ ] Repita em CBR comprimido comum e sólido com 7-Zip disponível. Registre separadamente o tempo até aparecer a primeira página e o tempo para voltar.
- [ ] Feche durante a navegação, reabra e confira o progresso. Depois de fechar, renomeie uma cópia para verificar se o arquivo foi liberado.
- [ ] Se usar o Drive, abra um CBZ online e avance antes de terminar o carregamento. A primeira página deve aparecer sem erro e a navegação deve continuar.
- [ ] Teste uma cópia inválida e outra protegida por senha. Espere uma mensagem clara e confirme que outra HQ abre normalmente.

Registre formato, SSD ou HD, página, resultado e mensagem de erro. O comparativo Linux em benchmarks/results/PERF-006 não mede renderização, tamanho do pacote Windows ou tráfego real do Drive. A leitura sequencial teve aumento de 3,1% na mediana total e 20,5% no p95 de sete rodadas. Repetir no Windows antes de aprovar.
