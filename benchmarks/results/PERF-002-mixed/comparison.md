# Reader ComiX — benchmark A/B

Baseline: e9449a8
Candidate: eb75bdf

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 538,828.000 | 540,170.000 | +0.2% |
| Source | lines | 10,069.000 | 10,098.000 | +0.3% |
| Source | files | 38.000 | 38.000 | +0.0% |
| Artifact | not measured (both paths required) | — | — | — |
| Mixed raster cache, 64 MiB | elapsed_s median | 0.287 | 0.287 | +0.0% |
| Mixed raster cache, 64 MiB | elapsed_s p95 | 0.308 | 0.308 | -0.1% |
| Mixed raster cache, 64 MiB | peak_cache_entries median | 3.000 | 3.000 | +0.0% |
| Mixed raster cache, 64 MiB | peak_cache_entries p95 | 3.000 | 3.000 | +0.0% |
| Mixed raster cache, 64 MiB | peak_pre_enforce_cache_bytes median | 63,640,000.000 | 58,840,000.000 | -7.5% |
| Mixed raster cache, 64 MiB | peak_pre_enforce_cache_bytes p95 | 63,640,000.000 | 58,840,000.000 | -7.5% |
| Mixed raster cache, 64 MiB | peak_settled_cache_bytes median | 63,640,000.000 | 58,840,000.000 | -7.5% |
| Mixed raster cache, 64 MiB | peak_settled_cache_bytes p95 | 63,640,000.000 | 58,840,000.000 | -7.5% |
| Mixed raster cache, 64 MiB | peak_tree_rss_bytes_sampled median | 130,527,232.000 | 130,519,040.000 | -0.0% |
| Mixed raster cache, 64 MiB | peak_tree_rss_bytes_sampled p95 | 130,818,048.000 | 130,756,608.000 | -0.0% |
| Mixed raster cache, 64 MiB | sequence_ms median | 86.995 | 85.372 | -1.9% |
| Mixed raster cache, 64 MiB | sequence_ms p95 | 100.173 | 99.844 | -0.3% |
| Mixed raster cache, 64 MiB | source_pixmap_calls median | 100.000 | 100.000 | +0.0% |
| Mixed raster cache, 64 MiB | source_pixmap_calls p95 | 100.000 | 100.000 | +0.0% |
| Mixed raster cache, 64 MiB | tree_cpu_s_sampled_lower_bound median | 0.270 | 0.270 | +0.0% |
| Mixed raster cache, 64 MiB | tree_cpu_s_sampled_lower_bound p95 | 0.280 | 0.290 | +3.6% |
| Mixed raster cache, 64 MiB | visible_cache_hits median | 100.000 | 100.000 | +0.0% |
| Mixed raster cache, 64 MiB | visible_cache_hits p95 | 100.000 | 100.000 | +0.0% |
| Mixed raster cache, 64 MiB | visible_cache_misses median | 0.000 | 0.000 | n/d |
| Mixed raster cache, 64 MiB | visible_cache_misses p95 | 0.000 | 0.000 | n/d |
| Mixed raster cache, 128 MiB | elapsed_s median | 0.306 | 0.306 | +0.0% |
| Mixed raster cache, 128 MiB | elapsed_s p95 | 0.448 | 0.308 | -31.3% |
| Mixed raster cache, 128 MiB | peak_cache_entries median | 3.000 | 3.000 | +0.0% |
| Mixed raster cache, 128 MiB | peak_cache_entries p95 | 3.000 | 3.000 | +0.0% |
| Mixed raster cache, 128 MiB | peak_pre_enforce_cache_bytes median | 63,640,000.000 | 63,640,000.000 | +0.0% |
| Mixed raster cache, 128 MiB | peak_pre_enforce_cache_bytes p95 | 63,640,000.000 | 63,640,000.000 | +0.0% |
| Mixed raster cache, 128 MiB | peak_settled_cache_bytes median | 63,640,000.000 | 63,640,000.000 | +0.0% |
| Mixed raster cache, 128 MiB | peak_settled_cache_bytes p95 | 63,640,000.000 | 63,640,000.000 | +0.0% |
| Mixed raster cache, 128 MiB | peak_tree_rss_bytes_sampled median | 130,383,872.000 | 130,326,528.000 | -0.0% |
| Mixed raster cache, 128 MiB | peak_tree_rss_bytes_sampled p95 | 130,617,344.000 | 130,576,384.000 | -0.0% |
| Mixed raster cache, 128 MiB | sequence_ms median | 91.536 | 93.219 | +1.8% |
| Mixed raster cache, 128 MiB | sequence_ms p95 | 211.359 | 98.405 | -53.4% |
| Mixed raster cache, 128 MiB | source_pixmap_calls median | 100.000 | 100.000 | +0.0% |
| Mixed raster cache, 128 MiB | source_pixmap_calls p95 | 100.000 | 100.000 | +0.0% |
| Mixed raster cache, 128 MiB | tree_cpu_s_sampled_lower_bound median | 0.280 | 0.290 | +3.6% |
| Mixed raster cache, 128 MiB | tree_cpu_s_sampled_lower_bound p95 | 0.430 | 0.290 | -32.6% |
| Mixed raster cache, 128 MiB | visible_cache_hits median | 100.000 | 100.000 | +0.0% |
| Mixed raster cache, 128 MiB | visible_cache_hits p95 | 100.000 | 100.000 | +0.0% |
| Mixed raster cache, 128 MiB | visible_cache_misses median | 0.000 | 0.000 | n/d |
| Mixed raster cache, 128 MiB | visible_cache_misses p95 | 0.000 | 0.000 | n/d |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.

Teste adicional do candidato em Linux Qt offscreen com cache002.py --mixed --moves 10000 --budget-mib 64. São pixmaps sintéticos de tamanhos variados. O teste acelerado não mede uma hora de leitura nem o uso real no Windows. O arquivo CBZ do runner não participa deste cenário.

BENCH_METRICS {"source_pixmap_calls": 10000, "visible_cache_hits": 10000, "visible_cache_misses": 0, "peak_settled_cache_bytes": 58840000, "peak_pre_enforce_cache_bytes": 58840000, "peak_cache_entries": 3, "sequence_ms": 20216.233181999996}
10001 visits verified; 10000/10000 target cache hits
