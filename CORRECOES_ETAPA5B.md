# Reader.ComiX 2 — Etapa 5B: correções pós-validação

Base: Etapa 5 aprovada parcialmente no Windows, com observações do usuário.

## Alterações

1. **Biblioteca e caminhos antigos:** movimentar um arquivo para um destino fisicamente vazio, porém ainda registrado no SQLite, não provoca erro. Metadados antigos do destino (livro, marcadores, destaques, configurações, OCR e posição) são arquivados com JSON em `orphaned_book_records`, antes de serem substituídos pelo caminho do livro ativo. A transação SQLite conserva os dados e o sistema tenta reverter a movimentação física se houver erro.
2. **Zoom:** Shift + roda é o atalho para zoom em passos de 3%. A roda sem modificador vira página na leitura paginada e percorre o conteúdo no contínuo. A ação "Roda troca páginas" ainda pode ser desativada no menu, caso se queira usar rolagem vertical no modo paginado.
3. **Marcadores:** entradas individuais com botões à direita para **✎ Renomear** e **× Excluir**, tanto na lista rápida quanto no painel da biblioteca. A navegação pelo título permanece disponível.
4. **Destaques antigos:** área própria "DESTAQUES DESTE LIVRO" com botão de remoção por identificador, sem depender da posição exata do cursor nem de seleção do texto. Comentários são preservados como anotações.
5. **Modo contínuo:** substituição da interpolação `InOutCubic` por `Linear`, com tempo de animação adaptativo à distância. Reduz a pausa artificial de desaceleração ao fim de cada impulso, sem reescrever o carregador de páginas. Ainda requer verificação gráfica para distinguir animação de tempo de decodificação.
6. **PDF original:** comportamento da Etapa 5 mantido. A abertura inicial no modo original já foi validada pelo usuário; o PDF adaptável continua reservado para a fase final.

## Verificação

- Suíte Python `unittest discover -s tests -v`: 68 testes de regressão aprovados na preparação.
- Inclusos testes que reproduzem um registro obsoleto do Batman no caminho raiz (arquivo físico inexistente), preservação do livro atual e arquivamento dos metadados do caminho antigo.
- Abertura gráfica PySide6 não validada no ambiente de preparação; testes visuais devem ser realizados no Windows.

## Recuperação de um registro antigo

As entradas arquivadas permanecem na tabela `orphaned_book_records` do banco SQLite do Reader, com `original_path`, `archived_at` e `snapshot` em JSON. Não são exibidas na Home. Recomenda-se manter uma cópia do banco antes de movimentar livros reais; a restauração dessas entradas ainda não possui interface gráfica.
