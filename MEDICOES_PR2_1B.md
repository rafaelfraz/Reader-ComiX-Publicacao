# Medições — Passo 1B: filtro escuro após OCR

Os números a seguir são de testes automatizados usando Pillow 12.3.0 no ambiente de desenvolvimento Linux. São medições do núcleo `darken_scanned_paper` com um único retângulo OCR, **não incluem renderização do PDF no Qt, abertura do arquivo, nem desempenho real do Windows**.

| Imagem sintética | Antes (Passo 1) | Após otimização inicial (Passo 1B) |
|---|---:|---:|
| 1000 × 1350 px | ~3,24 s | ~0,11 s |
| 1800 × 2400 px | ~19,91 s | ~0,21 s |
| 3000 × 4000 px | não medido | ~0,56 s |

A versão final do 1B ampliou o fechamento de regiões coloridas para preservar legendas claras em imagens grandes. Sua execução inclui um teste de regressão com página 1800 × 2400 px (2 novos testes), cujo resultado observado é inferior a 1 s neste ambiente. Tempos podem variar por hardware, número de palavras OCR e complexidade visual.

**Limite arquitetural conhecido:** a renderização de PDF e a transferência de imagens para a interface ainda são síncronas. Este patch otimiza a parte que levava dezenas de segundos. A introdução de um renderizador assíncrono poderá ser analisada na subetapa 5 se os testes do Windows revelarem outros congelamentos.
