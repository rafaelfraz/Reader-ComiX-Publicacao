# PERF-014 — Distribuição Windows x64

Medição local em Windows, NSIS 3.11 e dicionário de 16 MiB. As duas compilações usaram a mesma árvore preparada da candidata 2.1.1 com as correções de validação da PERF-015. Somente a compressão mudou. O controle é uma compilação de laboratório e não é o instalador histórico da 2.1.0.

| Configuração | Bytes | MiB |
|---|---:|---:|
| LZMA por arquivo | 121.440.552 | 115,81 |
| LZMA sólida | 107.762.437 | 102,77 |
| Árvore antes de empacotar | 415.887.473 | 396,62 |

Economia de 13.678.115 bytes por download, ou 11,3%. A área instalada não diminui com essa compressão. Não foram retirados formatos, OCR, dados de idioma ou licenças. Os objetos de compilação .obj do QML foram excluídos das duas árvores. A montagem usa uma pasta temporária curta para evitar o limite de caminhos do NSIS.

O pacote local usa o lançador compilado com Zig 0.13.0 para x86_64-windows-gnu, recurso de versão 2.1.1.0, Python embarcado e dependências do lock. O fluxo do GitHub recompila o lançador com GCC. Cada compilação deve ter seu próprio hash. O agente de benchmark registrou o controle inicial no ambiente anterior. A comparação final após a troca de ambiente foi executada diretamente no Windows.

O arquivo SHA256SUMS.txt é usado internamente no fluxo. Apenas ReaderComiX-2.1.1-Setup.exe é anexado à release. Os downloads automáticos de código-fonte do GitHub ficam separados.

As duas extrações com 7-Zip foram comparadas arquivo a arquivo com o conteúdo preparado. Todos os 4.361 arquivos conferiram por SHA-256 em ambas. O SHA-256 do candidato local é `4b733ff0a3e6950327cb5616f645c95ad4899b61ed5f9dc48e4ceb9e939de1c2`.
