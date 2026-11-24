# Checklist Windows — Reader.ComiX 2, Etapa 6B

## Ambiente

Extraia numa pasta nova (não sobreponha a Etapa 6). Execute os comandos
instalação, testes e `main.py` descritos em `README.md`.

## EPUB com fundo branco explícito

1. Abra `samples/EPUB_tema_papel_teste.epub`.
2. Em **Filtros → Fundo escuro** ou **Aa — Aparência → Tema → Preto**, aplique o tema.
3. Verifique se o fundo branco de dentro do documento ficou **preto**, não
   apenas o fundo da janela. O texto originalmente preto deve ficar branco.
4. As faixas vermelha, azul e verde da ilustração devem manter suas cores.
5. Os trechos de texto vermelho/azul devem manter suas cores.
6. O texto branco sobre o bloco cinza deve permanecer legível.
7. Volte ao tema branco e confirme que o fundo volta ao branco original.
8. Alternar novamente para preto não deve acumular qualquer mudança de cor.
9. Abra também `samples/EPUB_multilingue_teste.epub` e repita os passos.

## PDF de layout original

10. Abra `samples/PDF_tema_papel_e_imagem_teste.pdf` no modo original.
11. Confira a abertura normal (sem preparação demorada de PDF adaptável).
12. Escolha explicitamente **Fundo escuro** em Filtros/Aparência.
13. O papel deve ficar preto, o texto preto deve virar branco; a foto com
    faixas coloridas, inclusive suas áreas pretas/brancas, deve ficar idêntica.
14. Teste também o modo contínuo e o modo paginado, mantendo o mesmo aspecto.
15. Volte ao tema original/branco. Confira a página original.

**Limites conhecidos:** um PDF digitalizado em que a página inteira é uma única
imagem permanecerá com o papel branco; isso impede que uma transformação
indiscriminada destrua as cores da digitalização. Também há limitações para
quadros que sejam desenhos vetoriais muito complexos ou imagens sem regiões
identificáveis. EPUBs de layout fixo não recebem a conversão de pixels
(para não interferir nas imagens).

## Regressão

16. Verifique as pastas da Home e a busca.
17. Verifique marcadores, destaques, zoom com Shift+roda e navegação com roda.
18. Abra um CBZ/CBR e confira que nenhuma cor foi afetada pelos temas de texto.
19. Abra seu PDF original que tinha lentidão na Etapa 4; compare a abertura
    inicial (o modo automático não faz a nova conversão de pixels).

Registre nome e formato de qualquer documento em que o papel continue branco
no tema preto e, se possível, uma captura antes/depois. Nunca use documentos
confidenciais para testes compartilhados.
