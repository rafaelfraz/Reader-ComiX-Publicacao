# Testes automatizados do Passo 6

A suíte local cobre o código Python herdado, a resolução de ferramentas auxiliares dentro do instalador e a presença/consistência dos arquivos de empacotamento. Ela **não gera um binário de Windows** e não substitui o teste de instalação em Windows real.

Execute `python -m unittest discover -s tests -q` para comparar o resultado com o Passo 5B.

Os testes Qt que eram pulados em Linux devem ser executados em Windows com PySide6 instalado, idealmente usando o workflow manual do GitHub. A geração do Setup depende de PyInstaller e Inno Setup no Windows.
