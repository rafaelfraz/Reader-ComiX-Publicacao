# Reader.ComiX — Pré-Release 2 · Passo 3 — Validação no Windows

Esta etapa só estará aprovada após **seus testes gráficos no Windows**. Os testes automatizados verificam a composição do PDF, mas não substituem a inspeção visual no Qt.

## Preparação

1. Extraia o ZIP do Passo 3 em uma **pasta nova**, sem misturar arquivos do Passo 2.
2. Abra o PowerShell na pasta que contém `main.py`.
3. Se ainda não existir um ambiente virtual nesta pasta:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

As bibliotecas de nuvem são opcionais para testes locais. Tesseract é necessário somente para reconhecer páginas adicionais. A amostra já inclui uma referência de OCR **usada por testes automatizados**, mas ela não é automaticamente importada para seu banco do Reader. Para avaliar a interface, execute OCR normalmente.

## Documento de testes

Abra **`samples/PDF_misto_PR2_passo3.pdf`**. Contém **7 páginas originais**, todas produzidas para testes:

1. **Texto digital + fotografia:** título e parágrafos devem ser adaptáveis; fotografia continua colorida e aparece na sequência do texto.
2. **Página totalmente escaneada:** faça OCR com Tesseract e ative PDF adaptável; o conteúdo deve virar parágrafos sem repetir a imagem da folha inteira.
3. **Página híbrida:** texto digital antes/depois de uma área digitalizada, mais uma fotografia. Faça OCR desta página, ative o modo adaptável e confira que o texto digital é mantido, o texto da área escaneada aparece apenas uma vez e a fotografia permanece.
4. **Tabela com linhas e texto digital:** no modo adaptável, a tabela deve aparecer **como imagem preservada** e os parágrafos antes e depois devem continuar. Para selecionar/copiar células, volte ao original. Esse limite é intencional.
5. **Digitalização ilustrada:** faça OCR; no modo adaptável, a página **deve permanecer como imagem**, para não perder a ilustração. OCR continua acessível no PDF original. Não é um defeito de conversão.
6. **Duas colunas de texto digital:** o leitor deve mostrar primeiro o conteúdo da coluna esquerda e depois o da direita. Layouts mais complexos podem exigir o original.
7. **Gráfico vetorial:** no modo adaptável, a página deverá permanecer como imagem íntegra; não deve desaparecer o diagrama.

## Reteste de compatibilidade

- Alterar fonte 12 → 28 e margens: texto das páginas 1, 2, 3 e 6 se reorganiza.
- Pesquisar, selecionar e destacar texto do OCR da página 2 e da parte OCR da página 3.
- Alternar PDF original ↔ adaptável mantendo a página de origem e as anotações.
- Conferir o aviso abaixo do botão PDF adaptável nas páginas de tabela/ilustração.
- Alternar filtros, incluindo Fundo escuro na digitalização do Passo 1B, sem “Não responde”.
- Fechar/reabrir o Reader e confirmar preferências e registros OCR.
- Abrir um PDF e um CBZ de teste do Google Drive; o fluxo de cache do Drive não deve mudar.
- Testar pelo menos **um PDF misto real e não confidencial**. Se houver tabela/figura/fórmula complexa, compare com o original.
- Não deve haver alteração dos arquivos originais, inclusive os que vierem do Drive.

## Checklist para devolver

```text
[SIM/NÃO] Página 1 — texto nativo e foto aparecem
[SIM/NÃO] Página 2 — scan vira parágrafos depois do OCR
[SIM/NÃO] Página 3 — OCR e texto digital sem duplicação; fotografia preservada
[SIM/NÃO] Página 4 — tabela não desaparece; texto externo mantido
[SIM/NÃO] Página 5 — fotografia colorida preservada como fac-símile
[SIM/NÃO] Página 6 — leitura das colunas na ordem correta
[SIM/NÃO] Página 7 — diagrama vetorial preservado
[SIM/NÃO] Pesquisa, cópia e destaques funcionam nas partes textuais
[SIM/NÃO] Original/adaptável mantém página, OCR e anotações
[SIM/NÃO] Passo 1B continua fluido, sem “Não responde”
[SIM/NÃO] Google Drive e biblioteca continuam funcionando
[SIM/NÃO] Documento PDF original intacto
```

Se algo falhar, informe o número da página original, se havia OCR, modo original/adaptável, filtros aplicados e uma captura de tela (se possível). Não envie documentos particulares sem necessidade.

## Limites conhecidos

- Tabelas com linhas são preservadas como recortes de imagem: **não há reconstrução de células editáveis** no modo adaptável.
- Digitalizações ilustradas e páginas com diagramas vetoriais complexos podem manter a página original completa. O texto não é refluído nessas páginas; procure/copiei o OCR no modo original.
- OCR pode confundir palavras e ordem de leitura; fotos em preto e branco podem ser difíceis de classificar; fórmulas e colunas complexas nem sempre são recuperadas corretamente.
- Não há edição do PDF original. A leitura remota por intervalos do Google Drive é **Passo 4**, ainda não implementado.
