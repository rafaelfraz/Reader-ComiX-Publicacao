# Reader.ComiX — Pré-Release 2 · Passo 2

## Meta

Validar que texto obtido de **PDFs digitalizados por Tesseract** seja realmente convertido em parágrafos do modo **PDF adaptável**, com fonte, tamanho, margens, alinhamento, busca e seleção independentes da imagem. O arquivo de origem deve permanecer inalterado; OCR e preferências ficam em SQLite local.

> A validação gráfica final só pode ser feita no Windows com Qt/PySide6 instalado. Os testes Python sem Qt verificam montagem de parágrafos, posições originais, persistência e regressões, mas não asseguram a aparência e a paginação gráfica.

## 1. Instalação e execução

Extraia o ZIP **em uma pasta nova**. Não sobrescreva a instalação aprovada do Passo 1B. No PowerShell aberto na pasta de `main.py`:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

`PyMuPDF` (arquivo `requirements-optional.txt`) é **necessário para PDF adaptável e OCR do Reader**. `Tesseract OCR` precisa estar instalado com idioma `por` (português), como nas etapas anteriores. Google Drive (`requirements-cloud.txt`) é opcional para PDF local; a tradução por IA/Ollama não é necessária.

Caso o PDF já tenha OCR válido salvo pelo Reader e não tenha mudado no disco, **não é necessário repetir o reconhecimento**. O arquivo de referência `samples/OCR_adaptavel_referencia_PR2.json` serve apenas para os testes automatizados; não é uma configuração que você precisa importar na interface.

## 2. Teste principal — reconhecer e ativar

1. Abra `samples/PDF_OCR_adaptavel_PR2.pdf`. Ele possui **duas páginas inteiramente digitalizadas**, sem texto nativo.
2. Ainda no **PDF original**, abra **OCR — Reconhecer texto**. Selecione `Português (por)`; escolha **Páginas: todas** (ou reconheça primeiro só a página 1 para testar o caso parcial), rotação `0°`, segmentação automática e DPI ~200–300.
3. Concluído o OCR, deverá surgir uma opção **Ativar PDF adaptável**. Clique nela. Também é possível ativar manualmente no painel lateral.
4. No painel lateral, confira a mensagem **PDF adaptável após OCR: texto reorganizado**. A página deve conter texto fluido, **não a imagem da folha**.
5. Vá a **Aa — Aparência** e altere tamanho de fonte de **12 pt para 28 pt**, margem **Média → Larga** e alinhamento **Esquerda**. Confirme que as palavras e linhas mudam de posição, e que o número de páginas adaptadas pode aumentar.
6. Use **buscar** o trecho `texto desta pagina` e depois `leitura adaptavel`; confira se encontra os termos no modo adaptado.
7. Selecione uma frase na versão adaptada, copie o texto e teste a criação de um destaque ou marcador.
8. Retorne a **PDF original**. Verifique que a digitalização continua visivelmente intacta e que as anotações continuam associadas ao documento.
9. Feche e reabra o Reader. Ative o modo adaptável novamente sem refazer o OCR e confirme a persistência das preferências e marcações.

## 3. Situações de borda

- **Página parcialmente reconhecida:** execute OCR somente na página 1; ao ativar o modo adaptável, a página 1 deve apresentar texto fluido e a página 2 deve continuar como imagem. Reconheça a página 2 e abra novamente o modo adaptável para conferir atualização.
- **Texto original e OCR:** abra um PDF que já possua texto extraível e verifique que a leitura adaptável continua funcionando normalmente. Não alteramos seu mecanismo de extração nativa.
- **Idioma e rotação:** texto torto, manuscrito, tabelas, colunas e fórmulas podem exigir OCR com outra configuração ou conferência no original.
- **Filtro Fundo escuro:** retorne ao modo PDF original e confirme que a otimização do Passo 1B continua fluida após OCR.
- **Google Drive:** um PDF já baixado no cache do Drive deve conservar as preferências e o OCR enquanto o caminho do arquivo e sua versão não forem alterados.
- **Bancos e arquivos:** o original nunca deve ser regravado; se possível compare tamanho/data de modificação, ou SHA-256 antes/depois.

## 4. Resposta de teste para copiar

```text
[SIM/NÃO] Texto digitalizado vira parágrafos na versão adaptada (sem imagem inteira)
[SIM/NÃO] OCR das duas páginas aparece após reconhecimento
[SIM/NÃO] Fonte 12 → 28 pt realmente muda a paginação/visual
[SIM/NÃO] Margens e alinhamento são aplicados
[SIM/NÃO] Pesquisa de frase funciona no PDF adaptado
[SIM/NÃO] Seleção/cópia de trecho e destaques funcionam
[SIM/NÃO] Alternar original/adaptável mantém página e anotações
[SIM/NÃO] Fechar e reabrir mantém OCR/preferências
[SIM/NÃO] Fundo escuro do Passo 1B continua fluido
[SIM/NÃO] PDF original permanece inalterado
Observações: ...
```

Se o modo adaptável ainda mostrar imagem, informe **página original**, resultado do OCR (quantidade de páginas reconhecidas), mensagem exibida no painel, tamanho da fonte e captura de tela. Se a janela apresentar “não responde”, informe o tempo aproximado e se ocorreu na conversão inicial ou ao mudar a fonte.

## Limitações deliberadas desta subetapa

A reconstrução usa **parágrafos e ordem reconhecidos pelo Tesseract**, sem IA de linguagem. Pode haver erros de palavras, separação de parágrafos e ordem de leitura em diagramações complexas; a recuperação de tabelas/fotos intercaladas é objeto do **Passo 3 — PDFs mistos**. Seleções projetadas sobre o PDF original usam **retângulos aproximados por palavra**. Não há exportação/edição do PDF, nem alteração de conteúdo remoto do Drive.
