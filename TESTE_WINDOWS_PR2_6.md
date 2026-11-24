# Reteste — Pré-Release 2, Passo 6 RC1

**Objetivo:** testar a distribuição, não reescrever o leitor validado do Passo 5B.

### 1. Compilação do programa

- [ ] Windows x64 com Python 3.12 somente no computador que constrói o instalador.
- [ ] `packaging/build_windows.ps1 -RequireInstaller` conclui sem erros.
- [ ] `release/` contém ZIP portátil e Setup.exe; ambos não contêm pasta `.venv`, documentos de teste, tokens ou bancos privados.
- [ ] `packaging/smoke_windows.ps1` abre e fecha o Reader normalmente, usando perfil isolado.

### 2. PC de teste limpo, sem Python, Qt, Tesseract ou 7-Zip

- [ ] Setup instala sem exigir Python ou Visual Studio Code.
- [ ] O ícone abre o Reader com dois cliques, sem linhas de comando.
- [ ] PDF, CBZ e EPUB locais abrem normalmente.
- [ ] Google Drive oferece login e lista os arquivos quando credenciais de teste válidas forem fornecidas, sem incorporar essas credenciais ao Setup.
- [ ] Se Tesseract e 7-Zip não foram incorporados, o Reader informa a indisponibilidade opcional, sem falhar na abertura.
- [ ] Se foram incorporados, OCR por/eng e CBR/RAR funcionam sem instalação externa.

### 3. Regressão do Passo 5B

- [ ] PDF digitalizado após OCR: fundo escuro sem travar.
- [ ] PDF adaptável: fontes, margens, pesquisa, seleção e destaques.
- [ ] PDF misto: fotos, tabela, duas colunas e diagrama preservados.
- [ ] CBZ remoto: carregamento assíncrono sem “Não responde”.
- [ ] PDF remoto: abre, mantém marcadores; em rede lenta pequenas pausas são uma limitação registrada.
- [ ] Download offline funciona sem internet.
- [ ] Troca de livros durante transferência e fechamento não travam.

### 4. Atualização e desinstalação

- [ ] Cópia de segurança de `%LOCALAPPDATA%\CMX` realizada antes da comparação.
- [ ] Instalação sobre uma versão de teste anterior mantém biblioteca, marcações e configurações.
- [ ] A desinstalação remove o aplicativo e os atalhos, **não apaga** `%LOCALAPPDATA%\CMX`.
- [ ] Antivírus/SmartScreen e erros de DLL/Qt registrados com captura e texto de erro.

### 5. Relatório

Registre Windows 10/11 e versão, quantidade de RAM, versão do instalador, tamanho final do Setup e da pasta instalada, tempo de inicialização e resultados acima. Não publique arquivos OAuth, tokens, caminhos privados nem PDFs particulares.

**Não declarar RC1 lançado publicamente enquanto licenças, OAuth e teste em Windows limpo estiverem pendentes.**
