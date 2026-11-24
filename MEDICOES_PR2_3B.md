# Reader.ComiX 2 — Pré-Release 2 · Passo 3B — Registro técnico

- 148 testes automatizados coletados pelo `unittest discover`: 146 `OK`, 2 `skipped` porque PySide6/Qt real não está instalado neste ambiente.
- 6 testes novos de regressão da página 3 (imagem fotográfica diferente da página 2; imagem colorida presente; OCR híbrido sem duplicação) e da página 6 (título fora da tabela, duas colunas simultâneas, fallback para regiões incertas).
- Em exame local de `samples/PDF_misto_PR2_passo3B.pdf` com Tesseract inglês, a página 3 produziu texto referente à página 3, incluindo o bloco digitalizado; não retornou o título da página 2. Essa observação não substitui o OCR no Windows com as opções do usuário.
- PDF original de testes anteriores não foi modificado. O novo PDF 3B tem nome próprio para impedir confusão com OCR previamente persistido.
- `FakeQt` verifica a ordem e a presença do HTML de duas colunas; **não valida** a geometria da tabela do Qt, que exige teste visual no Windows.
- Recurso de leitura remota do Google Drive e instalador não foram alterados nesta correção.
