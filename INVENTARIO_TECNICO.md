# Inventário da Etapa 6

- Novo: `reading/languages.py` (Unicode e políticas de cor, sem Qt).
- Alterados: `reading/appearance.py`, `formats/epub.py`, `legacy_app.py`, título em `ui/home.py`.
- Removido do código ativo: `reading/font_data.py`.
- Preservado sem mudanças: `formats/pdf.py` e módulos de biblioteca.
- Novos: `tests/test_multilingual.py`, `samples/EPUB_multilingue_teste.epub`, `TESTE_WINDOWS_6.md`.
- Baseline 5B no ZIP como ponto de reversão.

# Inventário técnico — Etapa 5

## Preservação

- Base: `Reader_ComiX_Release2_Etapa4.zip`, preservada como
  `BASELINE_ETAPA4.zip` sem modificações;
- Banco SQLite, Home hierárquica, leitores de arquivos e OCR continuam nos
  seus módulos anteriores;
- O código-fonte principal de leitura é `reader_comix/legacy_app.py`;
- `main.py` permanece como ponto de entrada;
- `requirements.txt` e `requirements-optional.txt` permanecem inalterados.

## Alterações

- `reading/controls.py`: novas políticas de controles e zoom, sem Qt;
- `legacy_app.py`: sidebar, slider, roda do mouse, marcadores, destaques e
  abertura padrão de PDF original;
- `ui/widgets.py`: duração da transição contínua 280 ms;
- `ui/home.py`: legenda da versão atualizada;
- `tests/test_reading_controls.py`: novos testes isolados, sem Qt;
- `tests/test_ui_contract.py`: contrato legado substituído por teste de
  métodos de controle não modificados (AST).

## Verificações

Validação local: `python -m unittest discover -s tests -v`.
O aplicativo ainda requer validação visual com Qt no Windows.
