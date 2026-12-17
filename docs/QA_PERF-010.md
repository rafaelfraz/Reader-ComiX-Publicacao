# PERF-010 — Abertura do leitor e primeiro uso

Base PERF-009 74352ccdbafae13fc03bf729cd730a81ba7ade08. Validação no Windows pendente.

Extraia o código em uma pasta nova e execute TESTAR_211_WINDOWS.bat com Python 3.12 x64 e internet para instalar dependências. Os ensaios usam uma biblioteca temporária. O resultado de inicialização fica em %LOCALAPPDATA%\ReaderComix-211-Lab\start010.txt. O tempo de instalação e dos testes anteriores à abertura da janela fica fora da medição.

- [ ] Abra o leitor e uma HQ CBZ. Avance, volte e feche sem usar PDF ou tradução. Repita com CBR.
- [ ] Em um PDF com texto, pressione Ctrl+F, busque uma palavra, use F3 e feche a busca. Repita em outro PDF e confira se as ocorrências pertencem ao documento atual.
- [ ] Use Ctrl+Alt+T. O painel deve aparecer uma única vez. Feche e reabra em outro PDF. Verifique se as anotações correspondem ao título e à página.
- [ ] Abra e cancele o OCR. Se tiver Tesseract instalado, reconheça uma página de teste e reabra o PDF para verificar o texto.
- [ ] Teste o modo de texto adaptável de um PDF e abra um EPUB. Verifique sumário, busca e navegação.
- [ ] Abra e feche o painel do Drive. Feche o leitor e confira se o processo termina.

O benchmark abre diálogos sem executar reconhecimento, tradução ou autenticação. O ensaio Linux usa Qt offscreen. Os dois testes de leitura remota da suíte usam amostras sintéticas. Ainda falta medir o pacote Portable e o instalador em Windows.
