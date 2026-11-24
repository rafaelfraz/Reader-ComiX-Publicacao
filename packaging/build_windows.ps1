$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$seven = (Get-Command '7z.exe' -ErrorAction SilentlyContinue).Source
if (!$seven) { $seven = Join-Path $env:ProgramFiles '7-Zip\7z.exe' }
$nsis = (Get-Command 'makensis.exe' -ErrorAction SilentlyContinue).Source
if (!$nsis) { $nsis = Join-Path ${env:ProgramFiles(x86)} 'NSIS\makensis.exe' }
if (!(Test-Path $seven) -or !(Test-Path $nsis)) { throw 'Para compilar, instale 7-Zip e NSIS 3 ou use o fluxo no GitHub.' }
if (!(Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Para compilar, instale uv e coloque-o no PATH.' }
& python (Join-Path $PSScriptRoot 'windows\stage.py') --archiver $seven --makensis $nsis
if ($LASTEXITCODE -ne 0) { throw 'Falha ao gerar o instalador.' }
Write-Host "Instalador e SHA-256 em $root\release"
