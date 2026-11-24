# Etapa 8 — arquitetura da integração Google Drive

## Componentes

- `reader_comix/cloud/drive.py`: módulo puro Python, carregado sob demanda; valida formatos e IDs, filtra arquivos, pagina listagens, autentica com Google OAuth Desktop, baixa arquivos em blocos e mantém um cache por ID remoto.
- `reader_comix/ui/drive_dialog.py`: interface Qt com `QThread` para login, listagem e download; a janela principal continua responsiva. Possibilita abrir arquivos salvos localmente mesmo sem login ou internet.
- `reader_comix/legacy_app.py`: integra o diálogo à barra do Reader (`Ctrl+Shift+G`) e preserva o nome legível do documento remoto no histórico SQLite.
- `reader_comix/ui/home.py`: nova entrada no menu Arquivo.
- `requirements-cloud.txt`: bibliotecas opcionais Google API/OAuth e `keyring` para armazenamento da sessão no cofre do SO.

## Fluxo

1. Usuário escolhe Arquivo → Abrir do Google Drive…
2. Usuário seleciona credenciais Desktop e autoriza no navegador (uma conta de teste liberada pelo proprietário do app).
3. Worker Qt faz listagem paginada na API Drive com escopo readonly; mostra pastas e formatos que o Reader lê.
4. Ao selecionar um livro, worker transfere para `%LOCALAPPDATA%/CMX/google_drive_cache/<drive_file_id>/documento.<ext>` (ou diretório equivalente do banco SQLite).
5. O cache registra versão remota e nome original; usa arquivo `.partial` e renomeação atômica quando o download termina. Mudanças de nome não mudam o caminho local, preservando a chave SQLite do Reader.
6. Leitor abre o caminho local como qualquer PDF/CBZ/CBR/EPUB; suas marcações e traduções permanecem apenas no banco local.
7. Em uso offline, o diálogo lê somente o catálogo do cache, sem solicitar a API.

## Segurança e escopo

- Nunca usa endpoints de modificação no Drive (`create`, `update`, `delete`, `upload`).
- Valida IDs remotos antes de compor consultas ou caminhos; não usa o nome remoto para formar caminhos de arquivo.
- Escopo `drive.readonly` é **restrito** segundo Google, e esta edição é apropriada apenas para desenvolvimento/testes autorizados; a alternativa de produção é `drive.file` com seleção explícita via Picker.
- O Reader não inclui nem envia credenciais OAuth, documentos ou tokens para o GitHub. `keyring` guarda a sessão no cofre do sistema.
- Downloads não modificam o arquivo original e arquivos incompletos são descartados. Arquivos remotos alterados invalidam o cache de versão.
- O cache ocupa espaço, não tem criptografia própria e requer atenção à privacidade do perfil do Windows. Sem sincronização bidirecional.

## Testes

`tests/test_drive_8.py` simula a API Drive, sem internet ou credenciais. Verifica paginação, filtros, integridade de download, cancelamento, versão, cache offline, path traversal e integração estática. Os 103 testes legados também são preservados. A GUI em Windows e a autorização Google precisam de teste humano real.


## Pré-Release 2 · Passo 1 — política de filtros em scans

A interface (`Reader.transform_page`) passa o registro OCR da página atual ao `darken_pdf_pixmap`, que converte apenas a imagem de renderização (Pillow/Qt). `reading.fixed_paper` detecta cobertura de raster de página inteira via `page.get_image_info` (PyMuPDF), calcula uma máscara de papel quase neutro e palavras OCR, e processa sem regravar o PDF ou o banco de OCR. Raster de foto pequena permanece protegido. Sem OCR, imagem de página inteira permanece protegida para minimizar falsos positivos; `Preto e branco`, `Sépia` e `Nítido` são independentes desse modo.

Limitações: as imagens de PDFs escaneados já chegam achatadas; separar perfeitamente tinta, fotografias acromáticas e fundo exige processamento adicional. Ajustes no PDF adaptável após OCR são atribuição do Passo 2. Testes via `tests/test_pr2_step1_scanned_paper.py` executam sem Qt; teste gráfico Windows permanece necessário.


## Pré-Release 2 · Passo 1B — otimização do escurecimento

