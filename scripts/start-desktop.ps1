param([ValidateSet('Auto','Base','HA')][string]$Mode='Auto',[switch]$WithoutFirewall,[switch]$NoBrowser)
$ErrorActionPreference='Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$docker=Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'
if (-not (Test-Path -LiteralPath $docker)) { $docker=(Get-Command docker -ErrorAction Stop).Source }
$env:PATH=(Split-Path -Parent $docker)+';'+$env:PATH
& $docker desktop start --timeout 120
if ($LASTEXITCODE -ne 0) { throw 'Docker Desktop did not start. Check WSL and the Docker Desktop window.' }
if (-not (Test-Path -LiteralPath .env)) {
    & (Join-Path $PSScriptRoot 'init-env.ps1')
}
$dbHostLine=Get-Content -LiteralPath .env | Where-Object { $_ -match '^DB_HOST=' } | Select-Object -First 1
if (($env:DB_HOST -and $env:DB_HOST -ne 'postgres') -or ($dbHostLine -and $dbHostLine -ne 'DB_HOST=postgres')) {
    throw 'DB_HOST points to a promoted standby. Automatic startup is stopped to keep the old primary fenced. Follow docs/failover.md.'
}
if ($Mode -eq 'Auto') {
    $standby=& $docker compose -f compose.yaml -f compose.ha.yaml ps -a -q standby
    $Mode=if ($standby) { 'HA' } else { 'Base' }
}
if ($Mode -eq 'HA') {
    & (Join-Path $PSScriptRoot 'start-ha.ps1')
    if (-not $WithoutFirewall) { & (Join-Path $PSScriptRoot 'firewall-desktop.ps1') apply }
    if (-not $NoBrowser) { Start-Process 'http://localhost:8080' }
    exit
}
& $docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Compose configuration is invalid.' }
& $docker compose up -d --build --wait
if ($LASTEXITCODE -ne 0) { throw 'MusicHub startup failed. Inspect docker compose logs.' }
if (-not $WithoutFirewall) { & (Join-Path $PSScriptRoot 'firewall-desktop.ps1') apply }
if (-not $NoBrowser) { Start-Process 'http://localhost:8080' }
