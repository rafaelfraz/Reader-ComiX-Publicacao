# Reader ComiX — benchmark A/B

Baseline: /workspace/scratch/aea299bd9311/perf9
Candidate: /workspace/scratch/aea299bd9311/perf10

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 555,460.000 | 556,216.000 | +0.1% |
| Source | lines | 10,463.000 | 10,401.000 | -0.6% |
| Source | files | 39.000 | 39.000 | +0.0% |
| Artifact | not measured (both paths required) | — | — | — |
| PERF-010 Qt startup and offline first uses | elapsed_s median | 0.530 | 0.469 | -11.6% |
| PERF-010 Qt startup and offline first uses | elapsed_s p95 | 0.753 | 0.630 | -16.3% |
| PERF-010 Qt startup and offline first uses | final_rss_bytes median | 132,603,904.000 | 125,898,752.000 | -5.1% |
| PERF-010 Qt startup and offline first uses | final_rss_bytes p95 | 132,759,552.000 | 125,997,056.000 | -5.1% |
| PERF-010 Qt startup and offline first uses | first_cbz_ms median | 13.341 | 11.808 | -11.5% |
| PERF-010 Qt startup and offline first uses | first_cbz_ms p95 | 28.208 | 25.972 | -7.9% |
| PERF-010 Qt startup and offline first uses | first_drive_dialog_ms median | 8.377 | 8.102 | -3.3% |
| PERF-010 Qt startup and offline first uses | first_drive_dialog_ms p95 | 9.152 | 9.605 | +5.0% |
| PERF-010 Qt startup and offline first uses | first_epub_ms median | 15.442 | 14.732 | -4.6% |
| PERF-010 Qt startup and offline first uses | first_epub_ms p95 | 22.394 | 17.485 | -21.9% |
| PERF-010 Qt startup and offline first uses | first_ocr_dialog_ms median | 27.406 | 28.090 | +2.5% |
| PERF-010 Qt startup and offline first uses | first_ocr_dialog_ms p95 | 39.186 | 30.971 | -21.0% |
| PERF-010 Qt startup and offline first uses | first_pdf_ms median | 21.546 | 18.242 | -15.3% |
| PERF-010 Qt startup and offline first uses | first_pdf_ms p95 | 70.030 | 69.411 | -0.9% |
| PERF-010 Qt startup and offline first uses | first_pdf_search_ms median | 8.170 | 8.116 | -0.7% |
| PERF-010 Qt startup and offline first uses | first_pdf_search_ms p95 | 30.263 | 10.819 | -64.2% |
| PERF-010 Qt startup and offline first uses | first_translation_panel_ms median | 6.101 | 17.986 | +194.8% |
| PERF-010 Qt startup and offline first uses | first_translation_panel_ms p95 | 7.008 | 20.685 | +195.2% |
| PERF-010 Qt startup and offline first uses | idle_rss_bytes median | 101,244,928.000 | 91,664,384.000 | -9.5% |
| PERF-010 Qt startup and offline first uses | idle_rss_bytes p95 | 101,400,576.000 | 91,881,472.000 | -9.4% |
| PERF-010 Qt startup and offline first uses | import_ms median | 117.863 | 113.372 | -3.8% |
| PERF-010 Qt startup and offline first uses | import_ms p95 | 182.242 | 160.642 | -11.9% |
| PERF-010 Qt startup and offline first uses | modules median | 268.000 | 234.000 | -12.7% |
| PERF-010 Qt startup and offline first uses | modules p95 | 268.000 | 234.000 | -12.7% |
| PERF-010 Qt startup and offline first uses | peak_tree_rss_bytes_sampled median | 135,716,864.000 | 129,257,472.000 | -4.8% |
| PERF-010 Qt startup and offline first uses | peak_tree_rss_bytes_sampled p95 | 137,371,648.000 | 134,418,432.000 | -2.1% |
| PERF-010 Qt startup and offline first uses | qt_pdf_at_start median | 1.000 | 0.000 | -100.0% |
| PERF-010 Qt startup and offline first uses | qt_pdf_at_start p95 | 1.000 | 0.000 | -100.0% |
| PERF-010 Qt startup and offline first uses | start_ms median | 341.065 | 277.565 | -18.6% |
| PERF-010 Qt startup and offline first uses | start_ms p95 | 484.860 | 373.179 | -23.0% |
| PERF-010 Qt startup and offline first uses | translation_at_start median | 1.000 | 0.000 | -100.0% |
| PERF-010 Qt startup and offline first uses | translation_at_start p95 | 1.000 | 0.000 | -100.0% |
| PERF-010 Qt startup and offline first uses | tree_cpu_s_sampled_lower_bound median | 0.520 | 0.450 | -13.5% |
| PERF-010 Qt startup and offline first uses | tree_cpu_s_sampled_lower_bound p95 | 0.720 | 0.620 | -13.9% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.

## Escopo e limites

Base PERF-009, commit 74352ccdbafae13fc03bf729cd730a81ba7ade08. Sete pares alternados após aquecimento. Cada amostra abre um novo processo com perfil vazio, Python 3.12.16, PySide6 6.12.1 e Qt offscreen. O hash da fixture é o do gerador start010.py. O tempo start_ms começa imediatamente antes da importação do controlador e termina após exibir a janela e processar eventos. Exclui o início do interpretador e do empacotador. O cache de disco do sistema não foi esvaziado. idle_rss_bytes mede o processo nesse mesmo instante.

O ensaio cria CBZ, PDF com texto selecionável e EPUB temporários. A ordem é CBZ, PDF, busca de palavra conhecida com verificação do resultado, painel de tradução, diálogo OCR, EPUB e diálogo Drive. Os diálogos são fechados automaticamente. O teste não executa reconhecimento, tradução, autenticação ou transferências online. final_rss_bytes mede a memória após essa sequência, antes do fechamento.

Na revisão final, a mediana da inicialização caiu de 341,065 para 277,565 ms e o RSS inicial diminuiu 9,5%. O RSS final recuou 5,1%. A primeira abertura do painel de tradução passou de 6,101 para 17,986 ms, acréscimo de 11,885 ms. A abertura do diálogo OCR acrescentou 0,684 ms. O custo da criação do cliente HTTP na primeira operação Ollama não está incluído. Os resultados não abrangem o instalador, o ZIP portátil ou o PC Windows.
