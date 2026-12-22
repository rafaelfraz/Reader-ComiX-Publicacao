# Reader Comix 2.1.1 · Estante

Versão 2.1.1 para Windows x64 com biblioteca em grade, prévia à direita, leitor centralizado e controles inferiores.

## Windows x64 sem instalar Python

A distribuição Windows 2.1.1 usa o instalador ReaderComiX-2.1.1-Setup.exe. Na tela de componentes, marque “Criar atalho na área de trabalho” se quiser. O menu Iniciar recebe o atalho automaticamente. Feche o leitor anterior e faça backup de `%LOCALAPPDATA%\CMX` antes de testar.

## Executar pelo código-fonte

1. Instale o [Python 3.12 x64](https://www.python.org/downloads/release/python-31210/) com o inicializador py.
2. Extraia o código-fonte em uma pasta nova.
3. Feche o leitor antigo. Se já tiver uma biblioteca, faça uma cópia de segurança de `%LOCALAPPDATA%\CMX`. As versões podem compartilhar dados e preferências.
4. Na pasta que contém main.py, execute **INSTALAR_WINDOWS.bat**. A primeira instalação usa a internet para baixar as dependências em .venv.
5. Execute **INICIAR_READER.bat** sempre que quiser abrir o leitor. Para testar sem seus livros, abra um arquivo da pasta samples pelo menu Arquivo.

O ZIP contém o código-fonte. Para investigar falhas de inicialização, use DIAGNOSTICO_WINDOWS.bat.

## Recursos e desenvolvimento

A leitura local aceita PDF, EPUB, CBZ e CBR. A execução pelo código pode exigir 7-Zip para RAR e Tesseract com dados de idioma para OCR. Google Drive exige OAuth próprio. Tradução local requer Ollama e um modelo configurado.

O código está em reader_comix. Os testes usam samples, tools e o arquivo de referências em tests. Após a instalação, rode `.venv\Scripts\python.exe -m unittest discover -s tests -q`.

Para gerar o instalador x64, instale Python 3.12, Rust 1.86, uv, 7-Zip, NSIS 3 e MinGW-w64 (gcc e windres no PATH) e execute GERAR_INSTALADOR_WINDOWS.bat. O build recompila o launcher usando a versão de `reader_comix/__version__.py` e gera Setup.exe, `payload-manifest.json` e `SHA256SUMS.txt` em `release/`. O workflow de instalador no Actions é manual e apenas de QA, sem publicação. Consulte [os avisos de distribuição](packaging/AVISOS_DISTRIBUICAO.md).

A [base original](https://github.com/rafaelfraz/Reader-ComiX-Publicacao/tree/f478e6e558a2e440bb6b118a3dff4f7b04e4b646) mantém o histórico técnico e os relatórios de etapas anteriores.

## Linha de comando · RC-017

Na raiz do código, com o ambiente do Reader ativo, use uma ação por execução.

```powershell
python main.py
python main.py --help
python main.py --version
python main.py --diagnose "Diagnóstico de leitura.zip"
python main.py --verify-bundle
python -O main.py --verify-bundle --headless
```

- Sem argumentos, abre a janela normalmente. Use `-h` ou `--help` para consultar as opções.
- `--version` escreve somente a versão. Ajuda, versão e diagnóstico funcionam sem carregar a interface.
- `--diagnose` exige um destino novo em pasta existente. A saída padrão reproduz somente o caminho informado. Use um nome relativo se quiser evitar caminhos pessoais no terminal. O ZIP não inclui o nome do destino. Para nomes iniciados em hífen, use um prefixo de diretório como `./-teste.zip`.
- `--verify-bundle` verifica a distribuição instalada, incluindo Rust, 7-Zip e OCR. A execução em um ambiente de desenvolvimento incompleto pode retornar 1. A opção `--headless` é aceita com essa verificação ou com `--selftest`, antes ou depois dela. Seleciona Qt offscreen antes das importações gráficas. Não abre livros.
- Códigos de saída das ações de terminal: **0** sucesso, **1** falha operacional ou de validação, **2** argumento ou combinação inválida. Os erros usam stderr. Com pythonw sem console, consulte o registro local minimizado em `%LOCALAPPDATA%\CMX\logs` quando disponível. Para visualizar a ajuda e a versão, use python com console.

## Autoteste offline · RC-018

Execute no terminal, com as dependências do projeto disponíveis.

```powershell
python main.py --selftest --headless
$LASTEXITCODE
```

Sem `--headless`, o autoteste também usa Qt offscreen nos processos de renderização. Cada linha JSON indica a verificação, resultado, código, duração em milissegundos, versão e backend solicitado e efetivo. O código de saída é 0 quando nenhuma verificação falhou, 1 em falha e 2 para combinações inválidas. O orçamento é de 25 segundos por processo e 90 segundos para a sequência, além do tempo de encerramento e limpeza.

- **Sessão** valida abertura, cancelamento da próxima leitura, retomada, seleção de página e fechamento.
- **PDF, EPUB e CBZ** usam arquivos temporários gerados na hora. O leitor abre cada documento, renderiza a primeira página, confere dimensões e fecha o arquivo.
- **Drive local** testa a listagem e a leitura por intervalos com dados simulados. Não verifica a conta Google, a rede nem o login.
- **OCR** pede ao Tesseract que reconheça 123 numa imagem gerada. Em desenvolvimento, usa inglês e informa skip se o executável não estiver disponível. No pacote Windows, exige o Tesseract incluído e os idiomas português e inglês.
- **Backend** em desenvolvimento usa Python por padrão. Para exigir Rust em PowerShell, defina `$env:CMX_SESSION_BACKEND = 'rust'` antes do teste. Remova a variável com `Remove-Item Env:CMX_SESSION_BACKEND` para voltar ao padrão. A distribuição Windows exige Rust e rejeita fallback.

O autoteste e `--verify-bundle` são complementares. A verificação da distribuição continua necessária para dependências como 7-Zip. Nenhum livro pessoal é necessário.
