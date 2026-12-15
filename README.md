# Reader.ComiX 2.0.0-rc2 · Estante

Versão de teste para Windows x64 com biblioteca em grade, prévia à direita, leitor centralizado e controles inferiores.

## Windows x64 sem instalar Python

Abra a [versão RC2](https://github.com/rafaelfraz/Reader-ComiX-Publicacao/releases/tag/v2.0.0-rc2-build2). Escolha o Setup.exe ou extraia todo o Portable.zip e abra ReaderComiX.exe. Feche o leitor anterior e faça backup de `%LOCALAPPDATA%\CMX` antes de testar.

## Executar pelo código-fonte

1. Instale o [Python 3.12 x64](https://www.python.org/downloads/release/python-31210/) com o inicializador py.
2. [Baixe o ZIP da branch Estante](https://github.com/rafaelfraz/Reader-ComiX-Publicacao/archive/refs/heads/design-estante-2.0.0-rc2.zip) e use **Extrair tudo** em uma pasta nova.
3. Feche o leitor antigo. Se já tiver uma biblioteca, faça uma cópia de segurança de `%LOCALAPPDATA%\CMX`. As versões podem compartilhar dados e preferências.
4. Na pasta que contém main.py, execute **INSTALAR_WINDOWS.bat**. A primeira instalação usa a internet para baixar as dependências em .venv.
5. Execute **INICIAR_READER.bat** sempre que quiser abrir o leitor. Para testar sem seus livros, abra um arquivo da pasta samples pelo menu Arquivo.

O ZIP contém o código-fonte. Para investigar falhas de inicialização, use DIAGNOSTICO_WINDOWS.bat.

## Recursos e desenvolvimento

A leitura local aceita PDF, EPUB, CBZ e CBR. A execução pelo código pode exigir 7-Zip para RAR e Tesseract com dados de idioma para OCR. Google Drive exige OAuth próprio. Tradução local requer Ollama e um modelo configurado.

O código está em reader_comix. Os testes usam samples, tools e o arquivo de referências em tests. Após a instalação, rode `.venv\Scripts\python.exe -m unittest discover -s tests -q`.

Para gerar o instalador x64, instale Python 3.12, uv, 7-Zip e NSIS 3 e execute GERAR_INSTALADOR_WINDOWS.bat. Consulte [os avisos de distribuição](packaging/AVISOS_DISTRIBUICAO.md).

A [base original](https://github.com/rafaelfraz/Reader-ComiX-Publicacao/tree/f478e6e558a2e440bb6b118a3dff4f7b04e4b646) mantém o histórico técnico e os relatórios de etapas anteriores.
