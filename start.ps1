[CmdletBinding()]
param([switch]$Production)

$ErrorActionPreference = 'Stop'
$composeFile = Join-Path $PSScriptRoot 'compose.yml'

function Start-DockerDesktop {
    $ErrorActionPreference = 'Continue'
    & docker.exe info --format '{{.ServerVersion}}' *> $null
    if ($LASTEXITCODE -ne 0) {
        & docker.exe desktop start --timeout 120
        if ($LASTEXITCODE -ne 0) { throw 'Docker Desktop did not start.' }
    }
}

if (-not (Get-Command docker.exe -ErrorAction SilentlyContinue)) {
    throw 'Install Docker Desktop for Windows, then run this command again.'
}

$options = @('-f', $composeFile, '--project-name', 'rsvina-local')
$services = @('website')
$port = 18082
if ($Production) {
    $options = @('-f', $composeFile, '--project-name', 'rsvina', '--profile', 'production')
    $services = @('website', 'tunnel')
    $port = 18081

    $configuration = & docker.exe compose @options config --format json
    if ($LASTEXITCODE -ne 0) { throw 'Unable to load the production Compose configuration.' }
    $tunnel = ($configuration | ConvertFrom-Json).services.tunnel
    $credentials = $tunnel.volumes | Where-Object { $_.target -eq '/etc/cloudflared/tunnel.json' }
    if (-not (Test-Path -LiteralPath $credentials.source -PathType Leaf)) {
        throw "Restore the RSVINA Cloudflare Tunnel credentials file at '$($credentials.source)', then rerun with -Production."
    }

    $mailCredential = Join-Path $env:LOCALAPPDATA 'RSVINA/gmail.credential.xml'
    if (-not (Test-Path -LiteralPath $mailCredential -PathType Leaf)) {
        & (Join-Path $PSScriptRoot 'scripts/run_site.ps1') -ConfigureMail
    }
}

Start-DockerDesktop
$previousPort = $env:RSVINA_PORT
try {
    $env:RSVINA_PORT = [string]$port
    & docker.exe compose @options up -d --build --wait --wait-timeout 120 @services
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose could not start RSVINA.' }
} finally {
    $env:RSVINA_PORT = $previousPort
}

if ($Production) {
    & (Join-Path $PSScriptRoot 'scripts/deliver_inquiries.ps1') -InstallTask
    & (Join-Path $PSScriptRoot 'scripts/run_site.ps1') -InstallTask
    Write-Output 'Public website: https://rsvina.com/'
}
Write-Output "RSVINA: http://localhost:$port/"
