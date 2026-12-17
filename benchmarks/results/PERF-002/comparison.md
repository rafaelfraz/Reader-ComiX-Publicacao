# PERF-002

Base após PERF-001-Window. ContinuousView com uma página visível simulada, QPixmaps sintéticos, 50 avanços e 50 retornos. O arquivo CBZ identificado pelo runner não é usado neste cenário. Use benchmarks/cache002.json. CMX_CACHE_MIB=64 seleciona o limite econômico, padrão 128. Reserva estimada antes da decodificação. Imagens de tamanho desconhecido ou visíveis podem ultrapassar o limite. RSS inclui o processo Qt. Falta validar sessões longas e tamanhos variados no Windows.

# Reader ComiX — benchmark A/B

Baseline: work
Candidate: next

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 538,828.000 | 540,170.000 | +0.2% |
| Source | lines | 10,069.000 | 10,098.000 | +0.3% |
| Source | files | 38.000 | 38.000 | +0.0% |
| Artifact | not measured (both paths required) | — | — | — |
| Cache 64 MiB | elapsed_s median | 0.310 | 0.273 | -11.8% |
| Cache 64 MiB | elapsed_s p95 | 0.400 | 0.301 | -24.8% |
| Cache 64 MiB | peak_cache_entries median | 2.000 | 2.000 | +0.0% |
| Cache 64 MiB | peak_cache_entries p95 | 2.000 | 2.000 | +0.0% |
| Cache 64 MiB | peak_pre_enforce_cache_bytes median | 72,000,000.000 | 48,000,000.000 | -33.3% |
| Cache 64 MiB | peak_pre_enforce_cache_bytes p95 | 72,000,000.000 | 48,000,000.000 | -33.3% |
| Cache 64 MiB | peak_settled_cache_bytes median | 48,000,000.000 | 48,000,000.000 | +0.0% |
| Cache 64 MiB | peak_settled_cache_bytes p95 | 48,000,000.000 | 48,000,000.000 | +0.0% |
| Cache 64 MiB | peak_tree_rss_bytes_sampled median | 134,979,584.000 | 111,075,328.000 | -17.7% |
| Cache 64 MiB | peak_tree_rss_bytes_sampled p95 | 135,188,480.000 | 111,353,856.000 | -17.6% |
| Cache 64 MiB | sequence_ms median | 115.199 | 89.030 | -22.7% |
| Cache 64 MiB | sequence_ms p95 | 211.456 | 98.280 | -53.5% |
| Cache 64 MiB | source_pixmap_calls median | 100.000 | 100.000 | +0.0% |
| Cache 64 MiB | source_pixmap_calls p95 | 100.000 | 100.000 | +0.0% |
| Cache 64 MiB | tree_cpu_s_sampled_lower_bound median | 0.300 | 0.260 | -13.3% |
| Cache 64 MiB | tree_cpu_s_sampled_lower_bound p95 | 0.390 | 0.290 | -25.6% |
| Cache 64 MiB | visible_cache_hits median | 100.000 | 100.000 | +0.0% |
| Cache 64 MiB | visible_cache_hits p95 | 100.000 | 100.000 | +0.0% |
| Cache 64 MiB | visible_cache_misses median | 0.000 | 0.000 | n/d |
| Cache 64 MiB | visible_cache_misses p95 | 0.000 | 0.000 | n/d |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.
