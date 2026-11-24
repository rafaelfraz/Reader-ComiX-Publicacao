# Medições — Etapa 7

A medição real do desempenho da interface e dos modelos precisa acontecer no Windows do testador.

## Custos e limites do protótipo

- O Ollama não é iniciado ou conectado até o usuário escolher uma ação no painel.
- Somente a página corrente do quadrinho é enviada para OCR; imagens são reduzidas a 1600 px no maior lado antes da detecção.
- OCR de página completa: uma chamada Tesseract. Se OpenCV detectar regiões claras de baixa legibilidade, até oito recortes são reprocessados de forma limitada.
- Tradução em QThread: até 90 segundos por trecho e até oito regiões por lote, sem interromper as ferramentas de leitura.
- Os modelos não são incorporados ao ZIP e não são baixados automaticamente.

## Itens para registrar no Windows

| Medida | Como medir |
|---|---|
| Tempo para abrir PDF | Abrir `samples/PDF_traducao_teste.pdf` e comparar com Etapa 6B |
| Tempo de tradução de trecho | Início do clique até o texto aparecer no painel |
| Tempo de OCR da página | Clique em Detectar até a lista aparecer |
| Quantidade de regiões corretas | Conferir os dois balões em cada página do CBZ de teste |
| Uso de memória | Gerenciador de Tarefas com e sem tradução |
| Persistência | Mover CBZ para outra pasta no Reader e reabrir traduções |

Não há promessas de desempenho em hardware não testado. Nenhum benchmark Ollama real foi realizado neste ambiente.
