@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo ERRO: Python Launcher ^(py^) nao encontrado. Instale Python 3.12 x64 para Windows.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements-optional.txt pymupdf==1.26.6
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements-cloud.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto fail
echo.
echo Dependencias instaladas com sucesso. Execute INICIAR_READER.bat.
pause
exit /b 0
:fail
echo.
echo ERRO na instalacao. Verifique a conexao e o texto acima.
pause
exit /b 1
