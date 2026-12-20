# Reader Comix v2.1.1 — Performance Update

Atualização do leitor para Windows x64. Inclui as melhorias acumuladas de PDF-004 a PDF-013, com aceleração de sessões e planejamento de páginas em Rust e fallback em Python.

- Carregamento progressivo e reutilização do layout no PDF adaptável.
- Priorização de páginas visíveis e adiamento de pré-carregamento durante rolagem rápida.
- Invalidação de tarefas ao trocar ou fechar documentos; suspensão ao minimizar.
- Redução do trabalho de paginação ao trocar fontes e tamanhos.
- Melhorias anteriores de cache, estante, indexação, arquivos compactados e reabertura.

## Instalação

Baixe ReaderComiX-2.1.1-Setup.exe para Windows 64 bits. Compare o SHA-256 com SHA256SUMS.txt. Feche o leitor anterior e faça uma cópia de segurança de %LOCALAPPDATA%\CMX antes de atualizar. O instalador preserva os dados da biblioteca e não exige instalação de Python ou Rust.

O módulo Rust é habilitado por padrão no pacote. Para escolher o fallback Python, defina a variável de ambiente CMX_SESSION_BACKEND=python antes de iniciar o leitor. A aceleração experimental de geometria PDF permanece desligada por padrão.

## Limitações conhecidas

- Em alguns PDFs adaptáveis, tabelas ou imagens podem ser reconhecidas incorretamente. Use o modo original quando necessário.
- Alguns quadrinhos PDF e CBZ ainda podem apresentar lentidão, e aberturas muito demoradas precisam de investigação.
- O QA manual das versões PDF-009 e PDF-013 indicou melhora com quatro documentos simultâneos, porém o pico de RAM permaneceu semelhante. Os cenários manuais não foram idênticos; não há garantia de ganho universal.
- A etapa PDF-014 não integra esta versão.

## Validação

A etapa PDF-013 teve 259 testes por backend (257 passaram, 2 ignorados, sem falhas) em Windows offscreen. O instalador desta release é publicado pelo workflow somente após validação da distribuição e regressões. Consulte o código-fonte e os relatórios técnicos incluídos na tag.
