param(
    [string]$DriveConfig = '',
    [string]$CrawlerRoot = '',
    [switch]$ReuseLocalModels,
    [string]$RemoteOllamaUrl = '',
    [switch]$Build
)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$taskPython = Join-Path $taskRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) { $taskPython = 'python' }
Push-Location $taskRoot
$taskPreviousRemote = $env:REMOTE_OLLAMA_URL
try {
    if (Test-Path -LiteralPath '.local/phobert-predictor.json') {
        & "$PSScriptRoot/local/start-phobert-predictor.ps1"
    }
    $taskArgs = @('scripts/prepare_docker.py')
    if ($DriveConfig) { $taskArgs += @('--drive-config', $DriveConfig) }
    if ($CrawlerRoot) { $taskArgs += @('--crawler-root', $CrawlerRoot) }
    if ($ReuseLocalModels) { $taskArgs += '--reuse-local-models' }
    & $taskPython @taskArgs
    if ($LASTEXITCODE -ne 0) { throw 'Docker preparation failed.' }
    $taskCompose = @('compose')
    if ($RemoteOllamaUrl) {
        $env:REMOTE_OLLAMA_URL = $RemoteOllamaUrl
        $taskCompose += @('-f','docker-compose.yaml','-f','docker-compose.remote-ai.yaml')
        $taskConfigText = & docker @taskCompose config --format json
        if ($LASTEXITCODE -ne 0) { throw 'Remote Compose configuration is invalid.' }
        $taskConfig = ($taskConfigText -join "`n") | ConvertFrom-Json
        $taskProbeArgs = @('projects/kol_content_intelligence/src/kol/ollama_probe.py','--url',$RemoteOllamaUrl)
        foreach ($taskModel in @($taskConfig.services.'ai-v2'.environment.OLLAMA_MODEL,
                                 $taskConfig.services.'ai-v2'.environment.OLLAMA_VISION_MODEL)) {
            if ($taskModel) { $taskProbeArgs += @('--model',$taskModel) }
        }
        & $taskPython @taskProbeArgs
        if ($LASTEXITCODE -ne 0) { throw 'Host cannot reach the remote models. Stack was not started.' }
        # A host check alone does not prove Docker Desktop can reach the Tailscale peer.
        if ($Build) {
            & docker @taskCompose build ai-v2
            if ($LASTEXITCODE -ne 0) { throw 'Application build failed.' }
        }
        & docker @taskCompose run --rm --no-deps ai-v2 python -m kol.ollama_probe
        if ($LASTEXITCODE -ne 0) { throw 'Container cannot reach remote models. Check Docker/Tailscale routing; stack was not started.' }
        & docker compose stop worker-v2 ollama-v2 models-v2
        if ($LASTEXITCODE -ne 0) { throw 'Could not stop the local model/worker before switching.' }
    }
    $taskComposeArgs = $taskCompose + @('up','-d','--wait','--wait-timeout','600')
    if ($Build) { $taskComposeArgs += '--build' }
    & docker @taskComposeArgs
    if ($LASTEXITCODE -ne 0) { throw 'Docker startup failed; inspect docker compose ps -a and logs.' }
    Write-Host 'Dashboard: http://localhost:8000 | Airflow: http://localhost:8080 | AI: http://localhost:8002/docs'
} finally {
    $env:REMOTE_OLLAMA_URL = $taskPreviousRemote
    Pop-Location
}
