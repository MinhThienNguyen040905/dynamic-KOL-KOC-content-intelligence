param(
    [ValidateSet('run','status','stop')][string]$Action = 'status',
    [switch]$Detached
)
$ErrorActionPreference = 'Stop'
$learningPython = Join-Path $PSScriptRoot '../.venv/Scripts/python.exe'
$learningEntry = Join-Path $PSScriptRoot 'continual-training.py'
$learningOutput = Join-Path $env:LOCALAPPDATA 'kol-phobert/continual/main'
if ($Detached) {
    if ($Action -ne 'run') { throw 'Detached only supports run.' }
    $learningExisting = Get-CimInstance Win32_Process -Filter "name = 'python.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.Contains($learningEntry) -and $_.CommandLine.Contains('run')
    }
    if ($learningExisting) { Write-Output 'Learning supervisor already running.'; exit 0 }
    New-Item -ItemType Directory -Force -Path $learningOutput | Out-Null
    $learningArgs = @('-u', $learningEntry, 'run') | ForEach-Object {
        if ($_ -match '"') { throw 'Unexpected quote in argument.' }
        '"' + $_ + '"'
    }
    $learningProcess = Start-Process -FilePath $learningPython -ArgumentList $learningArgs -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $learningOutput 'supervisor.out.log') `
        -RedirectStandardError (Join-Path $learningOutput 'supervisor.err.log')
    @{pid=$learningProcess.Id;started_at=(Get-Date).ToString('o')} | ConvertTo-Json |
        Set-Content -Encoding utf8 (Join-Path $learningOutput 'process.json')
    Write-Output "Learning supervisor started; PID=$($learningProcess.Id)"
    exit 0
}
& $learningPython -u $learningEntry $Action
exit $LASTEXITCODE
