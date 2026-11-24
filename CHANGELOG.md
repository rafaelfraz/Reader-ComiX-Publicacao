# Passo 5B — reconstrução segura
- Reconstrução a partir do Passo 4C aprovado.
- Restauração do `RangeReader` da base aprovada (reversão da otimização de leitura do Passo 5).
- Índices SQLite aditivos com transação explícita após migrações de versões antigas.
- Scripts Windows de instalação, inicialização e diagnóstico.
- Testes de regressão do fluxo de intervalos e de migração de uma biblioteca antiga.
- ZIP principal enxuto, sem backups históricos gigantes aninhados; backup de código do Passo 4C incluído.
- Fonte, PDFs originais, marcadores e recursos de nuvem não foram intencionalmente modificados.

---

## Pré-Release 2 — Passo 4C (correção de PDF remoto e navegação CBZ)

- Correção da chamada `QPdfDocument.load(QIODevice)`: verifica `status()` em vez de interpretar o retorno `None` como enum `Error`; tratamento de `Loading` e de erro com mensagem sem `AttributeError`.
- CBZ remoto: `RemoteComicArchive` busca e descompacta páginas em thread dedicada, usa fila limitada, antecipa a página seguinte e não bloqueia a janela para aguardar bytes.
- Leitura normal e contínua: indicadores de carregamento pendente, verificações periódicas via Qt; navegação não bloqueia enquanto o Drive transfere dados de quadrinhos.
- Contadores de transferência não bloqueiam a thread gráfica à espera do lock de uma requisição HTTP.
- Encerramento de tarefa CBZ usa limpeza posterior, sem esperar pela rede na thread gráfica.
- Testes com Qt simulado e dados CBZ reais (sem internet); mais dois testes Qt/PDFium reservados para Windows com PySide6 real.
- Não modifica o fluxo offline nem os dados da nuvem; mantém histórico anterior e backup do código do Passo 4B.

## Pré-Release 2 — Passo 4B (correção de parâmetro ausente na abertura remota)

- Corrigido `AttributeError` no worker Google Drive: o botão **Ler na nuvem** não enviava `cache_root` e a preparação tentava acessar `.parent` de `None`.
- Adicionada validação explícita do parâmetro e três testes de regressão para a passagem do argumento, a mensagem de erro e a criação do marcador local.
- Mantidas todas as funções de download offline, leitura local e OAuth da versão anterior.
- Necessário reteste no Windows com PDF e CBZ reais no Drive; nenhuma alegação de login/streaming real validado neste ambiente.

## Pré-Release 2 — Passo 4 (Google Drive streaming experimental)

- Adiciona escolha entre **Ler na nuvem** (PDF/CBZ/ZIP) e **Baixar para leitura offline** (todos os formatos anteriores); download é o comportamento padrão aprovado da Etapa 8.
- Integra busca de blocos autorizados HTTP Range com validação estrita de resposta parcial e cache LRU de 12 MiB na memória.
- Adiciona suporte a ZIP remoto por acesso aleatório às páginas e um dispositivo QIODevice para leitura PDF por intervalos, com ressalva de teste Qt real ainda pendente.
- Mantém marcadores e anotações no modo nuvem com pequena referência local `.cmxremote`, sem copiar o livro completo.
- Mantém intactas a biblioteca, os modos locais, OCR/PDF adaptável, filtros dos Passos 1B–3B e exportações.
- Restringe OCR/PDF adaptável e escurecimento avançado do PDF remoto até o download offline; formatos EPUB/CBR/RAR seguem sem streaming.
- Documenta limites de conexão, volume de dados, diferenças entre anotações do modo remoto/offline e possível espera em rede lenta.
- Inclui PDFs/CBZ sintéticos e 12 novos testes da camada de intervalos.

## Pré-Release 2 — Passo 3B: correção após testes reais no Windows

- Corrigida a **amostra** da página 3: ao montar a página híbrida, o gerador usava uma variável de imagem sobrescrita na página 2. Isso inseria a digitalização anterior na posição destinada à fotografia. A nova amostra tem imagem correta e nome distinto, para evitar dados de OCR em cache da amostra com defeito.
- Mantidos deduplicação do OCR, textos nativos e preservação da imagem colorida da página 3.
- Layout lateral de duas colunas quando ambas forem reconhecidas de forma conservadora; título comum permanece separado, e ordem de busca/cópia continua esquerda → direita. Qt usa uma tabela somente de apresentação, sem reconstruir o documento original.
- Páginas com figuras/tabelas ou layout incerto permanecem na representação linear/conservadora; gráfico da página 7 segue preservado como fac-símile.
- Corrigidos títulos de janela/diálogo que ainda indicavam Passo 1B.
- Acrescentados 6 testes de regressão; 148 executados, 146 aprovados e 2 pulados por indisponibilidade de Qt real no ambiente. Reteste gráfico no Windows obrigatório.
- Não iniciado o Passo 4 (leitura remota seletiva no Drive).

## Pré-Release 2 — Passo 3: PDFs mistos

