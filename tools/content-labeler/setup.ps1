param([string]$Python = 'python')

$ErrorActionPreference = 'Stop'
$labelerRoot = $PSScriptRoot
$repositoryRoot = [System.IO.Path]::GetFullPath((Join-Path $labelerRoot '../..'))
$labelerVenv = Join-Path $labelerRoot '.venv'
$labelerPython = Join-Path $labelerVenv 'Scripts/python.exe'

if (-not (Test-Path -LiteralPath (Join-Path $repositoryRoot 'pyproject.toml'))) {
    throw 'Run this setup from its tools/content-labeler location in the repository.'
}
if (-not (Test-Path -LiteralPath $labelerPython)) {
    & $Python -m venv $labelerVenv
    if ($LASTEXITCODE -ne 0) { throw 'Failed to create the tool virtual environment.' }
}
& $labelerPython -m pip install -e $repositoryRoot -e "${labelerRoot}[dev]"
if ($LASTEXITCODE -ne 0) { throw 'Failed to install tool dependencies.' }

$labelerEnv = Join-Path $labelerRoot '.env'
if (-not (Test-Path -LiteralPath $labelerEnv)) {
    Copy-Item -LiteralPath (Join-Path $labelerRoot '.env.example') -Destination $labelerEnv
}
& $labelerPython -m content_labeler doctor
if ($LASTEXITCODE -ne 0) { throw 'Tool doctor failed.' }
Write-Output 'Setup complete. Run .\run.ps1 demo for an offline example.'
