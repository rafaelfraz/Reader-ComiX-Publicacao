# Reader Comix 2.1.1 — Performance Update

## Desenvolvimento incremental

- Preserve recursos e dados do usuário, aparência e contratos da versão 2.1.0.
- Base acumulada: `reader-comix-2.1.0`, SHA `797dd688081471d592e6b036860d0f525b2db9a5`.
- Execute um item de `docs/PERFORMANCE_2.1.1.md` por mudança/commit, com testes e critérios de aceitação específicos.
- Antes de modificar o código de produção, acione o agente **benchmark** com instruções em `benchmarks/README.md`, caso a sessão disponha de agentes; caso contrário, desempenhe o papel separadamente. Registre a baseline antes de alterar. Depois, repita os mesmos cenários no candidato, comparando versões em condições equivalentes. O agente não deve implementar a otimização que avalia.
- Use `benchmarks/compare.py` e acrescente os probes necessários para a alteração; guarde report.json e comparison.md por item e SHA. Sem ganhos comprovados, sem paridade funcional ou sem dados, marque inconclusivo/rejeitado, não aprovado.
- Prefira testes no i3-9100 / 8 GiB; resultados de outra máquina devem ser identificados como tais. Não invente resultados ou substitua a validação do Windows por estimativas.
- Na migração Rust, mantenha fallback Python e teste paridade, segurança, tempo total, RAM e tamanho do bundle; não aceite simplesmente por compilar.
- Compare Portable.zip com Portable.zip e Setup.exe com Setup.exe, ambos construídos com mesma configuração e recursos. Inclua tamanho descompactado; mantenha licenças e funcionalidades.
- Não faça merge na main, publicação de release ou alteração de arquivos de usuário sem autorização.
