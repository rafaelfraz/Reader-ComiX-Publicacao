@echo off
setlocal
cd /d "%~dp0"
set "LAB=%LOCALAPPDATA%\ReaderComix-211-Lab"
set "PY=%LAB%\venv\Scripts\python.exe"
if not exist "%PY%" py -3.12 -m venv "%LAB%\venv"
if not exist "%PY%" goto erro
"%PY%" -m pip install --only-binary=:all: --require-hashes -r packaging\windows\requirements.lock
if errorlevel 1 goto erro
"%PY%" benchmarks\make_fixture.py "%LAB%\large003.cbz" --pages 6 --width 4000 --height 6000
if errorlevel 1 goto erro
set "QT_QPA_PLATFORM=offscreen"
"%PY%" benchmarks\raster003.py . "%LAB%\large003.cbz" --out "%LAB%\raster003.json"
if errorlevel 1 goto erro
"%PY%" benchmarks\cache002.py --root . --mixed --budget-mib 64 --out "%LAB%\cache002.json"
if errorlevel 1 goto erro
"%PY%" -m pip install --only-binary=:all: -r benchmarks\requirements.txt
if errorlevel 1 goto erro
"%PY%" benchmarks\shelf004.py . --books 10000 --out "%LAB%\shelf004.json"
if errorlevel 1 goto erro
"%PY%" benchmarks\covers005.py --make-fixture "%LAB%\covers005.zip"
if errorlevel 1 goto erro
"%PY%" benchmarks\covers005.py . "%LAB%\covers005.zip" --out "%LAB%\covers005.json"
if errorlevel 1 goto erro
"%PY%" -m unittest tests.test_archive006 tests.test_pr2_step4c_async
if errorlevel 1 goto erro
"%PY%" benchmarks\archive006.py --make-fixture "%LAB%\archive006.cbz"
if errorlevel 1 goto erro
"%PY%" benchmarks\archive006.py . "%LAB%\archive006.cbz" --out "%LAB%\archive006.json"
if errorlevel 1 goto erro
"%PY%" benchmarks\rar006.py . > "%LAB%\rar006.txt"
if errorlevel 1 goto erro
"%PY%" -m unittest tests.test_scan007 tests.test_covers005
if errorlevel 1 goto erro
"%PY%" benchmarks\scan007.py . > "%LAB%\scan007.txt"
if errorlevel 1 goto erro
"%PY%" -m unittest tests.test_sql008
if errorlevel 1 goto erro
"%PY%" benchmarks\sql008.py . > "%LAB%\sql008.txt"
if errorlevel 1 goto erro
"%PY%" -m unittest tests.test_scan009
if errorlevel 1 goto erro
"%PY%" benchmarks\scan009.py . > "%LAB%\scan009.txt"
if errorlevel 1 goto erro
"%PY%" -m unittest tests.test_start010
if errorlevel 1 goto erro
"%PY%" benchmarks\start010.py . > "%LAB%\start010.txt"
if errorlevel 1 goto erro
echo Resultados em "%LAB%"
set "QT_QPA_PLATFORM="
"%PY%" benchmarks\lab211.py "%LAB%"
if errorlevel 1 goto erro
exit /b 0
:erro
echo Falha no teste. Verifique o Python 3.12 x64 e as mensagens acima.
pause
exit /b 1
