<#
.SYNOPSIS
  Installs windseal-tally-agent.exe as a Windows service using NSSM (https://nssm.cc).
.EXAMPLE
  .\install-windows-service.ps1 -InstallDir "C:\WindsealAgent" -ApiKey "xxx" -ApiSecret "yyy"
#>
param(
    [string]$InstallDir = "C:\WindsealAgent",
    [Parameter(Mandatory = $true)][string]$ApiKey,
    [Parameter(Mandatory = $true)][string]$ApiSecret,
    [string]$ServiceName = "WindsealTallyAgent"
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command nssm -ErrorAction SilentlyContinue)) {
    throw "NSSM not found in PATH. Install via: winget install NSSM.NSSM"
}

$ExePath = Join-Path $InstallDir "windseal-tally-agent.exe"
$CfgPath = Join-Path $InstallDir "config.json"

if (-not (Test-Path $ExePath)) { throw "Missing $ExePath" }
if (-not (Test-Path $CfgPath)) { throw "Missing $CfgPath (copy config.example.json -> config.json first)" }

nssm install $ServiceName $ExePath "-config `"$CfgPath`""
nssm set $ServiceName AppDirectory $InstallDir
nssm set $ServiceName AppEnvironmentExtra "WINDSEAL_ERP_API_KEY=$ApiKey" "WINDSEAL_ERP_API_SECRET=$ApiSecret"
nssm set $ServiceName AppStdout (Join-Path $InstallDir "logs\agent.log")
nssm set $ServiceName AppStderr (Join-Path $InstallDir "logs\agent-err.log")
nssm set $ServiceName AppRotateFiles 1
nssm set $ServiceName AppRotateBytes 10485760
nssm set $ServiceName Start SERVICE_AUTO_START
New-Item -ItemType Directory -Force -Path (Join-Path $InstallDir "logs") | Out-Null
nssm start $ServiceName

Write-Host "Service '$ServiceName' installed and started."
