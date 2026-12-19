"""Verified backup/restore and narrowly targeted failure simulations in musichub-exam only."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from exam import dc, EXAM, ROOT, env_values, failover

TABLES=['catalog.tracks','playlist.playlists','playlist.playlist_tracks','playlist.outbox',
        'statistics.processed_events','statistics.track_stats','identity.users','identity.sessions','identity.role_permissions']


def sql(service,statement,database='musichub'):
    return dc('exec','-T',service,'psql','-U','postgres','-d',database,'-At','-v','ON_ERROR_STOP=1','-c',statement,capture=True)


def save(name,value):
    path=EXAM/'evidence';path.mkdir(exist_ok=True)
    (path/(name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(value,ensure_ascii=False,indent=2))


def broker():
    before=json.loads(dc('exec','-T','rabbit1','rabbitmqctl','--timeout','10','list_queues','name','leader','members','online','--formatter=json',capture=True))
    queue=next(q for q in before if q['name']=='musichub.events')
    assert len(queue['members'])==3 and len(queue['online'])==3,queue
    leader=queue['leader'].split('@')[-1]
    assert leader in ('rabbit1','rabbit2','rabbit3'),leader
    cid=dc('ps','-q',leader,capture=True)
    assert re.fullmatch(r'[a-f0-9]{64}',cid),cid
    survivor=next(x for x in ('rabbit1','rabbit2','rabbit3') if x!=leader)
    started=time.perf_counter()
    try:
        subprocess.run(['docker','update','--restart=no',cid],check=True,capture_output=True)
        subprocess.run(['docker','kill','--signal=SIGKILL',cid],check=True,capture_output=True)
        after=None
        for _ in range(20):
            try:
                rows=json.loads(dc('exec','-T',survivor,'rabbitmqctl','--timeout','5','list_queues','name','leader','members','online','--formatter=json',capture=True))
                after=next(q for q in rows if q['name']=='musichub.events')
                if after['leader']!=queue['leader'] and len(after['online'])==2:break
            except (subprocess.CalledProcessError,ValueError):pass
            time.sleep(1)
        else:raise RuntimeError('No verified new leader with a majority')
        election=time.perf_counter()-started
        result=subprocess.run([sys.executable,ROOT/'scripts'/'exam_check.py','functional'],capture_output=True,text=True,encoding='utf-8')
        assert result.returncode==0,result.stdout+result.stderr
        (EXAM/'evidence'/'functional-broker-failure.txt').write_text(result.stdout,encoding='utf-8')
        save('broker-failover',{'scenario':'5.2 RabbitMQ leader failure','before':queue,'killed_service':leader,
            'container_status':subprocess.check_output(['docker','inspect',cid,'--format','{{.State.Status}}'],text=True).strip(),
            'after':after,'observed_election_seconds':round(election,3),'functional_with_failed_leader':True,
            'observed_end_to_end_seconds':round(time.perf_counter()-started,3)})
    finally:
        subprocess.run(['docker','start',cid],check=True,capture_output=True)
        subprocess.run(['docker','update','--restart=unless-stopped',cid],check=True,capture_output=True)


def backup():
    active=env_values()['EXAM_DB_HOST']
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    dest=EXAM/'runtime'/'backups'/('musichub-'+stamp+'.dump');dest.parent.mkdir(exist_ok=True)
    restored='restore_check_'+datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    writers=['gateway','auth','playlist','publisher','worker']
    dc('stop',*writers)
    try:
        command=['docker','compose','-p','musichub-exam','--env-file',str(EXAM/'.env'),'-f',str(EXAM/'compose.yaml')]
        with dest.open('xb') as f:
            subprocess.run(command+['exec','-T',active,'pg_dump','-U','postgres','-d','musichub','-Fc'],stdout=f,check=True)
        sql(active,'CREATE DATABASE '+restored+' TEMPLATE template0')
        with dest.open('rb') as f:
            subprocess.run(command+['exec','-T',active,'pg_restore','-U','postgres','-d',restored,'--exit-on-error'],stdin=f,check=True)
        checks=[]
        for table in TABLES:
            statement="SELECT count(*)||'|'||COALESCE(md5(string_agg(to_jsonb(t)::text,'' ORDER BY to_jsonb(t)::text)),md5('')) FROM "+table+' t'
            source=sql(active,statement);copy=sql(active,statement,restored)
            checks.append({'table':table,'source_count':int(source.split('|')[0]),'same_count_and_content':source==copy})
        assert all(x['same_count_and_content'] for x in checks),checks
        save('backup-restore',{'scenario':'5.3 backup and restore','dump_file':str(dest.relative_to(ROOT)),
            'dump_bytes':dest.stat().st_size,'restored_database':restored,'checks':checks,'all_equal':True,
            'note':'Writers stopped only to compare a stable source with restored content; pg_dump supports online backups.'})
    finally:dc('start',*reversed(writers))


def database():
    source=env_values()['EXAM_DB_HOST']
    target={'postgres':'standby','standby':'replacement'}[source]
    marker='Failover-marker-'+datetime.now(timezone.utc).strftime('%H%M%S')
    track_id=sql(source,"INSERT INTO catalog.tracks(title,artist,genre,duration_seconds) VALUES('"+marker+"','MusicHub','Ambient',60) RETURNING id").splitlines()[0]
    lsn=sql(source,'SELECT pg_current_wal_lsn()')
    assert re.fullmatch(r'[0-9A-F]+/[0-9A-F]+',lsn)
    for _ in range(30):
        if sql(target,"SELECT pg_last_wal_replay_lsn()>='"+lsn+"'::pg_lsn")=='t':break
        time.sleep(.5)
    else:raise RuntimeError('Standby has not replayed the marker')
    started=time.perf_counter()
    failover()
    assert sql(target,'SELECT pg_is_in_recovery()')=='f'
    survived=sql(target,'SELECT title FROM catalog.tracks WHERE id='+track_id)==marker
    assert survived
    result=subprocess.run([sys.executable,ROOT/'scripts'/'exam_check.py','functional'],capture_output=True,text=True,encoding='utf-8')
    assert result.returncode==0,result.stdout+result.stderr
    (EXAM/'evidence'/'functional-db-failure.txt').write_text(result.stdout,encoding='utf-8')
    save('database-failover',{'scenario':'5.1 PostgreSQL crash and promotion','old_primary':source,
        'old_primary_status':subprocess.check_output(['docker','inspect','musichub-exam-'+source+'-1','--format','{{.State.Status}}'],text=True).strip(),
        'active_host':target,'pg_is_in_recovery':False,'marker_id':int(track_id),'marker_survived':survived,
        'functional_after_promotion':True,'observed_recovery_and_checks_seconds':round(time.perf_counter()-started,3),
        'note':'Single observed exercise, not MTBF or a monthly SLO. Async replication cannot guarantee zero RPO for every crash.'})


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('scenario',choices=['broker','backup','database'])
    {'broker':broker,'backup':backup,'database':database}[parser.parse_args().scenario]()
