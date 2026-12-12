param(
    [string]$DriveConfig = '',
    [string]$AIServiceUrl = 'http://127.0.0.1:8002',
    [ValidateSet('database','kafka')][string]$Transport = 'database',
    [int]$Port = 8000
)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$taskPython = Join-Path $taskRoot '.venv\Scripts\python.exe'
$taskLogs = Join-Path $taskRoot '.local\logs'
New-Item -ItemType Directory -Path $taskLogs -Force | Out-Null
$env:V2_MEDIA_ROOT = Join-Path $taskRoot 'data\raw'
$env:V2_AI_SERVICE_URL = $AIServiceUrl
$env:V2_TRANSPORT = $Transport
if ($DriveConfig) { $env:DRIVE_CONFIG_PATH = (Resolve-Path -LiteralPath $DriveConfig).Path }
Push-Location $taskRoot
try {
    & $taskPython -c 'from kol.db import migrate; migrate()'
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL migration failed; start PostgreSQL first.' }
    if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
        throw 'Application port already in use; stop the known application process before restarting.'
    }
    $taskApi = Start-Process -FilePath $taskPython -ArgumentList @('-m','uvicorn','kol.api:app','--host','127.0.0.1','--port',"$Port") -WorkingDirectory $taskRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $taskLogs 'v2-api.stdout.log') -RedirectStandardError (Join-Path $taskLogs 'v2-api.stderr.log') -PassThru
    $taskWorker = Start-Process -FilePath $taskPython -ArgumentList @('-m','kol.v2_worker','--transport',$Transport) -WorkingDirectory $taskRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $taskLogs 'v2-worker.stdout.log') -RedirectStandardError (Join-Path $taskLogs 'v2-worker.stderr.log') -PassThru
    [pscustomobject]@{ApiProcess=$taskApi.Id;WorkerProcess=$taskWorker.Id;Dashboard="http://127.0.0.1:$Port"}
} finally { Pop-Location }
