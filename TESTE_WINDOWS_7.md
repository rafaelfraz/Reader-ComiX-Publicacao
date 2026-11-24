# Reader.ComiX 2 — Validação no Windows (Etapa 7)

## Preparação

1. Extraia a Etapa 7 em uma pasta nova, sem substituir a Etapa 6B que funcionou.
2. Execute os comandos do `README.md` e confirme o resultado da suíte automatizada.
3. Teste com os arquivos artificiais da pasta `samples`; não use ainda sua biblioteca principal.
4. Sem o Ollama instalado, o Reader deve **abrir e ler normalmente**. O reconhecimento OCR pode ser testado sem IA.

## Teste A — PDF

1. Abra `samples/PDF_traducao_teste.pdf`.
2. Verifique se o tempo de abertura continua normal e se o modo original funciona.
3. Pressione `Ctrl+Alt+T`; confirme que aparece o painel lateral **Tradução local (experimental)**.
4. Caso tenha Ollama, clique `Procurar`, escolha um modelo instalado e traduza a página atual para português. Aguarde o resultado na lista.
5. Clique na entrada: original e tradução deverão aparecer em campos separados. Edite a tradução, pressione **Salvar edição**, mude de página e volte: a edição deverá continuar.
6. Selecione texto com o mouse e teste **Traduzir seleção do PDF**. Caso a seleção esteja vazia, não deverá iniciar trabalho.
7. Verifique que o PDF original no disco não foi alterado (tamanho/arquivo intacto).

## Teste B — Quadrinhos

1. Abra `samples/CBZ_baloes_teste.cbz`.
2. Abra o painel de tradução e selecione idioma OCR `Inglês (eng)`.
3. Confirme o caminho do Tesseract; instale `requirements-ai-optional.txt` para testar também o reconhecimento de áreas claras.
4. Clique **Detectar textos de balões (quadrinhos)**. Devem surgir regiões de texto na lista, embora a qualidade do reconhecimento varie conforme a instalação.
5. Selecione uma região, edite o texto original se o OCR errou e pressione **Salvar edição**.
6. Com um modelo Ollama local selecionado, teste **Traduzir entrada selecionada** e, se desejado, **Traduzir até 8 entradas pendentes**. Confirme o texto traduzido editável.
7. Clique **Exportar balões em HTML editável**. Abra o HTML no navegador, edite um texto e clique **Exportar edições (.json)**. O quadrinho original deve permanecer intacto.
8. Mude de página e volte: registros anteriormente salvos devem continuar na página correspondente.

## Teste C — Regressão e segurança

- Home, capas e pastas continuam normais.
- Mover o CBZ para outra pasta pelo Reader **não apaga** as traduções, pois os dados usam `book_id`.
- PDF, EPUB, CBR/CBZ, tema escuro, fontes e seleção continuam funcionando.
- Marcadores, destaques, seus botões de editar/excluir e zoom com `Shift + roda` permanecem corretos.
- A roda sem Shift continua navegando/rolando, sem mudar o zoom.
- Um modelo Ollama inexistente apresenta mensagem amigável; a leitura não fica bloqueada.
- Ao tentar fechar o Reader durante uma tarefa, o programa deve solicitar o término/cancelamento antes de sair, evitando derrubar uma thread em execução.

## Relato útil para próximas correções

Envie: o que funcionou, o que não funcionou, o idioma do quadrinho, a presença de Tesseract/OpenCV, o modelo Ollama selecionado e, em caso de falha, a mensagem de erro.

## Etapa seguinte

A validação desta entrega determinará se a Etapa 7 precisa de uma correção 7B (por exemplo, desempenho, OCR ou sobreposição) antes de avançarmos para Google Drive. A detecção neural de balões via ONNX ainda requer estudo e licença/pesos definidos; não está incorporada nesta versão.
