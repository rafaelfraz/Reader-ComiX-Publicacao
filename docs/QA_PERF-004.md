# QA manual • Reader Comix 2.1.1 • PERF-004

Extraia o ZIP da branch em uma pasta nova. Execute TESTAR_211_WINDOWS.bat com internet e Python 3.12 x64. Aguarde a janela de teste e volte à estante. Os relatórios ficam em %LOCALAPPDATA%\ReaderComix-211-Lab. Use cópias de quadrinhos e uma subpasta de teste. Mover ou renomear altera os arquivos físicos.

| Feito | Ação | Resultado esperado |
|---|---|---|
| ☐ | Escolher uma pasta com HQs e subpastas | Só aparecem os filhos diretos e o cartão Adicionar título. |
| ☐ | Rolar rápido até o fim, voltar e repetir enquanto chegam capas | Capas correspondem aos títulos, sem blocos vazios permanentes ou saltos de seleção. |
| ☐ | Selecionar o último título e abrir com Enter | Prévia, título, progresso e arquivo aberto correspondem à seleção. |
| ☐ | Voltar à estante, selecionar uma HQ, pesquisar parte do nome e limpar | Se o título continuar nos resultados, a seleção permanece. |
| ☐ | Buscar uma HQ de uma subpasta, depois algo inexistente | A busca alcança subpastas. Sem resultado, continua possível adicionar um título. |
| ☐ | Abrir pasta, voltar, usar o menu de contexto e mover uma cópia | O menu acompanha o item clicado. A cópia aparece na pasta correta com o progresso preservado. |
| ☐ | Reduzir a janela, maximizar e navegar com as setas | A grade se reorganiza e o painel lateral acompanha a largura disponível. |
| ☐ | Fechar e reabrir a versão de teste, conferir a última HQ | A biblioteca abre, as capas válidas reaparecem e o progresso salvo continua correto. |

Se possível, repita a rolagem no SSD e no HD com a mesma pasta de teste. Informe quantidade de títulos, unidade, passo que falhou, resultado observado e, se houver, captura de tela. O relatório shelf004.json usa 10 mil caminhos simulados e não mede a velocidade de leitura física das capas.
