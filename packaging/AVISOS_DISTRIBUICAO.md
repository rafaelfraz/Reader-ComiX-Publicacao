# Reader.ComiX 2.0.0-rc1 para Windows x64

O instalador contém o código Python do Reader na pasta reader_comix, o interpretador CPython 3.12.10 e as bibliotecas do aplicativo em runtime/packages. As licenças e os avisos fornecidos pelos pacotes Python ficam nos diretórios *.dist-info. A licença do Python acompanha o interpretador. A relação completa das versões e os hashes das dependências estão em packaging/windows/requirements.lock no pacote de fontes.

O leitor usa Qt/PySide6 (Essentials e PDF), Pillow, rarfile e PyMuPDF 1.26.6. A licença fornecida com PyMuPDF está em runtime/packages/pymupdf-1.26.6.dist-info/COPYING. O código correspondente dessa dependência está em https://github.com/pymupdf/PyMuPDF/tree/1.26.6. O código do Qt for Python está em https://code.qt.io/cgit/pyside/pyside-setup.git/.

O OCR usa o Tesseract 5.5.0 e os modelos português e inglês de tessdata_fast 4.1.0. Os avisos acompanham tools/Tesseract-OCR/doc. Fontes em https://github.com/tesseract-ocr/tesseract e https://github.com/tesseract-ocr/tessdata_fast. O leitor de CBR usa 7-Zip 25.01, incluindo componentes com restrições unRAR. A licença completa acompanha tools/7-Zip/License.txt. Código em https://www.7-zip.org/download.html.

O acesso opcional ao Google Drive exige configuração OAuth de aplicativo desktop e autorização da conta. Credenciais pessoais não acompanham o instalador. A tradução opcional usa uma instalação do Ollama e um modelo escolhido pelo usuário. Os dados da biblioteca do leitor ficam em %LOCALAPPDATA%\CMX.
