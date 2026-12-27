$ErrorActionPreference = 'Stop'
$predictorRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$predictorConfig = Get-Content -LiteralPath (Join-Path $predictorRoot '.local/phobert-predictor.json') -Raw | ConvertFrom-Json
$predictorUrl = 'http://127.0.0.1:8003/ready'
function Get-PredictorStatus {
    try { Invoke-RestMethod -Uri $predictorUrl -TimeoutSec 2 -ErrorAction Stop }
    catch { $null }
}

$predictorStatus = Get-PredictorStatus
if (-not $predictorStatus) {
    $predictorLogs = Join-Path $predictorRoot '.local/logs'
    New-Item -ItemType Directory -Force -Path $predictorLogs | Out-Null
    $predictorPreviousPath = $env:PYTHONPATH
    try {
        $env:PYTHONPATH = Join-Path $predictorRoot 'projects/kol_content_intelligence/src'
        $predictorArgs = @('-m', 'kol.phobert_predictor', '--checkpoint', ('"' + $predictorConfig.checkpoint + '"'), '--segmenter-cache', ('"' + $predictorConfig.segmenter_cache + '"'))
        $predictorProcess = Start-Process -FilePath $predictorConfig.python -ArgumentList $predictorArgs -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput (Join-Path $predictorLogs 'phobert-predictor.out.log') `
            -RedirectStandardError (Join-Path $predictorLogs 'phobert-predictor.err.log')
    } finally {
        $env:PYTHONPATH = $predictorPreviousPath
    }
    $predictorDeadline = (Get-Date).AddSeconds(90)
    do {
        Start-Sleep -Seconds 2
        $predictorStatus = Get-PredictorStatus
    } until ($predictorStatus -or $predictorProcess.HasExited -or (Get-Date) -gt $predictorDeadline)
}

if (-not $predictorStatus -or $predictorStatus.model_digest -ne $predictorConfig.model_digest) {
    throw 'PhoBERT predictor did not load the configured checkpoint. See .local/logs/phobert-predictor.err.log.'
}
Write-Host 'PhoBERT predictor ready.'