- Mantidas as melhorias aprovadas nos Passos 1B e 2.
- Reorganização híbrida: blocos de texto digital, OCR remanescente e imagens posicionados por regiões da página, sem descartar as fontes nativas.
- OCR sobreposto a texto nativo é deduplicado geometricamente; dados armazenados em SQLite não são modificados.
- Regiões raster compostas quase exclusivamente por texto podem ser substituídas pelos respectivos parágrafos OCR; fotografias coloridas permanecem.
- Tabelas com linhas detectadas pelo PyMuPDF são recortadas como imagem para preservar as células visuais; o texto fora da tabela segue adaptável.
- Páginas de scan ilustrado ou com gráficos vetoriais complexos permanecem como fac-símile para evitar perda silenciosa de arte ou diagramas; interface exibe alerta contextual.
- Novo PDF de 7 páginas, conjunto de OCR de referência, testes de layout misto/FakeQt e teste real Qt executável no Windows.
- Não houve alteração no Drive, biblioteca, OCR original, banco de dados ou funcionalidade de tradução de PDF.
- O Passo 4 (leitura remota seletiva no Drive) ainda não foi implementado.

# Histórico de alterações

## Pré-Release 2 — Passo 2: PDF adaptável após OCR

- O texto de Tesseract armazenado no SQLite é agrupado em parágrafos próprios de leitura adaptável, em vez de depender da imagem digitalizada.
- Mapeamento sequencial de caracteres OCR a caixas originais aproximadas, respeitando os índices UTF-16 do Qt, inclusive caracteres Unicode fora do BMP.
- Preservado o motor anterior de PDF com texto nativo e a possibilidade de voltar ao PDF original.
- Após reconhecer um PDF no modo original, o Reader oferece a opção **Ativar PDF adaptável**.
- Painel indica quando a página atual utiliza texto reconhecido por OCR.
- Amostra nova de duas páginas escaneadas, referência de OCR e testes de parágrafos, persistência, texto original intacto e construção do reflow.
- 131 testes: 130 aprovados neste ambiente e 1 teste com PySide6/Qt real adiado para o Windows.
- Backup integral `BASELINE_PR2_PASSO1B.zip` e guia `TESTE_WINDOWS_PR2_2.md`.
- A detecção de tabelas/imagens misturadas continua reservada ao Passo 3.


## Pré-Release 2 — Passo 1B: desempenho dos filtros em PDFs digitalizados

- Corrigida lentidão reportada ao alternar para Fundo escuro após OCR: duas operações morfológicas de alto custo em imagens grandes foram reduzidas por uma máscara calculada em resolução proporcional, mantendo a composição final no tamanho original.
- Na página de 1.800 × 2.400 px do benchmark local, o tempo de `darken_scanned_paper` caiu de cerca de 20 s para menos de 1 s; resultados e ressalvas em `MEDICOES_PR2_1B.md`.
- Menu **Filtros → Fundo escuro** em PDF utiliza a política seletiva (não a inversão total de pixels) e evita inversão dupla quando a aparência também está escura. A intensidade continua ajustável.
- Proteção de legendas claras em regiões coloridas ampliada para páginas grandes.
- Adicionados 2 testes de regressão (121 automatizados no total).
- Não houve modificação no OCR salvo, documentos de origem, Drive ou PDF adaptável. O Passo 1 original está preservado em `BASELINE_PR2_PASSO1.zip`.


## Pré-Release 2 — Passo 1: filtros para PDF digitalizado

- Corrigida a política de papel escuro para digitalizações em imagem de página inteira **quando houver palavras reconhecidas pelo OCR local**.
- O filtro agora usa retângulos OCR da página para realçar letras e escurecer papel quase neutro; preserva cores e mantém a versão original intacta.
- PDFs com imagens menores continuam usando a proteção de áreas raster implementada na Etapa 6B.
- Incluídos 7 testes automatizados novos (119 no total), documento sintético de duas páginas e guia Windows específico.
- Preservada a Etapa 8 integral em `BASELINE_ETAPA8.zip`; subetapas 2–6 ainda não implementadas.
- Limite conhecido: fotos acromáticas claras podem mudar de aparência; em scans sem OCR, mantém-se a proteção conservadora.


## Etapa 8 — Integração Google Drive (somente leitura)

- Integrada entrada **Abrir do Google Drive…** à Home e à barra de leitura (`Ctrl+Shift+G`).
- Criado navegador de pastas do Google Drive e listagem de documentos compatíveis com paginação.
- OAuth Desktop pela conta Google via navegador; tokens guardados no cofre de credenciais do sistema (`keyring`).
- Downloads isolados, incrementais e atômicos para pasta de cache; nomes remotos não compõem os caminhos locais.
- Abertura de arquivos em cache quando offline; preservação dos marcadores graças ao caminho local por ID.
- Mantida integralmente a tradução de PDF opcional e removida a tradução de quadrinhos do núcleo, conforme decisão anterior.
- Novo `requirements-cloud.txt` e testes do Drive com serviço simulado. Sem alterações em arquivos remotos.
- API com escopo restrito `drive.readonly` apenas para beta; verificação/menor privilégio pendente para lançamento público.

Etapas anteriores documentadas nos backups encadeados em `BASELINE_ETAPA7_PDF.zip`.
