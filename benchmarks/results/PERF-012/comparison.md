# Reader ComiX — benchmark A/B

Baseline: /workspace/scratch/aea299bd9311/perf10
Candidate: /workspace/scratch/aea299bd9311/perf12

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 556,216.000 | 553,942.000 | -0.4% |
| Source | lines | 10,401.000 | 10,350.000 | -0.5% |
| Source | files | 39.000 | 39.000 | +0.0% |
| Artifact | not measured (both paths required) | — | — | — |
| PERF-010 Qt startup and offline first uses | elapsed_s median | 0.517 | 0.469 | -9.1% |
| PERF-010 Qt startup and offline first uses | elapsed_s p95 | 0.682 | 0.531 | -22.2% |
| PERF-010 Qt startup and offline first uses | final_rss_bytes median | 125,902,848.000 | 126,320,640.000 | +0.3% |
| PERF-010 Qt startup and offline first uses | final_rss_bytes p95 | 126,128,128.000 | 126,533,632.000 | +0.3% |
| PERF-010 Qt startup and offline first uses | first_cbz_ms median | 14.576 | 11.529 | -20.9% |
| PERF-010 Qt startup and offline first uses | first_cbz_ms p95 | 21.652 | 14.369 | -33.6% |
| PERF-010 Qt startup and offline first uses | first_drive_dialog_ms median | 8.354 | 9.436 | +12.9% |
| PERF-010 Qt startup and offline first uses | first_drive_dialog_ms p95 | 11.043 | 10.372 | -6.1% |
| PERF-010 Qt startup and offline first uses | first_epub_ms median | 15.404 | 13.850 | -10.1% |
| PERF-010 Qt startup and offline first uses | first_epub_ms p95 | 29.505 | 15.211 | -48.4% |
| PERF-010 Qt startup and offline first uses | first_ocr_dialog_ms median | 28.988 | 29.858 | +3.0% |
| PERF-010 Qt startup and offline first uses | first_ocr_dialog_ms p95 | 35.418 | 41.184 | +16.3% |
| PERF-010 Qt startup and offline first uses | first_pdf_ms median | 22.784 | 17.320 | -24.0% |
| PERF-010 Qt startup and offline first uses | first_pdf_ms p95 | 34.044 | 27.529 | -19.1% |
| PERF-010 Qt startup and offline first uses | first_pdf_search_ms median | 8.375 | 8.395 | +0.2% |
| PERF-010 Qt startup and offline first uses | first_pdf_search_ms p95 | 10.257 | 8.782 | -14.4% |
| PERF-010 Qt startup and offline first uses | first_translation_panel_ms median | 17.914 | 18.015 | +0.6% |
| PERF-010 Qt startup and offline first uses | first_translation_panel_ms p95 | 29.429 | 19.034 | -35.3% |
| PERF-010 Qt startup and offline first uses | idle_rss_bytes median | 91,586,560.000 | 92,020,736.000 | +0.5% |
| PERF-010 Qt startup and offline first uses | idle_rss_bytes p95 | 91,893,760.000 | 92,205,056.000 | +0.3% |
| PERF-010 Qt startup and offline first uses | import_ms median | 121.425 | 117.037 | -3.6% |
| PERF-010 Qt startup and offline first uses | import_ms p95 | 147.934 | 147.416 | -0.3% |
| PERF-010 Qt startup and offline first uses | modules median | 234.000 | 234.000 | +0.0% |
| PERF-010 Qt startup and offline first uses | modules p95 | 234.000 | 234.000 | +0.0% |
| PERF-010 Qt startup and offline first uses | peak_tree_rss_bytes_sampled median | 125,820,928.000 | 126,885,888.000 | +0.8% |
| PERF-010 Qt startup and offline first uses | peak_tree_rss_bytes_sampled p95 | 131,158,016.000 | 134,656,000.000 | +2.7% |
| PERF-010 Qt startup and offline first uses | qt_pdf_at_start median | 0.000 | 0.000 | n/d |
| PERF-010 Qt startup and offline first uses | qt_pdf_at_start p95 | 0.000 | 0.000 | n/d |
| PERF-010 Qt startup and offline first uses | start_ms median | 310.158 | 280.779 | -9.5% |
| PERF-010 Qt startup and offline first uses | start_ms p95 | 396.071 | 320.174 | -19.2% |
| PERF-010 Qt startup and offline first uses | translation_at_start median | 0.000 | 0.000 | n/d |
| PERF-010 Qt startup and offline first uses | translation_at_start p95 | 0.000 | 0.000 | n/d |
| PERF-010 Qt startup and offline first uses | tree_cpu_s_sampled_lower_bound median | 0.480 | 0.460 | -4.2% |
| PERF-010 Qt startup and offline first uses | tree_cpu_s_sampled_lower_bound p95 | 0.660 | 0.510 | -22.7% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.

## PERF-012 — auditoria de código

Base PERF-010 b62e3a2cd6f700afa2b0be274e397dc9d5922a04. Sete pares alternados após aquecimento, mesmo Python 3.12.16 e PySide6 6.12.1 com Qt offscreen. A configuração start010.json reutiliza o cenário da PERF-010 e o hash da fixture representa o gerador start010.py. As cópias de trabalho contêm os 39 módulos de produção. Os hashes desses arquivos foram conferidos antes e depois do ensaio.

A remoção de 2.274 bytes e 51 linhas físicas corresponde a 33 linhas a menos ao excluir linhas vazias e inteiramente comentadas, e 37 instruções a menos na árvore sintática Python. Essas medidas não estimam o tamanho do instalador.

A compilação e os 73 testes selecionados passaram nas duas versões. As amostras de PDF e CBZ de leitura remota são sintéticas. Os três módulos de contratos estáticos que dependem do arquivo histórico indisponível ficaram fora da seleção. Em ensaio adicional com perfis temporários, as sete prioridades de migração de biblioteca legada preservaram os dados e os backups das etapas 4 e 7 após reabertura nas duas versões.

A mediana do início do controlador até a primeira exibição passou de 310,158 para 280,779 ms. O diálogo do Drive subiu de 8,354 para 9,436 ms em mediana, com p95 de 11,043 para 10,372 ms. O aumento de 1,082 ms e os demais tempos de primeira abertura exigem cautela devido à variabilidade de sete pares. A RAM inicial subiu 0,5%. A redução comprovada é a do código. Não foram aferidas autenticação, tradução, reconhecimento, inicialização do executável, instalação ou execução no Windows.
