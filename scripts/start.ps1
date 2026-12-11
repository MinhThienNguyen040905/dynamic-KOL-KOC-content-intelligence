param(
    [string]$DriveConfig = '',
    [switch]$ReuseLocalModels,
    [switch]$Build
)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$taskPython = Join-Path $taskRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) { $taskPython = 'python' }
Push-Location $taskRoot
try {
    $taskArgs = @('scripts/prepare_docker.py')
    if ($DriveConfig) { $taskArgs += @('--drive-config', $DriveConfig) }
    if ($ReuseLocalModels) { $taskArgs += '--reuse-local-models' }
    & $taskPython @taskArgs
    if ($LASTEXITCODE -ne 0) { throw 'Docker preparation failed.' }
    $taskComposeArgs = @('compose','up','-d','--wait','--wait-timeout','600')
    if ($Build) { $taskComposeArgs += '--build' }
    & docker @taskComposeArgs
    if ($LASTEXITCODE -ne 0) { throw 'Docker startup failed; inspect docker compose ps -a and logs.' }
    Write-Host 'Dashboard: http://localhost:8000 | Airflow: http://localhost:8080 | AI: http://localhost:8002/docs'
} finally { Pop-Location }
