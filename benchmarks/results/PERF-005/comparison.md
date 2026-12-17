# Reader ComiX — benchmark A/B

Baseline: 0dc47c1
Candidate: PERF-005

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 542,839.000 | 546,773.000 | +0.7% |
| Source | lines | 10,169.000 | 10,263.000 | +0.9% |
| Source | files | 38.000 | 38.000 | +0.0% |
| Artifact | not measured (both paths required) | — | — | — |
| PERF-005 cover generation with varied synthetic JPEGs | cover_bytes_median median | 99,471.000 | 51,991.000 | -47.7% |
| PERF-005 cover generation with varied synthetic JPEGs | cover_bytes_median p95 | 99,471.000 | 51,991.000 | -47.7% |
| PERF-005 cover generation with varied synthetic JPEGs | cover_bytes_total median | 1,127,677.000 | 631,385.000 | -44.0% |
| PERF-005 cover generation with varied synthetic JPEGs | cover_bytes_total p95 | 1,127,677.000 | 631,385.000 | -44.0% |
| PERF-005 cover generation with varied synthetic JPEGs | elapsed_s median | 1.163 | 0.900 | -22.6% |
| PERF-005 cover generation with varied synthetic JPEGs | elapsed_s p95 | 1.238 | 1.123 | -9.4% |
| PERF-005 cover generation with varied synthetic JPEGs | peak_tree_rss_bytes_sampled median | 101,027,840.000 | 100,974,592.000 | -0.1% |
| PERF-005 cover generation with varied synthetic JPEGs | peak_tree_rss_bytes_sampled p95 | 102,711,296.000 | 101,519,360.000 | -1.2% |
| PERF-005 cover generation with varied synthetic JPEGs | quality_mae_mean median | 2.537 | 2.855 | +12.6% |
| PERF-005 cover generation with varied synthetic JPEGs | quality_mae_mean p95 | 2.537 | 2.855 | +12.6% |
| PERF-005 cover generation with varied synthetic JPEGs | quality_psnr_db_mean median | 35.723 | 34.822 | -2.5% |
| PERF-005 cover generation with varied synthetic JPEGs | quality_psnr_db_mean p95 | 35.723 | 34.822 | -2.5% |
| PERF-005 cover generation with varied synthetic JPEGs | quality_psnr_db_min median | 33.639 | 32.350 | -3.8% |
| PERF-005 cover generation with varied synthetic JPEGs | quality_psnr_db_min p95 | 33.639 | 32.350 | -3.8% |
| PERF-005 cover generation with varied synthetic JPEGs | tree_cpu_s_sampled_lower_bound median | 1.170 | 0.900 | -23.1% |
| PERF-005 cover generation with varied synthetic JPEGs | tree_cpu_s_sampled_lower_bound p95 | 1.220 | 1.120 | -8.2% |
| PERF-005 cover generation with varied synthetic JPEGs | worker_cover_max_ms median | 67.156 | 29.283 | -56.4% |
| PERF-005 cover generation with varied synthetic JPEGs | worker_cover_max_ms p95 | 88.289 | 45.349 | -48.6% |
| PERF-005 cover generation with varied synthetic JPEGs | worker_cover_median_ms median | 37.790 | 15.913 | -57.9% |
| PERF-005 cover generation with varied synthetic JPEGs | worker_cover_median_ms p95 | 47.285 | 20.631 | -56.4% |
| PERF-005 cover generation with varied synthetic JPEGs | worker_total_ms median | 481.630 | 215.316 | -55.3% |
| PERF-005 cover generation with varied synthetic JPEGs | worker_total_ms p95 | 542.625 | 261.045 | -51.9% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.

## Interpretação

Base 0dc47c1, candidato JPEG qualidade 96. O lote contém 12 quadrinhos CBZ de uma página com JPEG sintético. A geração da miniatura é medida no método run do worker, sem fila ou banco. RSS e CPU do processo incluem a comparação de qualidade. Reproduzir com covers005.py --make-fixture covers005.zip e compare.py --config benchmarks/covers005.json --fixture covers005.zip.

O erro médio absoluto aumentou de 2,537 para 2,855 em escala de 0 a 255. A diferença de PSNR médio foi de -0,90 dB em relação à referência Pillow Lanczos. A variação percentual de dB da tabela genérica não representa perda percentual de qualidade. Validar letras e traços em capas reais antes de liberar. O programa mantém as capas existentes até que o arquivo mude ou a miniatura precise ser recriada.

O orçamento CMX_COVER_CACHE_MIB (256 MiB por padrão) remove primeiro miniaturas registradas mais antigas, fora da varredura ativa. É um limite flexível. A pasta ativa pode ultrapassá-lo. Arquivos sem registro não entram na limpeza. O tamanho do ZIP portátil não foi medido.
