# Reader ComiX — benchmark A/B

Baseline: 2.1.0 (797dd688081471d592e6b036860d0f525b2db9a5)
Candidate: 2.1.1 após PERF-012 (d2ce247b1b8df65694f202dd70c864ec5a8c02e9)

Environment: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical cores; 9.7 GiB RAM.

Repeats: 5. Negative delta means lower, not necessarily better.

| Scope | Metric | Baseline | Candidate | Delta |
|---|---|---:|---:|---:|
| Source | bytes | 535,719.000 | 553,942.000 | +3.4% |
| Source | lines | 9,995.000 | 10,350.000 | +3.6% |
| Source | files | 38.000 | 39.000 | +2.6% |
| Artifact | not measured (both paths required) | — | — | — |
| PERF-010 Qt startup and offline first uses | elapsed_s median | 0.634 | 0.534 | -15.9% |
| PERF-010 Qt startup and offline first uses | elapsed_s p95 | 0.692 | 0.559 | -19.2% |
| PERF-010 Qt startup and offline first uses | final_rss_bytes median | 132,087,808.000 | 126,410,752.000 | -4.3% |
| PERF-010 Qt startup and offline first uses | final_rss_bytes p95 | 132,186,112.000 | 126,537,728.000 | -4.3% |
| PERF-010 Qt startup and offline first uses | first_cbz_ms median | 17.478 | 12.299 | -29.6% |
| PERF-010 Qt startup and offline first uses | first_cbz_ms p95 | 28.652 | 13.822 | -51.8% |
| PERF-010 Qt startup and offline first uses | first_drive_dialog_ms median | 13.886 | 9.770 | -29.6% |
| PERF-010 Qt startup and offline first uses | first_drive_dialog_ms p95 | 15.352 | 10.840 | -29.4% |
| PERF-010 Qt startup and offline first uses | first_epub_ms median | 15.268 | 13.881 | -9.1% |
| PERF-010 Qt startup and offline first uses | first_epub_ms p95 | 16.829 | 16.574 | -1.5% |
| PERF-010 Qt startup and offline first uses | first_ocr_dialog_ms median | 29.180 | 30.535 | +4.6% |
| PERF-010 Qt startup and offline first uses | first_ocr_dialog_ms p95 | 35.530 | 34.610 | -2.6% |
| PERF-010 Qt startup and offline first uses | first_pdf_ms median | 38.794 | 17.867 | -53.9% |
| PERF-010 Qt startup and offline first uses | first_pdf_ms p95 | 73.730 | 55.505 | -24.7% |
| PERF-010 Qt startup and offline first uses | first_pdf_search_ms median | 8.412 | 9.344 | +11.1% |
| PERF-010 Qt startup and offline first uses | first_pdf_search_ms p95 | 10.161 | 11.424 | +12.4% |
| PERF-010 Qt startup and offline first uses | first_translation_panel_ms median | 6.351 | 18.556 | +192.2% |
| PERF-010 Qt startup and offline first uses | first_translation_panel_ms p95 | 7.687 | 22.104 | +187.6% |
| PERF-010 Qt startup and offline first uses | idle_rss_bytes median | 100,306,944.000 | 92,106,752.000 | -8.2% |
| PERF-010 Qt startup and offline first uses | idle_rss_bytes p95 | 100,384,768.000 | 92,241,920.000 | -8.1% |
| PERF-010 Qt startup and offline first uses | import_ms median | 147.192 | 128.517 | -12.7% |
| PERF-010 Qt startup and offline first uses | import_ms p95 | 155.960 | 166.972 | +7.1% |
| PERF-010 Qt startup and offline first uses | modules median | 259.000 | 234.000 | -9.7% |
| PERF-010 Qt startup and offline first uses | modules p95 | 259.000 | 234.000 | -9.7% |
| PERF-010 Qt startup and offline first uses | peak_tree_rss_bytes_sampled median | 131,809,280.000 | 126,709,760.000 | -3.9% |
| PERF-010 Qt startup and offline first uses | peak_tree_rss_bytes_sampled p95 | 134,668,288.000 | 131,604,480.000 | -2.3% |
| PERF-010 Qt startup and offline first uses | qt_pdf_at_start median | 1.000 | 0.000 | -100.0% |
| PERF-010 Qt startup and offline first uses | qt_pdf_at_start p95 | 1.000 | 0.000 | -100.0% |
| PERF-010 Qt startup and offline first uses | start_ms median | 384.326 | 309.185 | -19.6% |
| PERF-010 Qt startup and offline first uses | start_ms p95 | 427.444 | 346.984 | -18.8% |
| PERF-010 Qt startup and offline first uses | translation_at_start median | 1.000 | 0.000 | -100.0% |
| PERF-010 Qt startup and offline first uses | translation_at_start p95 | 1.000 | 0.000 | -100.0% |
| PERF-010 Qt startup and offline first uses | tree_cpu_s_sampled_lower_bound median | 0.600 | 0.500 | -16.7% |
| PERF-010 Qt startup and offline first uses | tree_cpu_s_sampled_lower_bound p95 | 0.660 | 0.540 | -18.2% |
| PERF-008 SQLite 10000 titles | annotations_read_p95_ms median | 0.069 | 0.094 | +36.4% |
| PERF-008 SQLite 10000 titles | annotations_read_p95_ms p95 | 0.102 | 0.149 | +45.8% |
| PERF-008 SQLite 10000 titles | backup_wal_bytes median | 86,552.000 | 86,552.000 | +0.0% |
| PERF-008 SQLite 10000 titles | backup_wal_bytes p95 | 86,552.000 | 86,552.000 | +0.0% |
| PERF-008 SQLite 10000 titles | busy_timeout_ms median | 5,000.000 | 5,000.000 | +0.0% |
| PERF-008 SQLite 10000 titles | busy_timeout_ms p95 | 5,000.000 | 5,000.000 | +0.0% |
| PERF-008 SQLite 10000 titles | db_bytes median | 2,826,240.000 | 2,822,144.000 | -0.1% |
| PERF-008 SQLite 10000 titles | db_bytes p95 | 2,830,336.000 | 2,826,240.000 | -0.1% |
| PERF-008 SQLite 10000 titles | elapsed_s median | 1.242 | 0.468 | -62.3% |
| PERF-008 SQLite 10000 titles | elapsed_s p95 | 1.263 | 0.552 | -56.3% |
| PERF-008 SQLite 10000 titles | first_100_p95_ms median | 12.294 | 0.109 | -99.1% |
| PERF-008 SQLite 10000 titles | first_100_p95_ms p95 | 12.395 | 0.146 | -98.8% |
| PERF-008 SQLite 10000 titles | import_10000_ms median | 552.634 | 230.445 | -58.3% |
| PERF-008 SQLite 10000 titles | import_10000_ms p95 | 598.455 | 260.838 | -56.4% |
| PERF-008 SQLite 10000 titles | peak_tree_rss_bytes_sampled median | 31,858,688.000 | 25,763,840.000 | -19.1% |
| PERF-008 SQLite 10000 titles | peak_tree_rss_bytes_sampled p95 | 33,349,632.000 | 27,238,400.000 | -18.3% |
| PERF-008 SQLite 10000 titles | progress_p95_ms median | 0.122 | 0.090 | -26.4% |
| PERF-008 SQLite 10000 titles | progress_p95_ms p95 | 0.160 | 0.129 | -19.4% |
| PERF-008 SQLite 10000 titles | search_100_p95_ms median | 13.704 | 6.070 | -55.7% |
| PERF-008 SQLite 10000 titles | search_100_p95_ms p95 | 22.875 | 11.780 | -48.5% |
| PERF-008 SQLite 10000 titles | tree_cpu_s_sampled_lower_bound median | 1.220 | 0.450 | -63.1% |
| PERF-008 SQLite 10000 titles | tree_cpu_s_sampled_lower_bound p95 | 1.230 | 0.540 | -56.1% |
| PERF-009 incremental Qt scan of 10000 local paths | changed_key_calls median | 10,000.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | changed_key_calls p95 | 10,000.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | changed_lag_p95_ms median | 467.028 | 14.077 | -97.0% |
| PERF-009 incremental Qt scan of 10000 local paths | changed_lag_p95_ms p95 | 479.657 | 16.779 | -96.5% |
| PERF-009 incremental Qt scan of 10000 local paths | changed_ms median | 492.051 | 97.023 | -80.3% |
| PERF-009 incremental Qt scan of 10000 local paths | changed_ms p95 | 509.688 | 97.895 | -80.8% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_key_calls median | 10,000.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_key_calls p95 | 10,000.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_lag_p95_ms median | 473.280 | 15.784 | -96.7% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_lag_p95_ms p95 | 485.219 | 20.075 | -95.9% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_ms median | 500.402 | 116.189 | -76.8% |
| PERF-009 incremental Qt scan of 10000 local paths | cold_ms p95 | 515.234 | 138.659 | -73.1% |
| PERF-009 incremental Qt scan of 10000 local paths | elapsed_s median | 2.562 | 0.856 | -66.6% |
| PERF-009 incremental Qt scan of 10000 local paths | elapsed_s p95 | 2.636 | 0.920 | -65.1% |
| PERF-009 incremental Qt scan of 10000 local paths | index_bytes median | 0.000 | 1,032,192.000 | n/d |
| PERF-009 incremental Qt scan of 10000 local paths | index_bytes p95 | 0.000 | 1,032,192.000 | n/d |
| PERF-009 incremental Qt scan of 10000 local paths | offline_key_calls median | 0.000 | 1.000 | n/d |
| PERF-009 incremental Qt scan of 10000 local paths | offline_key_calls p95 | 0.000 | 1.000 | n/d |
| PERF-009 incremental Qt scan of 10000 local paths | offline_ms median | 0.854 | 12.599 | +1374.6% |
| PERF-009 incremental Qt scan of 10000 local paths | offline_ms p95 | 0.869 | 12.773 | +1369.1% |
| PERF-009 incremental Qt scan of 10000 local paths | peak_tree_rss_bytes_sampled median | 108,310,528.000 | 101,781,504.000 | -6.0% |
| PERF-009 incremental Qt scan of 10000 local paths | peak_tree_rss_bytes_sampled p95 | 108,482,560.000 | 102,150,144.000 | -5.8% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_key_calls median | 10,000.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_key_calls p95 | 10,000.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_lag_p95_ms median | 471.861 | 11.116 | -97.6% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_lag_p95_ms p95 | 513.709 | 13.279 | -97.4% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_ms median | 496.881 | 56.117 | -88.7% |
| PERF-009 incremental Qt scan of 10000 local paths | reconnected_ms p95 | 543.731 | 68.281 | -87.4% |
| PERF-009 incremental Qt scan of 10000 local paths | tree_cpu_s_sampled_lower_bound median | 2.540 | 0.820 | -67.7% |
| PERF-009 incremental Qt scan of 10000 local paths | tree_cpu_s_sampled_lower_bound p95 | 2.610 | 0.890 | -65.9% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_key_calls median | 10,000.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_key_calls p95 | 10,000.000 | 102.000 | -99.0% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_lag_p95_ms median | 441.881 | 11.755 | -97.3% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_lag_p95_ms p95 | 445.728 | 12.706 | -97.1% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_ms median | 466.895 | 56.757 | -87.8% |
| PERF-009 incremental Qt scan of 10000 local paths | warm_ms p95 | 470.743 | 67.707 | -85.6% |
| PERF-006 300-page archive sequential and local-random reads | archive_open_max_ms median | 2.840 | 1.457 | -48.7% |
| PERF-006 300-page archive sequential and local-random reads | archive_open_max_ms p95 | 3.292 | 2.785 | -15.4% |
| PERF-006 300-page archive sequential and local-random reads | archive_open_median_ms median | 1.798 | 1.069 | -40.5% |
| PERF-006 300-page archive sequential and local-random reads | archive_open_median_ms p95 | 2.631 | 2.020 | -23.2% |
| PERF-006 300-page archive sequential and local-random reads | elapsed_s median | 0.578 | 0.349 | -39.7% |
| PERF-006 300-page archive sequential and local-random reads | elapsed_s p95 | 0.635 | 0.636 | +0.1% |
| PERF-006 300-page archive sequential and local-random reads | local_random_archive_open_calls median | 1,200.000 | 300.000 | -75.0% |
| PERF-006 300-page archive sequential and local-random reads | local_random_archive_open_calls p95 | 1,200.000 | 300.000 | -75.0% |
| PERF-006 300-page archive sequential and local-random reads | local_random_read_median_ms median | 0.216 | 0.001 | -99.6% |
| PERF-006 300-page archive sequential and local-random reads | local_random_read_median_ms p95 | 0.260 | 0.001 | -99.6% |
| PERF-006 300-page archive sequential and local-random reads | local_random_read_total_ms median | 247.043 | 71.238 | -71.2% |
| PERF-006 300-page archive sequential and local-random reads | local_random_read_total_ms p95 | 282.559 | 123.093 | -56.4% |
| PERF-006 300-page archive sequential and local-random reads | peak_tree_rss_bytes_sampled median | 87,498,752.000 | 88,317,952.000 | +0.9% |
| PERF-006 300-page archive sequential and local-random reads | peak_tree_rss_bytes_sampled p95 | 87,523,328.000 | 88,596,480.000 | +1.2% |
| PERF-006 300-page archive sequential and local-random reads | sequential_archive_open_calls median | 300.000 | 300.000 | +0.0% |
| PERF-006 300-page archive sequential and local-random reads | sequential_archive_open_calls p95 | 300.000 | 300.000 | +0.0% |
| PERF-006 300-page archive sequential and local-random reads | sequential_read_median_ms median | 0.268 | 0.260 | -2.9% |
| PERF-006 300-page archive sequential and local-random reads | sequential_read_median_ms p95 | 0.315 | 0.367 | +16.8% |
| PERF-006 300-page archive sequential and local-random reads | sequential_read_total_ms median | 69.732 | 67.560 | -3.1% |
| PERF-006 300-page archive sequential and local-random reads | sequential_read_total_ms p95 | 91.979 | 106.171 | +15.4% |
| PERF-006 300-page archive sequential and local-random reads | tree_cpu_s_sampled_lower_bound median | 0.570 | 0.330 | -42.1% |
| PERF-006 300-page archive sequential and local-random reads | tree_cpu_s_sampled_lower_bound p95 | 0.620 | 0.630 | +1.6% |
| PERF-006 stored CBR local-random reads | elapsed_s median | 0.144 | 0.143 | -0.8% |
| PERF-006 stored CBR local-random reads | elapsed_s p95 | 0.145 | 0.167 | +15.1% |
| PERF-006 stored CBR local-random reads | entry_opens median | 1,000.000 | 500.000 | -50.0% |
| PERF-006 stored CBR local-random reads | entry_opens p95 | 1,000.000 | 500.000 | -50.0% |
| PERF-006 stored CBR local-random reads | peak_tree_rss_bytes_sampled median | 31,719,424.000 | 31,043,584.000 | -2.1% |
| PERF-006 stored CBR local-random reads | peak_tree_rss_bytes_sampled p95 | 31,723,520.000 | 31,244,288.000 | -1.5% |
| PERF-006 stored CBR local-random reads | stored_cbr_ms median | 20.075 | 11.544 | -42.5% |
| PERF-006 stored CBR local-random reads | stored_cbr_ms p95 | 20.890 | 14.720 | -29.5% |
| PERF-006 stored CBR local-random reads | tree_cpu_s_sampled_lower_bound median | 0.120 | 0.120 | +0.0% |
| PERF-006 stored CBR local-random reads | tree_cpu_s_sampled_lower_bound p95 | 0.120 | 0.160 | +33.3% |

