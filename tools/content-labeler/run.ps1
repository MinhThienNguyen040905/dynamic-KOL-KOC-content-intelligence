param([Parameter(ValueFromRemainingArguments = $true)][string[]]$CliArgs)

$ErrorActionPreference = 'Stop'
$labelerPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $labelerPython)) {
    throw 'Run .\setup.ps1 first to create the tool environment.'
}
& $labelerPython -X utf8 -m content_labeler @CliArgs
exit $LASTEXITCODE
