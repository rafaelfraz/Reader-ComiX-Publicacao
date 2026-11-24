# Reader.ComiX — Release 2 / Etapa 5: leitura e interface

**Base:** Etapa 4 validada no Windows (Home, pastas, histórico, pesquisa, CBR/CBZ/PDF/EPUB).
Este é um pacote para **teste da interface**, não a Release 2 final. Todas as
mudanças são no projeto de desenvolvimento; a versão estável permanece no ZIP
`BASELINE_ETAPA4.zip`, incluído para reversão.

## Entrega desta etapa

- **Quadrinhos:** o menu de filtros esconde *Fundo escuro* e *Vívido*; os cards
  de PDF adaptável, Aparência e OCR não aparecem para CBZ/CBR.
- **PDF/EPUB:** o menu de filtros esconde *Vívido*; os cards *Mangá* e
  *Contínua* deixam de aparecer (as ações e atalhos antigos continuam
  disponíveis no menu Mais, para não invalidar leituras já salvas).
- **Slider de intensidade:** filtros ajustáveis agora têm controle de 1 a 100%,
  com atraso curto de 130 ms para não renderizar uma página inteira por evento
  durante o arraste do slider.
- **Zoom:** roda do mouse = aumentar/diminuir 3 pontos percentuais de zoom por
  passo, no modo de página. No modo contínuo, a roda conserva a rolagem
  vertical e Ctrl+roda ajusta zoom por 3%. A opção pode ser desligada em
  **Mais > Ferramentas > Roda do mouse ajusta zoom em 3% por passo** para
  recuperar navegação anterior pela roda.
- **Marcadores rápidos:** mini-lista na lateral do leitor, quando houver marcas,
  com acesso por clique duplo. Lista completa permanece no painel de biblioteca.
- **Destaque repetido:** marcar exatamente o mesmo trecho uma segunda vez
  retira o destaque. Se havia comentário, o comentário é preservado como anotação.
  A opacidade do destaque foi ligeiramente reduzida.
- **Transições no contínuo:** navegação suavizada e reduzida de 420 para 280 ms.
- **PDF lento:** PDFs abrem **primeiro no modo original**, mesmo se o modo
  adaptável ficou salvo antes. Isso evita reconstruir automaticamente todas
  as páginas ao abrir; a ativação manual do PDF adaptável segue disponível.
  Não foi modificada a implementação interna de PDF adaptável, que será
  revisitada no final da Release 2.
- **Título da janela:** atualizado de v09.1 para `Reader.ComiX 2 — Etapa 5`.

## Compatibilidade e limites

**O arquivo original não é modificado.** Pastas e histórico continuam com o
comportamento da Etapa 4. Não foi implementada tradução por IA, detecção de
balões ou Google Drive. A normalização completa de proporções de páginas
heterogêneas também não foi implementada; o ajuste existente à largura
preserva a relação de aspecto, evitando distorcer quadrinhos.

A classe `Reader` foi alterada de maneira intencional. O teste legado que
proibia *qualquer* mudança nessa classe foi substituído por comparação AST
com a versão validada, verificando os métodos que **não** foram modificados.

## Executar no Windows

No PowerShell, aberto na pasta que contém `main.py`:

```powershell
py --version
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

A criação do ambiente pode usar a versão de Python compatível com as
bibliotecas indicadas; não exigimos especificamente Python 3.12.

Para medir **tempos de abertura** no PowerShell:

```powershell
$env:READER_COMIX_DEBUG_OPEN = "1"
.\.venv\Scripts\python.exe main.py
```

Quando um documento abrir, procure no terminal uma linha `READER_OPEN`.
Exemplo hipotético: `READER_OPEN {"engine_seconds": 0.22,
"total_seconds": 0.48, "format": ".pdf", "adaptive": false}`.
Os números reais dependerão do seu computador e do arquivo.

## Segurança

Teste com **cópias** de livros, preferencialmente em biblioteca isolada.
Mantenha uma cópia do banco SQLite e da Etapa 4 validada. Os comandos acima
não publicam nada no GitHub nem criam executável. Se houver regressão em
movimentação de arquivos, interrompa os testes e preserve os backups.

Leia `TESTE_WINDOWS.md` e `MEDICOES.md` antes da validação.

## Atualização corretiva Etapa 5B

Este pacote integra as correções solicitadas após a validação da Etapa 5. Veja `CORRECOES_ETAPA5B.md` para os detalhes e `TESTE_WINDOWS_5B.md` para um roteiro específico dos sete problemas relatados.

**Importante:** o arquivo `BASELINE_ETAPA5.zip` preserva o pacote anterior. A Etapa 5B pode mover arquivos físicos e atualizar o SQLite; faça seus primeiros testes com cópias dos livros e um banco de testes.
