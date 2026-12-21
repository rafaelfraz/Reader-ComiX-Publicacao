# Reader Comix para Windows x64 — componentes de terceiros

O instalador contém o código Python do Reader na pasta reader_comix, o interpretador CPython 3.12.10 e as bibliotecas do aplicativo em runtime/packages. As licenças e os avisos fornecidos pelos pacotes Python ficam nos diretórios *.dist-info. A licença do Python acompanha o interpretador. As versões e os hashes dos arquivos de instalação dos pacotes Python estão em packaging/windows/requirements.lock no pacote de fontes.

O leitor usa Qt/PySide6 (Essentials e PDF), Pillow, rarfile e PyMuPDF 1.26.6. O aviso resumido de licenciamento do PyMuPDF está em runtime/packages/pymupdf-1.26.6.dist-info/COPYING. O aviso indica AGPL v3 ou licença comercial da Artifex. Consulte [o texto da AGPL v3](https://www.gnu.org/licenses/agpl-3.0.html) e [as modalidades de licença](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright). O código correspondente dessa dependência está em https://github.com/pymupdf/PyMuPDF/tree/1.26.6. O código do Qt for Python está em https://code.qt.io/cgit/pyside/pyside-setup.git/.

O OCR usa o Tesseract 5.5.0 e os modelos português e inglês de tessdata_fast 4.1.0. Os avisos acompanham tools/Tesseract-OCR/doc. Fontes em https://github.com/tesseract-ocr/tesseract e https://github.com/tesseract-ocr/tessdata_fast. O leitor de CBR usa 7-Zip 25.01, incluindo componentes com restrições unRAR. A licença completa acompanha tools/7-Zip/License.txt. Código em https://www.7-zip.org/download.html.

O acesso opcional ao Google Drive exige configuração OAuth de aplicativo desktop e autorização da conta. Credenciais pessoais não acompanham o instalador. A tradução opcional usa uma instalação do Ollama e um modelo escolhido pelo usuário. Os dados da biblioteca do leitor ficam em %LOCALAPPDATA%\CMX.

## Outros componentes incluídos

A extensão de sessões e planejamento de páginas usa Rust e PyO3. Os avisos das dependências externas estão em `native-licenses/<nome>-<versão>/`. No código-fonte, consulte `native/cmx_sessions/Cargo.lock`.

A distribuição inclui Qt for Python (PySide6 Essentials, PySide6 Pdf e Shiboken6). Os metadados dos pacotes indicam alternativas LGPLv3, GPLv2 ou GPLv3. Há referências a termos comerciais em `*.dist-info/licenses/LicenseRef-Qt-Commercial.txt`. Consulte [os termos do Qt](https://www.qt.io/licensing/open-source-lgpl-obligations) e [Qt PDF e PDFium](https://doc.qt.io/qt-6/qtpdf-index.html). A modalidade aplicável depende dos componentes e da distribuição.

Os arquivos de licença do CPython, do 7-Zip, do Tesseract e dos modelos de OCR estão em `runtime/LICENSE.txt`, `tools/7-Zip/License.txt`, `tools/Tesseract-OCR/doc/LICENSE` e `tools/Tesseract-OCR/doc/tessdata-LICENSE`, respectivamente.
