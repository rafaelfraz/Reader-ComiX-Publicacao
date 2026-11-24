# Reader.ComiX — Plano do Pré-Release 2

**Base de trabalho:** Etapa 8 (Google Drive), aprovada em 10 verificações manuais no Windows pelo testador. O pacote original da Etapa 8 permanece preservado em `BASELINE_ETAPA8.zip` (que inclui os backups anteriores). O trabalho será dividido em seis entregas independentes, uma aprovada de cada vez.

| Ordem | Subetapa | Meta de aceitação | Status |
|---|---|---|---|
| 1 | Filtros para PDF digitalizado | Escaneados com OCR: papel escuro e texto legível; PDFs com imagens menores conservam suas fotografias; arquivo-fonte intocado | **Passo 1B aprovado no Windows pelo testador (seis verificações SIM)** |
| 2 | PDF adaptável após OCR | Reorganização real de texto OCR, pesquisa, seleção, tamanho da letra/margens; preservação de páginas e anotações | **Passo 2 aprovado no Windows (10 SIM)** |
| 3 | PDFs mistos | Transição previsível entre texto digital, raster, imagens e tabelas sem perda silenciosa | **Passo 3B aprovado no Windows (6 SIM)** |
| 4 | Leitura remota do Drive | Leitura experimental de PDF/CBZ/ZIP por Range; download offline permanece | **Passo 4C em reteste Windows após falha no PDF e congelamento do CBZ remoto** |
| 5 | Revisão do código e otimização | Perfilamento de tempo/memória, refatoração, avaliação de dependências e licenças | Planejado |
| 6 | Testes gerais e instalador | Testes em Windows limpo sem Python, empacotamento de bibliotecas e OCR, assinatura/atualização conforme viabilidade | Planejado |

## Critérios permanentes

- Preservar CBR/CBZ, EPUB/PDF, biblioteca, Google Drive opcional, marcadores, destaques, pesquisa e tradução opcional de PDF.
- Nenhuma gravação nos documentos de origem nem alteração remota no Drive.
- OCR local e tradução por IA permanecem opcionais; não incluir tradução automática de balões no núcleo oficial.
- Informar limites conhecidos, especialmente PDFs com fotografias em escala de cinza e documentos complexos.
- Separar testes automatizados dos testes gráficos reais no Windows. Não declarar uma etapa aprovada pelo usuário apenas com testes automatizados.

## Passo 1 — entrega técnica

`reader_comix/reading/fixed_paper.py` diferencia imagens individuais de digitalizações que ocupam a página inteira. Ao encontrar registro OCR válido para essa página, escurece pixels claros e quase neutros (papel) e realça a tinta na área das palavras reconhecidas. Pixels de cor preservam seu RGB. Para scans sem OCR, o filtro conservador existente continua protegendo o raster completo para não inverter fotografias sem referência de texto. Em imagens preto e branco de alto contraste, o usuário deverá comparar visualmente o resultado com Original. `Filtros → Preto e branco destacado`, `Sépia` e `Nítido` continuam utilizando os efeitos anteriores.

O Passo 1 **não** corrige o algoritmo de geração de texto do PDF adaptável. Isso é objeto do Passo 2. A página 2 do arquivo de amostra ajuda a verificar uma regressão, mas não corresponde à validação completa do Passo 3.


## Reteste do Passo 1B (responsividade)

O testador confirmou resultados visuais do Passo 1 em Windows, mas relatou que, ao aplicar Fundo escuro em páginas após OCR, o Windows marcou o Reader como “não responde” antes de concluir. A correção 1B reduz drasticamente o custo das operações de máscara sem alterar dados. A aceitação depende de retestar o PDF sintético e um PDF digitalizado real, inclusive ao trocar de página e usar a rolagem contínua. O Passo 2 só deverá iniciar após essa validação.


## Passo 2 — texto OCR convertido em parágrafos

