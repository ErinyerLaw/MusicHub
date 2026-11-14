param([ValidateSet('apply','show','dump','break','repair','remove')][string]$Action='show')
$ErrorActionPreference='Stop'
# Operate only on the Docker daemon's Linux network namespace, not Windows Firewall.
$taskDaemonPid=(& wsl.exe -d docker-desktop -u root -- pidof dockerd | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $taskDaemonPid -notmatch '^\d+$') {
    throw 'A single dockerd process was not found in the docker-desktop WSL distribution. Start Docker Desktop in WSL 2 mode.'
}
$rulePath=Join-Path (Split-Path -Parent $PSScriptRoot) 'infrastructure/firewall/rules.sh'
$ruleText=(Get-Content -LiteralPath $rulePath -Raw).Replace("`r`n","`n")
$ruleBase64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($ruleText))
# Base64 contains only a fixed safe alphabet; Action is restricted by ValidateSet.
$taskCommand="printf %s '$ruleBase64' | base64 -d | sh -s -- $Action"
if ($Action -eq 'dump') { $taskCommand='iptables-save && ip6tables-save' }
& wsl.exe -d docker-desktop -u root -- nsenter -t $taskDaemonPid -m -n -r -- sh -c $taskCommand
if ($LASTEXITCODE -ne 0) { throw 'MusicHub firewall command failed in the Docker Linux namespace.' }
