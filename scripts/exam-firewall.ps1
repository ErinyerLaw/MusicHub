param([ValidateSet('apply','show','dump','break','repair','remove')][string]$Action='show')
$ErrorActionPreference='Stop'
$daemonProcess=(& wsl.exe -d docker-desktop -u root -- pidof dockerd | Out-String).Trim()
if($daemonProcess -notmatch '^\d+$'){throw 'Expected one running Docker daemon'}
$rulePath=Join-Path (Split-Path -Parent $PSScriptRoot) 'exam/firewall_rules.sh'
$ruleText=[IO.File]::ReadAllText($rulePath).Replace("`r`n","`n")
$payload=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($ruleText))
$command="printf %s '$payload' | base64 -d | sh -s -- $Action"
& wsl.exe -d docker-desktop -u root -- nsenter -t $daemonProcess -m -n -r -- sh -c $command
if($LASTEXITCODE -ne 0){throw 'Exam firewall operation failed'}
