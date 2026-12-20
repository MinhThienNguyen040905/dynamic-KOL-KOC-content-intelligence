param(
    [ValidateSet('plan', 'run', 'status', 'stop')][string]$Action = 'plan',
    [ValidatePattern('^[a-z][a-z0-9-]{2,60}$')][string]$Campaign = 'kol-autolearn-20261220',
    [switch]$Detached,
    [switch]$ResumeNoGain
)
$ErrorActionPreference = 'Stop'
$autoPython = Join-Path $PSScriptRoot '../.venv/Scripts/python.exe'
$autoEntry = Join-Path $PSScriptRoot 'autotrain.py'
$autoRoot = Join-Path $env:LOCALAPPDATA "kol-phobert/autolearn/$Campaign"
$autoArgs = @('-u', $autoEntry, $Action, '--output', $autoRoot)
if ($ResumeNoGain) {
    if ($Action -ne 'run') { throw 'ResumeNoGain only supports run.' }
    $autoArgs += '--resume-no-gain'
}
if ($Detached) {
    if ($Action -ne 'run') { throw 'Detached only supports run.' }
    New-Item -ItemType Directory -Force -Path $autoRoot | Out-Null
    $autoProcessFile = Join-Path $autoRoot 'process.json'
    if (Test-Path -LiteralPath $autoProcessFile) {
        $autoPrevious = Get-Content -Raw -Encoding utf8 -LiteralPath $autoProcessFile | ConvertFrom-Json
        $autoExisting = Get-CimInstance Win32_Process -Filter "ProcessId = $($autoPrevious.pid)" -ErrorAction SilentlyContinue
        if ($autoExisting -and $autoExisting.CommandLine -and
            $autoExisting.CommandLine.Contains($autoEntry) -and
            $autoExisting.CommandLine.Contains($autoRoot)) {
            throw 'Campaign process already exists.'
        }
    }
    $autoQuoted = $autoArgs | ForEach-Object {
        if ($_ -match '"') { throw 'Unexpected quote in argument.' }
        '"' + $_ + '"'
    }
    $autoProcess = Start-Process -FilePath $autoPython -ArgumentList $autoQuoted -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $autoRoot 'campaign.out.log') `
        -RedirectStandardError (Join-Path $autoRoot 'campaign.err.log')
    @{pid=$autoProcess.Id;output=$autoRoot;started_at=(Get-Date).ToString('o')} | ConvertTo-Json |
        Set-Content -Encoding utf8 $autoProcessFile
    Write-Output "Campaign started; PID=$($autoProcess.Id); output=$autoRoot"
    exit 0
}
& $autoPython @autoArgs
exit $LASTEXITCODE
