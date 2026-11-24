# Medições e limites — Pré-Release 2, Passo 4

## Resultados automatizados locais

- 160 testes encontrados: **158 aprovados**, **2 ignorados** por falta de dependências Qt. Os 12 testes adicionados para esta etapa estão em `tests/test_pr2_step4_remote.py`.
- Google Drive real: **não testado no ambiente de construção**. A autenticação e a navegação foram aprovadas anteriormente no Windows pelo usuário (Etapa 8).
- Leitor QPdfDocument com dispositivo Python de leitura por intervalos: **pendente de teste gráfico real no Windows**.
- Testes de acesso remoto simulam HTTP `206`, validação de `Content-Range`, resposta indevida `200`, alteração de versão, cancelamento de conexão, blocos incompletos, LRU, caminho seguro e abertura parcial de ZIP/CBZ com biblioteca padrão Python.
- Tamanho dos blocos: **256 KiB**; limite LRU: **12 MiB por documento remoto**. A renderização de página e a descompressão de imagens também consomem memória, fora desse limite.
- PDF de amostra e CBZ de amostra: aproximadamente 6 MiB cada, inteiramente sintéticos.

## Interpretação e limites

`RangeReader.stats.transferred` mede bytes retornados em respostas de intervalo aceitas; não mede cabeçalhos, dados extraídos pelo renderizador, bytes de imagens decodificadas ou o tráfego total da conexão TLS.

O motor PDFium pode solicitar uma fração grande ou a totalidade de certos PDFs para localizar tabelas internas. **Leitura remota significa que não há download completo obrigatório para um arquivo de cache persistente**, não que a rede jamais transmita todo o conteúdo. A melhoria real depende do formato e de testes de rede no Windows.

Comportamento em rede lenta/instável e abertura de PDFs grandes devem ser avaliados pelo usuário. Não há métrica de tempo real do Windows nesta entrega.

### Exemplo de acesso seletivo ao CBZ sintético

Com o CBZ de **6.351.968 bytes** gerado no pacote, um `RangeReader` local conectado a uma função de intervalos leu o diretório ZIP e a primeira página transferindo **1.109.088 bytes** (aprox. 1,06 MiB). Isso corresponde a cerca de 17,5% do arquivo, **sem simular tempo de internet**. Depois da abertura de páginas adicionais, o total de bytes transferidos aumenta. Não extrapolar essa proporção para outros arquivos nem para o motor PDF.
