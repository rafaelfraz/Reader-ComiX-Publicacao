# Reader.ComiX Pré-Release 2 — Passo 1: teste dos filtros para PDFs digitalizados

## Preparação

Extraia o pacote em uma pasta **nova** (não substitua a Etapa 8 validada). Abra o PowerShell nessa pasta e execute:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

`requirements-cloud.txt` é opcional para leitura local. Para OCR, instale Tesseract no Windows com o idioma `por` (além do `eng`, se desejar); configure o executável no diálogo `OCR — Reconhecer texto`.

## Sequência recomendada

1. Abra `samples/PDF_digitalizado_filtros_PR2.pdf`. **Página 1** é inteiramente uma imagem escaneada com texto, detalhes vermelhos e azuis; **Página 2** combina texto PDF nativo e imagem colorida.
2. Na página 1, sem OCR, escolha **Filtros → Fundo escuro**. A imagem inteira pode permanecer clara: é uma proteção deliberada contra inversão cega de fotografias.
3. Retorne a **Original / papel branco**. Clique **OCR — Reconhecer texto**, escolha `por`, selecione a primeira página, inicie o OCR e confirme que o sistema reconheceu palavras. A fonte do PDF nunca é regravada.
4. Escolha **Filtros → Fundo escuro** na página 1. Esperado: papel claro escurece, letras reconhecidas se destacam; blocos vermelho/azul mantêm sua cor original. Experimente alternar **Original** / **Fundo escuro**.
5. Na mesma página, experimente separadamente **Preto e branco destacado**, **Sépia** e **Nítido**. Verifique se cada efeito altera a aparência. Ajuste o controle de intensidade de 1 a 100% quando aplicável.
6. Na página 2, selecione **Fundo escuro**: texto preto e fundo branco devem mudar; a ilustração inserida deve continuar colorida sem inversão.
7. Teste um PDF digitalizado próprio com OCR já realizado na Etapa 8. Escolha **Fundo escuro**. Caso tenha muitos tons de cinza/fotografias, compare visualmente e registre o que mudou.
8. Feche e reabra o PDF; confira que o filtro e os marcadores são preservados e que o PDF no disco permanece idêntico. Repita uma página no modo de leitura contínua caso esse controle esteja disponível para o documento.
9. Confira um EPUB e um CBZ da biblioteca local e reabra um arquivo do Google Drive. Nenhum fluxo anterior deve deixar de funcionar.

## Avaliar e registrar

- Fundo escuro realmente aplicado à **página escaneada após OCR**? Letras legíveis?
- Fotografia e arte coloridas preservadas? Áreas monocromáticas claras podem ser alteradas: isso é uma limitação conhecida do processamento de imagem.
- Filtros preto e branco, sépia e nitidez alteram a página?
- Arquivo original continua intacto? Houve lentidão, tela branca, travamento ou pico de RAM em PDFs grandes?
- Para defeitos, anote **número da página, modo escolhido, se havia OCR, resolução aproximada e uma captura da tela**, se possível. Não envie PDFs privados sem necessidade.

**Atenção:** PDF adaptável com texto OCR será revisado no **Passo 2**. Leitura remota sem download completo será feita no **Passo 4**. A Etapa 8 permanece no backup `BASELINE_ETAPA8.zip`.

**Estado da validação:** 119 testes automatizados no ambiente de desenvolvimento; teste de interface e aparência no Windows pendente.
