"""Binary-safe backup and restore verification using Docker CLI (Windows/Linux)."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import json
import os

root = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('action', choices=['backup', 'verify'])
p.add_argument('file', nargs='?')
p.add_argument('--service', default='postgres', choices=['postgres', 'standby'])
p.add_argument('--ha', action='store_true')
a = p.parse_args()
compose = ['docker', 'compose', '-f', 'compose.yaml']
if a.ha: compose += ['-f', 'compose.ha.yaml']

def run(*args, capture=False):
    return subprocess.run(compose + list(args), cwd=root, check=True,
        capture_output=capture, text=capture).stdout

def sql(database, statement):
    return run('exec','-T',a.service,'psql','-U','postgres','-d',database,'-At','-v','ON_ERROR_STOP=1','-c',statement,capture=True).strip()

if a.action == 'backup':
    target = Path(a.file) if a.file else root/'backups'/('musichub-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.dump')
    target = target.resolve()
    if target.exists(): raise SystemExit('Refusing to overwrite existing backup')
    target.parent.mkdir(parents=True, exist_ok=True)
    run('exec','-T',a.service,'pg_dump','-U','postgres','-d','musichub','-Fc','-f','/tmp/musichub.dump')
    run('cp',a.service+':/tmp/musichub.dump',str(target))
    print(json.dumps({'backup':str(target),'bytes':target.stat().st_size}))
else:
    if not a.file: p.error('verify requires a backup path')
    target = Path(a.file).resolve(strict=True)
    database = 'restore_check_'+os.urandom(4).hex()
    run('cp',str(target),a.service+':/tmp/musichub-restore.dump')
    run('exec','-T',a.service,'createdb','-U','postgres',database)
    run('exec','-T',a.service,'pg_restore','-U','postgres','-d',database,'--exit-on-error','/tmp/musichub-restore.dump')
    tables=['catalog.tracks','playlist.playlists','playlist.playlist_tracks','playlist.outbox',
            'statistics.track_stats','statistics.processed_events']
    results={}
    # Stop writers before backup + verification for comparable snapshots.
    for table in tables:
        statement=f"SELECT count(*)::text || ':' || md5(COALESCE(string_agg(v,',' ORDER BY v),'')) FROM (SELECT row_to_json(t)::text v FROM {table} t) q"
        source, restored = sql('musichub',statement), sql(database,statement)
        results[table]={'source':source,'restored':restored,'equal':source==restored}
    report={'database':database,'tables':results,'passed':all(x['equal'] for x in results.values())}
    print(json.dumps(report,indent=2))
    # Retain database for inspection. Drop explicitly after reviewing evidence.
    if not report['passed']: raise SystemExit(1)
