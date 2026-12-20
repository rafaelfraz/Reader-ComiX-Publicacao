# Reader ComiX — benchmark A/B

Baseline: 0b713c0
Candidate: PERF-004

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 541,180.000 | 542,839.000 | +0.3% |
| Source | lines | 10,126.000 | 10,169.000 | +0.4% |
| Source | files | 38.000 | 38.000 | +0.0% |
| Artifact | not measured (both paths required) | — | — | — |
| PERF-004 library grid 10000 books | clear_search_ms median | 181.874 | 70.248 | -61.4% |
| PERF-004 library grid 10000 books | clear_search_ms p95 | 207.291 | 74.717 | -64.0% |
| PERF-004 library grid 10000 books | elapsed_s median | 0.936 | 0.594 | -36.5% |
| PERF-004 library grid 10000 books | elapsed_s p95 | 0.999 | 0.676 | -32.3% |
| PERF-004 library grid 10000 books | peak_checkpoint_rss_bytes median | 95,092,736.000 | 84,353,024.000 | -11.3% |
| PERF-004 library grid 10000 books | peak_checkpoint_rss_bytes p95 | 95,371,264.000 | 84,836,352.000 | -11.0% |
| PERF-004 library grid 10000 books | peak_tree_rss_bytes_sampled median | 95,105,024.000 | 84,353,024.000 | -11.3% |
| PERF-004 library grid 10000 books | peak_tree_rss_bytes_sampled p95 | 95,481,856.000 | 84,836,352.000 | -11.1% |
| PERF-004 library grid 10000 books | populate_ms median | 215.436 | 73.715 | -65.8% |
| PERF-004 library grid 10000 books | populate_ms p95 | 237.980 | 78.535 | -67.0% |
| PERF-004 library grid 10000 books | scroll_last_ms median | 0.914 | 1.179 | +29.0% |
| PERF-004 library grid 10000 books | scroll_last_ms p95 | 1.034 | 1.474 | +42.6% |
| PERF-004 library grid 10000 books | search_ms median | 208.453 | 180.823 | -13.3% |
| PERF-004 library grid 10000 books | search_ms p95 | 237.610 | 209.598 | -11.8% |
| PERF-004 library grid 10000 books | selection_ms median | 0.676 | 0.830 | +22.7% |
| PERF-004 library grid 10000 books | selection_ms p95 | 0.917 | 1.121 | +22.2% |
| PERF-004 library grid 10000 books | tree_cpu_s_sampled_lower_bound median | 0.900 | 0.580 | -35.6% |
| PERF-004 library grid 10000 books | tree_cpu_s_sampled_lower_bound p95 | 0.980 | 0.650 | -33.7% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.

## Escopo e decisão

Base 0b713c0 e candidato deste commit. Qt offscreen em Linux, janela 1280 × 800. O cenário usa caminhos simulados, sem varredura de disco ou decodificação de 10 mil capas. O CBZ indicado pelo executor não participa do cenário. A seleção e o salto ao fim excederam o limiar relativo de 5%, com diferenças medianas de +0,154 e +0,265 ms. Mantemos a alteração na branch de teste pelo ganho de 141,7 ms ao montar a grade e pela redução de memória. Confirmar fluidez da rolagem com capas reais no Windows antes de liberar. Sem medição de tamanho de distribuição.
