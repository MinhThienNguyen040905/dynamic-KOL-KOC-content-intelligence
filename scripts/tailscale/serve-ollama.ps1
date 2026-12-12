param(
    [Parameter(Mandatory=$true)][string]$ClientIP,
    [int]$Port = 11434,
    [switch]$ConfigureFirewall
)
$ErrorActionPreference = 'Stop'

function Test-TailscaleIPv4([string]$Address) {
    $taskAddress = $null
    if (-not [System.Net.IPAddress]::TryParse($Address, [ref]$taskAddress)) { return $false }
    $taskBytes = $taskAddress.GetAddressBytes()
    return ($taskBytes.Length -eq 4 -and $taskBytes[0] -eq 100 -and
            $taskBytes[1] -ge 64 -and $taskBytes[1] -le 127)
}

if (-not (Test-TailscaleIPv4 $ClientIP)) { throw 'ClientIP must be the client Tailscale IPv4 address (100.64.0.0/10).' }
if ($Port -lt 1 -or $Port -gt 65535) { throw 'Port must be between 1 and 65535.' }
$taskTailscale = Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'
if (-not (Test-Path -LiteralPath $taskTailscale)) { throw 'Install and sign in to Tailscale first.' }
$taskState = (& $taskTailscale status --json | ConvertFrom-Json)
if ($LASTEXITCODE -ne 0 -or $taskState.BackendState -ne 'Running') { throw 'Tailscale is not connected. Sign in first.' }
$taskServerIP = @($taskState.TailscaleIPs | Where-Object { Test-TailscaleIPv4 $_ }) | Select-Object -First 1
if (-not $taskServerIP) { throw 'No Tailscale IPv4 address is available.' }
if ($taskServerIP -eq $ClientIP) { throw 'ClientIP must be the other computer, not this server.' }
$taskOllamaCommand = Get-Command ollama -ErrorAction SilentlyContinue
if (-not $taskOllamaCommand) { throw 'Install Ollama for Windows, then open a new PowerShell window.' }
$taskListener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
if ($taskListener) { throw "Port $Port is already in use. Quit the Ollama tray application before running this script." }

if ($ConfigureFirewall) {
    $taskIdentity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $taskPrincipal = New-Object Security.Principal.WindowsPrincipal($taskIdentity)
    if (-not $taskPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Run PowerShell as Administrator for -ConfigureFirewall.'
    }
    $taskRuleName = 'KOL-Ollama-Tailscale'
    $taskExistingRule = Get-NetFirewallRule -Name $taskRuleName -ErrorAction SilentlyContinue
    if ($taskExistingRule) {
        if ($taskExistingRule.Group -ne 'KOL Content Intelligence') { throw 'A firewall rule with this name belongs to another configuration.' }
        Remove-NetFirewallRule -Name $taskRuleName
    }
    New-NetFirewallRule -Name $taskRuleName -DisplayName 'KOL Ollama over Tailscale' `
        -Group 'KOL Content Intelligence' -Direction Inbound -Action Allow -Protocol TCP `
        -LocalAddress $taskServerIP -LocalPort $Port -RemoteAddress $ClientIP `
        -Program $taskOllamaCommand.Source -Profile Any | Out-Null
    Write-Host "Firewall allows only $ClientIP to reach $taskServerIP on TCP $Port."
}

$taskEnvNames = @('OLLAMA_HOST','OLLAMA_NO_CLOUD','OLLAMA_NUM_PARALLEL','OLLAMA_MAX_LOADED_MODELS')
$taskOldEnv = @{}
foreach ($taskName in $taskEnvNames) { $taskOldEnv[$taskName] = [Environment]::GetEnvironmentVariable($taskName,'Process') }
try {
    # Bind only to the VPN interface. No persistent system environment changes.
    $env:OLLAMA_HOST = "${taskServerIP}:$Port"
    $env:OLLAMA_NO_CLOUD = '1'
    $env:OLLAMA_NUM_PARALLEL = '1'
    $env:OLLAMA_MAX_LOADED_MODELS = '1'
    Write-Host "Ollama URL: http://${taskServerIP}:$Port"
    Write-Host 'Keep this window open. Ctrl+C stops the model server.'
    & $taskOllamaCommand.Source serve
    if ($LASTEXITCODE -ne 0) { throw 'Ollama server exited with an error.' }
} finally {
    foreach ($taskName in $taskEnvNames) { [Environment]::SetEnvironmentVariable($taskName,$taskOldEnv[$taskName],'Process') }
}
