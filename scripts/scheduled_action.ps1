[CmdletBinding()]
param([Parameter(Mandatory)][string]$ScriptPath)

$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'windows/scheduled_action.ps1') -ScriptPath $ScriptPath
