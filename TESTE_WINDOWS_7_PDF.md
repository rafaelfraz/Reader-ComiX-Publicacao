# Testes Windows — Reader.ComiX 2, Etapa 7 simplificada

**Use cópias dos arquivos e mantenha backup da base SQLite.**

1. Instale `requirements.txt` e `requirements-optional.txt` em `.venv`, conforme o README.
2. Rode `python -m unittest discover -s tests -v` e confira `OK`.
3. Abra `main.py` e teste Home, pastas, capas, CBR/CBZ, PDF, EPUB, leitura contínua, zoom e marcadores/destaques.
4. Abra um quadrinho e pressione `Ctrl+Alt+T`: o Reader deve informar que a tradução integrada está disponível somente para PDF, **sem oferecer recursos de balões**.
5. Abra `samples/PDF_traducao_teste.pdf` e pressione `Ctrl+Alt+T`: o painel deve apresentar apenas tradução de seleção/página e gestão das traduções.
6. Sem Ollama instalado: confira que o PDF abre, a leitura permanece possível e a busca por modelos falha de modo claro e não trava o programa.
7. Com Ollama em execução e modelo local baixado: clique `Procurar`, escolha o modelo, traduza uma seleção e uma página, revise a qualidade do português, edite/salve e copie o resultado.
8. Feche e reabra o mesmo PDF; confira se as traduções persistem.
9. Mova o PDF para outra pasta pelo Reader; confira se o texto salvo continua vinculado ao título.
10. Confirme que o PDF original não foi alterado e que a interface permanece utilizável durante a tradução.
11. Não é necessário instalar OpenCV ou arquivos de detecção de balões.

**Limites:** PDF digitalizado sem texto selecionável pode precisar de OCR separado; o resultado traduzido aparece em painel lateral, não substitui o texto impresso na página. A interface precisa ser validada no Windows porque o ambiente de criação não executa PySide6 graficamente.
