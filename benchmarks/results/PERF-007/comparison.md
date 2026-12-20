# Reader ComiX — benchmark A/B

Baseline: /workspace/scratch/aea299bd9311/perf6
Candidate: /workspace/scratch/aea299bd9311/perf7

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 547,711.000 | 550,265.000 | +0.5% |
| Source | lines | 10,282.000 | 10,358.000 | +0.7% |
| Source | files | 38.000 | 39.000 | +2.6% |
| Artifact | not measured (both paths required) | — | — | — |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | deadline_lag_max_ms median | 102.376 | 12.678 | -87.6% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | deadline_lag_max_ms p95 | 136.242 | 14.120 | -89.6% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | deadline_lag_p95_ms median | 92.376 | 9.120 | -90.1% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | deadline_lag_p95_ms p95 | 126.242 | 10.565 | -91.6% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | dispatch_ms median | 95.329 | 0.521 | -99.5% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | dispatch_ms p95 | 105.772 | 0.572 | -99.5% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | elapsed_s median | 0.664 | 0.560 | -15.6% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | elapsed_s p95 | 0.755 | 0.634 | -16.0% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | page_bytes_p95_ms median | 0.103 | 0.327 | +216.9% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | page_bytes_p95_ms p95 | 0.185 | 0.767 | +313.8% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | peak_tree_rss_bytes_sampled median | 99,840,000.000 | 99,987,456.000 | +0.1% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | peak_tree_rss_bytes_sampled p95 | 100,102,144.000 | 100,204,544.000 | +0.1% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | rescan_then_switch_ms median | 89.847 | 12.893 | -85.7% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | rescan_then_switch_ms p95 | 134.683 | 13.218 | -90.2% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | scan_total_ms median | 95.341 | 110.100 | +15.5% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | scan_total_ms p95 | 105.785 | 124.089 | +17.3% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | ticks median | 2.000 | 21.000 | +950.0% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | ticks p95 | 2.000 | 23.000 | +1050.0% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | tree_cpu_s_sampled_lower_bound median | 0.650 | 0.540 | -16.9% |
| PERF-007 Qt scan and library switch, 3000 local CBZ entries | tree_cpu_s_sampled_lower_bound p95 | 0.740 | 0.610 | -17.6% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.

## Leitura dos resultados

A base é a PERF-006, revisão f034794fc4c6601f657a3386b2b6d12afbaf4122. O candidato é a cópia local da PERF-007. O hash de fixture corresponde ao gerador scan007.py. O teste usa Qt 6.12.1 offscreen, SQLite temporário, um CBZ de dez imagens JPEG sintéticas e 3.000 nomes locais vinculados ao mesmo arquivo. A janela fica oculta, sem geração de capas. Os testes de estante, capas, pastas e descartes de resultados obsoletos passaram em ambas as cópias, 16 por versão.

O QTimer tenta ler uma página a cada 5 ms. Cada prazo vencido até o próximo callback contribui para o atraso p95, inclusive se o Qt agrupar vários eventos. O teste inclui a varredura e uma nova solicitação seguida de troca imediata de pasta. A métrica de troca inclui a espera até a nova lista ficar pronta. O retorno de rescan mede só a chamada inicial.

A varredura completa demorou 14,76 ms a mais na mediana. O atraso p95 caiu 83,26 ms. A versão anterior só conseguiu executar duas leituras por rodada. A candidata executou 21 na mediana. Por isso o p95 de leitura de bytes tem amostras desiguais, com aumento de 0,224 ms. Falta validar navegação e renderização no Windows e pastas grandes em HD. O resultado exige revisão antes da aprovação.
