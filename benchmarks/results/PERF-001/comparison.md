# PERF-001 · Leitura antecipada de CBZ local

Experimento desativado por padrão. Para testar no modo paginado, defina CMX_PREFETCH=1 antes de iniciar o aplicativo. Base 3a21f9a e candidato neste commit. Apenas módulos necessários ao teste, sem interface. A espera pelos bytes caiu, mas o custo de CPU observado aumentou. Aguardar validação de renderização e navegação real no Windows antes de ativar. A leitura em andamento pode bloquear navegação e fechamento até terminar.

CBZ sintético de 100 páginas gerado por make_fixture.py com valores padrão. Cache do sistema aquecido, pausa de 10 ms entre páginas. O RSS inclui as cópias para validação byte a byte. O probe chama prefetch diretamente quando disponível. Reproduzir com compare.py usando --config benchmarks/perf001.json --sample-ms 5 e as duas árvores de código.



Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 7. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Artifact | not measured (both paths required) | — | — | — |
| CBZ sequential | close_median_ms median | 0.012 | 0.148 | +1133.6% |
| CBZ sequential | close_median_ms p95 | 0.012 | 0.326 | +2537.5% |
| CBZ sequential | elapsed_s median | 1.105 | 1.102 | -0.3% |
| CBZ sequential | elapsed_s p95 | 1.127 | 1.115 | -1.0% |
| CBZ sequential | first_page_median_ms median | 0.265 | 0.265 | +0.1% |
| CBZ sequential | first_page_median_ms p95 | 0.926 | 0.875 | -5.5% |
| CBZ sequential | open_median_ms median | 0.918 | 0.919 | +0.0% |
| CBZ sequential | open_median_ms p95 | 1.281 | 1.110 | -13.4% |
| CBZ sequential | page_read_median_ms median | 0.171 | 0.007 | -96.1% |
| CBZ sequential | page_read_median_ms p95 | 0.192 | 0.007 | -96.3% |
| CBZ sequential | page_read_p95_ms median | 0.248 | 0.031 | -87.6% |
| CBZ sequential | page_read_p95_ms p95 | 0.409 | 0.038 | -90.7% |
| CBZ sequential | peak_tree_rss_bytes_sampled median | 43,671,552.000 | 44,933,120.000 | +2.9% |
| CBZ sequential | peak_tree_rss_bytes_sampled p95 | 43,675,648.000 | 44,937,216.000 | +2.9% |
| CBZ sequential | sequence_median_ms_including_pauses median | 1,019.531 | 1,011.457 | -0.8% |
| CBZ sequential | sequence_median_ms_including_pauses p95 | 1,027.557 | 1,013.817 | -1.3% |
| CBZ sequential | subsequent_page_median_ms median | 0.171 | 0.007 | -96.1% |
| CBZ sequential | subsequent_page_median_ms p95 | 0.192 | 0.007 | -96.3% |
| CBZ sequential | subsequent_page_p95_ms median | 0.248 | 0.031 | -87.6% |
| CBZ sequential | subsequent_page_p95_ms p95 | 0.409 | 0.038 | -90.7% |
| CBZ sequential | tree_cpu_s_sampled_lower_bound median | 0.090 | 0.110 | +22.2% |
| CBZ sequential | tree_cpu_s_sampled_lower_bound p95 | 0.120 | 0.120 | +0.0% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.