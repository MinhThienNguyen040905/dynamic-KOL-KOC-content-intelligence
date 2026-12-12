param(
    [string]$OllamaUrl = 'http://127.0.0.1:11434',
    [string]$Model = 'llama3.2:3b',
    [string]$BindAddress = '127.0.0.1',
    [int]$Port = 8002,
    [string]$SttEnvFile = '',
    [switch]$DisableAutoExpansion,
    [string]$VisionModel = 'qwen3-vl:2b-instruct'
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Create .venv and install the project first; see docs/16-ollama-served-ai.md'
}

# Only this process and its child inherit these values; no system settings are changed.
$env:OLLAMA_BASE_URL = $OllamaUrl
$env:OLLAMA_MODEL = $Model
$env:OLLAMA_VISION_MODEL = $VisionModel
$env:V2_MEDIA_ROOT = Join-Path $projectRoot 'data\raw'
$env:TAXONOMY_AUTO_EXPAND = if ($DisableAutoExpansion) { '0' } else { '1' }
if ($SttEnvFile) { $env:STT_ENV_FILE = (Resolve-Path -LiteralPath $SttEnvFile).Path }
Push-Location $projectRoot
try {
    & $pythonPath -m uvicorn kol.ollama_service:create_app --factory --host $BindAddress --port $Port
    if ($LASTEXITCODE -ne 0) { throw 'AI service exited with an error' }
} finally {
    Pop-Location
}
