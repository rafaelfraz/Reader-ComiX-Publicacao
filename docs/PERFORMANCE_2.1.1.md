# Reader Comix 2.1.1 — Performance Update

## Baseline e escopo

Base: `reader-comix-2.1.0` (commit `797dd688081471d592e6b036860d0f525b2db9a5`).
Branch de trabalho: `reader-comix-2.1.1-performance`.
Alvo mínimo: Windows x64, Intel Core i3-9100 (4 núcleos/4 threads), 8 GiB de RAM, SSD, tela 1920×1080. Repetir em HDD como cenário secundário. Não pressupor GPU dedicada.
Manter interface, recursos, compatibilidade local/remota, biblioteca, progresso, anotações, OCR, tradução, exportação e qualidade visual. Não alterar originais. Não publicar uma release antes dos testes.

### Inventário observado no GitHub (16/12/2026)

| Artefato | Baseline |
|---|---:|
| Portable.zip v2.1.0 (asset publicado) | 163.431.638 bytes / 155,86 MiB |
| Setup.exe v2.1.0 (asset publicado) | 121.682.215 bytes / 116,05 MiB |
| Código Python da aplicação (reader_comix/ + main.py, tamanho Git) | 536.841 bytes |
| legacy_app.py | 170.119 bytes (31,7% do Python da aplicação) |
| Arquivos rastreados (somatório sem compressão) | 15.631.965 bytes |
| samples/ (rastreados) | 13.342.542 bytes |
| tests/ (rastreados) | 1.586.393 bytes |

A soma Git não é o tamanho do ZIP oficial. O stage atual copia somente a aplicação, runtime, ferramentas, launcher e avisos; retirar amostras/testes do repositório não reduzirá o ZIP portátil. Não remover fixtures de regressão. O tamanho do payload extraído, importações, RSS, CPU e latência ainda não foram aferidos. Esses números não são benchmarks de execução.

## Metas propostas, não medidas

- Inicialização até 3 s no SSD (janela utilizável; frio/quente separados).
- RSS em repouso até 150 MiB; leitura usual até 350 MiB; pico intensivo até 600 MiB, incluindo processos auxiliares, e reportar memória privada quando disponível; reavaliar após baseline.
- Página previamente carregada p95 ≤ 100 ms. Medir também primeira página, leitura sem cache e atraso do event loop p95 durante importação.
- Bibliotecas 100, 1.000 e 10.000 títulos, navegação fluida, sem crescimento de memória contínuo.
- CPU estática abaixo de 2% da capacidade total da máquina (medição após estabilizar por 30 s).
- Meta aspiracional: reduzir o Portable.zip em 15–25% (116,9–132,5 MiB), sem retirar funcionalidades; comparar instalação completa e componentes opcionais separadamente. Reduzir código duplicado, sem perseguir LOC às custas da clareza.
- Nenhuma regressão funcional. Meta de ganho por intervenção: ≥10% na métrica-alvo quando significativa e sem piora >5% nas demais; revisitar resultados ruidosos. Limites são critérios propostos, sujeitos à baseline.

## Backlog: os 10 itens

Cada item recebe commit/PR isolado, medições imediatamente antes e depois, mais comparação acumulada com 2.1.0. Medir na mesma máquina e com mesma configuração. O estado abaixo é baseado em inspeção estática do código, não execução.

