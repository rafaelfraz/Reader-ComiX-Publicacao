# Pré-Release 2 · Passo 3 — Validação técnica

**Base aprovada manualmente:** Passo 2, com 10 verificações SIM no Windows. O Passo 1B também foi aprovado no Windows, incluindo fluidez do Fundo escuro.

**Nova implementação:** `reader_comix/reading/mixed_pdf.py` classifica e ordena regiões de texto nativo, palavras OCR não duplicadas, imagens e tabelas com linhas; `PdfReflowBook` as combina ou conserva uma imagem fiel quando um gráfico/fotografia correria risco de sumir. Interface explica o limite de páginas em fac-símile/tabela.

**PDF sintético:** `samples/PDF_misto_PR2_passo3.pdf` com sete páginas distintas; `samples/OCR_misto_referencia_PR2.json` usado em testes de integração simulados. Não corresponde a um documento real de usuário.

**Método:** testes unitários em Python com PyMuPDF e Pillow, construção do `PdfReflowBook` real com composição de QTextDocument simulada (FakeQt). Verificação SHA-256 do PDF antes/depois. Teste com PySide6 real previsto na suíte, ignorado no ambiente sem Qt e **deve ser executado no Windows**.

**Limites:** a classificação por cores/tons é heurística; nem todos os gráficos vetoriais são detectáveis; imagens de texto podem repetir algumas palavras se não forem classificadas como recortes OCR; tabelas sem linhas e diagramações altamente complexas podem precisar do PDF original. O preservador opta pelo original sempre que reconhece um caso de risco, mesmo que isso sacrifique a adaptação textual daquela página.

Para executar: `python -m unittest discover -s tests -v` e os testes gráficos em `TESTE_WINDOWS_PR2_3.md`. Um teste ignorado por ausência de Qt **não é um teste aprovado**.
