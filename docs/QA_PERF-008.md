# PERF-008 — SQLite e biblioteca lateral

Base PERF-007 e015ccd589365a6d46b784722f35b9bc27fe2ec3. Aguardando QA no Windows.

Extraia em pasta nova e execute TESTAR_211_WINDOWS.bat com Python 3.12 x64 e internet. O teste cria 10 mil registros em banco temporário e grava %LOCALAPPDATA%\ReaderComix-211-Lab\sql008.txt. A janela de laboratório usa um banco separado. Use uma pasta de cópias para os testes manuais.

- [ ] Em Exibir, abra a Biblioteca lateral. Com mais de 200 títulos cadastrados, role além dos títulos 100 e 200. Verifique ordem, duplicatas e itens ausentes.
- [ ] Pesquise um título do final da lista e uma coleção com acentos. Alterne maiúsculas e minúsculas. Limpe a busca.
- [ ] Selecione um livro depois da posição 100, altere a coleção e confira a seleção.
- [ ] Abra uma HQ, avance, salve um marcador e feche. Ao reabrir no laboratório, verifique página e marcador. Confira também uma anotação em PDF.
- [ ] Alterne entre pastas de nomes semelhantes, como HQ e HQ2. Verifique capas, subpastas e progresso.

O ensaio de lote usa a API de armazenamento diretamente. A interface continua cadastrando individualmente os títulos conforme as capas são processadas. WAL foi testado apenas em uma cópia. Nenhum índice novo ou mudança no esquema foi necessário. Testes locais em Linux com Qt offscreen, incluindo dois testes remotos com amostras sintéticas de PDF e CBZ.
