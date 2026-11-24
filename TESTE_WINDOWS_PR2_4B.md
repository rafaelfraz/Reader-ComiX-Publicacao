# Reteste Windows — Pré-Release 2 · Passo 4B

**Problema corrigido:** o Google Drive listava os arquivos, mas ao usar **Ler na nuvem** surgia a mensagem genérica “A conexão com o Google Drive falhou…”. A preparação remota recebeu agora o parâmetro `cache_root` que faltava.

## Iniciar

Extraia **este ZIP em uma pasta NOVA** e abra PowerShell na pasta de `main.py`. Instale as dependências caso ainda não exista `.venv` nessa pasta:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

O login OAuth está **inalterado**. Use o JSON do projeto já configurado. Não compartilhe senhas, JSON OAuth ou tokens.

## Reteste principal

1. Abra o Drive pelo Reader (`Ctrl + Shift + G`) e conecte sua conta.
2. Selecione **Ler na nuvem (experimental; PDF/CBZ/ZIP)**.
3. Abra `PDF_drive_remoto_PR2_4.pdf`; confira as seis páginas e o volume de transferência no rodapé.
4. Abra `CBZ_drive_remoto_PR2_4.cbz` no mesmo modo; confira as seis páginas.
5. Reabra o CBZ na nuvem e teste marcadores.
6. Confira que não houve cópia integral adicional desses livros em `google_drive_cache` apenas pelo uso do modo remoto.
7. Confira a opção **Baixar para leitura offline** com o mesmo PDF.

**Checklist**

```text
[SIM/NÃO] A mensagem genérica de conexão não aparece mais ao clicar Ler na nuvem
[SIM/NÃO] PDF remoto abre e permite navegar pelas seis páginas
[SIM/NÃO] CBZ remoto abre e permite navegar pelas seis páginas
[SIM/NÃO] A leitura remota mostra o total de dados transferidos
[SIM/NÃO] Os marcadores do mesmo livro remoto são recuperados ao reabrir
[SIM/NÃO] Nenhuma cópia integral nova é criada em google_drive_cache pelo modo remoto
[SIM/NÃO] Baixar para leitura offline continua funcionando
```

Caso uma nova mensagem apareça, copie apenas o texto do aviso ou uma captura de tela. O acesso HTTP por intervalo e a renderização Qt real ainda estão sendo validados nesta etapa; uma segunda falha pode ter outra causa.
