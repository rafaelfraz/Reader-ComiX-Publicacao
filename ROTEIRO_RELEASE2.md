# Roteiro Reader.ComiX Release 2

- Etapas 1–6B: modularização, melhorias de leitura, biblioteca por pastas, marcadores, Unicode e correção de fundos — aprovadas pelo testador no Windows.
- Etapa 7: tradução opcional de **PDF apenas**, mantendo balões/tradução de quadrinhos fora do núcleo oficial.
- **Etapa 8 (atual)**: Google Drive, somente leitura e abertura de arquivos sob demanda via cache local. Requer teste de OAuth real/GUI Windows e revisão de permissões para distribuição pública.
- Etapa final: revisão do PDF adaptável, testes gerais de desempenho, usabilidade, auditoria de dependências/licenças, instalador Windows independente de Python, decisão de empacotamento OCR/IA e política de atualização.

A Etapa 8 não transforma a conexão OAuth de teste em uma autorização de aplicativo público; isso é uma entrega futura distinta.


**Pré-Release 2:** o desenvolvimento segue agora as seis subetapas descritas em `ROTEIRO_PRE_RELEASE_2.md`; a Etapa 8 foi validada manualmente pelo usuário.


Pré-Release 2 Passo 4: leitura remota experimental PDF/CBZ/ZIP com HTTP Range. Veja `ROTEIRO_PRE_RELEASE_2.md` e `TESTE_WINDOWS_PR2_4.md`.
