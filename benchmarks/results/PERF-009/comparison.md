# Reader ComiX — benchmark A/B

Baseline: 1fe5763efa959363df1eccbdab6a1d76eabdac3f
Candidate: PERF-009

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 552,590.000 | 555,460.000 | +0.5% |
| Source | lines | 10,409.000 | 10,463.000 | +0.5% |
| Source | files | 39.000 | 39.000 | +0.0% |
| Artifact | not measured (both paths required) | — | — | — |
| PERF-009 incremental Qt scan of 10000 local paths | changed_key_calls median | 10,001.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | changed_key_calls p95 | 10,001.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | changed_lag_p95_ms median | 153.929 | 11.701 | -92.4% |
| PERF-009 incremental Qt scan of 10000 local paths | changed_lag_p95_ms p95 | 168.815 | 18.501 | -89.0% |
| PERF-009 incremental Qt scan of 10000 local paths | changed_ms median | 518.030 | 88.372 | -82.9% |
| PERF-009 incremental Qt scan of 10000 local paths | changed_ms p95 | 590.999 | 101.544 | -82.8% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_key_calls median | 10,001.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_key_calls p95 | 10,001.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_lag_p95_ms median | 164.788 | 17.414 | -89.4% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_lag_p95_ms p95 | 206.699 | 26.318 | -87.3% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_ms median | 520.884 | 121.095 | -76.8% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_ms p95 | 576.711 | 138.969 | -75.9% |
| PERF-009 incremental Qt scan of 10000 local paths | elapsed_s median | 2.679 | 0.924 | -65.5% |
| PERF-009 incremental Qt scan of 10000 local paths | elapsed_s p95 | 2.869 | 1.029 | -64.1% |
| PERF-009 incremental Qt scan of 10000 local paths | index_bytes median | 0.000 | 1,032,192.000 | n/d |
| PERF-009 incremental Qt scan of 10000 local paths | index_bytes p95 | 0.000 | 1,032,192.000 | n/d |
| PERF-009 incremental Qt scan of 10000 local paths | offline_key_calls median | 1.000 | 1.000 | +0.0% |
| PERF-009 incremental Qt scan of 10000 local paths | offline_key_calls p95 | 1.000 | 1.000 | +0.0% |
| PERF-009 incremental Qt scan of 10000 local paths | offline_lag_p95_ms median | 0.884 | 0.922 | +4.3% |
| PERF-009 incremental Qt scan of 10000 local paths | offline_lag_p95_ms p95 | 1.073 | 1.012 | -5.6% |
| PERF-009 incremental Qt scan of 10000 local paths | offline_ms median | 12.856 | 12.653 | -1.6% |
| PERF-009 incremental Qt scan of 10000 local paths | offline_ms p95 | 13.216 | 12.875 | -2.6% |
| PERF-009 incremental Qt scan of 10000 local paths | peak_tree_rss_bytes_sampled median | 108,838,912.000 | 111,788,032.000 | +2.7% |
| PERF-009 incremental Qt scan of 10000 local paths | peak_tree_rss_bytes_sampled p95 | 109,113,344.000 | 112,365,568.000 | +3.0% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_key_calls median | 10,001.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_key_calls p95 | 10,001.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_lag_p95_ms median | 151.711 | 11.109 | -92.7% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_lag_p95_ms p95 | 172.434 | 15.676 | -90.9% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_ms median | 516.721 | 63.898 | -87.6% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_ms p95 | 554.859 | 66.436 | -88.0% |
| PERF-009 incremental Qt scan of 10000 local paths | tree_cpu_s_sampled_lower_bound median | 2.660 | 0.880 | -66.9% |
| PERF-009 incremental Qt scan of 10000 local paths | tree_cpu_s_sampled_lower_bound p95 | 2.870 | 0.970 | -66.2% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_key_calls median | 10,001.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_key_calls p95 | 10,001.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_lag_p95_ms median | 161.997 | 10.969 | -93.2% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_lag_p95_ms p95 | 178.478 | 27.617 | -84.5% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_ms median | 513.131 | 57.407 | -88.8% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_ms p95 | 543.892 | 82.621 | -84.8% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.

## Escopo e limites

Amostra gerada por scan009.py (hash do gerador no JSON). Cada processo Qt offscreen cria 100 subpastas com 100 arquivos CBZ vazios em cada uma, em disco temporário. A janela permanece oculta e a geração de capas fica parada. A primeira varredura começa sem índice próprio. Não houve limpeza do cache do sistema operacional. A segunda varredura usa os mesmos dados. Na terceira, cada pasta perde um arquivo, ganha um novo e tem um renomeado e outro modificado. Cada operação corresponde a 1% dos títulos.

Os testes comparam conjuntos de caminhos e carimbos dos modificados. A pasta é temporariamente renomeada para simular desconexão e depois restaurada. O progresso e o marcador de um título permanecem salvos, e o banco principal passa na verificação de integridade. O tamanho do índice é medido após reconexão e depende do comprimento dos caminhos. As chamadas contadas são apenas as de Library.key. A leitura dos metadados de cada entrada continua necessária.

O atraso p95 usa os prazos de 5 ms do QTimer durante cada varredura e inclui atrasos até o fim da atualização da estante. A amostra de prazos é pequena nos cenários curtos. Não mede renderização de capas, tempo de inicialização do Windows ou comportamento em HD físico. O RSS e a CPU abrangem todo o processo, inclusive criação e remoção dos arquivos temporários.
