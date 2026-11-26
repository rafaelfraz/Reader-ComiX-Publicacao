# Reader.ComiX 2.0.0-rc1

Leitor de quadrinhos e livros para Windows x64. Na página Releases, abra a versão **2.0.0-rc1** e baixe **ReaderComiX-2.0.0-rc1-Windows-x64-Setup.exe**. Execute o instalador e abra **Reader.ComiX 2 RC1** no menu Iniciar. A instalação é por usuário e funciona offline.

PDF, EPUB, CBZ, CBR e OCR em português e inglês acompanham o programa. O Google Drive exige configuração OAuth própria. A tradução opcional exige Ollama e um modelo local. A desinstalação pelo Windows preserva a biblioteca em %LOCALAPPDATA%\CMX.

## Gerar e testar

Para compilar localmente no Windows, instale Python 3.12 x64, uv, 7-Zip e NSIS 3. Execute GERAR_INSTALADOR_WINDOWS.bat. O instalador e o SHA-256 ficam em release/. Os arquivos externos usados na montagem têm a versão e o hash registrados em packaging/windows. O inicializador nativo tem fontes C e recurso de ícone na mesma pasta. No Linux, ele pode ser recompilado nessa pasta com MinGW-w64 (windres launcher.rc -O coff -o launcher.o e gcc -Os -municode -mwindows -s -Wl,--no-insert-timestamp launcher.c launcher.o -o ReaderComiX.exe, usando as ferramentas x86_64-w64-mingw32). O aplicativo principal e os módulos do leitor são instalados em código-fonte.

A tag v2.0.0-rc1-build2 aciona o GitHub Actions. O fluxo compila o Setup e o instala em um segundo ambiente Windows, verifica OCR e o suporte a RAR, abre a janela do leitor, renderiza arquivos PDF, EPUB e CBZ, testa a desinstalação e executa a suíte de regressão. Após essas etapas, publica o EXE e seu SHA-256 como pré-release.

As notas para testadores ficam em packaging/NOTAS_RC1.md. Os avisos dos componentes distribuídos ficam em packaging/AVISOS_DISTRIBUICAO.md. Os documentos do Passo 6 e anteriores registram versões históricas do processo.
