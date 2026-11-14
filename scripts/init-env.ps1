$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$target=Join-Path $root '.env'
if (Test-Path -LiteralPath $target) { throw '.env already exists and was preserved.' }
$rng=[Security.Cryptography.RandomNumberGenerator]::Create()
try {
    $lines=Get-Content -LiteralPath (Join-Path $root '.env.example') | ForEach-Object {
        if ($_ -match '=replace_me$') {
            $bytes=New-Object byte[] 24
            $rng.GetBytes($bytes)
            $secret=[BitConverter]::ToString($bytes).Replace('-','').ToLowerInvariant()
            $_.Replace('replace_me',$secret)
        } else { $_ }
    }
    [IO.File]::WriteAllText($target,($lines -join "`n")+"`n",[Text.UTF8Encoding]::new($false))
} finally { $rng.Dispose() }
Write-Host 'Created .env with local credentials. Do not publish it.'
