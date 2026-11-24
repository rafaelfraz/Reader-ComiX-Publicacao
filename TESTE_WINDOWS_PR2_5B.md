# Roteiro Windows — Pré-Release 2, Passo 5B

## Preparação

1. Extraia este pacote em uma pasta **nova**, sem substituir o Passo 4C.
2. Execute `INSTALAR_WINDOWS.bat` para preparar um ambiente Python isolado; **não copie** a pasta `.venv` antiga.
3. Execute `DIAGNOSTICO_WINDOWS.bat` para verificar dependências e executar a suíte. Revise qualquer relatório antes de compartilhar.
4. Execute `INICIAR_READER.bat`.

Instalação alternativa via PowerShell aberto ao lado de `main.py`:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

## Reteste curto (responda SIM ou NÃO)

- [ ] Abre a Home e o título identifica **Passo 5B**.
- [ ] Biblioteca, capas e pastas aparecem, sem perda de progresso.
- [ ] PDF e CBZ locais abrem, navegam e preservam marcadores/destaques.
- [ ] Documento PDF digitalizado: OCR, PDF adaptável e Fundo escuro estão corretos.
- [ ] PDF misto (amostra passo3B): fotografia da página 3 e colunas da página 6 corretas.
- [ ] CBZ remoto abre por blocos sem mensagem **Não está respondendo**.
- [ ] PDF remoto abre, navega e permite marcador; informe pausas longas se ocorrerem.
- [ ] Alternativa **Baixar para leitura offline** funciona.
- [ ] EPUB e CBR continuam no modo de download.
- [ ] Fechar durante transferência não congela o Reader.

## Se houver falha

Copie as primeiras linhas do erro e indique qual arquivo/modo gerou o problema. Não envie credenciais JSON, tokens ou PDFs particulares. Execute `DIAGNOSTICO_WINDOWS.bat` e compartilhe **somente trechos relevantes depois de revisar o conteúdo**, que pode mostrar caminhos locais.
