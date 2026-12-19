param(
    [string]$ContainerName = 'kol-annotation-drive-fast-20261219',
    [string]$Output = 'data/annotations/drive-all-fast-auto-20261219',
    [string]$Snapshots = 'data/annotations/drive-all-auto-20261219/imports',
    [string]$ClaudeEnvFile = 'D:/Data/Project/tool/crawl-data-for-se363/.env.claude',
    [string]$GroqEnvFile,
    [string]$BeeknoeeEnvFile,
    [int]$MaxApiRequests = 1785,
    [int]$MaxGroqRequests = 10,
    [int]$MaxBeeknoeeRequests = 1785,
    [int]$BeeknoeeWorkers = 1,
    [int]$BeeknoeeRpm = 45,
    [switch]$BeeknoeeQualityPass,
    [int]$RecoveryPasses = 2,
    [long]$MinimumFreeBytes = 2147483648,
    [long]$ResumeFreeBytes = 2684354560,
    [string]$StatusFile = '.local/annotation-recovery-20261219.json'
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
if ($MinimumFreeBytes -lt 0 -or $ResumeFreeBytes -lt $MinimumFreeBytes) {
    throw 'Disk thresholds must satisfy 0 <= minimum <= resume.'
}
foreach ($relativePath in @($Output, $Snapshots)) {
    if ($relativePath -notmatch '^data/annotations/' -or $relativePath.Split('/') -contains '..') {
        throw 'Annotation output and snapshots must be beneath data/annotations/.'
    }
}
function Write-RecoveryStatus([string]$State, [int]$Pass, $Progress) {
    $status = @{ state=$State; recovery_pass=$Pass; updated_at=(Get-Date).ToString('o');
        output=$Output; progress=$Progress; disk_free_bytes=$script:diskFreeBytes;
        pause_below_bytes=$MinimumFreeBytes; resume_at_bytes=$ResumeFreeBytes }
    $status | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $StatusFile -Encoding UTF8
}
function Get-AnnotationDiskFreeBytes {
    $disk = [System.IO.DriveInfo]::new((Get-Item -LiteralPath $projectRoot).PSDrive.Root)
    return $disk.AvailableFreeSpace
}
function Wait-AnnotationContainer([string]$Name, [int]$Pass) {
    $pausedByWatcher = $false
    while ($true) {
        $containerState = & docker inspect --format '{{.State.Status}}' $Name
        if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect annotation container.' }
        $containerState = $containerState.Trim()
        if ($containerState -in @('exited','dead')) { break }
        $script:diskFreeBytes = Get-AnnotationDiskFreeBytes
        if ($containerState -eq 'running' -and $script:diskFreeBytes -lt $MinimumFreeBytes) {
            & docker pause $Name | Out-Null
            if ($LASTEXITCODE -ne 0) { throw 'Cannot pause annotation for low disk space.' }
            $pausedByWatcher = $true
        } elseif ($containerState -eq 'paused' -and $pausedByWatcher -and
                  $script:diskFreeBytes -ge $ResumeFreeBytes) {
            & docker unpause $Name | Out-Null
            if ($LASTEXITCODE -ne 0) { throw 'Cannot resume annotation after disk recovery.' }
            $pausedByWatcher = $false
        }
        $progress = $null
        $manifest = Join-Path $Output 'manifest.json'
        if (Test-Path -LiteralPath $manifest) {
            $progress = Get-Content -Raw -Encoding UTF8 -LiteralPath $manifest | ConvertFrom-Json
        }
        $state = if ($pausedByWatcher) { 'waiting_for_disk' } else { 'processing' }
        Write-RecoveryStatus $state $Pass $progress
        Start-Sleep -Seconds 15
    }
}
try {
    Write-RecoveryStatus 'waiting_for_first_pass' 0 $null
    Wait-AnnotationContainer $ContainerName 0
    for ($recoveryPass=0; $recoveryPass -le $RecoveryPasses; $recoveryPass++) {
        $manifestPath = Join-Path $Output 'manifest.json'
        if (-not (Test-Path -LiteralPath $manifestPath)) { throw 'Annotation manifest unavailable.' }
        $progress = Get-Content -Raw -Encoding UTF8 -LiteralPath $manifestPath | ConvertFrom-Json
        if ($progress.error -eq 0 -and $progress.proposal -eq $progress.input_contents) {
            Write-RecoveryStatus 'completed' $recoveryPass $progress
            exit 0
        }
        if ($recoveryPass -eq $RecoveryPasses) {
            Write-RecoveryStatus 'finished_with_remaining_errors' $recoveryPass $progress
            exit 1
        }
        if (Test-Path -LiteralPath (Join-Path $Output 'annotation.lock')) {
            # Do not remove a lock that might belong to another process.
            throw 'Output remains locked; refusing concurrent recovery.'
        }
        Write-RecoveryStatus 'recovering' ($recoveryPass + 1) $progress
        $resumeArgs = @('--output', "/app/$Output", '--execute', '--automatic', '--resume',
            '--no-stt', '--no-ocr', '--limit', '10000', '--max-api-requests', "$MaxApiRequests",
            '--claude-env-file', '/data/annotation/.env.claude', '--service-url', 'http://annotation-ai:8002')
        Get-ChildItem -LiteralPath $Snapshots -Directory | Sort-Object Name | ForEach-Object {
            $resumeArgs += @('--raw-input', "/app/$Snapshots/$($_.Name)/source-content.jsonl")
        }
        $credentialPath = (Resolve-Path -LiteralPath $ClaudeEnvFile).Path
        $recoveryName = "$ContainerName-recovery-$($recoveryPass + 1)"
        $composeArgs = @('compose', '--profile', 'tools', 'run', '--detach', '--no-deps', '--name',
            $recoveryName, '--volume', "${credentialPath}:/data/annotation/.env.claude:ro")
        if ($GroqEnvFile) {
            $groqPath = (Resolve-Path -LiteralPath $GroqEnvFile).Path
            $composeArgs += @('--volume', "${groqPath}:/data/annotation/.env.groq:ro")
            $resumeArgs += @('--groq-env-file', '/data/annotation/.env.groq', '--max-groq-requests', "$MaxGroqRequests")
        }
        if ($BeeknoeeEnvFile) {
            $beePath = (Resolve-Path -LiteralPath $BeeknoeeEnvFile).Path
            $composeArgs += @('--volume', "${beePath}:/data/annotation/.env.beeknoee:ro")
            $resumeArgs += @('--beeknoee-env-file', '/data/annotation/.env.beeknoee', '--max-beeknoee-requests', "$MaxBeeknoeeRequests")
            $resumeArgs += @('--beeknoee-workers', "$BeeknoeeWorkers", '--beeknoee-rpm', "$BeeknoeeRpm")
            if ($BeeknoeeQualityPass) { $resumeArgs += '--beeknoee-quality-pass' }
        }
        & docker @composeArgs dataset-annotator @resumeArgs
        if ($LASTEXITCODE -ne 0) { throw 'Cannot start recovery process.' }
        Wait-AnnotationContainer $recoveryName ($recoveryPass + 1)
        $recoveryExitCode = & docker inspect --format '{{.State.ExitCode}}' $recoveryName
        # A normal exit 1 can mean some items still failed; the next pass reads the journal.
        if ($LASTEXITCODE -ne 0 -or [int]$recoveryExitCode -notin @(0,1)) {
            throw 'Recovery process did not complete normally.'
        }
    }
} catch {
    Write-RecoveryStatus 'blocked' 0 @{error_type=$_.Exception.GetType().Name}
    throw
}