Páginas rasterizadas grandes deixaram de aplicar `MaxFilter/MinFilter` com janelas de 35 pixels na imagem completa. A máscara de vizinhança é reduzida por fator 4 nas páginas com menor dimensão ≥ 1000 px, a dilatação e o fechamento são executados nessa máscara menor, e os resultados são ampliados por vizinho mais próximo. O mapa de cor, a decisão de quais pixels são neutros e a composição continuam no tamanho integral da página. Há máscara de fechamento maior para preservar letras brancas no interior de arte colorida. O caminho antigo é mantido para imagens pequenas, evitando diferenças em casos simples.

A tela continua renderizando a página no processo principal do Qt (não há ainda pipeline de renderização em threads); portanto o ganho elimina a operação que levava dezenas de segundos, mas PDFs excepcionalmente grandes ainda podem apresentar pequenos atrasos na renderização ou filtros diferentes. O caminho do menu `Filtros → Fundo escuro` para PDF foi unificado com a lógica de papel escuro de `fixed_paper.py`, evitando a inversão total de imagens e inversões duplas quando o tema também é preto.

Regressões: `tests/test_pr2_step1b_responsiveness.py`; medição: `MEDICOES_PR2_1B.md`.


## Pré-Release 2 · Passo 2 — PDF adaptável após OCR

A fonte permanece inalterada. `reader_comix/storage/library.py` mantém registros OCR por impressão digital SHA-256 do arquivo e número da página. `reader_comix/reading/ocr_reflow.py` é puro Python, recebe esses registros e devolve parágrafos na ordem de leitura fornecida pelo Tesseract, com caracteres associados a retângulos **de palavra**, e não aproximações arbitrárias de largura de glifo.

`reader_comix/formats/pdf.py` constrói HTML seguro com `html.escape` e cria documentos QTextDocument via o mecanismo adaptável existente; só utiliza o novo percurso quando há OCR válido. As demais páginas continuam com a extração PyMuPDF original ou imagem de fallback. Para OCR, o mapeamento `source_character_positions` usa `toPlainText()` e endereços UTF-16 do Qt, em vez de buscas `QTextDocument.find` que podem ser ambíguas para certos textos reconhecidos. A extração/mapeamento nativos anteriores não foram modificados.

A interface (`Reader.run_pdf_ocr`) oferece ativar o modo adaptável após o OCR; `Reader.update_controls` informa a origem OCR da página. Os controles de fonte/tamanho, margem e alinhamento já usam `EpubBook.reflow`, com reindexação de páginas adaptadas. As marcações continuam referidas ao arquivo original e seus intervalos são reconstruídos por citações e caixas; resultados de OCR exigem conferência humana. Tabelas complexas, imagens em páginas mistas e ordem de múltiplas colunas são escopo do Passo 3, não do Passo 2.

Os testes de integração sem Qt montam `PdfReflowBook` com um QTextDocument simulado, mas **não** atestam a renderização real; um teste condicional `test_real_qt_font_margin_and_search_after_ocr` fica habilitado automaticamente quando PySide6 está disponível. Validar no Windows antes de declarar aprovado.


## Pré-Release 2 · Passo 3 — PDF misto

- `reading/mixed_pdf.py`: funções sem dependência de Qt para comparar retângulos de OCR/nativo, suprimir palavras duplicadas, preservar áreas raster e detectar tabelas com linhas e desenhos vetoriais potencialmente não representáveis em texto.
- `formats/pdf.py`: `PdfReflowBook` mantém um capítulo por página original, mesclando blocos nativos, parágrafos OCR e imagens. Tabelas são recortes raster em memória; páginas ilustradas/vetoriais podem usar `original-N` (fac-símile).
- A correspondência de seleção entre capítulo adaptável e retângulos de origem continua com `source_character_positions` para OCR e os caracteres nativos do PDF. Dados OCR originais não são modificados; o PDF não é gravado.
- `legacy_app.py`: nota contextual para páginas mistas, tabelas e fac-símiles; os marcadores continuam vinculados à página original.
- Política deliberada: quando não se pode reconstruir um visual com confiança, preservar a página original é preferível a removê-lo sem aviso. O modo original é sempre o caminho de conferência.


## Pré-Release 2 — Passo 3B

