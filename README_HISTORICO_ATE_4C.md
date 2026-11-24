# Reader.ComiX — Pré-Release 2 · Passo 4C (reparo de PDF e navegação CBZ remota)

**Esta versão substitui o Passo 4B nos retestes Windows.** Dois defeitos foram relatados após conexão real com o Google Drive:

1. **PDF remoto:** a chamada `QPdfDocument.load(QIODevice)` do PySide6 retorna `None`, não um código `Error`. O código anterior acessava `error.name` e não abria o PDF. Agora usa `document.status()` e, se necessário, `document.error()`, aguardando brevemente a transição de estado `Loading` quando o Qt a utiliza.
2. **CBZ remoto:** baixar/decompactar páginas de modo síncrono na função de desenho bloqueava a interface. Agora há fila limitada de requisições e leitura de páginas em **thread de trabalho**, com pré-carregamento da próxima página, cache RAM de até 24 MiB para dados das páginas e sinalização de **Carregando página…**. Navegar ou atualizar o contador de tráfego não aguarda a rede. O modo de leitura contínua também reconhece páginas pendentes.

**O download offline (padrão) e as funções das etapas anteriores permanecem disponíveis.** Não é necessário reenviar os arquivos do Drive, gerar novo JSON OAuth ou instalar outra biblioteca para essa alteração.

O pacote inclui código-fonte, exemplos PDF/CBZ, suíte de testes, histórico de etapas e backup `BASELINE_PR2_PASSO4B_CODIGO.zip` (código + documentação + testes da versão anterior). O backup histórico encadeado já presente na versão anterior também foi mantido.

**Validação:** testes locais de lógica e de streaming simulado foram aprovados. Não existe PySide6 ou sessão real do Drive no ambiente de desenvolvimento; dois novos testes de integração Qt foram adicionados e precisam ser executados no Windows. Não considere o streaming aprovado antes do resultado dos testes manuais.

**Comece pelo arquivo `TESTE_WINDOWS_PR2_4C.md`.**

---

# Reader.ComiX — Pré-Release 2 · Passo 4B (correção de abertura remota)

**Correção do erro reportado no Windows:** a lista de arquivos do Drive aparecia, mas selecionar **Ler na nuvem** para um PDF/CBZ resultava em “A conexão com o Google Drive falhou…”. A causa era um parâmetro `cache_root` omitido na chamada da tarefa `remote`, que lançava `AttributeError` antes de qualquer download parcial.

- `reader_comix/ui/drive_dialog.py`: encaminha explicitamente `cache_root=self.cache_root` também no modo remoto.
- O worker agora verifica a presença da pasta e retorna um erro explicativo se ela não for informada.
- Modo **Baixar para leitura offline** permanece igual, assim como o login e o cache validado no Passo 3B.
- Não é necessário gerar novas credenciais nem reenviar as amostras ao Google Drive.
- Testes de regressão sem Qt incluídos em `tests/test_pr2_step4b_remote_parameter.py`.

**Use `TESTE_WINDOWS_PR2_4B.md` para repetir os testes.** A correção do erro de abertura foi testada de forma estática e com serviço simulado. O streaming PDF/CBZ real ainda precisa de validação no Windows, pois PySide6 e credenciais reais não estão disponíveis neste ambiente.

Se o Drive devolver uma resposta de intervalo HTTP diferente de 206, o Reader deve orientar a usar a opção de download offline. Esse comportamento deliberado permanece inalterado.

A versão anterior do código está preservada em `BASELINE_PR2_PASSO4_CODIGO.zip`.

---

# Reader.ComiX — Pré-Release 2 · Passo 4 (leitura remota do Google Drive)

**Esta é a versão a testar:** `TESTE_WINDOWS_PR2_4.md`. O Passo 3B foi **aprovado pelo usuário no Windows** em seis verificações. A Etapa 8 (download/cache do Drive) continua disponível, inclusive como modo padrão.

## Novidade: ler na nuvem sem salvar o livro inteiro

Na janela do Google Drive há dois modos de abertura:

- **Baixar para leitura offline (padrão)** — comportamento aprovado da Etapa 8; funciona com PDF, EPUB, CBZ/ZIP e CBR/RAR.
- **Ler na nuvem (experimental)** — para **PDF, CBZ e ZIP**, solicita pequenas porções do arquivo por HTTP Range e usa cache **limitado à memória**. Não grava o livro completo no `google_drive_cache`; guarda somente um pequeno marcador `.cmxremote` para manter o histórico de leitura do documento remoto.

O Reader **não envia, altera ou exclui** arquivos no Drive. O streaming requer internet; o botão **Arquivos salvos (offline)** continua listando apenas documentos que foram efetivamente baixados. OCR, PDF adaptável e fundo escuro seletivo de PDFs precisam de uma cópia offline. Não há streaming nesta versão para EPUB, CBR e RAR.

