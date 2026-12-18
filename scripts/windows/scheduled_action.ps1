[CmdletBinding()]
param([Parameter(Mandatory)][string]$ScriptPath)

$ErrorActionPreference = 'Stop'
$source = Join-Path $PSScriptRoot 'scheduled_powershell.cs'
$state = Join-Path $env:LOCALAPPDATA 'RSVINA'
$hash = (Get-FileHash -LiteralPath $source).Hash
$launcher = Join-Path $state "task-launcher-$hash.exe"

if (!(Test-Path -LiteralPath $launcher -PathType Leaf)) {
    New-Item -ItemType Directory -Path $state -Force | Out-Null
    $compiler = Join-Path $env:SystemRoot 'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    $temporary = Join-Path $state ("task-launcher-{0}.tmp.exe" -f [Guid]::NewGuid())
    try {
        $output = & $compiler /nologo /target:winexe "/out:$temporary" $source 2>&1
        if ($LASTEXITCODE -ne 0) { throw "Could not build the scheduled-task launcher: $($output -join ' ')" }
        try {
            [IO.File]::Move($temporary, $launcher)
        } catch {
            if (!(Test-Path -LiteralPath $launcher -PathType Leaf)) { throw }
        }
    } finally {
        if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary }
    }
}

New-ScheduledTaskAction -Execute $launcher -Argument ('"{0}"' -f $ScriptPath)