**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound from observed process samples. Short-lived subprocesses and transient peaks can be missed. Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.

The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), feature parity, distribution contents and scenario-specific targets before approving.

## PERF-011 — comparação direta das versões

Cada cenário teve um aquecimento descartado e cinco pares em ordem alternada. Os 50 processos medidos terminaram com código zero. O ambiente compartilhado executou Python 3.12.16 e Qt 6.12.1 fora da tela. Os hashes Git acima identificam as cópias de código usadas, sem metadados Git locais. A contagem inclui somente os módulos Python em reader_comix. Após a limpeza da PERF-012, a candidata ainda tem 355 linhas e 18.223 bytes adicionais frente à 2.1.0.

- A mediana da abertura caiu de 384,33 para 309,19 ms. A medição começa antes da importação do controlador e termina quando a janela processa os primeiros eventos. Exclui a inicialização do interpretador. A primeira abertura da tradução acrescentou 12,21 ms, a do OCR acrescentou 1,36 ms e a primeira busca PDF acrescentou 0,93 ms. Foram abertos os diálogos sem executar serviços externos.
- A varredura usa 100 subpastas e 10 mil CBZ vazios. São 100 adições, 100 remoções, 100 renomeações e 100 modificações. A indisponibilidade simulada demorou 11,75 ms adicionais para ser reconhecida. A reconexão preservou o marcador e o progresso. O índice ocupou 1.032.192 bytes nesse cenário.
- O SQLite usa 10 mil registros sintéticos. A medição de inclusão compara chamadas unitárias com a API em lote, sem cópia de arquivos nem processamento de capas. A mediana do p95 de leitura de anotações aumentou de 0,069 para 0,094 ms. Os testes verificam backup, reabertura e integridade.
- O CBZ reúne 300 páginas JPEG e 1.200 releituras locais. O CBR usa RAR4 sem compressão. Os dois cenários conferem os bytes, sem medir renderização. O pico amostrado de RAM no ensaio de CBZ cresceu 0,9%.
- Os tempos são locais e sujeitos à carga concorrente do ambiente. As medições não certificam o PC do usuário, um HD físico ou o instalador Windows. Não há comparação de tamanho de pacotes neste ensaio.

### Reprodução

Gere o arquivo sintético com o mesmo ambiente e use o comparador na raiz da revisão que contém os scripts. Para reproduzir a contagem de código, os dois diretórios medidos devem conter apenas a pasta reader_comix de cada revisão.

```sh
python benchmarks/archive006.py --make-fixture a011.cbz
python benchmarks/compare.py --baseline original210 --candidate perf12 --fixture a011.cbz --config benchmarks/consolidated011.json --repeats 5 --out benchmarks/results/PERF-011
```