**Importante:** não conseguimos executar a interface Qt neste ambiente. O PDF remoto depende da implementação real de `QPdfDocument.load(QIODevice)` e precisa de testes no Windows. O Qt/PDFium pode solicitar muitos intervalos (até o conteúdo integral em alguns PDFs), e a rede pode provocar pausas. O objetivo não é garantir redução absoluta do tráfego, e sim abrir sem obrigar a gravar o documento completo no disco.

**Comandos Windows (PowerShell na pasta com `main.py`):**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

Dois documentos sintéticos de teste estão em `samples/CBZ_drive_remoto_PR2_4.cbz` e `samples/PDF_drive_remoto_PR2_4.pdf`. Suba os exemplos para uma pasta na sua conta Google Drive e siga `TESTE_WINDOWS_PR2_4.md`.

**Validação automatizada:** 160 testes, 158 aprovados e 2 ignorados pela ausência do Qt neste ambiente (sem teste de autenticação real). Os testes do Passo 4 verificam respostas HTTP 206, controle de cache RAM e leitura seletiva de CBZ. Limites documentados em `MEDICOES_PR2_4.md`.

**Aviso sobre anotações:** o mesmo título no modo remoto e no modo offline ainda possui históricos separados nesta versão. Reabrir o remoto preserva o histórico remoto, e reabrir o offline preserva o histórico offline.

**Backup desta base:** `BASELINE_PR2_PASSO3B_CODIGO.zip` (código/documentos/amostras do Passo 3B). Os backups anteriores também permanecem no pacote.

---

## Histórico da etapa anterior

# Reader.ComiX 2 — Pré-Release 2 · Passo 3B (correção)

**Esta é a versão a testar:** `TESTE_WINDOWS_PR2_3B.md`.

- **Página 3:** o gerador da amostra anterior havia reaproveitado por engano a imagem escaneada da página 2 como se fosse a fotografia da página 3. O arquivo de teste agora foi regenerado com uma imagem colorida e tem **nome novo**, evitando misturá-lo com o OCR salvo do exemplo anterior: `samples/PDF_misto_PR2_passo3B.pdf`.
- **Página 6:** a ordem de leitura esquerda → direita é mantida, mas duas colunas textuais claras são exibidas lado a lado com uma tabela de apresentação simples compatível com Qt, em vez de virar uma lista vertical. O título comum fica acima das colunas. Áreas incertas, imagens e tabelas continuam no layout conservador.
- **Página 7:** continua como fac-símile, com fundo original, conforme aprovado pelo testador.
- **Janela:** identificada como Passo 3B, corrigindo título herdado incorretamente do Passo 1B.
- **Preservação:** sem mudanças na biblioteca, Drive, banco, conteúdo OCR, formatos de arquivo ou documentos originais.
- **Validação:** 148 testes automatizados no total, 146 aprovados e 2 ignorados por indisponibilidade de PySide6 neste ambiente. É obrigatório testar visualmente as duas colunas no Windows antes de aprovar o Passo 3B.

**Instalação (PowerShell, na pasta que contém `main.py`):**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

Backup pequeno do código da versão anterior: `BASELINE_PR2_PASSO3_CODIGO.zip`. O ZIP integral da versão anterior foi preservado separadamente como `Reader_ComiX_PreRelease2_Passo3.zip`.

---

## Histórico: Passo 3 anterior (arquivo de amostra substituído no Passo 3B)

**PDFs mistos:** texto digital, OCR de áreas escaneadas, fotografias, tabelas e desenhos vetoriais agora têm uma política de preservação. OCR já representado por texto digital é ignorado para evitar duplicação. Tabelas com linhas são preservadas como imagens; scans coloridos ilustrados e gráficos vetoriais complexos podem permanecer como fac-símile para não perder figuras.

- Guia da entrega anterior: **`TESTE_WINDOWS_PR2_3.md`**. O **retorno atual deve seguir** `TESTE_WINDOWS_PR2_3B.md`.
- PDF sintético corrigido de 7 páginas: **`samples/PDF_misto_PR2_passo3B.pdf`**. O PDF de nome antigo foi retirado por conter uma imagem incorreta.
- Base de segurança: **`BASELINE_PR2_PASSO2_CODIGO.zip`** (snapshot do código/documentação/amostras do Passo 2, sem o histórico de ZIPs aninhados). A distribuição integral do Passo 2 permanece disponível separadamente.
- O Passo 2 foi aprovado pelo testador no Windows (10 verificações SIM).
- Limites e resultados técnicos: `MEDICOES_PR2_3.md`.

---

**PDF adaptável após OCR:** páginas digitalizadas reconhecidas pelo Tesseract são reorganizadas em parágrafos pesquisáveis e selecionáveis, com fonte, tamanho, margens e alinhamento ajustáveis. O **Passo 1B**, aprovado pelo testador, foi preservado como backup. O documento original continua intacto.

