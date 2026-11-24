# Reteste no Windows — Pré-Release 2 · Passo 3B

Este pacote corrige **somente** as páginas 3 e 6 que falharam no Passo 3, e atualiza o documento de teste. Não é necessário revalidar todos os itens que passaram se não houver regressão.

## Preparação

1. Extraia o ZIP em **pasta nova**, sem misturar arquivos do Passo 3.
2. Instale dependências e abra `main.py` com os comandos da primeira página do `README.md`.
3. Abra **`samples/PDF_misto_PR2_passo3B.pdf`**. Não abra o arquivo antigo `PDF_misto_PR2_passo3.pdf` para o reteste: ele continha a imagem errada. O nome novo também evita recuperar um registro de OCR associado ao teste com defeito.
4. Faça **OCR novamente da página 3**. Use o mesmo idioma do teste anterior. Ative **PDF adaptável**.

## Página 3 — documento híbrido

- Exibir o título e o texto digital no início, seguido do trecho **“Texto reconhecido pelo OCR nesta imagem.”** uma única vez.
- Exibir, mais abaixo, **uma fotografia/gradiente colorido**, em vez de um recorte contendo “PAGINA 2 - APENAS DIGITALIZADA”.
- Texto digital após o recorte e texto após a fotografia permanecem legíveis.
- Pesquisa, cópia e destaque do trecho OCR continuam funcionando. Retornar ao original deve preservar a fotografia e o PDF no disco.

## Página 6 — colunas

- Ative PDF adaptável, preferencialmente com fonte padrão (12 pt) e margens médias.
- Título “PAGINA 6 - DUAS COLUNAS” deve ficar **acima**, ocupando a largura habitual.
- Embaixo do título, a **coluna esquerda e a coluna direita devem ser exibidas lado a lado**, não uma embaixo da outra.
- A leitura/cópia deve seguir todo o texto da esquerda e só depois a direita.
- Teste pesquisa/seleção de texto nas duas colunas. Altere para fonte maior e verifique se não há corte de texto; a largura estreita poderá resultar em mais quebras de linha ou páginas.

## Verificações rápidas de regressão

- Página 7 mantém diagrama íntegro e fundo original (aprovado anteriormente).
- Página 4 mantém tabela; página 2 mantém OCR e modo adaptável.
- Fundo escuro permanece fluido; marcadores, biblioteca e Google Drive continuam disponíveis.
- O arquivo PDF não é modificado.

## Retorne com este checklist

```text
[SIM/NÃO] Página 3 agora mostra a fotografia colorida correta, não a imagem da página 2
[SIM/NÃO] Texto OCR da página 3 aparece uma única vez e na posição correta da leitura
[SIM/NÃO] Página 6 apresenta as duas colunas lado a lado
[SIM/NÃO] Título da página 6 fica acima das duas colunas
[SIM/NÃO] Pesquisa, cópia, destaque e aumento de fonte funcionam nas duas colunas
[SIM/NÃO] Páginas 2, 4 e 7 continuam corretas; biblioteca/Drive seguem funcionando
```

Se alguma opção falhar, envie captura da página, fonte/margens escolhidas e número da página. **Não envie PDFs particulares sem necessidade.**

A interface real de tabelas HTML do PySide6 não foi executada neste ambiente; ela depende deste reteste no Windows.
