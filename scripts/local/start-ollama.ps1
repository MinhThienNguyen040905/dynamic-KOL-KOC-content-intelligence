param([int]$Port = 11434)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$ollamaPath = Join-Path $projectRoot '.local\ollama\ollama.exe'
if (-not (Test-Path -LiteralPath $ollamaPath)) {
    $ollamaCommand = Get-Command ollama -ErrorAction SilentlyContinue
    if (-not $ollamaCommand) { throw 'Ollama is missing; see docs/16-ollama-served-ai.md' }
    $ollamaPath = $ollamaCommand.Source
}
$env:OLLAMA_HOST = "127.0.0.1:$Port"
$env:OLLAMA_MODELS = Join-Path $projectRoot '.local\ollama-models'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
& $ollamaPath serve
if ($LASTEXITCODE -ne 0) { throw 'Ollama exited with an error' }
