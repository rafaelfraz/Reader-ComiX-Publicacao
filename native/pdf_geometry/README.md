# PDF-007 · Geometria opcional para PDF adaptável

O módulo _pdf_geometry transforma as caixas de cada trecho de texto nativo.
A aplicação mantém o PyMuPDF quando a opção está desligada, a extensão falta
ou o lote não é aceito. O cache de estrutura existente é compartilhado.
Não há ganho esperado em páginas já recuperadas integralmente do cache.

## Compilação em ambiente de desenvolvimento

Use CPython 3.12 x64, Rust 1.86 e maturin 1.8.7. No Windows, use o
toolchain MSVC com as ferramentas de compilação C++ instaladas.
Dentro de native/pdf_geometry, execute

    python -m pip install maturin==1.8.7
    maturin build --release --locked --interpreter python

Instale o wheel de target/wheels no ambiente de teste com python -m pip install.
No PowerShell, ative apenas para o processo de teste com
`$env:CMX_PDF_NATIVE = "1"`. Volte à raiz e execute
`python -m unittest tests.test_pdf007`. Para voltar ao comportamento anterior,
use `Remove-Item Env:CMX_PDF_NATIVE` e reinicie o processo.

O limite de 65.536 caixas por chamada é aplicado no adaptador antes da
conversão para o vetor Rust. O código não interpreta arquivos PDF diretamente.
O benchmark usa cache desligado e mede a construção integral. A distribuição
Windows exige medir o instalador e testar em máquina limpa antes da inclusão.
