# Reader Comix 2.1.1 • QA de miniaturas

PERF-004 aprovada pelo usuário. Para a PERF-005, extraia o ZIP desta revisão em outra pasta e execute TESTAR_211_WINDOWS.bat com Python 3.12 x64 e internet. O resultado sintético fica em %LOCALAPPDATA%\ReaderComix-211-Lab\covers005.json. Volte à estante e use uma pasta nova com cópias de HQs. Miniaturas antigas válidas continuam em uso.

| Feito | Ação | Resultado esperado |
|---|---|---|
| ☐ | Abrir uma pasta nova com CBZ de capas JPEG, PNG e pelo menos uma capa transparente | As capas aparecem com proporções corretas. A transparência do PNG é preservada. |
| ☐ | Selecionar uma capa com letras pequenas e outra com desenho detalhado | A prévia permite reconhecer os detalhes sem borrões ou blocos perceptíveis. Compare com a versão anterior. |
| ☐ | Rolar até o fim enquanto as primeiras capas aparecem | As capas visíveis recebem prioridade. O título e a prévia correspondem à seleção. |
| ☐ | Abrir uma HQ e voltar, depois reiniciar o leitor | As capas válidas reaparecem sem uma nova geração em massa. |
| ☐ | Substituir apenas uma cópia de teste por uma HQ de capa diferente com o mesmo nome e atualizar | A capa correspondente muda. As outras permanecem iguais. |
| ☐ | Trocar de pasta antes do fim da geração e retornar | Nenhuma capa de outra HQ substitui a correta. |
| ☐ | Conferir PDF, EPUB e CBR se disponíveis | Capas e leitura seguem funcionando. CBR exige 7-Zip. |
| ☐ | Conferir tamanho e data de modificação das HQs intactas | Os arquivos originais não são regravados pelo gerador. |

Opcional, só em ambiente descartável: definir CMX_COVER_CACHE_MIB=1 na sessão de teste e alternar duas pastas com muitas capas. As miniaturas mais antigas da pasta inativa podem ser excluídas e refeitas ao retornar. A pasta ativa é preservada. Feche a sessão de teste para voltar ao limite padrão.

Informe o passo, formato, quantidade de livros, SSD ou HD e comportamento observado. Para defeitos visuais envie uma captura da estante e da primeira página.
