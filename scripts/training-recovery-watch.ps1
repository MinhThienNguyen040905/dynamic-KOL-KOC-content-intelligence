param(
    [ValidateSet('start','status','stop')][string]$Action = 'status'
)
$ErrorActionPreference = 'Stop'
$watchRoot = Join-Path $env:LOCALAPPDATA 'kol-phobert/continual/recovery-watch'
$watchStop = Join-Path $watchRoot 'stop.request'
if ($Action -eq 'status') {
    foreach ($watchFile in @('process.json','status.json','agent.json')) {
        $watchPath = Join-Path $watchRoot $watchFile
        if (Test-Path -LiteralPath $watchPath) { Get-Content -LiteralPath $watchPath -Raw }
    }
    exit 0
}
New-Item -ItemType Directory -Force -Path $watchRoot | Out-Null
if ($Action -eq 'stop') {
    New-Item -ItemType File -Force -Path $watchStop | Out-Null
    exit 0
}
$watchExisting = Get-CimInstance Win32_Process -Filter "name = 'python.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Contains('kol.training_recovery_watch')
}
if ($watchExisting) { Write-Output 'Training recovery watcher already running.'; exit 0 }
$watchCodex = (Get-Command codex.exe -ErrorAction Stop | Select-Object -First 1).Source
$watchPython = Join-Path $PSScriptRoot '../.venv/Scripts/python.exe'
if (Test-Path -LiteralPath $watchStop) { Remove-Item -LiteralPath $watchStop }
$watchArgs = @('-u', '-m', 'kol.training_recovery_watch', '--codex', $watchCodex) | ForEach-Object {
    if ($_ -match '"') { throw 'Unexpected quote in argument.' }
    '"' + $_ + '"'
}
$watchProcess = Start-Process -FilePath $watchPython -ArgumentList $watchArgs -WorkingDirectory (Resolve-Path (Join-Path $PSScriptRoot '..')).Path -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $watchRoot 'watch.out.log') `
    -RedirectStandardError (Join-Path $watchRoot 'watch.err.log')
@{pid=$watchProcess.Id;started_at=(Get-Date).ToString('o')} | ConvertTo-Json |
    Set-Content -Encoding utf8 (Join-Path $watchRoot 'process.json')
Write-Output "Training recovery watcher started; PID=$($watchProcess.Id)"
