# Reader ComiX — benchmark A/B

Baseline: e015ccd589365a6d46b784722f35b9bc27fe2ec3
Candidate: /workspace/scratch/aea299bd9311/perf8

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 550,265.000 | 552,590.000 | +0.4% |
| Source | lines | 10,358.000 | 10,409.000 | +0.5% |
| Source | files | 39.000 | 39.000 | +0.0% |
| Artifact | not measured (both paths required) | — | — | — |
| PERF-008 SQLite 10000 titles | annotations_read_p95_ms median | 0.089 | 0.069 | -22.7% |
| PERF-008 SQLite 10000 titles | annotations_read_p95_ms p95 | 0.128 | 0.096 | -25.1% |
| PERF-008 SQLite 10000 titles | backup_wal_bytes median | 86,552.000 | 86,552.000 | +0.0% |
| PERF-008 SQLite 10000 titles | backup_wal_bytes p95 | 86,552.000 | 86,552.000 | +0.0% |
| PERF-008 SQLite 10000 titles | busy_timeout_ms median | 5,000.000 | 5,000.000 | +0.0% |
| PERF-008 SQLite 10000 titles | busy_timeout_ms p95 | 5,000.000 | 5,000.000 | +0.0% |
| PERF-008 SQLite 10000 titles | db_bytes median | 2,826,240.000 | 2,818,048.000 | -0.3% |
| PERF-008 SQLite 10000 titles | db_bytes p95 | 2,834,432.000 | 2,834,432.000 | +0.0% |
| PERF-008 SQLite 10000 titles | elapsed_s median | 1.286 | 0.469 | -63.6% |
| PERF-008 SQLite 10000 titles | elapsed_s p95 | 1.431 | 0.510 | -64.4% |
| PERF-008 SQLite 10000 titles | first_100_p95_ms median | 14.711 | 0.105 | -99.3% |
| PERF-008 SQLite 10000 titles | first_100_p95_ms p95 | 17.597 | 0.152 | -99.1% |
| PERF-008 SQLite 10000 titles | import_10000_ms median | 592.224 | 227.557 | -61.6% |
| PERF-008 SQLite 10000 titles | import_10000_ms p95 | 675.750 | 255.345 | -62.2% |
| PERF-008 SQLite 10000 titles | peak_tree_rss_bytes_sampled median | 31,862,784.000 | 25,731,072.000 | -19.2% |
| PERF-008 SQLite 10000 titles | peak_tree_rss_bytes_sampled p95 | 32,677,888.000 | 27,201,536.000 | -16.8% |
| PERF-008 SQLite 10000 titles | progress_p95_ms median | 0.160 | 0.094 | -41.2% |
| PERF-008 SQLite 10000 titles | progress_p95_ms p95 | 0.253 | 0.144 | -43.2% |
| PERF-008 SQLite 10000 titles | search_100_p95_ms median | 14.469 | 5.498 | -62.0% |
| PERF-008 SQLite 10000 titles | search_100_p95_ms p95 | 17.033 | 5.726 | -66.4% |
| PERF-008 SQLite 10000 titles | tree_cpu_s_sampled_lower_bound median | 1.270 | 0.440 | -65.4% |
| PERF-008 SQLite 10000 titles | tree_cpu_s_sampled_lower_bound p95 | 1.400 | 0.480 | -65.7% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.

## Escopo e limites

O gerador sql008.py cria 10 mil registros temporários com o mesmo horário de atualização para as consultas. O ensaio compara os 100 primeiros resultados de books() com books_page(limit=100). A busca anterior usa apenas o título. Todos os itens têm a mesma coleção e os resultados foram conferidos. O p95 de cada operação usa 21 chamadas por rodada. O plano da primeira consulta nas duas versões foi SCAN books USING INDEX idx_books_recent, sem ordenação temporária.

A importação mede o uso direto de add() em laço e add_many() em lote no armazenamento. Não inclui cópia de arquivos, widgets nem o fluxo de importação da interface. O RSS inclui a massa de testes e a lista completa usada para validar os resultados. A contagem do código foi recalculada após um ajuste de seleção na interface, fora do módulo medido.

O banco principal manteve journal_mode DELETE. Um backup separado foi aberto em WAL e recebeu 21 gravações antes de um checkpoint TRUNCATE, que zerou o arquivo WAL. Não houve teste de concorrência. Foram conferidos reabertura, integridade, chaves estrangeiras, progresso, opções, marcador e anotação. Pequenas diferenças no tamanho do banco variam conforme os identificadores aleatórios e a ocupação das páginas.