- Teste anterior: **`TESTE_WINDOWS_PR2_2.md`**; roteiro anterior: `TESTE_WINDOWS_PR2_1B.md`.
- Backup integral do Passo 1B: **`BASELINE_PR2_PASSO1B.zip`** (inclui a Etapa 8 e os backups históricos).
- Plano das seis entregas: **`ROTEIRO_PRE_RELEASE_2.md`**.
- Exemplo principal: `samples/PDF_OCR_adaptavel_PR2.pdf` (duas páginas escaneadas); arquivo `OCR_adaptavel_referencia_PR2.json` para testes automatizados. A amostra anterior `PDF_digitalizado_filtros_PR2.pdf` continua disponível.
- Mantida a máscara otimizada do Passo 1B, aprovada em seis verificações reais no Windows.
- Ao concluir OCR de um PDF no modo original, o programa oferece **Ativar PDF adaptável**; o usuário também pode ativar manualmente.
- O texto reconhecido é recuperado do SQLite e convertido em parágrafos com vínculo aproximado às coordenadas da imagem para seleção/destaques. Não modificamos o PDF original, os registros de OCR nem os arquivos do Google Drive.
- Limites: OCR pode errar palavras, ordem de leitura e parágrafos; reconstrução de tabelas, imagens misturadas e layouts complexos é assunto do **Passo 3**. A interface/Qt do modo adaptável deverá ser confirmada no Windows.

---

## Base herdada da Etapa 8

Evolução da Etapa 7 (PDF), preservando os leitores, a biblioteca física com pastas, os filtros, destaques, marcadores, texto multilíngue e tradução opcional de PDFs por Ollama.

## Novidade

O Reader permite abrir **arquivos de leitura armazenados no Google Drive**, mediante conexão autorizada pelo navegador. A função aparece em **Arquivo → Abrir do Google Drive…** e `Ctrl+Shift+G` na Home ou no leitor. Faz **somente leitura** da nuvem: mostra pastas e arquivos compatíveis e baixa somente o documento escolhido para um cache local isolado. O menu **Arquivos salvos (offline)** abre documentos que já foram baixados mesmo sem conexão com o Google. Nenhum título remoto é movido para a biblioteca principal automaticamente.

### Instalação da versão de desenvolvimento (Windows)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

O Reader convencional **não depende** de `requirements-cloud.txt` e continua abrindo offline. O Ollama também permanece opcional para traduções de PDF. A tradução de quadrinhos e balões **não está no núcleo oficial**.

### Autorização do Google Drive

Para testar em uma conta real, são necessárias credenciais OAuth 2.0 do tipo Desktop app, criadas em um projeto com Google Drive API habilitada e usuário adicionado aos Test users (enquanto o aplicativo estiver em teste). Consulte **TESTE_WINDOWS_8.md**. A aplicação **não contém um cliente OAuth público pronto**. Nunca digite sua senha dentro do Reader; o login ocorre no navegador.

O escopo usado neste protótipo é `https://www.googleapis.com/auth/drive.readonly`. Ele concede **acesso de leitura amplo a todos os arquivos da conta** e é **restrito**, com requisitos específicos de verificação para a publicação pública. Antes de distribuir a integração para o público, devemos redesenhar o fluxo com `drive.file` + Google Picker, ou concluir os requisitos de verificação exigidos. Documentação oficial: https://developers.google.com/workspace/drive/api/guides/api-specific-auth

As credenciais de sessão são armazenadas por `keyring` no cofre do sistema operacional Windows, não na pasta do código. O Reader guarda apenas o caminho do JSON escolhido em `QSettings`. O botão Desconectar exclui a sessão local salva; para revogar totalmente o acesso, utilize as configurações de segurança da sua Conta Google.

### Limitações desta etapa

Somente `.pdf`, `.epub`, `.cbz`, `.cbr`, `.zip`, `.rar`; documentos Google Workspace nativos não são convertidos, não há upload ou sincronização, e cada download está limitado a 512 MiB. O cache não é criptografado nem apagado automaticamente e pode ocupar disco; fica em `google_drive_cache` ao lado do banco local do Reader, no perfil do usuário. A abertura remota não funciona sem internet, mas **arquivos anteriormente baixados** podem ser abertos offline. A Etapa 8 já foi aprovada pelo testador no Windows em 10 verificações. Os testes locais do Passo 2 não substituem a validação gráfica no Windows.

Para detalhes de arquitetura, confira **ARQUITETURA.md**; roteiro completo em **TESTE_WINDOWS_8.md**. A Etapa 8 validada é preservada em `BASELINE_ETAPA8.zip`, que contém os backups encadeados anteriores.
