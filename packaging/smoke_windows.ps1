param([Parameter(Mandatory)][string]$InstallDir)
$ErrorActionPreference = 'Stop'
$launcher = Start-Process (Join-Path $InstallDir 'ReaderComiX.exe') -PassThru
try {
    $ready = $false
    foreach ($attempt in 1..60) {
        if ($launcher.HasExited) { throw 'O leitor encerrou antes de mostrar a biblioteca.' }
        $child = Get-CimInstance Win32_Process -Filter "ParentProcessId=$($launcher.Id) AND Name='pythonw.exe'"
        if ($child) {
            $ui = Get-Process -Id $child.ProcessId
            if ($ui.MainWindowHandle -ne 0 -and $ui.MainWindowTitle -like 'Reader.ComiX*Biblioteca*') {
                $ready = $true
                break
            }
        }
        Start-Sleep -Milliseconds 750
    }
    if (!$ready) { throw 'A janela da biblioteca não apareceu.' }
    if (!$ui.CloseMainWindow() -or !$launcher.WaitForExit(20000) -or $launcher.ExitCode -ne 0) {
        throw 'Falha ao fechar o Reader normalmente.'
    }
} finally {
    if (!$launcher.HasExited) { & taskkill.exe /PID $launcher.Id /T /F }
}
