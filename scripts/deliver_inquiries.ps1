[CmdletBinding()]
param([switch]$InstallTask)

$ErrorActionPreference = 'Stop'
$state = Join-Path $env:LOCALAPPDATA 'RSVINA'
$credentialPath = Join-Path $state 'gmail.credential.xml'
$composeFile = Join-Path (Split-Path -Parent $PSScriptRoot) 'compose.yml'
$recipient = 'contact@rsvina.com'

if ($InstallTask) {
    $action = & (Join-Path $PSScriptRoot 'scheduled_action.ps1') -ScriptPath $PSCommandPath
    $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
    $user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
    Register-ScheduledTask -TaskName 'RSVINA Inquiry Delivery' -Action $action -Trigger $trigger `
        -Principal $principal -Settings $settings -Force | Out-Null
    return
}

$output = & docker.exe compose -f $composeFile --project-name rsvina exec -T inquiries python /app/inquiries.py pending 2>$null
if ($LASTEXITCODE -ne 0) { exit 1 }
$pending = ($output -join "`n") | ConvertFrom-Json
if (!$pending) { return }

$credential = Import-Clixml -LiteralPath $credentialPath
$smtp = [Net.Mail.SmtpClient]::new('smtp.gmail.com', 587)
$smtp.EnableSsl = $true
$smtp.Timeout = 15000
$smtp.Credentials = $credential.GetNetworkCredential()
$requestLabels = @{ 'lien-he' = 'Contact inquiry'; 'bao-gia' = 'Quote'; 'mau' = '500 g sample'; 'coa-tds' = 'COA / TDS documents' }
$failed = $false
try {
    foreach ($item in $pending) {
        $inquiry = $item.payload | ConvertFrom-Json
        $grade = switch ($inquiry.grade) {
            '' { 'Not specified' }
            'all' { 'All three grades' }
            default { 'RSVINA-' + $inquiry.grade }
        }
        $message = [Net.Mail.MailMessage]::new($credential.UserName, $recipient)
        try {
            $message.ReplyToList.Add($inquiry.email)
            $message.Subject = '[RSVINA] ' + $requestLabels[$inquiry.request] + ' (' + $item.id + ')'
            $message.BodyEncoding = [Text.Encoding]::UTF8
            $message.Body = @"
Website inquiry at $($item.created_at) UTC

Request: $($requestLabels[$inquiry.request])
Grade: $grade
Name: $($inquiry.name)
Company: $($inquiry.company)
Email: $($inquiry.email)
Phone: $($inquiry.phone)

Project details:
$($inquiry.message)
"@
            $smtp.Send($message)
        } catch {
            Write-Warning ('Unable to deliver inquiry ' + $item.id + ' (' + $_.Exception.GetType().Name + ').')
            $failed = $true
            continue
        } finally {
            $message.Dispose()
        }
        & docker.exe compose -f $composeFile --project-name rsvina exec -T inquiries python /app/inquiries.py delivered $item.id *> $null
        if ($LASTEXITCODE -ne 0) { throw 'Unable to acknowledge inquiry delivery.' }
    }
} finally {
    $smtp.Dispose()
}
if ($failed) { exit 1 }
