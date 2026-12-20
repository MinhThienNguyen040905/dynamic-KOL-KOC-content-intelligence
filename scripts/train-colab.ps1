param(
    [ValidateSet('plan', 'run', 'status', 'stop')][string]$Action = 'plan',
    [ValidatePattern('^[a-z][a-z0-9-]{2,60}$')][string]$RunName = 'phobert-auto-v1-20261220',
    [string]$Bundle = '',
    [string]$BundleSha256 = '',
    [ValidateRange(1,8)][int]$Epochs = 8,
    [ValidateRange(0.01,6)][double]$MaxHours = 6,
    [switch]$Detached,
    [switch]$TransferTest
)
$ErrorActionPreference = 'Stop'
$colabPython = Join-Path $env:LOCALAPPDATA 'kol-colab-control/venv/Scripts/python.exe'
$colabTrainingRoot = Join-Path $env:LOCALAPPDATA 'kol-phobert'
$colabOutput = Join-Path $colabTrainingRoot "automated-runs/$RunName"
$colabEntry = Join-Path $PSScriptRoot 'colab-training.py'
if (-not (Test-Path -LiteralPath $colabPython)) { throw 'Missing Colab control environment.' }
if (-not $Bundle -and $Action -in @('plan', 'run')) {
    $colabExport = Get-Content -Raw -Encoding utf8 (Join-Path $colabTrainingRoot 'colab/export.json') | ConvertFrom-Json
    $Bundle = $colabExport.archive
    $BundleSha256 = $colabExport.sha256
}
$colabArgs = @('-u', $colabEntry, $Action, '--output', $colabOutput,
    '--epochs', "$Epochs", '--max-hours', $MaxHours.ToString([System.Globalization.CultureInfo]::InvariantCulture))
if ($Bundle) { $colabArgs += @('--bundle', $Bundle) }
if ($BundleSha256) { $colabArgs += @('--bundle-sha256', $BundleSha256) }
if ($TransferTest) { $colabArgs += '--transfer-test' }
if ($Detached) {
    if ($Action -ne 'run') { throw 'Detached is only supported for run.' }
    New-Item -ItemType Directory -Force -Path $colabOutput | Out-Null
    $colabProcessFile = Join-Path $colabOutput 'process.json'
    if (Test-Path -LiteralPath $colabProcessFile) {
        $colabPreviousProcess = Get-Content -Raw -Encoding utf8 -LiteralPath $colabProcessFile | ConvertFrom-Json
        if (Get-Process -Id $colabPreviousProcess.pid -ErrorAction SilentlyContinue) {
            throw 'A controller process already exists for this run; inspect status first.'
        }
    }
    $colabQuotedArgs = $colabArgs | ForEach-Object {
        if ($_ -match '"') { throw 'Unexpected quote in argument.' }
        '"' + $_ + '"'
    }
    $colabProcess = Start-Process -FilePath $colabPython -ArgumentList $colabQuotedArgs -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $colabOutput 'controller.out.log') `
        -RedirectStandardError (Join-Path $colabOutput 'controller.err.log')
    @{pid=$colabProcess.Id;output=$colabOutput;started_at=(Get-Date).ToString('o')} | ConvertTo-Json |
        Set-Content -Encoding utf8 (Join-Path $colabOutput 'process.json')
    Write-Output "Controller started; PID=$($colabProcess.Id); output=$colabOutput"
    exit 0
}
& $colabPython @colabArgs
exit $LASTEXITCODE
