# Teste Windows — Pré-Release 2 · Passo 4C

**Correção do relato real do testador de 22/11/2026.** O Passo 4B exibiu `"'NoneType' object has no attribute 'name'"` ao abrir o PDF por intervalos. O CBZ chegava a mostrar páginas, mas a janela ficava `Não está respondendo` durante a transferência.

## 1. Instalação limpa para o reteste

1. Extraia `Reader_ComiX_PreRelease2_Passo4C.zip` em uma **pasta diferente** das versões anteriores.
2. No PowerShell, abra a pasta que contém `main.py`.
3. Execute:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

**Observação:** a suíte executará no Windows dois testes extras do PySide6: abertura/renderização de PDF por `QIODevice` e decodificação assíncrona de CBZ. Execute os testes antes de abrir o Reader e envie o trecho do terminal se algum falhar. Estes testes não foram executados no ambiente de desenvolvimento sem Qt.

## 2. Reteste com os MESMOS arquivos do Drive

Não é necessário reenviar os arquivos nem refazer as credenciais OAuth. Use `Ctrl + Shift + G`, conecte a mesma conta de teste, selecione **Ler na nuvem (experimental)** e abra:

### PDF — `PDF_drive_remoto_PR2_4.pdf`

- [ ] O arquivo de seis páginas abre **sem** o erro `'NoneType' object has no attribute 'name'`.
- [ ] As páginas 1, 2 e 6 são renderizadas corretamente.
- [ ] Pode navegar, voltar e registrar um marcador.
- [ ] Não foi gravado um novo PDF completo na pasta `google_drive_cache`.
- [ ] Ao ficar sem internet, o programa apresenta aviso recuperável ou permite retornar ao download offline, sem alterar o PDF remoto.

**Atenção:** no PDF experimental, o mecanismo Qt pode buscar blocos de rede durante renderização; pequenas pausas ainda são possíveis em conexão lenta. Não considere responsividade do PDF aprovada apenas porque o documento abriu.

### CBZ — `CBZ_drive_remoto_PR2_4.cbz`

- [ ] As seis páginas abrem e aparecem na ordem correta.
- [ ] Durante uma página ainda não transferida, aparece **Carregando página da nuvem…** em vez de travar o Reader.
- [ ] Alternar entre páginas 1, 2, 3, 4, 5 e 6 não exibe “Não está respondendo”.
- [ ] Voltar para uma página recentemente visitada responde sem nova pausa perceptível.
- [ ] O rodapé mostra transferência parcial por blocos; não surge uma cópia integral do CBZ na pasta de cache offline.
- [ ] Marcadores salvos no livro remoto continuam depois de fechar e reabrir o Reader conectado.
- [ ] Sem internet, a navegação não bloqueia a interface; para ler sem internet, usar **Baixar para leitura offline**.

### Regressões

- [ ] A opção **Baixar para leitura offline** ainda abre PDF e CBZ integralmente e permite desligar a internet.
- [ ] EPUB e CBR/RAR permanecem acessíveis pelo modo de download.
- [ ] Biblioteca, filtros, OCR e PDF adaptável locais continuam intactos.
- [ ] Ao fechar ou trocar um arquivo remoto durante uma transferência, o aplicativo não congela.

## 3. Relato de falhas

Informe **formato, número da página, se estava em leitura normal ou contínua, tempo aproximado da espera e mensagem completa**. Se possível, copie o resultado do terminal da suíte ou uma captura. Não envie documentos pessoais, tokens OAuth ou o JSON de credenciais.

## 4. Limitações e critério de aprovação

- A leitura remota ainda é **experimental** e exige conexão; os dados das páginas residem em RAM, não em cache persistente.
- OCR, PDF adaptável e alguns filtros de documento PDF exigem download local.
- Marcadores do remoto e do offline ainda têm históricos separados nesta versão.
- O carregamento inicial do índice ZIP ou PDF pode consumir dados e tempo. Não há garantia de que o Qt solicite menos bytes que o arquivo inteiro em todos os PDFs.
- Se o teste Qt em Windows não passar, a Subetapa 4 permanecerá **não aprovada**; a opção offline continua sendo a alternativa segura.
