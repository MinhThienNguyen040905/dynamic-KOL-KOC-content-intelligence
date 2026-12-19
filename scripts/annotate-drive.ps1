param(
    [string[]]$SourceRun = @('tiktok-3-12-5-18'),
    [string]$Output,
    [string]$ClaudeEnvFile = 'D:/Data/Project/tool/crawl-data-for-se363/.env.claude',
    [string]$GroqEnvFile,
    [string]$BeeknoeeEnvFile,
    [ValidateSet('claude-local', 'local')][string]$Provider = 'claude-local',
    [int]$Limit = 10,
    [int]$MaxApiRequests = 10,
    [int]$MaxGroqRequests = 10,
    [int]$MaxBeeknoeeRequests = 1785,
    [int]$BeeknoeeWorkers = 1,
    [int]$BeeknoeeRpm = 45,
    [switch]$BeeknoeeQualityPass,
    [switch]$Execute,
    [switch]$Resume,
    [switch]$NoStt,
    [switch]$NoOcr,
    [switch]$Automatic,
    [switch]$AllDriveRuns,
    [switch]$Detached,
    [string]$ServiceUrl = 'http://ai-v2:8002'
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    if (-not $Output) {
        if ($Resume) { throw 'Resume requires the original -Output directory.' }
        $Output = 'data/annotations/drive-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
    }
    $Output = $Output.Replace('\', '/')
    if ($Output -notmatch '^data/annotations/[^:]+$' -or $Output.Split('/') -contains '..') {
        throw 'Output must be a relative directory beneath data/annotations/.'
    }
    $annotationArgs = @('--output', "/app/$Output",
        '--drive-config', '/data/drive-auth/google-drive.json',
        '--provider', $Provider, '--limit', "$Limit", '--max-api-requests', "$MaxApiRequests",
        '--service-url', $ServiceUrl)
    $composeArgs = @('compose', '--profile', 'tools', 'run', '--rm', '--no-deps')
    if ($Detached) { $composeArgs += '--detach' }
    if ($Provider -eq 'claude-local' -and (Test-Path -LiteralPath $ClaudeEnvFile -PathType Leaf)) {
        $credentialPath = (Resolve-Path -LiteralPath $ClaudeEnvFile).Path
        $composeArgs += @('--volume', "${credentialPath}:/data/annotation/.env.claude:ro")
        $annotationArgs += @('--claude-env-file', '/data/annotation/.env.claude')
    }
    if ($GroqEnvFile) {
        $groqPath = (Resolve-Path -LiteralPath $GroqEnvFile).Path
        $composeArgs += @('--volume', "${groqPath}:/data/annotation/.env.groq:ro")
        $annotationArgs += @('--groq-env-file', '/data/annotation/.env.groq', '--max-groq-requests', "$MaxGroqRequests")
    }
    if ($BeeknoeeEnvFile) {
        $beePath = (Resolve-Path -LiteralPath $BeeknoeeEnvFile).Path
        $composeArgs += @('--volume', "${beePath}:/data/annotation/.env.beeknoee:ro")
        $annotationArgs += @('--beeknoee-env-file', '/data/annotation/.env.beeknoee', '--max-beeknoee-requests', "$MaxBeeknoeeRequests")
        $annotationArgs += @('--beeknoee-workers', "$BeeknoeeWorkers", '--beeknoee-rpm', "$BeeknoeeRpm")
        if ($BeeknoeeQualityPass) { $annotationArgs += '--beeknoee-quality-pass' }
    }
    if ($AllDriveRuns) { $annotationArgs += '--all-drive-runs' }
    else { foreach ($run in $SourceRun) { $annotationArgs += @('--source-run', $run) } }
    if ($Execute) { $annotationArgs += '--execute' }
    if ($Resume) { $annotationArgs += '--resume' }
    if ($NoStt) { $annotationArgs += '--no-stt' }
    if ($NoOcr) { $annotationArgs += '--no-ocr' }
    if ($Automatic) { $annotationArgs += '--automatic' }
    & docker @composeArgs dataset-annotator @annotationArgs
    if ($LASTEXITCODE -ne 0) { throw "Annotation exited with code $LASTEXITCODE" }
} finally {
    Pop-Location
}
