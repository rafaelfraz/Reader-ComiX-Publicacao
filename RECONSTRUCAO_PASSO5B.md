# Correção de entrega — Passo 5B

## Base confiável

Reconstrução iniciada no ZIP `Reader_ComiX_PreRelease2_Passo4C.zip`, cuja leitura local e remota foi aprovada pelo testador, com as ressalvas já documentadas do PDF remoto sob rede lenta. O ZIP anterior do Passo 5 foi conferido e não apresentou corrupção estrutural; **a falha relatada pelo usuário ainda não foi reproduzida ou identificada sem a mensagem de erro específica**.

## Alterações efetivas no código

1. `reader_comix/cloud/ranges.py`: **idêntico ao Passo 4C aprovado**. Desfeitas as duas modificações de baixo nível de `read()`/`readinto()` introduzidas no Passo 5. Não repetimos as alegações anteriores de ganho de desempenho do buffer.
2. `reader_comix/storage/library.py`: criação aditiva dos índices SQLite para consultas de marcadores, destaques e livros, **após as migrações**, com `with self.db` e `execute()` sem a transação implícita de `executescript()`. A biblioteca original é preservada, sem sobrescrever ou resetar banco.
3. `reader_comix/legacy_app.py`: apenas o título da janela muda de `Passo 4C` para `Passo 5B`.
4. Roteiro de instalação e diagnóstico Windows adicionado; verificação de migração legada e testes de regressão do leitor de intervalos.

## Limites conhecidos

- Não foi possível abrir Qt/PySide6 aqui e não há sessão OAuth real; testes de interface e Drive devem ser feitos no Windows.
- Leitura remota de PDF pode apresentar pausas em conexões lentas, mesmo sem bug.
- O mesmo título remoto e baixado pode ter históricos de anotações separados.
- OCR/PDF adaptável de livros em nuvem continua exigindo cópia local, por projeto.
- Passo 6 (instalador e assinatura) não foi iniciado.

## Preservação de dados

O ZIP **não contém dados de biblioteca do usuário** nem credenciais OAuth. O banco continua sob o perfil Windows do usuário. Recomenda-se manter uma cópia de segurança desse banco antes de comparar versões. Nunca exclua bancos e tokens para testar a abertura sem confirmar o backup.

## Suíte histórica

O antigo `BASELINE_PR2_PASSO1B.zip` era um backup histórico de ~77 MB, exigido por cinco testes antigos. Os arquivos efetivamente consultados pelos testes foram copiados sem alteração para `BASELINE_TESTES_LEGADOS.zip`, e `tests/baseline_archive.py` passou a abrir apenas essas referências. As verificações de integridade continuam comparando bytes originais. Esse arquivo compacto NÃO substitui um backup integral da versão antiga; para recuperação, utilize `BASELINE_PR2_PASSO4C_CODIGO.zip` ou o ZIP completo do Passo 4C recebido anteriormente.