| ID / prioridade | Estado observado | Alteração proposta | Critério e cenário |
|---|---|---|---|
| PERF-001 P0 — Lazy loading | `formats/comic.py:ComicArchive` lê uma página sob demanda; `ui/widgets.py:ContinuousView.load_nearby` limita a região visível; `legacy_app.py:Reader.load_display` decodifica páginas solicitadas na GUI | Unificar contrato de aquisição por página, request assíncrona cancelável, prioridade atual > próxima > anterior. Guardar apenas a janela útil, deduplicar pedidos e descartar resultados de geração anterior. Não compartilhar objetos de PDF/Qt entre threads sem contrato seguro. | CBZ 300 páginas, sequencial e saltos; medir primeira página, p95 troca, pico RSS; seleção, dupla/RTL e contínuo corretos. |
| PERF-002 P0 — Cache limitado | `ContinuousView.enforce_cache_budget` estima 4 bytes/pixel, limite 128 MiB, preserva visíveis e remove distantes; pode exceder o orçamento nas páginas visíveis | Cache central por chave documento/página/escala/filtro; contabilidade incremental aproximada por bytes, LRU ponderado com pin da atual, 64/128 MiB perfis, cancelar prefetch sob pressão; distinguir original/exportação e raster exibido. Tiles para páginas gigantes. | 100 trocas + leitura por 60 min; RSS, taxa de hit, latência, ausência de vazamentos; visíveis não desaparecem. |
| PERF-003 P0 — Raster adaptativo | `ComicArchive.pixmap` decodifica completa; contínuo reduz a 8 MP só depois; `PdfBook.page_size` limita 16 MP e `Reader.render` limita exibição a 24 MP | Decodificar com `QImageReader`/scaledSize quando codec suportar e limitar dimensões/pixels antes de alocar; JPEG reduzido, PDF renderizar direto na resolução útil, escala por viewport/DPR; zoom solicita resolução superior; exportação e seleção mantêm coordenadas de origem. | 2K/4K, página longa, zoom 200%, PDF; medir pico RSS/tempo e comparar imagem, cores, texto, coordenadas e exportação. |
| PERF-004 P0 — Virtualização da biblioteca | `ui/home.py:populate` usa QListWidget, cria todos os itens e ícones dos resultados e reconstrói na mudança | Migrar para QListView + QAbstractListModel e manter CoverDelegate; lotes/fetchMore, carregar ícones visíveis e preservar foco, seleção, pesquisa, pastas, menu e tecla. Delay de busca, não reconstruir tudo ao atualizar uma capa. | 10 mil títulos numa pasta, busca/rolagem; monitorar RSS, latência e tempos de layout; contagem e ordem idênticas. |
| PERF-005 P1 — Miniaturas persistentes | `cover_cache` SQLite e PNG de 300×400; stamp de mtime/tamanho, worker CBZ e descarte de conclusão antiga implementados | Limite de disco configurável (proposta 256 MiB), limpar somente arquivos comprovadamente gerenciados e órfãos, cache versionado por dimensões/codec, avaliar WebP/JPEG para capas opacas sem diferença perceptível; evitar duplicar ferramentas. Priorizar visíveis. | 1.000 capas, partida fria/quente; tamanho cache, tempo geração, chamadas de leitura; invalidação por alteração e mudança de caminho. |
| PERF-006 P1 — Descompactação sob demanda | `formats/comic.py` usa ZipFile/RarFile e `read_page_bytes` limitado a 64 MiB; `cloud/ranges.py` e remote_books já existem | Evitar leituras/copias repetidas, benchmark ZIP e RAR sólido/não sólido, preservar suporte a streams remotos e fallback 7-Zip. Limites de contagem/dimensões e proteção de entradas malformadas; não extrair archive completo; preservar erros claros e fechamento. | CBZ/RAR real, acesso aleatório, remoto simulado; tempo, I/O, RSS, bytes de rede; testes de formatos e limites. |
| PERF-007 P0 — Tarefas em segundo plano | `ui/cover_workers.py` QImage e pool de um worker; PDF/EPUB cover e `load_display`/continuum ainda têm trabalho síncrono; `rescan` varre na GUI | Workers limitados a 1–2, prioridades e cancelamento com geração; substituir fila list.pop(0) por deque; mover leitura/metadata/decodificação segura; PDF/EPUB criar documentos no thread proprietário ou processo isolado quando necessário; QPixmap/widgets e conexão SQLite de GUI só em GUI; encerrar tarefas em fechamento. | Importação + leitura simultânea; medir p95 atraso loop GUI, CPU, página e tempo de cancelamento; sem chamadas GUI fora da thread. |
| PERF-008 P1 — SQLite | `storage/library.py` já possui índices de marcadores, destaques e recência; `books()` faz SELECT * fetchall; `rescan` carrega todos livros/capas | EXPLAIN QUERY PLAN antes de novos índices; projeção por colunas, paginação por chave, transações em lote, medir WAL/busy_timeout com conexões por thread e políticas de checkpoint; migrar schema de forma aditiva e testar backup/reabertura. | 10 mil títulos, pesquisa, progresso/annotations; p95 consulta, tempo importação, db/WAL bytes; integridade e migração de dados. |
| PERF-009 P1 — Indexação incremental | `home.py:rescan` percorre os.walk e stat a cada varredura; já reconhece capas válidas pelo stamp | Snapshot persistente de caminhos, mtime_ns, tamanho; varredura em lotes fora da GUI, atualização apenas de novos/modificados/removidos; não interpretar pasta offline/erro de acesso como exclusão; watchdog só se necessário, fallback manual. | 10 mil títulos, adicionar/remover/renomear 1%; medir varredura a frio/quente, chamadas, atraso GUI; detectar alterações e proteger dados. |
| PERF-010 P1 — Imports sob demanda | `main.py` importa legacy_app só após verify-bundle; módulos OCR/PDF/EPUB importados via legacy, QPdfDocument e Pillow parcialmente lazy, cloud opcional | Medir importtime, isolar factories/registry de formatos, deferir painéis, OCR, tradução/cloud e recursos de PDF/EPUB até uso, sem alterar tipos/contratos; medir primeira abertura opcional também; evitar carregar IA no startup. | Startup frio/quente, RSS idle e primeira utilização de cada recurso; todos os formatos e bundle offline funcionam. |

