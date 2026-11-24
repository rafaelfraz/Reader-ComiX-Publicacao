# Etapa 6 — roteiro de validação no Windows

Teste com uma **cópia** da biblioteca, como nas etapas anteriores.

1. **Inicialização:** o título da janela deve dizer `Reader.ComiX 2 — Etapa 6`.
2. **EPUB de exemplo:** abra `samples/EPUB_multilingue_teste.epub`. Verifique
   se as quatro seções abrem, inclusive a imagem colorida.
3. **Grego e russo:** letras legíveis, palavras não cortadas ou sobrepostas.
4. **Árabe:** texto da segunda seção alinhado e fluindo da direita para a
   esquerda; no terceiro parágrafo, inglês e árabe podem coexistir.
5. **Chinês, japonês e coreano:** caracteres renderizados sem quadrados.
   Se aparecerem quadrados, informe o texto e a fonte do Windows utilizada.
6. **Aa — Aparência:** OpenDyslexic não deve constar na lista de fontes.
7. **Tema preto:** em EPUB, letras pretas devem se tornar brancas; letras
   originalmente brancas devem se tornar pretas. Texto vermelho, azul e
   verde **não pode ser invertido**. A imagem de três faixas não deve mudar.
8. **Voltar ao branco:** confira se os trechos coloridos continuam com as
   cores originais, inclusive após alternar entre temas várias vezes.
9. **Marcas:** crie um marcador e um destaque num trecho árabe ou japonês,
   feche o Reader, reabra e confira a persistência.
10. **Compatibilidade:** abra 1 CBZ/CBR e 1 PDF no modo original. Navegação,
    Shift + roda, marcadores, destaques, pastas e pesquisa devem continuar OK.
11. **PDF adaptável:** só confira que pode ser ativado manualmente. Os bugs de
    reflow, tabelas e diagramação serão abordados na etapa final, como acordado.

Se algo falhar, envie uma captura de tela, o idioma/capítulo e o comportamento.
Envie também o final da saída dos testes automáticos, se apresentar falha.
