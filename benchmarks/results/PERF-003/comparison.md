# Reader ComiX — benchmark A/B

Baseline: 16c5042
Candidate: PERF-003

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 540,170.000 | 541,180.000 | +0.2% |
| Source | lines | 10,098.000 | 10,126.000 | +0.3% |
| Source | files | 38.000 | 38.000 | +0.0% |
| Artifact | not measured (both paths required) | — | — | — |
| PERF-003 ContinuousView raster 1280x800 | elapsed_s median | 1.154 | 0.499 | -56.8% |
| PERF-003 ContinuousView raster 1280x800 | elapsed_s p95 | 1.401 | 0.773 | -44.8% |
| PERF-003 ContinuousView raster 1280x800 | page_load_repaint_max_ms median | 641.151 | 186.025 | -71.0% |
| PERF-003 ContinuousView raster 1280x800 | page_load_repaint_max_ms p95 | 809.737 | 264.549 | -67.3% |
| PERF-003 ContinuousView raster 1280x800 | page_load_repaint_median_ms median | 73.735 | 23.413 | -68.2% |
| PERF-003 ContinuousView raster 1280x800 | page_load_repaint_median_ms p95 | 76.146 | 46.793 | -38.5% |
| PERF-003 ContinuousView raster 1280x800 | peak_cache_bytes median | 127,974,016.000 | 120,000,000.000 | -6.2% |
| PERF-003 ContinuousView raster 1280x800 | peak_cache_bytes p95 | 127,974,016.000 | 120,000,000.000 | -6.2% |
| PERF-003 ContinuousView raster 1280x800 | peak_tree_rss_bytes_sampled median | 290,140,160.000 | 191,426,560.000 | -34.0% |
| PERF-003 ContinuousView raster 1280x800 | peak_tree_rss_bytes_sampled p95 | 290,910,208.000 | 192,262,144.000 | -33.9% |
| PERF-003 ContinuousView raster 1280x800 | sequence_including_display_checks_ms median | 958.749 | 292.088 | -69.5% |
| PERF-003 ContinuousView raster 1280x800 | sequence_including_display_checks_ms p95 | 1,128.960 | 508.726 | -54.9% |
| PERF-003 ContinuousView raster 1280x800 | tree_cpu_s_sampled_lower_bound median | 1.490 | 0.510 | -65.8% |
| PERF-003 ContinuousView raster 1280x800 | tree_cpu_s_sampled_lower_bound p95 | 1.870 | 0.800 | -57.2% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.

Linux Qt 6.12.1 offscreen. Use make_fixture.py --width 4000 --height 6000 --pages 6 e compare.py --config benchmarks/raster003.json --sample-ms 5. A medição inclui o carregamento de vizinhas. Teste sintético de seis JPEGs com ajuste à página no modo contínuo. A prévia em meia resolução atende ao viewport testado. O zoom manual volta ao limite anterior de 8 MP do cache. A exportação usa a resolução original. Validar nitidez de letras em HQs reais, PDF e Windows separadamente.

Para testar no Windows, extraia o ZIP do código da branch e execute TESTAR_211_WINDOWS.bat com Python 3.12 x64 e internet. O script cria um ambiente virtual e banco de testes em %LOCALAPPDATA%\ReaderComix-211-Lab, grava os dois relatórios e abre o leitor. Não inclui 7-Zip ou Tesseract. O script ainda não foi executado no Windows.