O perfil econômico será uma configuração transversal (64 MiB cache, 1 worker, prefetch 1, animações reduzidas); equilibrado (128 MiB, 1–2 workers, prefetch 1–2). Ajustar após medições.

## PERF-011 — Reduzir fonte e pacote

1. Medir composição do payload real por diretório, extensão e dependência (Qt, Python, PDF, WebEngine, Pillow, PyMuPDF, Google, 7-Zip e Tesseract); registrar bytes descompactados e compressão por arquivo. A build atual usa Python embutido, lock com hashes, bundle offline, distribuição NSIS e ZIP.
2. `packaging/windows/stage.py`: avaliar runtime Qt mínimo via módulos/plugins realmente necessários, recursos e traduções não utilizados, bibliotecas duplicadas MSVC e dados OCR/documentos; **não** remover DLL, plugin, metadado, recurso ou licença por extensão/nome sem validar os imports e runtime. Descobrir se PySide6_Addons/WebEngine exigidos pelo uso real; validar PDF/EPUB/Drive/OCR/tradução em máquina limpa. Observar que stage já elimina documentos discovery não Drive e pycache do código.
3. Comparar ZIP deflate nível 6 vs 9, mesmos bytes/arquivos, tempo de compactação/descompactação e verificação SHA256. Evitar UPX por padrão. Não trocar .zip por .7z como única distribuição.
4. Se bundle único offline continuar grande, oferecer ZIP essencial e pacote adicional opcional somente mediante decisão do mantenedor, com tamanho total e instalação offline documentados. Não declarar ganho contando recursos omitidos.
5. Auditar `legacy_app.py` e `ui/theme.py` via AST, detectar funções duplicadas e imports não usados, separar componentes com contratos; eliminar apenas redundância comprovada. Trackeie bytes e linhas não vazias de Python e Rust separadamente e somados; não apagar testes/comentários necessários, não minificar fonte.
6. Build por versão, lock e ferramentas fixos; comparar Portable.zip, Setup.exe, payload extraído. Executar smoke e testes existentes da instalação/portable, operação offline, hashes, desinstalação sem apagar dados. Meta de 15–25% sujeita ao inventário do payload.

## PERF-012 — Rust / PyO3 incremental

Rust não substitui Qt, SQLite, PyMuPDF ou Pillow de forma automática: já são motores nativos. Um .pyd extra pode aumentar o pacote. A fronteira Python/Rust deve ser grossa, processando buffers/lotes e evitando copiar pixels repetidamente.

