# Reader Comix 2.1.1 — Validação no Windows

A versão candidata inclui apenas ReaderComiX-2.1.1-Setup.exe para distribuição. Não houve publicação de release.

## Verificações locais

- A suíte Windows x64 com Python 3.12 e as dependências do arquivo requirements.lock encontrou 216 testes. Passaram 215. O teste de symlinks externos não executou porque o ambiente não permitiu criar o link.
- A troca entre PDFs revelou que o Qt mantinha um arquivo aberto. O leitor agora libera o documento nativo no fechamento. O teste adicional reabre o arquivo com OCR, fecha duas vezes e exclui a cópia temporária.
- Os testes históricos de código preservam as assinaturas dos métodos alterados pela paginação, pelo carregamento sob demanda e pelo fechamento de PDF. Os testes funcionais cobrem os novos comportamentos.
- O diagnóstico --verify-bundle da árvore preparada passou. Inclui reconhecimento local de um texto de controle com Tesseract, idiomas por e eng, suporte a RAR e importação das dependências. O runtime incluído também abriu e renderizou PDF, EPUB e CBZ.
- Uma compilação de teste com pastas de atalhos redirecionadas para um diretório isolado e sem gravar o registro real validou a seleção do componente, o destino do link e a remoção dos atalhos. O fluxo Windows do GitHub valida o instalador integral em perfil descartável antes de publicar por tag. Esse fluxo ainda precisa rodar.
- O ensaio de primeiro uso abriu busca PDF, tradução, OCR, EPUB e Drive. O teste sem tela no Windows registra Arial para criar o PDF com texto pesquisável. Sem autenticação ou envio de dados a serviços externos.

## QA manual da candidata

1. Feche o leitor antigo. Guarde uma cópia de %LOCALAPPDATA%\CMX antes de testar com dados reais.
2. Instale sem marcar a opção de atalho. Verifique o menu Iniciar e a ausência de um novo atalho na área de trabalho.
3. Execute o instalador novamente, marque “Criar atalho na área de trabalho” e abra pelo atalho. Verifique a versão 2.1.1.
4. Abra dois PDFs em sequência, use Ctrl+F e confirme que consegue renomear o primeiro após a troca. Confira também CBZ, CBR, EPUB, marcadores e progresso.
5. Desinstale a candidata. Confira a remoção dos atalhos da 2.1.1 e a preservação da biblioteca e dos arquivos pessoais.
