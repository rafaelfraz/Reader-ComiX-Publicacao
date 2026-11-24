# Teste Windows — Reader.ComiX Pré-Release 2 · Passo 4

**Objetivo:** validar a nova leitura remota experimental de PDF e CBZ/ZIP, sem cópia integral obrigatória no cache local. A Etapa 8 aprovada (download para cache + offline) permanece disponível e é o modo padrão.

## 1. Instalação

Extraia o pacote em **uma pasta nova**. Na pasta de `main.py`, abra PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

É possível reutilizar o JSON OAuth desktop já configurado no Passo 3B. O escopo permanece `drive.readonly`. **Não envie tokens, senha ou o JSON OAuth a terceiros.**

## 2. Prepare dois arquivos sintéticos

Suba para uma pasta de testes no seu Google Drive:

- `samples/PDF_drive_remoto_PR2_4.pdf` — seis páginas de imagens, ~6 MiB;
- `samples/CBZ_drive_remoto_PR2_4.cbz` — seis páginas ilustradas, ~6 MiB.

Os arquivos são gerados por `tools/build_pr2_step4_cloud_fixtures.py`, sem conteúdo privado. Você pode testar também um PDF ou CBZ real, mas não é necessário enviá-lo aqui.

## 3. Novo modo remoto (PDF)

1. Abra `Arquivo → Abrir do Google Drive` ou `Ctrl + Shift + G`, conecte-se e entre na pasta dos exemplos.
2. No campo **Modo de abertura**, altere a opção padrão **Baixar para leitura offline** para **Ler na nuvem (experimental; PDF/CBZ/ZIP)**.
3. Selecione o PDF de exemplo e clique em **Abrir no Reader**.
4. Confirme as seis páginas, avance para a página 5 e retorne à 2. Verifique se os marcadores funcionam. **A amostra foi gerada como imagens**: ela não contém texto pesquisável antes de OCR. A pesquisa de texto nativo pode ser conferida com outro PDF não digitalizado.
5. Veja no rodapé do leitor `Nuvem: ... MiB`; trata-se da soma dos blocos transferidos nesta abertura (não é uma métrica da memória em uso).
6. Feche o Reader e confira a pasta `%LOCALAPPDATA%\CMX\google_drive_cache`: não deve ter aparecido uma **nova cópia completa** deste PDF somente por ter usado o modo remoto. A pasta `google_drive_remote` pode conter um arquivo pequeno `.cmxremote` de referência para marcadores.
7. **Atenção:** o motor PDFium pode solicitar muitos blocos, às vezes quase todo o PDF. O modo remoto **não assegura economia de tráfego** em todos os documentos, apenas evita o download completo *obrigatório e persistente* antes de abrir.

## 4. Novo modo remoto (CBZ)

1. Reabra o Drive, escolha **Ler na nuvem** e selecione o CBZ de teste.
2. Confira que a página 1 aparece e que é possível navegar até as páginas 3 e 6.
3. Volte à página 1 e alterne entre página simples e dupla.
4. Crie um marcador, saia para a Home, reabra o mesmo CBZ no modo nuvem e confirme que o marcador voltou.
5. Confira novamente que o CBZ completo não foi adicionado ao `google_drive_cache` apenas por essa leitura. Um conjunto de pequenos blocos pode permanecer **na memória durante a sessão**, limitado a 12 MiB por documento remoto.

## 5. Erros e modo offline

- Com um livro remoto aberto, desligue a internet e tente abrir uma página **ainda não lida**. A aplicação pode apresentar página indisponível ou mensagem de falha de rede; **não deve fechar inesperadamente, corromper marcadores ou alterar o arquivo no Drive**. Páginas já na memória podem continuar abrindo.
- Reative a internet; feche/reabra o mesmo livro via Google Drive para restabelecer a sessão.
- No campo Modo de abertura selecione a opção padrão **Baixar para leitura offline**, abra o mesmo arquivo e depois teste **Arquivos salvos (offline)** sem internet.
- **PDF adaptável, OCR e proteção avançada do Fundo escuro:** exigem selecionar **Baixar para leitura offline**. Não tente aplicar OCR remoto: o botão fica desabilitado.
- **EPUB e CBR/RAR:** nesta subetapa **não** têm streaming e devem ser abertos pela opção de download para leitura offline. CBR/RAR ainda exigem o extrator 7-Zip configurado.
- Verifique que a biblioteca local, filtros e documentos dos passos 1B–3B permanecem funcionais.

## 6. Limitações conhecidas

- **Interface Qt/PDF remoto ainda não validada neste ambiente de compilação.** Este teste no Windows é obrigatório antes de aprovar o Passo 4.
- Se o Google Drive não responder com HTTP `206` e `Content-Range` válido, a leitura remota deve falhar com orientação para baixar; **o Reader não realiza um GET integral silencioso** em substituição.
- O streaming pode gerar muitas solicitações, consumir dados móveis e causar esperas em conexões lentas. A renderização inicial de PDF ainda pode bloquear temporariamente a interface; estudar tarefas assíncronas no Passo 5.
- **Livro remoto e cópia offline usam históricos de anotações diferentes nesta versão.** Reabrir o mesmo arquivo **no mesmo modo** conserva suas anotações. Unificar os históricos é uma melhoria posterior, se desejada.
- Para compatibilidade e segurança, cada livro remoto tem limite inicial de 2 GiB. Arquivos remotos precisam de conexão contínua, e a leitura não funciona offline sem cópia baixada.
- O marcador `.cmxremote` contém apenas nome, tipo, tamanho, ID e data do arquivo remoto. Não é um PDF/CBZ nem permite leitura offline; não contém tokens ou conteúdo do livro.

## Retorne com este checklist

```text
[SIM/NÃO] PDF do Drive abre com Ler na nuvem e mostra as 6 páginas
[SIM/NÃO] PDF permite avançar, voltar e criar marcador sem baixar cópia integral
[SIM/NÃO] CBZ remoto mostra as 6 páginas e permite página dupla
[SIM/NÃO] Reabrir CBZ no modo nuvem recupera o marcador
[SIM/NÃO] Pasta google_drive_cache não recebeu novo PDF/CBZ completo no modo nuvem
[SIM/NÃO] Rodapé exibe volume de dados transferidos durante a leitura remota
[SIM/NÃO] Sem internet, falha remota é controlada, sem fechar ou perder dados
[SIM/NÃO] Modo Baixar para leitura offline continua funcionando e abre sem internet
[SIM/NÃO] EPUB e CBR/RAR seguem disponíveis pelo modo de download
[SIM/NÃO] OCR/PDF adaptável são desativados no remoto e funcionam no arquivo baixado
[SIM/NÃO] Biblioteca, filtros e PDFs mistos aprovados continuam funcionando
[SIM/NÃO] Nenhum arquivo da conta Google ou PDF local foi modificado
```

Em caso de falha, envie apenas: formato, tamanho aproximado, página, etapa da falha, trecho da mensagem e captura de tela **sem dados pessoais**. Não compartilhe JSON OAuth, tokens ou arquivos particulares.