| Candidato | Evidência / hipótese | Experimento |
|---|---|---|
| `reading/fixed_paper.py:darken_scanned_paper` / `darken_neutral_paper` (primeiro) | Cria várias imagens/máscaras e filtros morfológicos; código já reduz máscaras a 1/4 em imagens grandes | Núcleo Rust para máscara/transformação de pixels e buffers reutilizados, release do GIL durante processamento, mesmo resultado visual ou tolerância pactuada nos testes. Medir RSS, tempo e p95 UI em scans. |
| `reading/filters.py:filter_pixmap` (segundo) | Conversões QPixmap→QImage→bytes→Pillow→RGB/RGBA→QImage implicam cópias; Pillow já executa operações nativas | Protótipo de kernels RGBA em Rust, preserve alfa, stride, strength e modos; medir com 2K/4K e 0/100% strength. Aceitar só ganho ponta a ponta, sem alteração imperceptível presumida. |
| Indexação em lote (terceiro, condicional) | `home.rescan` varre todos os arquivos; Python/OS I/O pode dominar | Experimento Rust depois do PERF-009, dados de arquivos em lote, mesma semântica Windows de links/path, Unicode e erros; manter gravações SQLite pelo Python. |
| CBZ (condicional) | ZipFile usa zlib nativa; risco de duplicar motor e aumentar pacote | Só se profiler comprovar gargalo de parsing/streaming. RAR, remoto e PDF não serão reescritos nesta versão inicialmente. |

Estrutura proposta: `native/comix_core/{Cargo.toml, Cargo.lock, pyproject.toml, src/lib.rs}`, adaptador Python `reader_comix/native.py`. PyO3 + maturin, wheel Windows x64 Python 3.12, build release, dependências mínimas/lock, avaliar LTO/strip e tamanho sem flags CPU que excluam o i3-9100. Backend Python continua disponível via feature flag/fallback e testes de paridade. Fiscalizar segurança de arquivos não confiáveis, limites de pixels, paths e panic; sem unsafe desnecessário. Adicionar native wheel ao bundle somente após validação de desempenho e tamanho. Não reescrever o programa inteiro.

## Ordem e gates

- Fase 0: fixar baseline, benchmark e relatório de composição do pacote, com execução local no alvo.
- Fase 1: PERF-001/002/003/007 (motor), em commits independentes; PERF-004/005 (biblioteca).
- Fase 2: PERF-006/008/009/010 (I/O, banco e startup).
- Fase 3: PERF-011 (refactor/pacote), PERF-012 (Rust com prova de ganho), cada experimento isolado.
- Fase 4: matriz de regressão Windows e comparação final com 2.1.0; release candidate separada. Atualizar versão, build, setup, smoke, workflow e notas em conjunto ao preparar release.

Agente de benchmark independente da implementação: bloqueia avanço quando testes falham, métricas não foram coletadas ou comparação é inválida; registra ganhos/regressões, não inventa dados. Benchmark aproximado na nuvem não certifica desempenho do i3-9100. Comparação final precisa da máquina alvo ou equivalente documentado, com laptop/desktop ligado à energia, mesmo armazenamento, SO e versões, mesmo dataset e modos. A cada item usar ordem A/B alternada e pelo menos cinco repetições, separar frio/quente, mediana e p95, arquivar saídas brutas e identificar SHA, configuração e artefatos.

## Checklist de liberação

- [ ] Baseline de execução 2.1.0 no alvo registrada
- [ ] 10 intervenções comparadas e revisadas individualmente
- [ ] Rust confirmado por paridade, benchmark e footprint
- [ ] ZIP e Setup menores com suporte funcional equivalente
- [ ] Regressões local/remoto, OCR, PDF (fixo/adaptado), EPUB, CBZ/CBR, tradução, exportação, anotações e dados preservados
- [ ] Teste de sessão longa e pacote em Windows limpo
- [ ] Comparativo acumulado + notas de release, autorização de publicação

Neste kickoff nenhum módulo de produção foi alterado e nenhum ganho de desempenho foi medido. A branch de trabalho e a infraestrutura de benchmark permitem validar antes de mudar comportamento.