O testador confirmou em Windows os seis cenários do Passo 1B sem mais bloqueios. O Passo 2 parte desse pacote como base, sem reverter o processamento de papel escuro. `reading/ocr_reflow.py` normaliza palavras do Tesseract em parágrafos, acompanha a ordem de leitura e mantém coordenadas aproximadas de origem. `formats/pdf.py` usa esses parágrafos no `PdfReflowBook`, preservando o mecanismo já aprovado para PDFs com texto nativo. Após concluir OCR, a interface oferece ativar o modo adaptável. A atualização de fonte/margens se dá pelo mecanismo existente de `EpubBook.reflow`.

A coleta de imagens, tabelas, colunas complexas e PDFs mistos fica para o Passo 3. Nenhum arquivo de origem é modificado. A funcionalidade exige o teste visual do documento de exemplo em Windows antes de sua aprovação final.


## Passo 3 — páginas mistas

O testador confirmou o Passo 2 (10 verificações SIM). A construção do PDF adaptável passou a considerar texto nativo + OCR não duplicado + imagens. Tabelas com linhas tornam-se imagens recortadas; páginas ilustradas ou gráficos vetoriais complexos podem ser preservados integralmente como fac-símile. O modo original mantém OCR, seleção e anotações. PDF sintético de 7 páginas e guia `TESTE_WINDOWS_PR2_3.md`. A aprovação real ainda depende do teste Windows do usuário.


## Passo 3B — correção antes do Drive remoto

O testador aprovou 10 de 12 itens do Passo 3, mas detectou o recorte errado na página 3 e o achatamento visual das duas colunas da página 6. O primeiro defeito era do *gerador da amostra*: a página 2 havia sido inserida como imagem na página 3. O segundo defeito era da representação HTML: conteúdo em duas colunas era convertido numa sequência de parágrafos de largura total. O Passo 3B corrige ambos, com nova amostra para não reusar OCR salvo e estrutura lado a lado para duas colunas claras. A página 7 permanece intocada conforme o aceite.

A aceitação do Passo 3B exige teste gráfico Windows e não antecipa o Passo 4.


## Passo 4 — leitura por intervalos no Drive

O Passo 3B foi aprovado (seis verificações SIM). O Passo 4 inclui `cloud/ranges.py`, `cloud/remote.py` e `cloud/remote_books.py` para solicitar blocos HTTP `Range` da API Google Drive em vez de manter sempre uma cópia completa. A implementação inicia com PDF e CBZ/ZIP; EPUB/CBR/RAR preservam download integral. Um `.cmxremote` pequeno por arquivo é usado somente como chave para progresso e marcações; o conteúdo remoto fica em cache RAM limitado a 12 MiB. Verificação da versão antes da abertura, validação de resposta `206` e `Content-Range` e proteção de caminhos são obrigatórias. O modo offline existente é o padrão.

As condições de tempo de rede, compatibilidade do `QPdfDocument` com `QIODevice` Python, comportamento em queda de conexão, consumo de dados e tratamento de tela sem resposta deverão ser validados no Windows antes do aceite. A unificação dos históricos remoto/offline e a redução da latência da interface podem ser revisitadas no Passo 5.


## Passo 4C — correção obrigatória do streaming

No Passo 4B, o testador confirmou em Windows que o CBZ remoto baixava blocos mas a janela travava na troca de páginas; a abertura do PDF resultava em erro `NoneType.name`. O Passo 4C corrige a verificação de status do PDF por `QIODevice` e move as transferências/descompressão do CBZ para uma tarefa de leitura assíncrona, integrada aos modos discreto e contínuo do Reader. Os testes de integração Qt e da rede real são obrigatórios antes do aceite. A funcionalidade offline da Etapa 8 permanece padrão e não foi alterada.

## Passo 6 — Candidato de distribuição Windows (RC1)

- Passo 5B reconstruído: testes manuais no Windows aprovados 10/10.
- Candidato RC1: scripts PyInstaller/Inno Setup, workflow manual GitHub e testes de distribuição preparados.
- Pendência obrigatória: compilar EXE no Windows, executar `packaging/smoke_windows.ps1` e validar o Setup em sistema limpo.
- Pendência de lançamento público: licenças de Qt/PyMuPDF/Tesseract/7-Zip, credenciais OAuth públicas, assinatura e atualização/desinstalação.
