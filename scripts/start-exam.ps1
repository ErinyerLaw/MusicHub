param([ValidateSet('Start','Resume','Stop','Status','Test')][string]$Action='Start')
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$taskPython=$null
$existing=Join-Path $projectRoot '.venv/Scripts/python.exe'
if(Test-Path -LiteralPath $existing){
    & $existing -c 'import sys; assert sys.version_info >= (3,12)' 2>$null
    if($LASTEXITCODE -eq 0){$taskPython=$existing}
}
if(-not $taskPython){
    $candidates=@()
    $installed=Get-Command python.exe -ErrorAction SilentlyContinue
    if($installed -and $installed.Source -notlike '*Microsoft\WindowsApps\python.exe'){$candidates += $installed.Source}
    $runtime=Get-AppxPackage -Name 'OpenAI.CodexPrimaryRuntime*' -ErrorAction SilentlyContinue | Sort-Object Version -Descending | Select-Object -First 1
    if($runtime){$candidates += (Join-Path $runtime.InstallLocation 'dependencies/python/python.exe')}
    foreach($candidate in $candidates){
        if(Test-Path -LiteralPath $candidate){
            & $candidate -c 'import sys; assert sys.version_info >= (3,12)' 2>$null
            if($LASTEXITCODE -eq 0){$taskPython=$candidate;break}
        }
    }
}
if(-not $taskPython){throw 'Python 3.12+ was not found. Install Python and run this command again.'}
if($Action -in @('Stop','Status')){
    & $taskPython scripts/exam.py $Action.ToLower()
    if($LASTEXITCODE -ne 0){throw 'MusicHub command failed'}
    exit 0
}
if($taskPython -ne $existing){
    & $taskPython -m venv --upgrade .venv
    if($LASTEXITCODE -ne 0){throw 'Cannot prepare Python environment'}
    $taskPython=$existing
}
& $taskPython -m pip install -r exam/requirements.txt
if($LASTEXITCODE -ne 0){throw 'Dependency installation failed'}
if($Action -eq 'Test'){
    & $taskPython -m pytest tests/test_contracts.py tests/test_startup.py tests/test_security.py -q
    if($LASTEXITCODE -ne 0){throw 'Unit tests failed'}
    & $taskPython scripts/exam_check.py functional
    if($LASTEXITCODE -ne 0){throw 'Functional checks failed'}
    exit 0
}
& $taskPython scripts/exam.py init
if($LASTEXITCODE -ne 0){throw 'Initialization failed'}
$state=Get-Content -LiteralPath exam/.env | Where-Object {$_ -like 'EXAM_DB_HOST=*'}
$startAction=if($Action -eq 'Resume' -or $state -ne 'EXAM_DB_HOST=postgres'){'resume'}else{'start'}
& $taskPython scripts/exam.py $startAction
if($LASTEXITCODE -ne 0){throw 'Application startup failed'}
& powershell -NoProfile -ExecutionPolicy Bypass -File scripts/exam-firewall.ps1 apply
if($LASTEXITCODE -ne 0){throw 'Firewall setup failed'}
foreach($profile in @('monitoring','logging')){
    & $taskPython scripts/exam.py $profile
    if($LASTEXITCODE -ne 0){throw "Profile $profile failed"}
}
Write-Host 'MusicHub: https://localhost:8443'
Write-Host 'Operations: https://localhost:9443'
