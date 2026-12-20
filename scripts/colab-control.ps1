param(
    [ValidateSet('login', 'probe', 'smoke')][string]$Command = 'probe',
    [string]$QuotaProject = ''
)
$ErrorActionPreference = 'Stop'
$colabPython = Join-Path $env:LOCALAPPDATA 'kol-colab-control/venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $colabPython)) {
    throw 'Missing isolated environment. See docs/34-colab-control.md.'
}
$colabScript = Join-Path $PSScriptRoot '../projects/kol_content_intelligence/src/kol/colab_control.py'
$colabSettings = Join-Path $PSScriptRoot '../.local/colab-control/config.json'
if (-not $QuotaProject -and (Test-Path -LiteralPath $colabSettings)) {
    $QuotaProject = (Get-Content -Raw -Encoding utf8 -LiteralPath $colabSettings | ConvertFrom-Json).quota_project
}
$colabArgs = @($colabScript, $Command)
if ($Command -eq 'smoke') {
    $colabSource = Join-Path $PSScriptRoot '../projects/kol_content_intelligence/src'
    $colabArgs = @('-c', "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('kol.colab_smoke',run_name='__main__')", $colabSource)
}
if ($QuotaProject) { $colabArgs += @('--quota-project', $QuotaProject) }
& $colabPython @colabArgs
exit $LASTEXITCODE
