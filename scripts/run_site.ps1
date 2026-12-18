[CmdletBinding(DefaultParameterSetName = 'Run')]
param(
    [Parameter(ParameterSetName = 'Check', Mandatory)]
    [switch]$Check,
    [Parameter(ParameterSetName = 'Mail', Mandatory)]
    [switch]$ConfigureMail,
    [Parameter(ParameterSetName = 'Install', Mandatory)]
    [switch]$InstallTask,
    [Parameter(ParameterSetName = 'Install')]
    [switch]$RegisterOnly
)

$ErrorActionPreference = 'Stop'
$state = Join-Path $env:LOCALAPPDATA 'RSVINA'
$credentialFile = Join-Path $state 'gmail.credential.xml'
$logFile = Join-Path $state 'health.log'
$composeFile = Join-Path (Split-Path -Parent $PSScriptRoot) 'compose.yml'
New-Item -ItemType Directory -Path $state -Force | Out-Null

function Write-HealthLog([string]$Message) {
    if ((Test-Path -LiteralPath $logFile) -and (Get-Item -LiteralPath $logFile).Length -gt 1MB) {
        Move-Item -LiteralPath $logFile -Destination ($logFile + '.previous') -Force
    }
    Add-Content -LiteralPath $logFile -Encoding UTF8 -Value ('{0:o} {1}' -f [DateTimeOffset]::Now, $Message)
}

function Test-Endpoint([string]$Url) {
    $ErrorActionPreference = 'Continue'
    $body = & curl.exe --noproxy '*' -4 -fsS --max-time 8 $Url 2>$null
    return $LASTEXITCODE -eq 0 -and ($body -join "`n").Trim() -eq 'rsvina-ok'
}

function Get-SiteHealth {
    $origin = Test-Endpoint 'http://127.0.0.1:18081/healthz'
    $public = Test-Endpoint 'https://rsvina.com/healthz'
    [pscustomobject]@{
        Status = if ($origin -and $public) { 'Healthy' } else { 'Degraded' }
        Origin = $origin
        Public = $public
    }
}

function Start-Site {
    $ErrorActionPreference = 'Continue'
    & docker.exe info --format '{{.ServerVersion}}' *> $null
    if ($LASTEXITCODE -ne 0) {
        $output = & docker.exe desktop start --timeout 120 2>&1
        if ($LASTEXITCODE -ne 0) { throw "Docker Desktop did not start: $($output -join ' ')" }
    }
    $output = & docker.exe compose -f $composeFile --project-name rsvina --profile production up -d --no-build --pull never --wait --wait-timeout 90 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose did not start the production services: $($output -join ' ')" }
}

function Send-HealthMail($Health) {
    $credential = Import-Clixml -LiteralPath $credentialFile
    $smtp = [Net.Mail.SmtpClient]::new('smtp.gmail.com', 587)
    $message = [Net.Mail.MailMessage]::new($credential.UserName, $credential.UserName)
    try {
        $smtp.EnableSsl = $true
        $smtp.Timeout = 15000
        $smtp.Credentials = $credential.GetNetworkCredential()
        $message.Subject = '[RSVINA] Website ' + $Health.Status.ToLowerInvariant()
        $message.Body = @"
Website: https://rsvina.com/
Docker origin reachable: $($Health.Origin)
Public HTTPS reachable: $($Health.Public)
Checked at: $([DateTimeOffset]::Now.ToString('yyyy-MM-dd HH:mm:ss zzz'))
"@
        $smtp.Send($message)
    } finally {
        $message.Dispose()
        $smtp.Dispose()
    }
}

function Remove-PasswordWhitespace([Security.SecureString]$Password) {
    $result = [Security.SecureString]::new()
    $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Password)
    try {
        for ($i = 0; $i -lt $Password.Length; $i++) {
            $value = [Runtime.InteropServices.Marshal]::ReadInt16($buffer, 2 * $i)
            $character = [char]($value -band 0xffff)
            if (-not [char]::IsWhiteSpace($character)) {
                $result.AppendChar($character)
            }
        }
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer)
    }
    $result.MakeReadOnly()
    return $result
}

if ($InstallTask) {
    $action = & (Join-Path $PSScriptRoot 'scheduled_action.ps1') -ScriptPath $PSCommandPath
    $user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $logonTrigger = New-ScheduledTaskTrigger -AtLogOn -User $user
    $recoveryTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
    $task = Register-ScheduledTask -TaskName 'RSVINA Website' -Action $action -Trigger @($logonTrigger, $recoveryTrigger) `
        -Principal $principal -Settings $settings -Force
    if (!$RegisterOnly -and $task.State -ne 'Running') {
        Start-ScheduledTask -TaskName $task.TaskName
    }
    return
}

if ($ConfigureMail) {
    $mailbox = (Read-Host 'Gmail address used to send RSVINA mail').Trim()
    if ($mailbox -notmatch '^[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+$') {
        throw 'Enter the full Gmail address.'
    }
    while ($true) {
        $entered = Read-Host 'Paste the full Google app password (hidden)' -AsSecureString
        try {
            $password = Remove-PasswordWhitespace $entered
        } finally {
            $entered.Dispose()
        }
        try {
            if ($password.Length -ne 16) {
                Write-Warning "Received $($password.Length) characters after removing spaces. Copy all 16 characters from Google and try again."
                continue
            }
            [PSCredential]::new($mailbox, $password) | Export-Clixml -LiteralPath $credentialFile
            break
        } finally {
            $password.Dispose()
        }
    }
    Write-Output 'Gmail credential saved for this Windows user.'
    $task = Get-ScheduledTask -TaskName 'RSVINA Website' -ErrorAction SilentlyContinue
    if ($task -and $task.State -ne 'Running') {
        Start-ScheduledTask -TaskName $task.TaskName
    }
    return
}

if ($Check) {
    $health = Get-SiteHealth
    $health | ConvertTo-Json -Compress
    if ($health.Status -ne 'Healthy') { exit 1 }
    return
}

$lastHealth = $null
$pendingMail = $false
$nextAttempt = [DateTimeOffset]::MinValue
$nextStart = [DateTimeOffset]::MinValue
Write-HealthLog 'Monitor started.'

while ($true) {
    $health = Get-SiteHealth
    if ($health.Status -ne 'Healthy' -and [DateTimeOffset]::Now -ge $nextStart) {
        try {
            Start-Site
            $health = Get-SiteHealth
        } catch {
            Write-HealthLog $_.Exception.Message
        } finally {
            $nextStart = [DateTimeOffset]::Now.AddMinutes(5)
        }
    }

    $signature = '{0}/{1}' -f $health.Origin, $health.Public
    if ($signature -ne $lastHealth) {
        $lastHealth = $signature
        $pendingMail = $true
        $nextAttempt = [DateTimeOffset]::MinValue
        Write-HealthLog "$($health.Status). Origin=$($health.Origin) Public=$($health.Public)"
    }

    if ($pendingMail -and [DateTimeOffset]::Now -ge $nextAttempt -and (Test-Path -LiteralPath $credentialFile)) {
        try {
            Send-HealthMail $health
            $pendingMail = $false
            Write-HealthLog 'Health email sent.'
        } catch {
            Write-HealthLog "SMTP send failed ($($_.Exception.GetType().Name)). Will retry."
            $nextAttempt = [DateTimeOffset]::Now.AddMinutes(5)
        }
    }
    Start-Sleep -Seconds 60
}
