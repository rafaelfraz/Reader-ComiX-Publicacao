# PERF-001-Window

Base cc6e07c. Janela Reader em Qt 6.12.1 offscreen, CBZ sintético padrão, oito avanços com pausa de 60 ms, saltos, dupla e RTL. Hash das páginas exibidas igual nas 14 execuções. A antecipação JPEG local passa a ser padrão pelo ganho na navegação sequencial. CPU observada subiu 12,8%. CMX_PREFETCH=0 desativa. A primeira página e solicitações ainda pendentes podem bloquear. Falta validar no Windows alvo. Use benchmarks/window001.json com compare.py sem CMX_PREFETCH definido.

# Reader ComiX — benchmark A/B

Baseline: base
Candidate: work

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 538,604.000 | 538,828.000 | +0.0% |
| Source | lines | 10,065.000 | 10,069.000 | +0.0% |
| Source | files | 38.000 | 38.000 | +0.0% |
| Artifact | not measured (both paths required) | — | — | — |
| Reader | elapsed_s median | 2.015 | 1.760 | -12.7% |
| Reader | elapsed_s p95 | 2.149 | 1.975 | -8.1% |
| Reader | peak_tree_rss_bytes_sampled median | 279,191,552.000 | 284,450,816.000 | +1.9% |
| Reader | peak_tree_rss_bytes_sampled p95 | 280,834,048.000 | 284,925,952.000 | +1.5% |
| Reader | tree_cpu_s_sampled_lower_bound median | 1.640 | 1.850 | +12.8% |
| Reader | tree_cpu_s_sampled_lower_bound p95 | 1.750 | 2.020 | +15.4% |
| Reader | turn_ms median | 39.410 | 8.048 | -79.6% |
| Reader | turn_ms p95 | 41.596 | 9.030 | -78.3% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.
