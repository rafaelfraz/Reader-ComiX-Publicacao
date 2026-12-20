# PDF-004 — cache persistente de estrutura do PDF adaptável

## Escopo e decisão

Implementação candidata local; **QA manual e comparação antes/depois no Windows somente ao final (PDF-009)**. Não houve alteração de arquivos pessoais, instalação, publicação, merge ou push.

Base estável recuperada: Reader-ComiX-Publicacao, branch `reader-comix-2.1.1-performance`, SHA `8baf3d402026a19467183f003fa42532251d2337`. O candidato original PDF-003 era local e não foi encontrado neste ambiente ou na Library. A base de comparação PDF-003 foi reconstruída sobre o arquivo exato do GitHub: reutilização da matriz de rotação por página e `Rect.transform(rotation)` in-place, conforme registro da etapa anterior. O candidato tem 373 linhas na base PDF-003, mas sua identidade em bytes com a implementação anterior **não está comprovada**. PDF-002 permaneceu inconclusiva; não foi incorporada uma otimização de detecção de tabelas.

## Implementação

- `reader_comix/formats/pdf.py`: consulta estrutura antes de chamar rawdict, OCR, detecção de tabelas, análise vetorial ou geração de recortes. Sempre reconstrói documentos Qt, paginação, offsets e mapas de seleção com a configuração vigente.
- `reader_comix/reading/pdf_structure_cache.py`: cache local separado em `%LOCALAPPDATA%/CMX/pdf-structure-cache`. SHA-256 de conteúdo completo, OCR, versão do motor e schema; mudança de conteúdo com tamanho/mtime idênticos, OCR ou versão invalida o cache. O schema deve ser aumentado quando o algoritmo estrutural mudar.
- Um ZIP por chave, páginas independentes, JSON + coordenadas binárias em precisão dupla, imagens em bytes encapsulados, compressão DEFLATE. Não lê pickle, não extrai caminhos, não grava no PDF original e não altera SQLite pessoal.
- Gravação em temporário e publicação atômica somente quando o livro foi preparado integralmente, a origem continua estável e o cache respeita os limites. Cache indisponível/inconsistente é descartável: o leitor usa a análise original; uma interrupção limpa temporários. A corrupção detectada elimina a entrada quando possível, sem apagar arquivos não gerenciados.
- Limites best effort: 256 MiB por arquivo de cache, 64 MiB por registro descompactado e 512 MiB por diretório de caches gerenciados. Arquivos em uso no Windows/concorrença podem impedir exclusão imediata; cache não é criptografado e contém texto, coordenadas e imagens derivados dos PDFs, apenas no perfil local. Pode ser apagado sem perder progresso ou OCR.
- `cache_dir=False` permite desativação interna para diagnóstico/testes. Não foi criada preferência visual; aparência e demais modos permanecem iguais.

## Validação automatizada

O mesmo conjunto legado selecionado passou na reconstrução PDF-003 (46/46). Candidato: 58/58, incluindo 12 novos testes de cache. Foram usados Qt real offscreen, fixture real de PDF misto do repositório e fixtures sintéticas. Inclui:
- cache frio/quente sem nova extração; identidade após mudança de caminho; invalidação OCR, engine e conteúdo;
- PDF original intacto, paridade de capítulos, tabela, preservação de figuras, caracteres de origem, busca, mudanças de fonte/margem e OCR nativo/misto;
- ZIP truncado, página corrompida, erro de descompressão, diretório indisponível, cancelamento, origem alterada e cotas;
- regressões de contratos dos formatos, OCR, SQLite histórico, EPUB multilíngue e importações.

Execução reproduzível na raiz do projeto, com dependências Qt/PyMuPDF disponíveis:
```
python -m unittest -v tests.test_pdf004_structure_cache tests.test_pr2_step3_mixed_pdf tests.test_pr2_step3b_regression tests.test_pr2_step2_ocr_reflow tests.test_pr2_step2_runtime tests.test_multilingual tests.test_pr2_step5b_reconstruction tests.test_format_contract
```
No Linux, use QT_QPA_PLATFORM=offscreen e LOCALAPPDATA apontando para um diretório temporário. Os testes históricos exigem os arquivos versionados já existentes em samples/, tools/ e tests/.

## Benchmark

Consulte `benchmarks/results/PDF-004/comparison.md` e `report.json` para a medição independente final. Fixture sintética de 100 páginas com texto, rotação, tabelas, imagens e OCR. Sete pares em subprocessos separados, alternando A/B e B/A. Inclui cache de aplicação frio/quente, sem limpar cache do SO. Qt/PyMuPDF Linux não equivalem ao Windows com i3-9100. p95 com sete amostras é descritivo; o custo de criação do cache deve ser avaliado no QA final junto com o ganho em reaberturas. Nenhuma medição afirma aceleração para o PDF de 991 páginas.

| Métrica | PDF-003 reconstruída | PDF-004 fria | PDF-004 reabertura |
|---|---:|---:|---:|
| Tempo mediano | 1,285 s | 1,341 s (+4,4%) | 0,173 s (-86,5%) |
| p95 (descritivo) | 1,303 s | 1,383 s (+6,2%) | 0,177 s (-86,4%) |
| Pico RSS mediano | 109,855 MiB | 110,227 MiB (+0,3%) | 105,230 MiB (-4,2%) |
| Cache de aplicação | — | 0,519 MiB | 0,519 MiB |

Paridade exata em 15 campos, 28 execuções incluindo pré-baseline. Ganho em reabertura confirmado no cenário medido; a regressão p95 a frio supera o limite indicativo de 5%, por isso o status é **candidato, não aprovado no alvo**. A primeira abertura escreve o cache; repetições posteriores economizam a análise estrutural.

## Continuidade

- PDF-001: profiling concluído anteriormente.
- PDF-002: inconclusiva, sem aplicação.
- PDF-003: ganho medido anteriormente; base local reconstruída nesta sessão.
- PDF-004: implementada candidata, ganhos de reabertura medidos em Linux; QA manual pendente e aprovação de desempenho no alvo ainda não concedida.
- PDF-005: carregamento progressivo.
- PDF-006: índice espacial.
- PDF-007: Rust/PyO3.
- PDF-008: repaginação.
- PDF-009: QA comparativo final.

O checkpoint contém dois patches alternativos (não aplicar ambos): incremental sobre a base PDF-003 reconstruída, e acumulado sobre o commit estável 8baf3d4. Contém os arquivos de fonte modificados, testes e relatório independente. Não substitui uma release.
