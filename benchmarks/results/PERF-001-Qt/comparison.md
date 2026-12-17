# PERF-001 · JPEG em segundo plano

Base 61a3e97 com antecipação de bytes, candidato deste commit com QImage. Experimento CMX_PREFETCH=1, desligado por padrão. JPEG local até 6 MP e 8 MiB. Qt 6.12.1 Linux offscreen com QLabel a 1920×1080. O teste chama as APIs diretamente. Use compare.py com --config benchmarks/qt001.json --sample-ms 5 e CBZ padrão de make_fixture.py. Foram verificadas as primeiras 12 páginas, originais e redimensionadas, por hash em cada rodada, com pausa de 50 ms e cache aquecido. O tempo da sequência inclui validação e pausas. CPU e RAM incluem o teste. Fontes parciais, sem comparação de tamanho.

A primeira página continua síncrona. Navegação rápida pode aguardar o worker. Falta testar janela completa, saltos, modo duplo e RTL no Windows alvo. O modo contínuo mantém a política anterior.



Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Artifact | not measured (both paths required) | — | — | — |
| Qt JPEG | close_ms median | 0.160 | 0.157 | -1.3% |
| Qt JPEG | close_ms p95 | 0.413 | 0.224 | -45.9% |
| Qt JPEG | decode_scale_repaint_median_ms median | 29.459 | 2.686 | -90.9% |
| Qt JPEG | decode_scale_repaint_median_ms p95 | 31.365 | 3.094 | -90.1% |
| Qt JPEG | decode_scale_repaint_p95_ms median | 34.089 | 33.961 | -0.4% |
| Qt JPEG | decode_scale_repaint_p95_ms p95 | 69.324 | 41.699 | -39.8% |
| Qt JPEG | dispatch_median_ms median | 0.042 | 0.044 | +5.0% |
| Qt JPEG | dispatch_median_ms p95 | 0.048 | 0.048 | -0.6% |
| Qt JPEG | elapsed_s median | 2.125 | 1.851 | -12.9% |
| Qt JPEG | elapsed_s p95 | 2.244 | 1.887 | -15.9% |
| Qt JPEG | first_page_ms median | 33.612 | 33.956 | +1.0% |
| Qt JPEG | first_page_ms p95 | 69.324 | 34.821 | -49.8% |
| Qt JPEG | open_ms median | 0.918 | 0.935 | +1.9% |
| Qt JPEG | open_ms p95 | 3.046 | 2.881 | -5.4% |
| Qt JPEG | peak_tree_rss_bytes_sampled median | 159,080,448.000 | 160,419,840.000 | +0.8% |
| Qt JPEG | peak_tree_rss_bytes_sampled p95 | 159,432,704.000 | 160,661,504.000 | +0.8% |
| Qt JPEG | sequence_ms median | 1,267.729 | 960.992 | -24.2% |
| Qt JPEG | sequence_ms p95 | 1,337.417 | 995.270 | -25.6% |
| Qt JPEG | subsequent_median_ms median | 29.449 | 2.659 | -91.0% |
| Qt JPEG | subsequent_median_ms p95 | 30.979 | 3.061 | -90.1% |
| Qt JPEG | subsequent_p95_ms median | 34.035 | 3.126 | -90.8% |
| Qt JPEG | subsequent_p95_ms p95 | 37.826 | 41.699 | +10.2% |
| Qt JPEG | tree_cpu_s_sampled_lower_bound median | 1.900 | 1.950 | +2.6% |
| Qt JPEG | tree_cpu_s_sampled_lower_bound p95 | 2.010 | 1.990 | -1.0% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.