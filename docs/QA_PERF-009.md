# PERF-009 — Indexação incremental

PERF-008 aprovada pelo usuário. Base 1fe5763efa959363df1eccbdab6a1d76eabdac3f. PERF-009 em validação.

Extraia o ZIP em uma pasta nova e execute TESTAR_211_WINDOWS.bat com Python 3.12 x64 e internet. O ensaio cria 10 mil arquivos temporários vazios, sem decodificar capas. Consulte %LOCALAPPDATA%\ReaderComix-211-Lab\scan009.txt. Use cópias de quadrinhos para o QA manual.

- [ ] Selecione uma pasta no HD com subpastas e títulos numerados. Compare a primeira abertura e duas atualizações sem mudanças. Confira a ordem de 2 e 10.
- [ ] Adicione uma cópia, remova outra e renomeie uma terceira no Explorador. Atualize e confira nomes e contagem. A renomeação externa é detectada como saída e entrada. Use a função do leitor para mover livros com histórico.
- [ ] Substitua um CBZ por outro com capa e tamanho diferentes, mantendo o nome. Atualize e aguarde a nova miniatura.
- [ ] Salve progresso e marcador em um título. Feche o leitor, renomeie temporariamente a pasta de teste, reabra e confira o aviso de indisponibilidade. Restaure o nome e atualize. Confira o progresso e o marcador.
- [ ] Troque de pasta durante a atualização e feche o leitor durante outra varredura. Reabra e repita no SSD.

O leitor continua conferindo os metadados dos arquivos a cada varredura. O índice auxiliar .scan.sqlite3 registra caminho e uma assinatura formada por mtime_ns e tamanho. Alterações que preservem ambos podem exigir nova geração de capa. A ordem é reutilizada em memória quando os caminhos permanecem iguais. O índice não substitui o banco pessoal. Falhas de acesso impedem a reconciliação da varredura incompleta.
