# Reader ComiX — benchmark A/B

Baseline: perf5
Candidate: perf6

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 546,773.000 | 547,711.000 | +0.2% |
| Source | lines | 10,263.000 | 10,282.000 | +0.2% |
| Source | files | 38.000 | 38.000 | +0.0% |
| Artifact | not measured (both paths required) | — | — | — |
| PERF-006 300-page archive sequential and local-random reads | archive_open_max_ms median | 2.284 | 1.546 | -32.3% |
| PERF-006 300-page archive sequential and local-random reads | archive_open_max_ms p95 | 2.840 | 2.139 | -24.7% |
| PERF-006 300-page archive sequential and local-random reads | archive_open_median_ms median | 1.706 | 1.095 | -35.8% |
| PERF-006 300-page archive sequential and local-random reads | archive_open_median_ms p95 | 1.861 | 1.144 | -38.5% |
| PERF-006 300-page archive sequential and local-random reads | elapsed_s median | 0.552 | 0.388 | -29.7% |
| PERF-006 300-page archive sequential and local-random reads | elapsed_s p95 | 0.570 | 0.468 | -18.0% |
| PERF-006 300-page archive sequential and local-random reads | local_random_archive_open_calls median | 1,200.000 | 300.000 | -75.0% |
| PERF-006 300-page archive sequential and local-random reads | local_random_archive_open_calls p95 | 1,200.000 | 300.000 | -75.0% |
| PERF-006 300-page archive sequential and local-random reads | local_random_read_median_ms median | 0.217 | 0.001 | -99.6% |
| PERF-006 300-page archive sequential and local-random reads | local_random_read_median_ms p95 | 0.227 | 0.001 | -99.6% |
| PERF-006 300-page archive sequential and local-random reads | local_random_read_total_ms median | 247.589 | 71.463 | -71.1% |
| PERF-006 300-page archive sequential and local-random reads | local_random_read_total_ms p95 | 252.185 | 74.076 | -70.6% |
| PERF-006 300-page archive sequential and local-random reads | peak_tree_rss_bytes_sampled median | 87,482,368.000 | 88,375,296.000 | +1.0% |
| PERF-006 300-page archive sequential and local-random reads | peak_tree_rss_bytes_sampled p95 | 87,515,136.000 | 88,494,080.000 | +1.1% |
| PERF-006 300-page archive sequential and local-random reads | sequential_archive_open_calls median | 300.000 | 300.000 | +0.0% |
| PERF-006 300-page archive sequential and local-random reads | sequential_archive_open_calls p95 | 300.000 | 300.000 | +0.0% |
| PERF-006 300-page archive sequential and local-random reads | sequential_read_median_ms median | 0.269 | 0.266 | -1.5% |
| PERF-006 300-page archive sequential and local-random reads | sequential_read_median_ms p95 | 0.277 | 0.274 | -0.9% |
| PERF-006 300-page archive sequential and local-random reads | sequential_read_total_ms median | 70.063 | 72.220 | +3.1% |
| PERF-006 300-page archive sequential and local-random reads | sequential_read_total_ms p95 | 73.428 | 88.472 | +20.5% |
| PERF-006 300-page archive sequential and local-random reads | tree_cpu_s_sampled_lower_bound median | 0.540 | 0.360 | -33.3% |
| PERF-006 300-page archive sequential and local-random reads | tree_cpu_s_sampled_lower_bound p95 | 0.550 | 0.450 | -18.2% |
| PERF-006 stored CBR local-random reads | elapsed_s median | 0.143 | 0.143 | +0.1% |
| PERF-006 stored CBR local-random reads | elapsed_s p95 | 0.163 | 0.164 | +0.5% |
| PERF-006 stored CBR local-random reads | entry_opens median | 1,000.000 | 500.000 | -50.0% |
| PERF-006 stored CBR local-random reads | entry_opens p95 | 1,000.000 | 500.000 | -50.0% |
| PERF-006 stored CBR local-random reads | peak_tree_rss_bytes_sampled median | 31,711,232.000 | 31,248,384.000 | -1.5% |
| PERF-006 stored CBR local-random reads | peak_tree_rss_bytes_sampled p95 | 31,727,616.000 | 31,293,440.000 | -1.4% |
| PERF-006 stored CBR local-random reads | stored_cbr_ms median | 21.456 | 11.658 | -45.7% |
| PERF-006 stored CBR local-random reads | stored_cbr_ms p95 | 24.618 | 12.618 | -48.7% |
| PERF-006 stored CBR local-random reads | tree_cpu_s_sampled_lower_bound median | 0.130 | 0.120 | -7.7% |
| PERF-006 stored CBR local-random reads | tree_cpu_s_sampled_lower_bound p95 | 0.140 | 0.140 | +0.0% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.
