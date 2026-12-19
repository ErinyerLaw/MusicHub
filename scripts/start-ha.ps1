$ErrorActionPreference='Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$docker=Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'
if (-not (Test-Path -LiteralPath $docker)) { $docker=(Get-Command docker -ErrorAction Stop).Source }
. (Join-Path $PSScriptRoot 'startup-common.ps1')
if ((Get-MusicHubDbHost) -eq 'standby') {
    Start-MusicHubPromoted -DockerPath $docker
    return
}
function Invoke-Compose {
    & $docker compose -f compose.yaml -f compose.ha.yaml @args
    if ($LASTEXITCODE -ne 0) { throw 'HA startup command failed. Inspect the output before continuing.' }
}
Invoke-Compose up -d --wait postgres standby redis rabbit1
Invoke-Compose exec -T rabbit1 rabbitmqctl await_startup
Invoke-Compose up -d --wait rabbit2 rabbit3
Invoke-Compose exec -T rabbit1 rabbitmqctl await_online_nodes 3
Invoke-Compose up -d --build --wait
Invoke-Compose exec -T rabbit1 rabbitmq-queues grow rabbit@rabbit2 all
Invoke-Compose exec -T rabbit1 rabbitmq-queues grow rabbit@rabbit3 all
Invoke-Compose exec -T rabbit1 rabbitmq-queues --formatter json quorum_status --vhost / musichub.events
