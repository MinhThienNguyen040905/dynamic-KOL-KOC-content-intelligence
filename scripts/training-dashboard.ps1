param(
    [ValidatePattern('^[a-z][a-z0-9-]{2,60}$')][string]$Campaign = 'kol-autolearn-20261220',
    [ValidateRange(1024,65535)][int]$Port = 8767,
    [switch]$Open
)
$ErrorActionPreference = 'Stop'
$dashboardPython = Join-Path $PSScriptRoot '../.venv/Scripts/python.exe'
$dashboardEntry = Join-Path $PSScriptRoot 'training-dashboard.py'
$dashboardOutput = Join-Path $env:LOCALAPPDATA "kol-phobert/dashboards/$Campaign"
$dashboardUrl = "http://127.0.0.1:$Port"
$dashboardListener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
if ($dashboardListener) {
    try { $dashboardStatus = Invoke-RestMethod -Uri "$dashboardUrl/api/status" -TimeoutSec 3 }
    catch { throw 'Port is already used by another service. Choose another port.' }
    $dashboardWatched = if ($dashboardStatus.watched_campaign) { $dashboardStatus.watched_campaign } else { $dashboardStatus.campaign }
    if ($dashboardWatched -ne $Campaign) { throw 'Port belongs to another campaign/service.' }
    Write-Output "Dashboard already available: $dashboardUrl"
} else {
    New-Item -ItemType Directory -Force -Path $dashboardOutput | Out-Null
    $dashboardArgs = @('-u', $dashboardEntry, '--campaign', $Campaign, '--port', "$Port") | ForEach-Object {
        if ($_ -match '"') { throw 'Unexpected quote in argument.' }
        '"' + $_ + '"'
    }
    $dashboardProcess = Start-Process -FilePath $dashboardPython -ArgumentList $dashboardArgs -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $dashboardOutput 'server.out.log') `
        -RedirectStandardError (Join-Path $dashboardOutput 'server.err.log')
    @{pid=$dashboardProcess.Id;url=$dashboardUrl;started_at=(Get-Date).ToString('o')} | ConvertTo-Json |
        Set-Content -Encoding utf8 (Join-Path $dashboardOutput 'process.json')
    Write-Output "Dashboard started: $dashboardUrl"
}
if ($Open) { Start-Process $dashboardUrl }
