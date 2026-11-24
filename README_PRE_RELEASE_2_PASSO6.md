# Reader.ComiX — Pré-Release 2 / Passo 6 RC1

## Base de desenvolvimento

A versão usa integralmente o **Passo 5B reconstruído, validado com 10/10 testes manuais no Windows**. A única alteração no código do leitor é a possibilidade de localizar ferramentas OCR/7-Zip incluídas em um futuro instalador; a leitura atual e o caminho de ferramentas já instaladas são preservados.

## O que este ZIP entrega

1. Projeto completo e testes; não são incluídos bancos, tokens OAuth ou documentos particulares.
2. `packaging/ReaderComiX.spec`: compilação PyInstaller em formato **onedir**, sem Python externo.
3. `packaging/ReaderComiX.iss`: instalador Inno Setup sem necessidade de administrador, com atalhos e desinstalação.
4. `packaging/build_windows.ps1`: prepara Python 3.12 em venv de build, instala dependências, executa a suíte, constrói a versão portátil e o Setup quando Inno Setup estiver instalado.
5. `packaging/verify_bundle_windows.ps1`: verifica bibliotecas e DLLs congeladas sem abrir interface ou dados pessoais. `packaging/smoke_windows.ps1` abre/fecha GUI para validação manual em **conta Windows de teste**, pois o QSettings pode usar o Registro mesmo com LOCALAPPDATA temporário.
6. `.github/workflows/windows-pr2-installer.yml`: geração **manual** de artefatos de teste em `windows-latest`. Não cria Release pública nem publica código automaticamente.
7. `vendor/`: pastas opcionais para agregar Tesseract e 7-Zip com as respectivas licenças, quando a redistribuição estiver autorizada.
8. `TESTE_WINDOWS_PR2_6.md`: checklist de validação final.

## Como gerar um instalador no seu computador Windows

**Pré-requisitos somente para o DESENVOLVEDOR:** Windows 10/11 x64, Python 3.12 x64 (com `py`), acesso à internet e Inno Setup instalado.

Você também pode dar dois cliques em `GERAR_INSTALADOR_WINDOWS.bat`.

No PowerShell, na pasta extraída:

```powershell
powershell -ExecutionPolicy Bypass -File .\packaging\build_windows.ps1 -RequireInstaller
```

Se o Inno Setup não estiver disponível, omita `-RequireInstaller`; será gerado ao menos o ZIP portátil.

Após o build:

- `dist\ReaderComiX\ReaderComiX.exe`: executável dependente dos demais arquivos na pasta `dist\ReaderComiX`, mas **não exige Python/Qt instalados no PC do usuário**.
- `release\ReaderComiX_PreRelease2_RC1_Portatil_Windows_x64.zip`: versão portátil contendo toda a pasta necessária.
- `release\ReaderComiX_PreRelease2_RC1_Setup_Windows_x64.exe`: um único arquivo de instalação, caso o Inno Setup tenha sido encontrado.

**Recomendação:** teste primeiro a versão portátil, depois o instalador. A compilação deve ocorrer no Windows (PyInstaller não gera EXE Windows nativo a partir desta sessão Linux).

## Como usar GitHub Actions

Em um repositório **privado de validação**, copie este projeto incluindo `.github/workflows/windows-pr2-installer.yml`. Acesse Actions → *Reader.ComiX - Windows Pre-Release 2 RC1* → *Run workflow*. Ao concluir, consulte o artefato `ReaderComiX-PR2-RC1-Windows-x64`.

Não utilize um repositório público nem crie uma Release pública antes da revisão das licenças, do fluxo OAuth e dos testes de segurança. O workflow não baixa ferramentas auxiliares, não contém segredos e não envia arquivos do Drive.

## Tesseract e 7-Zip integrados

O futuro instalador pode contê-los, mas somente se os binários oficiais e avisos/licenças forem colocados em `vendor/Tesseract-OCR/` e `vendor/7-Zip/`. O script os copiará para `dist\ReaderComiX\tools\...`. O Reader passa a procurá-los automaticamente nesse local. Sem os binários:

- **PDF, EPUB, CBZ, biblioteca, filtros e Drive**: funcionamento normal.
- **OCR de PDF**: precisa de Tesseract instalado externamente.
- **CBR/RAR**: precisa de 7-Zip compatível instalado externamente.
- **Tradução por IA**: opção separada por Ollama, sem modelo incluído.

**Não afirmar que a distribuição inclui todas as funções offline** antes de embutir legalmente esses motores e testá-los em Windows limpo.

## Bloqueios para lançamento público

- Conferência das licenças de Qt, PyMuPDF e componentes auxiliares; avisos e eventuais fontes a disponibilizar.
- Cliente OAuth público/verificação de escopos do Google Drive — o atual cliente de testes não é solução de distribuição para todos.
- Compilação e teste em PC Windows sem ferramentas de desenvolvedor, incluindo atualização e desinstalação.
- Teste de antivírus/SmartScreen e possível assinatura digital; não há certificado de assinatura neste projeto.
- Verificar se os mecanismos auxiliares foram efetivamente incluídos e seus testes passaram.

Leia `packaging/AVISOS_DISTRIBUICAO.md` e `AUDITORIA_DISTRIBUICAO_PR2_5.md`.
