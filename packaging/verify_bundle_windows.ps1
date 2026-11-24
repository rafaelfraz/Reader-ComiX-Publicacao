param([Parameter(Mandatory)][string]$InstallDir)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $InstallDir 'ReaderComiX.exe'
$proc = Start-Process $exe -ArgumentList '--verify-bundle' -PassThru
if (!$proc.WaitForExit(100000) -or $proc.ExitCode -ne 0) {
    $report = Join-Path $env:LOCALAPPDATA 'CMX\erro-inicializacao.txt'
    if (Test-Path $report) { Get-Content $report }
    throw 'Falha no diagnóstico do aplicativo instalado.'
}
