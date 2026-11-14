param([string]$Python='python',[string]$BaseUrl='http://127.0.0.1:8080',[string]$ReportPath='')
$ErrorActionPreference='Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if ($Python -eq 'python' -and (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    $Python=(Resolve-Path -LiteralPath '.venv/Scripts/python.exe').Path
}
$tokenLine=Get-Content -LiteralPath .env | Where-Object {$_ -match '^ADMIN_TOKEN='} | Select-Object -First 1
if (-not $tokenLine) { throw 'ADMIN_TOKEN is missing. Create .env before running the checks.' }
$previous=@{}
foreach($name in @('RUN_STACK','BASE_URL','ADMIN_TOKEN')) { $previous[$name]=[Environment]::GetEnvironmentVariable($name,'Process') }
try {
    $env:RUN_STACK='1';$env:BASE_URL=$BaseUrl;$env:ADMIN_TOKEN=$tokenLine.Substring(12)
    $testArgs=@('-m','pytest','-p','no:cacheprovider','tests','-v')
    if ($ReportPath) { $testArgs+=('--junitxml='+$ReportPath) }
    & $Python @testArgs
    if ($LASTEXITCODE -ne 0) { throw 'MusicHub host checks failed. Inspect the test output.' }
} finally {
    foreach($name in $previous.Keys) { [Environment]::SetEnvironmentVariable($name,$previous[$name],'Process') }
}
