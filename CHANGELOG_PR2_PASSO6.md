# Pré-Release 2 — Passo 6 RC1 (candidato para Windows)

**Base funcional:** Passo 5B reconstruído, aprovado em Windows (10/10 verificações manuais enviadas pelo testador).

## Modificações de código

- `reader_comix/formats/bundled_tools.py` (novo): enumera caminhos opcionais de motores incluídos na distribuição; nunca baixa executáveis ou procura ferramentas na pasta do interpretador Python fora do modo congelado.
- `reader_comix/formats/ocr.py`: considera `tools/Tesseract-OCR/tesseract.exe` quando houver um instalador completo, preservando as configurações existentes e o PATH como alternativas.
- `reader_comix/formats/comic.py`: considera `tools/7-Zip/7z.exe` quando incluído, preservando 7-Zip externo e configuração manual.
- `reader_comix/legacy_app.py`: alteração apenas dos títulos de janela de Passo 5B para Passo 6 RC1.
- `main.py` e `reader_comix/release_checks.py`: modo `--verify-bundle` para conferir bibliotecas nativas sem iniciar interface ou ler dados pessoais.

## Empacotamento

- `packaging/ReaderComiX.spec`: PyInstaller em modo *onedir* para Windows x64, com imports sob demanda de PDF, Drive e chaveiro.
- `packaging/ReaderComiX.iss`: roteiro do Inno Setup, instalação por usuário, atalhos, desinstalação sem exclusão do perfil CMX.
- `packaging/build_windows.ps1`: compilação, testes e geração dos arquivos portátil e instalador.
- `packaging/smoke_windows.ps1`: teste de inicialização no Windows com perfil isolado.
- `.github/workflows/windows-pr2-installer.yml`: build manual em Windows GitHub Actions, sem publicação automática de Release.
- Ícone derivado do recurso gráfico já presente no próprio código (não inclui fontes de terceiros).

## O que não está entregue neste ZIP

- Nenhum executável Windows compilado: o ambiente local desta entrega é Linux.
- Nenhum OAuth público para conexão simplificada, certificado de assinatura digital ou binários opcionais Tesseract/7-Zip redistribuíveis.
- Nenhum teste de instalação/atualização/desinstalação em Windows limpo foi executado aqui.

A versão não deve ser publicada publicamente enquanto as pendências de licenças e Google OAuth estiverem abertas.
