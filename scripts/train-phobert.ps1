param(
    [string]$Dataset = 'data/training/phobert-broad-v1-20261219',
    [string]$Output,
    [string]$ContinueFrom,
    [string]$BaseDirectory,
    [switch]$FineTuneEncoder,
    [int]$MaxEpochs = 8,
    [string]$TrainingRoot = (Join-Path $env:LOCALAPPDATA 'kol-phobert')
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
$trainingPython = Join-Path $TrainingRoot 'venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $trainingPython)) {
    throw 'Prepare the isolated training environment described in docs/32-phobert-training.md.'
}
if (-not $Output) {
    $Output = Join-Path $TrainingRoot ('checkpoints/phobert-broad-' + (Get-Date -Format yyyyMMdd-HHmmss))
}
if (-not $BaseDirectory -and (Test-Path -LiteralPath (Join-Path $TrainingRoot 'base-model/pytorch_model.bin'))) {
    $BaseDirectory = Join-Path $TrainingRoot 'base-model'
}
$env:PYTHONPATH = Join-Path $projectRoot 'projects/kol_content_intelligence/src'
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = '1'
if ($ContinueFrom) {
    $previousConfig = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $ContinueFrom 'config.json') | ConvertFrom-Json
    if ($previousConfig.training_mode -eq 'phobert-final-two-blocks-v1') { $FineTuneEncoder = $true }
}
if ($FineTuneEncoder) {
    if (-not $ContinueFrom -or -not $BaseDirectory) { throw 'Encoder fine-tuning requires a previous checkpoint and local base model.' }
    $trainingArgs = @('-u','-m','kol.phobert_finetune','--dataset',$Dataset,'--output',$Output,
                      '--cache',(Join-Path $TrainingRoot 'cache'),'--previous',$ContinueFrom,
                      '--base-dir',$BaseDirectory,'--epochs',"$MaxEpochs")
    & $trainingPython @trainingArgs
    if ($LASTEXITCODE -ne 0) { throw 'Encoder fine-tuning did not complete; inspect output status.json.' }
    return
}
$trainingArgs = @('-u','-m','kol.phobert_train','--dataset',$Dataset,'--output',$Output,
                  '--cache',(Join-Path $TrainingRoot 'cache'))
if ($ContinueFrom) { $trainingArgs += @('--continue-from',$ContinueFrom) }
if ($BaseDirectory) { $trainingArgs += @('--base-dir',$BaseDirectory) }
& $trainingPython @trainingArgs
if ($LASTEXITCODE -ne 0) { throw 'Training did not complete; inspect the error and output status.json.' }
