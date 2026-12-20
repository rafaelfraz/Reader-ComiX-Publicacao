@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo ERRO: execute INSTALAR_WINDOWS.bat antes.
  pause
  exit /b 1
)
echo Gerando DIAGNOSTICO_PR2_PASSO5B.txt ...
(
  echo Reader.ComiX Pre-Release 2 Passo 5B
  echo === PYTHON ===
  ".venv\Scripts\python.exe" --version
  echo === DEPENDENCIAS ===
  ".venv\Scripts\python.exe" -m pip check
  echo === TESTES ===
  ".venv\Scripts\python.exe" -m unittest discover -s tests -v
) > "DIAGNOSTICO_PR2_PASSO5B.txt" 2>&1
echo Finalizado. Revise o relatorio antes de compartilhar.
pause
