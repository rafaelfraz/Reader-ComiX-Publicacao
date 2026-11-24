# Reader.ComiX 2 — Etapa 8: testes do Google Drive no Windows

## 1. Preparar o Reader

Descompacte em pasta nova, preservando a Etapa 7 (PDF) como referência. No PowerShell, na pasta de `main.py`:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

**Atenção:** não existe um arquivo OAuth real incluído no pacote. Ninguém precisa fornecer senha Google ao Reader. O login ocorre apenas pelo navegador Google.

## 2. Gerar credenciais OAuth de teste (Google Cloud)

Somente para esta edição de desenvolvimento; para uma versão pública, o mantenedor deverá criar/validar as credenciais da aplicação.

1. Entre em https://console.cloud.google.com/ e crie ou escolha um projeto.
2. Em APIs e serviços, habilite **Google Drive API**.
3. Em **Google Auth Platform**, configure Branding (tela de consentimento) e Audience (público). Para teste com contas externas, cadastre sua conta na lista **Test users**.
4. Em Data access, configure o escopo **`https://www.googleapis.com/auth/drive.readonly`**. Ele autoriza leitura de todos os arquivos do Drive da conta, não apenas dos PDFs. É escopo *restrito* e precisa de análise antes de distribuição pública. **Não é autorização somente para uma pasta!**
5. Em Clients, crie um OAuth Client ID do tipo **Desktop app / Aplicativo para computador** e baixe o JSON.
6. Guarde-o FORA da pasta pública do projeto e nunca publique credenciais, tokens ou arquivos privados no GitHub.
7. No Reader, clique **Arquivo → Abrir do Google Drive…** (ou `Ctrl + Shift + G`), depois **Conectar conta…** e selecione o JSON. O navegador abrirá para conceder permissão.

Se a tela informar que o aplicativo está em teste, somente contas adicionadas como usuárias de teste poderão autorizar. A autorização pode expirar, exigindo novo login. Em caso de bloqueio pela política da sua instituição, não tente contornar as restrições: teste com uma conta autorizada.

## 3. Teste A: listagem, pastas e formatos

- [ ] Abrir **Google Drive** pela Home e pelo atalho `Ctrl + Shift + G`.
- [ ] Conectar uma conta autorizada; confirmar que o Reader não solicitou a senha dentro de sua janela.
- [ ] Listar arquivos da raiz e entrar em uma pasta; retornar usando **← Voltar**.
- [ ] Conferir que só aparecem pastas e arquivos `.pdf`, `.epub`, `.cbz`, `.cbr`, `.zip`, `.rar`.
- [ ] Criar no Drive uma pasta com mais de 100 itens; conferir **Carregar mais arquivos**.
- [ ] Confirmar que arquivos nativos Google Docs/Sheets/Slides não são mostrados nesta edição.
- [ ] Confirmar que nenhum item é automaticamente adicionado à biblioteca física principal.

## 4. Teste B: download e abertura

- [ ] Abrir um PDF do Drive; a primeira vez deve baixar uma cópia para o cache.
- [ ] Confirmar que o PDF abre normalmente, inclusive com marcadores e destaques.
- [ ] Fechar e abrir novamente o mesmo PDF: deve aproveitar o cache se a versão remota não mudou.
- [ ] Repetir com EPUB e CBZ/CBR.
- [ ] Renomear um arquivo no Google Drive sem alterar sua extensão: o progresso deve continuar associado ao mesmo cache.
- [ ] Substituir o conteúdo do arquivo do Google Drive: ao abrir outra vez, deve baixar a versão atualizada.
- [ ] Cancelar um download grande e verificar que não se abre arquivo incompleto.
- [ ] Confirmar que o arquivo remoto original não foi modificado.

## 5. Teste C: offline e segurança

- [ ] Desligar a internet, abrir o Reader e entrar em **Arquivos salvos (offline)**.
- [ ] Abrir pelo menos um PDF ou CBZ já armazenado em cache.
- [ ] Confirmar que arquivos nunca baixados não estão disponíveis offline.
- [ ] Testar sem instalar `requirements-cloud.txt`: a leitura local deve funcionar normalmente, e a conexão deve apresentar orientação de instalação.
- [ ] Clicar **Desconectar**: o token salvo no cofre do sistema deve deixar de ser reutilizado (pode ser necessário usar novo login).
- [ ] Verificar que NÃO foram criados arquivos `token.json` ou `credentials.json` com dados sensíveis na pasta do projeto.
- [ ] Confirmar que a biblioteca de pastas físicas, as marcações e o tema escuro continuam funcionando.

## 6. Limitações esperadas

- Sem cliente OAuth registrado e autorizado, **não é possível testar a conexão real**. Os testes automatizados usam um serviço Drive simulado.
- Nesta versão: **somente leitura**, sem upload, alteração, exclusão, sincronização ou compartilhamento no Drive.
- Arquivos Google Docs, Sheets, Slides e atalhos nativos do Google Drive ainda não são suportados.
- Não há integração com unidades compartilhadas ou arquivos individuais abertos diretamente por URL.
- O limite por arquivo para download está configurado em **512 MiB** por segurança.
- O cache ocupa disco e não expira automaticamente; recomenda-se sua limpeza manual pelo usuário (pasta `google_drive_cache` próxima ao banco local, com o Reader fechado).
- A autenticação usa o escopo amplo `drive.readonly`, classificado pelo Google como restrito. Para a edição pública estudaremos `drive.file` + Google Picker para acesso somente aos itens escolhidos e menor superfície de permissão.

## 7. O que enviar após testar

Informe se o login funcionou, quantos arquivos foram listados, formatos testados, tempo aproximado de primeiro download e segunda abertura, teste offline, preservação de marcadores, e eventuais mensagens de erro. **Não compartilhe seu JSON OAuth, tokens, senhas ou documentos particulares.**
