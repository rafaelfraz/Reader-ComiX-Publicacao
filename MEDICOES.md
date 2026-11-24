# Medições — Etapa 6

Medição local ilustrativa (CPython 3.13, texto sintético, sem Qt; não é
benchmark de abertura de livros):

| Perfil de teste | Tamanho | Perfil Unicode | Segmentação por script |
| --- | ---: | ---: | ---: |
| Português/latino | 58.000 caracteres | 2,63 ms | 8,84 ms |
| Japonês | 36.000 caracteres | 8,51 ms | 11,46 ms |

Esses números dependem da máquina e não garantem o mesmo desempenho no Windows.
A análise usa busca binária nos intervalos Unicode para evitar varrer as faixas
por caractere; layout Qt e fallback de fontes ainda precisam de medição real.

---

# Medições — Etapa 5

## Fato observado no código anterior

A Etapa 4 reabria PDFs usando a preferência de modo adaptável gravada no
SQLite. No modo adaptável (`PdfReflowBook.__init__`), o processamento percorre
cada página, extrai texto/imagens e recalcula paginação. Em PDFs grandes,
essa etapa pode explicar a barra de progresso prolongada mostrada na captura.
**É hipótese técnica fundamentada no código, não medição no computador do usuário.**

## Alteração de comportamento

Quando o usuário escolhe abrir um PDF, a Etapa 5 carrega primeiro o `PdfBook`
(original). O modo adaptável só é processado se solicitado manualmente pela
interface. Dessa forma, a lentidão de preparação automática tende a desaparecer,
mas outros gargalos (disco, PDF específico, OCR salvo, renderização, tamanho do
arquivo) ainda podem ser investigados pelas métricas.

## Como coletar dados no Windows

```powershell
$env:READER_COMIX_DEBUG_OPEN = "1"
.\.venv\Scripts\python.exe main.py
```

Registre as linhas `READER_OPEN` de pelo menos duas aberturas consecutivas
do mesmo PDF e, idealmente, de um CBZ e um EPUB.

- `engine_seconds`: tempo decorrido até a criação do motor de leitura;
  não inclui toda a renderização visual posterior.
- `total_seconds`: tempo total do método `open_book`, incluindo atualização
  da interface e persistência dos metadados.
- `adaptive`: `false` deve aparecer em abertura padrão de PDF.

**Sem medição local do Windows ainda; não foi declarada nenhuma melhoria
percentual ou tempo absoluto comprovado.**
