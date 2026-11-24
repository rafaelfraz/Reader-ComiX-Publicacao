# Reader.ComiX — Etapa 5B (corretiva) — Testes no Windows

**Atenção:** trabalhe com uma biblioteca de testes e cópias dos seus CBZ/CBR/PDF/EPUB. Esta etapa movimenta arquivos reais. Preserve a pasta da Etapa 5 antes de substituir qualquer versão.

## Preparar o ambiente

Abra o PowerShell na pasta que contém `main.py`. Se ainda não houver `.venv`, execute:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
```

Execute os testes e abra o aplicativo:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

**Esperado:** `Ran 68 tests` e `OK` (ou mais testes se o projeto for ampliado).

## Checklist específico

- [ ] **Conflito da raiz:** importe um livro para a raiz, mova-o para a pasta `HQs` com o Reader e depois mova-o de volta para `Biblioteca (raiz)`. Não deve surgir o erro "O destino já possui um título registrado no banco".
- [ ] **Histórico:** confira que página, marcador e anotação continuam associados ao livro após a movimentação. Se um registro obsoleto estiver ocupando o destino, seu backup será guardado na tabela `orphaned_book_records` do SQLite.
- [ ] **Arquivo existente:** tente mover um título de mesmo nome para uma pasta onde já existe fisicamente outro arquivo; a operação deve recusar a substituição.
- [ ] **Zoom:** no modo paginado e no contínuo, pressione **Shift e gire a roda**. Zoom deve mudar em passos de 3%.
- [ ] **Navegação:** gire apenas a roda, sem pressionar nenhuma tecla. No modo paginado, deve mudar a página; no modo contínuo, deve rolar o documento sem alterar o zoom.
- [ ] **Marcadores:** cada entrada deve aparecer em uma linha individual, com **✎** para editar o nome e **×** para excluir. Teste essas ações no painel lateral e na biblioteca.
- [ ] **Destaque antigo:** abra um PDF/EPUB com destaque salvo antes da Etapa 5, procure **DESTAQUES DESTE LIVRO** no painel lateral e clique em **×** no destaque sem selecionar novamente o texto. Com comentários, o comentário deve permanecer como anotação.
- [ ] **Modo contínuo:** confira se a rolagem ficou mais uniforme, sem pausa artificial entre pequenos movimentos. Há uma mudança de interpolação e duração, mas a decodificação de páginas complexas ainda pode causar engasgos.
- [ ] **PDF:** abra novamente o PDF que estava lento. Ele deve continuar abrindo inicialmente no modo original.
- [ ] **Regressão:** verifique Home, pastas, capas, CBZ/CBR, EPUB, zoom, histórico e saída do programa.

## Se algo falhar

Envie uma captura de tela, o formato e tamanho do arquivo testado e, quando houver, a mensagem exibida no PowerShell. Para a parada no modo contínuo, informe se ocorre durante a rolagem da roda ou ao saltar para a página seguinte pelas setas.

## Limites desta entrega

- O mecanismo interno do PDF adaptável não foi alterado.
- Não foi possível executar a interface PySide6 neste ambiente de preparação; o resultado definitivo depende dos testes visuais no Windows.
