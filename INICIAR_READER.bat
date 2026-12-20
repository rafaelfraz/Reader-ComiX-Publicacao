@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo ERRO: Ambiente Python nao configurado nesta pasta.
  echo Execute INSTALAR_WINDOWS.bat antes de iniciar.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" main.py
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
  echo.
  echo O Reader foi encerrado com erro ^(codigo %RESULT%^).
  echo Execute DIAGNOSTICO_WINDOWS.bat e confira o relatorio gerado.
  pause
)
exit /b %RESULT%
