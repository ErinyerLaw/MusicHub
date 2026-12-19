# Shared startup checks. Import this file; it does not start services itself.
function Get-MusicHubDbHost {
    param([string]$EnvFile='.env', [string]$EnvironmentHost=$env:DB_HOST)
    $fileHost=''
    if (Test-Path -LiteralPath $EnvFile) {
        $line=Get-Content -LiteralPath $EnvFile | Where-Object { $_ -match '^\s*DB_HOST\s*=' } | Select-Object -First 1
        if ($line) { $fileHost=($line -split '=',2)[1].Trim().Trim("'").Trim('"') }
    }
    $processHost=$EnvironmentHost.Trim()
    if ($fileHost -and $processHost -and $fileHost -ne $processHost) {
        throw 'DB_HOST differs between the shell and .env. Make them consistent before starting either database.'
    }
    $selected=if ($processHost) { $processHost } elseif ($fileHost) { $fileHost } else { 'postgres' }
    if ($selected -notin @('postgres','standby')) { throw 'Unsupported DB_HOST. Expected postgres or standby.' }
    return $selected
}

function Invoke-MusicHubDocker {
    param([string]$DockerPath, [string[]]$Arguments)
    & $DockerPath @Arguments
    if ($LASTEXITCODE -ne 0) { throw 'Docker startup check failed. Inspect the command output; no database reset was performed.' }
}

function Assert-MusicHubOldPrimaryStopped {
    param([string]$DockerPath, [string[]]$ComposeArguments)
    $ids=@(Invoke-MusicHubDocker -DockerPath $DockerPath -Arguments ($ComposeArguments+@('ps','-a','-q','postgres')))
    foreach ($id in $ids) {
        if (-not $id) { continue }
        $running=Invoke-MusicHubDocker -DockerPath $DockerPath -Arguments @('inspect','--format','{{.State.Running}}',$id)
        if (([string]$running).Trim() -ne 'false') {
            throw 'The old postgres container is running. Stop it before resuming the promoted standby.'
        }
        $policy=Invoke-MusicHubDocker -DockerPath $DockerPath -Arguments @('inspect','--format','{{.HostConfig.RestartPolicy.Name}}',$id)
        if (([string]$policy).Trim() -ne 'no') {
            Invoke-MusicHubDocker -DockerPath $DockerPath -Arguments @('update','--restart=no',$id) | Out-Null
        }
    }
}

function Start-MusicHubPromoted {
    param([string]$DockerPath)
    $compose=@('compose','-f','compose.yaml','-f','compose.ha.yaml')
    Assert-MusicHubOldPrimaryStopped -DockerPath $DockerPath -ComposeArguments $compose
    # Capture configuration in memory; never print resolved environment passwords.
    $resolved=Invoke-MusicHubDocker -DockerPath $DockerPath -Arguments ($compose+@('config','--format','json'))
    $config=($resolved -join "`n") | ConvertFrom-Json
    $volume=[string]$config.volumes.standby.name
    $image=[string]$config.services.standby.image
    if (-not $volume -or -not $image) { throw 'Cannot locate the configured standby volume and image.' }
    Invoke-MusicHubDocker -DockerPath $DockerPath -Arguments @('volume','inspect','--format','{{.Name}}',$volume) | Out-Null
    # Only inspect the existing data read-only. A fresh/unpromoted volume must not
    # be bootstrapped against the old primary while DB_HOST points to standby.
    $check='test -s /data/PG_VERSION && test ! -e /data/standby.signal && test ! -e /data/recovery.signal'
    Invoke-MusicHubDocker -DockerPath $DockerPath -Arguments @('run','--rm','--pull=never','--network','none','--read-only','--mount',"type=volume,source=$volume,target=/data,readonly",'--entrypoint','sh',$image,'-c',$check) | Out-Null
    Write-Host 'Resuming MusicHub on promoted database standby. The old postgres stays stopped.'
    Invoke-MusicHubDocker -DockerPath $DockerPath -Arguments ($compose+@('up','-d','--no-deps','--wait','standby','redis','rabbit1','rabbit2','rabbit3','frontend'))
    $recovery=Invoke-MusicHubDocker -DockerPath $DockerPath -Arguments ($compose+@('exec','-T','standby','psql','-U','postgres','-d','musichub','-At','-v','ON_ERROR_STOP=1','-c','SELECT pg_is_in_recovery()'))
    if (([string]$recovery).Trim() -ne 'f') { throw 'Standby is not a writable primary. Applications were not started.' }
    Assert-MusicHubOldPrimaryStopped -DockerPath $DockerPath -ComposeArguments $compose
    Invoke-MusicHubDocker -DockerPath $DockerPath -Arguments ($compose+@('up','-d','--no-deps','--wait','catalog','playlist','publisher','worker','gateway'))
    Write-Host 'MusicHub is running. PostgreSQL replica rejoin remains a separate maintenance operation.'
}
