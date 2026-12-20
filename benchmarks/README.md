# Agente de benchmark — Reader ComiX 2.1.1

**Papel**: medir e auditar cada alteração independentemente de quem a implementou. Este runner não modifica o código das versões nem o banco pessoal do usuário. Ele recebe duas cópias de trabalho e produz dados de comparação, sem declarar automaticamente uma otimização aprovada.

## Execução

Use duas worktrees Git limpas, uma no commit anterior e outra no commit candidato. A referência acumulada é a branch `reader-comix-2.1.0`; anote também o SHA imutável. Instale as dependências específicas de cada versão em ambientes virtuais separados; use o Python 3.12 x64 de ambas. O executor necessita de psutil; o gerador da fixture usa Pillow.

```powershell
py -3.12 -m pip install -r benchmarks/requirements.txt pillow
py -3.12 benchmarks/make_fixture.py fixtures/comic.cbz
py -3.12 benchmarks/compare.py --baseline ../baseline --candidate ../candidate --baseline-python ../baseline/.venv/Scripts/python.exe --candidate-python ../candidate/.venv/Scripts/python.exe --fixture fixtures/comic.cbz --baseline-artifact ../baseline/release/ReaderComiX-2.1.0-Portable.zip --candidate-artifact ../candidate/release/ReaderComiX-2.1.1-Portable.zip --out reports/PERF-001 --repeats 7
```

Compare sempre com o mesmo fixture e ambiente, e repita o benchmark para comparar o candidato com a 2.1.0 original ao final. O runner alterna ordem A/B e B/A, efetua warmups descartados, usa processo separado com perfil temporário e salva `report.json` e `comparison.md`. A suite de regressão executa uma vez por versão. A saída do teste deve ser revisada também para verificar skips. Para comparar tamanho instalado ou Setup.exe, execute outra vez usando diretórios/pacotes equivalentes. Nunca compare ZIP de código-fonte com ZIP portable.

No Windows use conta de teste sem dados reais, pois QSettings pode acessar o registro do usuário mesmo quando os diretórios de perfil são isolados. Não forneça credenciais de Drive nem Ollama. Rode sem alterações simultâneas e mantenha o mesmo plano de energia e aplicativos ativos. Registre Windows, CPU, RAM, resolução, tipo de disco, versão das dependências e hash da fixture; o runner registra automaticamente parte desses metadados. Ideal: testar em i3-9100 (4C/4T), 8 GB RAM e SSD reais; VM com CPU/RAM limitadas é aproximação, não certificação.

## O que está automatizado agora

- Suite de testes Python existente.
- CBZ: abertura e leitura sequencial de até 100 páginas em bytes (sem extração global).
- Qt (offscreen): decodificação, escala e filtro de até 30 páginas; não é benchmark da responsividade da janela real.
- SQLite: materialização de 10 mil registros, repetida 30 vezes; não mede scanner/importação físicos.
- Fontes .py/.rs/.c/.h de produção: bytes, linhas físicas (inclui comentários) e quantidade de arquivos.
- Artefato explícito: bytes reais, bytes descompactados e principais grupos de arquivos do ZIP.
- Pico de RSS da árvore amostrado, CPU acumulada observada, tempo, mediana/p95 dos processos e das métricas específicas.

**Limitações**: cache do SO não é reinicializado automaticamente; os warmups não simulam partida fria. RAM é soma de RSS amostrada (pode contar páginas compartilhadas duas vezes). CPU é limite inferior observado, e subprocessos muito curtos podem não ser amostrados. p95 com sete repetições é descritivo. Testes de GUI offscreen não representam GPU/fluididade real.

## Checklist de responsabilidade do agente

Para cada alteração:
1. Confirmar SHA de A/B, estado limpo, hash da fixture, configuração, mesmo hardware e artefatos gerados pelo mesmo processo. Guardar medição anterior.
2. Executar suite funcional e cenários equivalentes nas duas versões; testar dados malformados, formatos PDF/CBR/EPUB/CBZ, zoom, progresso, marcadores, filtros, tradução/OCR e Drive quando afetados.
3. Garantir pelo menos sete repetições (preferencialmente 20 para estimativas de cauda), alternar ordem, investigar outliers. Métricas ausentes ou comando com erro = inconclusivo.
4. Reportar redução de tempo/RAM/CPU/bytes em números absolutos e percentuais. Não transformar códigos omitidos ou skips em aprovação. Não suprimir avisos.
5. Validação prática no alvo: operação comum fluida, meta inicial de RAM em leitura ≤350 MB, troca pré-carregada ≤100 ms, inicialização no SSD ≤3 s. Tratar metas como propostas até baseline real.
6. Aceitar mudança apenas se preservar recursos e dados, mostrar ganho verificável na métrica pretendida e não exceder regressão de 5% nas métricas críticas sem justificativa/revisão humana. Se variação natural encobrir os ganhos, repetir e marcar inconclusivo. Rust só entra quando ganho compensar os custos de binários e manutenção.
7. Salvar um relatório por commit; publicar comparação incremental contra o anterior e acumulada contra 2.1.0.

## Cenários a ampliar durante implementação

O arquivo `scenarios.json` permite comandos por cenário, definidos como listas de argumentos (sem shell), com placeholders `{python}`, `{root}`, `{fixture}`, `{temp}` e `{harness}`. O programa pode imprimir uma linha `BENCH_METRICS {"latency_ms": 123.4}` para registrar métricas adicionais. Cada cenário deve ter asserts de comportamento.

| Alteração | Cenário adicional exigido |
|---|---|
| Páginas/cache e escala | Navegação real por 300 páginas, zoom, modo contínuo, RAM em 1h, arquivos de alta resolução |
| Estante/miniaturas | 10 mil livros rolados, importação fria/quente, bytes do cache e tempo até capas visíveis |
| CBR/descompactação | CBR sólido e não sólido, página distante, uso de temporários, arquivo inválido |
| Trabalho em segundo plano | latência p95 do event loop enquanto importa; concorrência 1–2 workers |
| SQLite/indexação | busca, migração e importação incremental, banco com alterações externas |
| Startup e módulo sob demanda | tempo até primeira janela responsiva, OCR/Drive antes e após ativação |
| Distribuição e Rust | ZIP/Setup/pasta equivalente, smoke test instalador/portable, regressão funcional e microbenchmark do ponto migrado |

Esses cenários adicionais ainda não estão automatizados. Deve-se criar os probes de GUI e medição de operações específicas à medida que o código correspondente for alterado. Não apresente dados sintéticos como desempenho real do Reader ComiX.
