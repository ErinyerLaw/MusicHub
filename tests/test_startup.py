"""Exercise the PowerShell fencing decisions without starting real containers."""
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
SHELLS = [p for p in [shutil.which('pwsh'),
    str(Path(os.environ.get('WINDIR', 'C:/Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe')
    if os.name == 'nt' else None] if p and Path(p).exists()]
pytestmark = pytest.mark.skipif(not SHELLS, reason='PowerShell is not installed')


def run_script(tmp_path, shell, body):
    helper = str(ROOT / 'scripts/startup-common.ps1').replace("'", "''")
    script = tmp_path / 'check.ps1'
    script.write_text("$ErrorActionPreference='Stop'\n"
        "$env:PSModulePath=(Join-Path $PSHOME 'Modules')+';'+$env:PSModulePath\n"
        "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n"
        f". '{helper}'\n" + body, encoding='utf-8-sig')
    result = subprocess.run([shell, '-NoProfile', '-ExecutionPolicy', 'Bypass',
        '-File', str(script)], capture_output=True, text=True, encoding='utf-8',
        errors='replace', timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


FAKE = r'''
$script:calls=[Collections.Generic.List[object]]::new()
function Fake-Docker {
    $a=@($args)
    $script:calls.Add($a)
    $global:LASTEXITCODE=0
    if ($a[0] -eq 'inspect') {
        if ($a[2] -eq '{{.State.Running}}') { return [string]($scenario -eq 'old-running').ToString().ToLowerInvariant() }
        return 'unless-stopped'
    }
    if ($a[0] -eq 'volume') {
        if ($scenario -eq 'missing-volume') { $global:LASTEXITCODE=1; return }
        return 'musichub_standby'
    }
    if ($a[0] -eq 'run') {
        if ($scenario -eq 'unpromoted-volume') { $global:LASTEXITCODE=1 }
        return
    }
    if ($a[0] -eq 'update') { return 'old-primary-id' }
    if ($a[0] -eq 'compose' -and $a -contains 'config') {
        return '{"volumes":{"standby":{"name":"musichub_standby"}},"services":{"standby":{"image":"postgres:17-alpine"}}}'
    }
    if ($a[0] -eq 'compose' -and $a -contains 'ps') {
        if ($scenario -in @('old-running','old-stopped')) { return 'old-primary-id' }
        return
    }
    if ($a[0] -eq 'compose' -and $a -contains 'exec') {
        if ($scenario -eq 'recovery-true') { return 't' }
        return 'f'
    }
    if ($a[0] -eq 'compose' -and $a -contains 'up') { return }
    throw ('Unexpected Docker invocation: '+($a -join ' '))
}
$problem=''
try { Start-MusicHubPromoted -DockerPath 'Fake-Docker' }
catch { $problem=$_.Exception.Message }
[pscustomobject]@{error=$problem;calls=@($script:calls.ToArray())} | ConvertTo-Json -Depth 8 -Compress
'''


@pytest.mark.parametrize('shell', SHELLS or ['unavailable'])
@pytest.mark.parametrize('scenario', ['ready', 'old-stopped', 'old-running',
    'missing-volume', 'unpromoted-volume', 'recovery-true'])
def test_promoted_startup_fencing(tmp_path, shell, scenario):
    result = run_script(tmp_path, shell, f"$scenario='{scenario}'\n" + FAKE)
    calls = result['calls']
    starts = [a for a in calls if a[0] == 'compose' and 'up' in a]
    assert all('postgres' not in a for a in starts), 'old primary must never start'
    assert all('--no-deps' in a for a in starts)
    if scenario in {'ready', 'old-stopped'}:
        assert not result['error']
        assert any('catalog' in a and 'gateway' in a for a in starts)
        role_check = next(i for i, a in enumerate(calls) if 'exec' in a)
        app_start = next(i for i, a in enumerate(calls) if 'up' in a and 'catalog' in a)
        assert role_check < app_start
        if scenario == 'old-stopped':
            update = next(i for i, a in enumerate(calls) if a[0] == 'update')
            first_start = next(i for i, a in enumerate(calls) if 'up' in a)
            assert update < first_start
    else:
        assert result['error']
        assert not any('catalog' in a for a in starts)
        if scenario != 'recovery-true':
            assert not starts


@pytest.mark.parametrize('shell', SHELLS or ['unavailable'])
@pytest.mark.parametrize('file_host,process_host,expected', [
    ('standby', '', 'standby'), ("'standby'", 'standby', 'standby'),
    ('standby', 'postgres', 'ERROR'), ('other', '', 'ERROR'), ('', '', 'postgres')])
def test_db_host_selection(tmp_path, shell, file_host, process_host, expected):
    env_file = tmp_path / '.env'
    env_file.write_text(f'DB_HOST={file_host}\n', encoding='utf-8')
    path = str(env_file).replace("'", "''")
    result = run_script(tmp_path, shell,
        f"try {{ $value=Get-MusicHubDbHost -EnvFile '{path}' -EnvironmentHost '{process_host}' }} "
        "catch { $value='ERROR' }; @{value=$value} | ConvertTo-Json -Compress")
    assert result['value'] == expected
