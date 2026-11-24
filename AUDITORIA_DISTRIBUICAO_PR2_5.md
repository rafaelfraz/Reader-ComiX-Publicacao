# Auditoria preparatória — dependências, segurança e instalador

**Não é uma revisão jurídica nem declaração de conformidade para distribuição pública.** Este relatório separa o que foi verificado no código e os bloqueios que exigem decisão antes da publicação do executável.

## Situação atual

- Programa desktop Python/PySide6: Qt/PDF/QtWebEngine nativos devem ser testados com empacotador em Windows limpo (Passo 6); não há executável desta entrega.
- `requirements.txt` fixa versões de PySide6/rarfile/Pillow. `requirements-optional.txt` instala PyMuPDF; `requirements-cloud.txt` instala bibliotecas Google apenas para o Drive. Não empacotar Ollama ou modelos por padrão.
- Para quadrinhos RAR/CBR, `rarfile` precisa de backend 7-Zip. Instalar o pacote Python não é suficiente para um executável independente se o 7-Zip não for integrado/instalado.
- O modo OCR chama um Tesseract externo. A Etapa 6 do plano deverá decidir se o binário e os dados de idioma entram no instalador, com licença e atribuição apropriadas.
- Drive `drive.readonly`: escopo de acesso amplo/restrito; a versão beta depende de OAuth Desktop configurado. Um aplicativo público não pode exigir que cada usuário crie um projeto Google Cloud: avaliar Google Picker/`drive.file` ou processo de verificação do Google.
- A tradução de PDF com Ollama permanece opcional. A tradução de balões foi removida do núcleo oficial.
- Histórico remoto e offline ainda usa identidades distintas; esse comportamento é conhecido, não alterado neste passo.
- O leitor PDF remoto pode executar transferências durante a renderização no Qt. O CBZ usa transferência em thread separada; não extrapolar esse comportamento para o PDF.

## Verificações de licença a concluir antes de redistribuir

- **PySide6/Qt**: Qt para Python pode ser usado sob LGPLv3/GPLv3 ou licença comercial, com obrigações específicas de redistribuição. https://doc.qt.io/qtforpython-6/commercial/index.html
- **PyMuPDF**: AGPLv3 ou licença comercial; sua inclusão na distribuição final deve ser deliberadamente decidida. https://pymupdf.io/licensing
- **Tesseract**: motor OCR sob Apache 2.0; verificar também pacotes de idioma. https://github.com/tesseract-ocr/tesseract/blob/main/LICENSE
- **7-Zip/RAR**: variantes da LGPL e restrições unRAR em partes do código; avaliar os termos antes de embutir executáveis no instalador. https://github.com/ip7z/7zip/blob/main/DOC/License.txt
- **Modelos IA/Google OAuth**: auditoria independente de cada modelo escolhido e revisão do processo de consentimento/armazenamento de credenciais.

## Critérios de entrada no Passo 6

1. Aprovação do Passo 5 no Windows com os arquivos de teste remotos, locais e uma biblioteca existente; testar também uma coleção com muitas anotações.
2. Estratégia de licenciamento e arquivos de aviso das dependências; sem supor que "open source" significa livre de obrigações.
3. Instalador Windows em máquina sem Python/Qt/Tesseract/7-Zip, com funcionalidades claramente diferenciadas entre obrigatórias e opcionais.
4. Verificação de antivírus/SmartScreen, assinatura (se disponível), criação e remoção de atalhos, atualização e desinstalação sem excluir a biblioteca do usuário.
5. Limite de tamanho, memória, comportamento sob rede lenta e fallback offline; sem alegar que o PDF remoto não bloqueia em todas as redes.
6. Nunca publicar arquivo OAuth pessoal, token Google, banco de dados de usuário ou cache privado junto ao ZIP/EXE.
