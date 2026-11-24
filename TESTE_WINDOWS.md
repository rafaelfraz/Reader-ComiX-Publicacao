# Validação Windows — Etapa 5

Extraia o ZIP em uma pasta nova; **não** substitua a pasta funcional da Etapa 4.
Faça o teste com cópias de CBZ/CBR, PDF e EPUB e acervo separado.

## Preparar

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
```

## Testes de interface

- [ ] A Home abre; pastas criadas na Etapa 4 continuam funcionando.
- [ ] Abra CBZ/CBR. Não deve haver cards PDF adaptável, Aparência ou OCR.
- [ ] No menu **Filtros** de CBZ/CBR, *Fundo escuro* e *Vívido* não aparecem.
- [ ] Em CBZ/CBR, *Mangá* e *Contínua* permanecem no painel.
- [ ] Abra PDF. *Mangá* e *Contínua* não aparecem no painel lateral.
- [ ] Abra EPUB. *Mangá* e *Contínua* não aparecem no painel lateral.
- [ ] Em PDF/EPUB, a opção *Vívido* não aparece no menu Filtros.
- [ ] Para um filtro de imagem ajustável, deslize o controle 1–100%.
      O documento deve atualizar após breve pausa, sem travar no arraste.
- [ ] Roda para cima aumenta zoom em 3 pontos percentuais no modo de página;
      para baixo diminui em 3 pontos percentuais.
- [ ] No modo contínuo, roda normal continua rolando e Ctrl+roda ajusta zoom.
- [ ] No menu **Mais > Ferramentas**, desligue o zoom pela roda e confirme
      que a antiga rolagem/troca de páginas retorna.
- [ ] Insira 2 marcadores; eles aparecem na mini-lista lateral e o duplo clique
      leva ao local marcado.
- [ ] Em um PDF de texto ou EPUB, selecione um trecho e destaque. Selecione o
      mesmo trecho e destaque novamente: ele deve ser desmarcado.
- [ ] Feche/reabra o livro e confira que os demais destaques e comentários persistem.
- [ ] Navegue em modo contínuo e observe a transição reduzida para ~280 ms.

## PDF: investigar a lentidão sem mexer no adaptável

1. Escolha o **mesmo PDF** cuja abertura foi lenta na Etapa 4.
2. No PowerShell, feche o Reader e execute:

```powershell
$env:READER_COMIX_DEBUG_OPEN = "1"
.\.venv\Scripts\python.exe main.py
```

3. Abra o PDF e confira que a janela **não inicia uma preparação longa do PDF
   adaptável**. Deve abrir na diagramação original.
4. Copie a linha `READER_OPEN` que aparece no terminal e registre o tempo real.
5. Feche o Reader, abra novamente o mesmo documento, e registre outra linha.
6. Se quiser comparar com a Etapa 4, abra o PDF naquela versão e informe o
   tempo observado manualmente (a Etapa 4 não gerava métricas `READER_OPEN`).

**Atenção:** não é preciso ativar o PDF adaptável para estes testes. Suas
falhas específicas ficaram para o final da Release 2.

## Caso ocorra erro

Envie mensagem completa do PowerShell, captura da interface e diga se o arquivo
era CBZ, CBR, PDF ou EPUB. Informe qual filtro estava ativo e se a roda estava
configurada para zoom ou navegação. Não mova arquivos da coleção original.