Em `reader_comix/reading/mixed_pdf.py`, `column_layout_stream()` recebe os segmentos já ordenados em leitura lógica (coluna esquerda inteira, depois direita), identifica pares de regiões de texto simultâneas e emite delimitadores XHTML `<table><tr><td>` **apenas** quando os dados suportam com segurança duas colunas. Cabeçalhos acima das duas regiões permanecem fora da tabela. O mesmo `PdfReflowBook` mantém o vínculo entre caracteres selecionados e coordenadas do PDF original. Imagens, tabelas, textos de coluna única e regiões incertas mantêm os caminhos antigos, sem forçar uma grade.

O bug da página 3 original não ocorria no armazenamento SQLite: `tools/build_pr2_step3_fixture.py` reutilizava uma variável `image` contendo a digitalização da página 2 para preencher a região fotográfica da página 3. A amostra foi reconstruída e renomeada para evitar reaproveitar OCR já registrado para o documento antigo. O PDF da amostra anterior não deve ser usado para validar o Passo 3B.

A renderização de tabelas HTML do Qt e sua quebra em tamanho de fonte grande só podem ser aprovadas com interface real no Windows. Se houver paginação ruim com letras grandes, retornar à representação em uma coluna poderá ser considerado numa correção adicional, sem alterar os registros de origem.


## Pré-Release 2 · Passo 4 — acesso remoto

- `cloud/ranges.py`: fonte HTTP do Google Drive usando transporte OAuth já autorizado; apenas respostas `206` com `Content-Range` exato são aceitas. `RangeReader` implementa `seek/read/tell`, cache LRU de blocos de 256 KiB e orçamento de 12 MiB por documento. Não cria arquivo PDF/CBZ em disco.
- `cloud/remote.py`: confere nome/versão/tamanho do item antes de abrir; grava apenas marcador local `.cmxremote` com ID, nome, data, formato e tamanho (sem bytes do documento ou tokens). O marcador é identidade persistente para progresso e marcações; não permite leitura offline.
- `cloud/remote_books.py`: `RemoteComicArchive` utiliza `zipfile` sobre `RangeReader`; `RemotePdfBook` utiliza um `QIODevice` que expõe `seek/readData/size` ao `QPdfDocument`. Importação tardia: a Home e a leitura local não precisam do serviço de nuvem.
- `ui/drive_dialog.py`: opção explícita entre download offline **padrão** e streaming experimental PDF/CBZ/ZIP; conexão e conferência de metadados acontecem no worker; o Reader abre o remoto no motor apropriado.
- `legacy_app.py`: aceita `remote_document` em `open_book`, mantém o documento anterior aberto até criar o novo com sucesso, usa a chave `.cmxremote` para anotações e desabilita OCR/PDF adaptável que exigem conteúdo completo.
- Os PDF/CBZ originais nunca são modificados e a API permanece estritamente read-only. O modo em streaming é online. Transmissão efetiva pode se aproximar do arquivo inteiro para PDFs que exigem muitas leituras internas.
- Limitadores: no máximo 2 GiB para leitura remota de teste; imagens CBZ conservam o limite de 64 MiB descompactados por página; cache RAM não limita os buffers internos do PDFium/Qt nem da descompressão.

**Pendente:** teste real Qt/PDFium Windows; monitoramento de latência na etapa de otimização; unificação de históricos do mesmo arquivo aberto em modos diferentes.


### PR2 Passo 4C: fronteira entre rede e UI

`RemoteComicArchive` conserva o índice ZIP e o `RangeReader` de bytes em RAM. Um único `ThreadPoolExecutor` serializa leitura ZIP/decompressão (o `zipfile.ZipFile` não deve ter buscas simultâneas no mesmo arquivo remoto), mantendo até 3 páginas em curso e 24 MiB de bytes de página recentes. Quando a página ainda está pendente, `RemotePagePending` permite que `Reader.load_display` mostre um indicador; o `QTimer` consulta `page_ready` e repinta após conclusão. `ContinuousView` faz o mesmo sem gravar o evento pendente como erro de página. `RangeReader.stats` é lido como snapshot sem adquirir o lock que a rede segura durante as buscas.

No PDF, a sobrecarga de `QPdfDocument.load` depende da assinatura: `load(QIODevice)` retorna `None`. O Reader valida `QPdfDocument.status()` e usa `error()` somente quando o documento não está pronto. Ainda **não há promessa de renderização PDF totalmente assíncrona**: eventuais acessos por range solicitados por PDFium podem ocorrer no thread de UI e precisam de verificação e eventual evolução. O modo de download offline é mantido como fallback.
