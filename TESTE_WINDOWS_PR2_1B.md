# Reader.ComiX — Pré-Release 2 · Passo 1B

## Objetivo

Confirmar que **Filtros → Fundo escuro** deixa de fazer o Windows exibir “não responde” após OCR em PDFs escaneados, preservando o aspecto correto e as demais funções da Etapa 8. Esta é **uma correção do Passo 1**, não a implementação de PDF adaptável (Passo 2).

## Preparação no Windows

1. Extraia o ZIP do Passo 1B **em pasta nova**, sem substituir o Passo 1 que já foi testado. Não é necessário apagar sua biblioteca ou os registros OCR.
2. Abra PowerShell na pasta do `main.py`. Rode os comandos:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
   .\.venv\Scripts\python.exe -m pip install -r requirements-cloud.txt
   .\.venv\Scripts\python.exe -m unittest discover -s tests -v
   .\.venv\Scripts\python.exe main.py
   ```

3. Abra `samples/PDF_digitalizado_filtros_PR2.pdf`. Se essa página já tiver OCR salvo no banco local do Reader, não será necessário reconhecê-la novamente; caso contrário, execute OCR em português (`por`) na página 1.

## Roteiro específico

- **Teste 1 — Página escaneada:** acione **Filtros → Fundo escuro**. Observe se a janela continua respondendo e quanto tempo leva até aparecer o resultado; confira papel escuro, letras claras e detalhes em vermelho/azul preservados.
- **Teste 2 — Troca de páginas:** avance e retorne 3 vezes entre as páginas 1 e 2 com Fundo escuro ativo. O app não deve ficar como “não responde”.
- **Teste 3 — Repetição:** alterne Original ↔ Fundo escuro 5 vezes. A imagem deve atualizar sem espera prolongada ou áreas brancas de falha.
- **Teste 4 — Variação de tema:** se houver aparência **Preto**, use a opção Fundo escuro do menu para verificar que a página não é invertida duas vezes. Ajuste a intensidade para 50% e depois 100%.
- **Teste 5 — Documento real:** teste um PDF digitalizado com OCR. Se possível, escolha uma página de resolução maior. Anote a resolução aproximada e tempo de aplicação.
- **Teste 6 — Regressões:** experimente sépia, preto e branco, nítido, CBZ/EPUB e um arquivo do Drive previamente baixado; confirme que a leitura e marcações continuam funcionando.

## Resultado esperado e limites

O benchmark de um núcleo Pillow no ambiente de desenvolvimento reduziu uma página de 1.800 × 2.400 px de ~20 s para menos de 1 s; **esse tempo não é garantia para o Windows nem inclui a renderização do PDF e a transferência para Qt**. O Reader ainda processa a renderização na interface principal. Fotos monocromáticas muito claras podem mudar; modo Original restaura a aparência inicial. O PDF e os registros de OCR jamais são regravados pelo filtro.

Se ainda houver “não responde”, informe o número da página, a opção escolhida, a resolução aproximada e o tempo de bloqueio. Uma captura do Gerenciador de Tarefas (CPU e memória) poderá ajudar. Não envie PDFs privados sem necessidade.

**Validação Windows:** pendente de reteste do usuário. **PDF adaptável após OCR:** continua previsto para o Passo 2.
