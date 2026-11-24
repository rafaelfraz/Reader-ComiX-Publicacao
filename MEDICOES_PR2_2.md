# Pré-Release 2 · Passo 2 — registro de validação

- **Base:** Passo 1B aprovado em seis testes manuais pelo testador Windows; mantido em `BASELINE_PR2_PASSO1B.zip`.
- **Suíte automatizada:** 131 testes executados, **130 aprovados e 1 ignorado** neste ambiente por ausência de PySide6/Qt real.
- **Teste sem Qt:** inicia a classe real `PdfReflowBook` sobre um PDF de duas páginas escaneadas, simulando apenas a composição visual do Qt. Verifica identificação OCR, ausência de fallback e mapeamento de 712 e 479 glifos às coordenadas de origem (amostra).
- **Tesseract local:** `por`, `--psm 3`, duas páginas escaneadas de exemplo. 129 palavras na página 1 (~95,8 de confiança média) e 91 na página 2 (~95,5), dados armazenados em `samples/OCR_adaptavel_referencia_PR2.json`. Esta medição não garante desempenho ou precisão em outros documentos.
- **Original:** verificação SHA-256 antes/depois no teste unitário; PDF de exemplo mantém texto nativo vazio para garantir que a fonte do texto adaptado seja exclusivamente o OCR.
- **Não verificado neste ambiente:** QTextDocument real (fontes, margens, seleção/cópia, renderização, anotações no Windows), navegação gráfica e PDFs reais de diagramação difícil. A suíte do Windows contém um teste que será executado quando PySide6 estiver disponível.

Critério de aceitação: todas as verificações específicas de `TESTE_WINDOWS_PR2_2.md` devem funcionar no Windows. Uma falha de seleção ou no reflow real exige correção antes do Passo 3.
