"""Isolated final-defense deployment. No operation deletes an existing volume."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import base64

ROOT=Path(__file__).resolve().parents[1]
EXAM=ROOT/'exam'


def run(args, **kw):
    return subprocess.run([str(x) for x in args],check=True,cwd=ROOT,**kw)


def env_values():
    return dict(line.split('=',1) for line in (EXAM/'.env').read_text().splitlines() if '=' in line and not line.startswith('#'))


def dc(*args, capture=False, profiles=False):
    command=['docker','compose','--project-name','musichub-exam','--env-file',str(EXAM/'.env'),'-f',str(EXAM/'compose.yaml')]
    if profiles: command += ['--profile','monitoring','--profile','logging','--profile','recovery']
    result=run(command+list(args),capture_output=capture,text=capture,encoding='utf-8' if capture else None)
    return result.stdout.strip() if capture else result


def wait_http(service, port, path='/'):
    for _ in range(90):
        try:
            code="import urllib.request;urllib.request.urlopen('http://%s:%s%s',timeout=3)"%(service,port,path)
            dc('exec','-T','auth','python','-c',code,capture=True)
            return
        except subprocess.CalledProcessError:
            time.sleep(2)
    raise RuntimeError(f'{service} did not become ready')


def initialize():
    EXAM.mkdir(exist_ok=True)
    if not (EXAM/'.env').exists():
        keys=['POSTGRES_PASSWORD','CATALOG_PASSWORD','PLAYLIST_PASSWORD','WORKER_PASSWORD','REPLICATION_PASSWORD',
              'REDIS_PASSWORD','RABBITMQ_PASS','RABBITMQ_ERLANG_COOKIE','AUTH_PASSWORD','SERVICE_TOKEN',
              'ADMIN_PASSWORD','EDITOR_PASSWORD','VIEWER_PASSWORD','GRAFANA_PASSWORD','MONITOR_PASSWORD','KIBANA_KEY']
        values={key:secrets.token_hex(24) for key in keys}
        values.update(EXAM_DB_HOST='postgres',ACL_ALLOW='127.0.0.1/32,172.28.65.0/24,192.168.65.0/24',ACL_DENY='172.28.65.200/32,192.0.2.0/24')
        (EXAM/'.env').write_text('\n'.join(k+'='+v for k,v in values.items())+'\n',encoding='utf-8')
    (EXAM/'runtime'/'kube').mkdir(parents=True,exist_ok=True)
    (EXAM/'runtime'/'metrics').mkdir(parents=True,exist_ok=True)
    run([sys.executable,EXAM/'build_config.py'])
    run([sys.executable,EXAM/'build_firewall.py'])
    run([sys.executable,ROOT/'scripts'/'exam_tls.py','init'])
    dc('config','--quiet',profiles=True)
    print('Exam environment initialized. Credentials: exam/.env (do not publish).')


def pods_config():
    values=env_values()
    config={'apiVersion':'v1','kind':'Secret','metadata':{'name':'catalog-env','namespace':'musichub'},'type':'Opaque',
        'stringData':{'DB_HOST':'172.28.62.'+{'postgres':'10','standby':'11','replacement':'12'}[values['EXAM_DB_HOST']],
            'DB_NAME':'musichub','DB_USER':'catalog_app','DB_PASSWORD':values['CATALOG_PASSWORD'],
            'REDIS_HOST':'172.28.63.10','REDIS_PASSWORD':values['REDIS_PASSWORD'],'RBAC_ENABLED':'1',
            'AUTH_URL':'http://172.28.61.40:8000','SERVICE_TOKEN':values['SERVICE_TOKEN'],'JSON_LOGS':'1'}}
    template={'apiVersion':'apps/v1','kind':'StatefulSet','metadata':{'name':'catalog','namespace':'musichub'},
        'spec':{'serviceName':'catalog','replicas':2,'selector':{'matchLabels':{'app':'catalog'}},
            'template':{'metadata':{'labels':{'app':'catalog'}},'spec':{'containers':[{'name':'catalog','image':'docker.io/library/musichub-exam-app:local',
                'imagePullPolicy':'Never','ports':[{'containerPort':8000}],
                'envFrom':[{'secretRef':{'name':'catalog-env'}}],
                'readinessProbe':{'httpGet':{'path':'/health','port':8000},'initialDelaySeconds':2,'periodSeconds':3},
                'resources':{'requests':{'cpu':'50m','memory':'64Mi'},'limits':{'cpu':'500m','memory':'192Mi'}},
                'securityContext':{'allowPrivilegeEscalation':False,'runAsNonRoot':True,'runAsUser':1000,'capabilities':{'drop':['ALL']}}}]}}}}
    objects=[{'apiVersion':'v1','kind':'Namespace','metadata':{'name':'musichub'}},
        {'apiVersion':'v1','kind':'ServiceAccount','metadata':{'name':'prometheus','namespace':'musichub'}},
        {'apiVersion':'rbac.authorization.k8s.io/v1','kind':'ClusterRole','metadata':{'name':'musichub-metrics'},
         'rules':[{'nonResourceURLs':['/metrics'],'verbs':['get']}]},
        {'apiVersion':'rbac.authorization.k8s.io/v1','kind':'ClusterRoleBinding','metadata':{'name':'musichub-metrics'},
         'roleRef':{'apiGroup':'rbac.authorization.k8s.io','kind':'ClusterRole','name':'musichub-metrics'},
         'subjects':[{'kind':'ServiceAccount','name':'prometheus','namespace':'musichub'}]},config,template,
        {'apiVersion':'v1','kind':'Service','metadata':{'name':'catalog','namespace':'musichub'},
         'spec':{'clusterIP':'None','selector':{'app':'catalog'},'ports':[{'port':8000,'targetPort':8000}]}}]
    for i in range(2):
        objects.append({'apiVersion':'v1','kind':'Service','metadata':{'name':f'catalog-{i}','namespace':'musichub'},
            'spec':{'type':'NodePort','selector':{'statefulset.kubernetes.io/pod-name':f'catalog-{i}'},
                'ports':[{'port':8000,'targetPort':8000,'nodePort':32081+i}]}})
    return {'apiVersion':'v1','kind':'List','items':objects}


def deploy_pods(import_image=True):
    for _ in range(90):
        try:
            dc('exec','-T','k3s','kubectl','get','nodes',capture=True)
            break
        except subprocess.CalledProcessError: time.sleep(2)
    else: raise RuntimeError('Kubernetes API did not start')
    if import_image:
        image=EXAM/'runtime'/'app-image.tar'
        run(['docker','save','musichub-exam-app:local','-o',image])
        cid=dc('ps','-q','k3s',capture=True)
        run(['docker','cp',image,cid+':/tmp/app-image.tar'])
        dc('exec','-T','k3s','ctr','images','import','/tmp/app-image.tar')
        dc('exec','-T','k3s','rm','/tmp/app-image.tar')
        image.unlink()
    deployment=pods_config()
    image_id=run(['docker','image','inspect','musichub-exam-app:local','--format','{{.Id}}'],capture_output=True,text=True).stdout.strip()
    for obj in deployment['items']:
        if obj['kind']=='StatefulSet':
            obj['spec']['template']['metadata']['annotations']={'musichub/image-id':image_id}
    manifest=json.dumps(deployment).encode()
    command=['docker','compose','-p','musichub-exam','--env-file',str(EXAM/'.env'),'-f',str(EXAM/'compose.yaml'),
             'exec','-T','k3s','kubectl','apply','-f','-']
    run(command,input=manifest)
    token=dc('exec','-T','k3s','kubectl','-n','musichub','create','token','prometheus','--duration=720h',capture=True)
    metrics=EXAM/'runtime'/'metrics';metrics.mkdir(parents=True,exist_ok=True)
    (metrics/'token').write_text(token,encoding='utf-8')
    kube=__import__('yaml').safe_load((EXAM/'runtime'/'kube'/'kubeconfig.yaml').read_text())
    (metrics/'ca.crt').write_bytes(base64.b64decode(kube['clusters'][0]['cluster']['certificate-authority-data']))
    dc('exec','-T','k3s','kubectl','-n','musichub','rollout','status','statefulset/catalog','--timeout=180s')


def start():
    if not (EXAM/'.env').exists(): initialize()
    if env_values()['EXAM_DB_HOST']!='postgres':
        raise RuntimeError('Promoted standby configured. Use resume, not bootstrap; old Primary must remain stopped.')
    dc('config','--quiet',profiles=True)
    dc('build','auth')
    dc('up','-d','--wait','postgres','redis','rabbit1','rabbit2','rabbit3','standby')
    dc('exec','-T','rabbit1','rabbitmqctl','await_online_nodes','3')
    dc('up','-d','--wait','auth')
    dc('exec','-T','auth','python','-m','app.auth')
    dc('up','-d','k3s')
    deploy_pods()
    dc('up','-d','playlist','publisher','worker','frontend','gateway','haproxy','waf','pod-logs')
    print('MusicHub: https://localhost:8443. CA certificate: exam/runtime/tls/ca.crt')


def failover():
    source=env_values()['EXAM_DB_HOST']
    target={'postgres':'standby','standby':'replacement'}.get(source)
    if not target:raise RuntimeError('No initialized failover candidate; keep the active writer fenced from old primaries')
    # Validate that the intended standby is healthy before simulating a crash.
    recovery=dc('exec','-T',target,'psql','-U','postgres','-d','musichub','-Atc','SELECT pg_is_in_recovery()',capture=True)
    if recovery!='t': raise RuntimeError('Expected an unpromoted standby')
    cid=dc('ps','-q',source,capture=True)
    if len(cid.splitlines())!=1 or not cid: raise RuntimeError('Expected exactly one Primary container')
    run(['docker','update','--restart=no',cid])
    run(['docker','kill','--signal=SIGKILL',cid])
    dc('exec','-T',target,'psql','-U','postgres','-d','musichub','-c','SELECT pg_promote(true,30)')
    envpath=EXAM/'.env'
    envpath.write_text(envpath.read_text().replace('EXAM_DB_HOST='+source,'EXAM_DB_HOST='+target),encoding='utf-8')
    dc('up','-d','--no-deps','auth','playlist','publisher','worker')
    # Ordered StatefulSet rollout can wait on an old pod whose Primary just died.
    # Catalog is stateless: recreate both pods with the new Secret instead.
    dc('exec','-T','k3s','kubectl','-n','musichub','scale','statefulset/catalog','--replicas=0')
    dc('exec','-T','k3s','kubectl','-n','musichub','wait','--for=delete','pod','-l','app=catalog','--timeout=90s')
    deploy_pods(import_image=False)
    print(target+' promoted. Old Primary '+source+' remains fenced. Do not start it as writer.')


def resume():
    active=env_values()['EXAM_DB_HOST']
    if active!='postgres':
        for previous in ['postgres']+(['standby'] if active=='replacement' else []):
            old=dc('ps','--status','running','-q',previous,capture=True)
            if old: raise RuntimeError('Old Primary '+previous+' is running; inspect and fence it first')
        volume='musichub-exam_'+active
        run(['docker','volume','inspect',volume],capture_output=True)
        dc('up','-d','--wait','--no-deps',active,'redis','rabbit1','rabbit2','rabbit3','k3s')
        recovery=dc('exec','-T',active,'psql','-U','postgres','-d','musichub','-Atc','SELECT pg_is_in_recovery()',capture=True)
        if recovery!='f': raise RuntimeError('Standby has not been promoted')
        dc('up','-d','--no-deps','auth','playlist','publisher','worker','frontend','gateway','haproxy','waf','pod-logs')
        candidate={'standby':'replacement','replacement':'replica'}[active]
        found=subprocess.run(['docker','volume','inspect','musichub-exam_'+candidate],capture_output=True).returncode==0
        if found:dc('up','-d','--no-deps',candidate)
    else: start()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['init','start','resume','pods','status','stop','monitoring','logging','failover'])
    args=parser.parse_args()
    if args.action=='init':initialize()
    elif args.action=='start':start()
    elif args.action=='resume':resume()
    elif args.action=='pods':deploy_pods()
    elif args.action=='status':
        dc('ps','-a',profiles=True)
        dc('exec','-T','k3s','kubectl','-n','musichub','get','pods','-o','wide')
    elif args.action=='stop':dc('stop',profiles=True)
    elif args.action=='failover':failover()
    else:
        profile=args.action
        if profile=='logging':
            run(['docker','volume','create','musichub-exam_alerts'],capture_output=True)
            run(['docker','run','--rm','--user','0','-v','musichub-exam_alerts:/alerts',
                 'musichub-exam-app:local','python','-c',"import os;os.chown('/alerts',1000,1000)"])
        dc('up','-d',*[name for name,cfg in json.loads(json.dumps(__import__('yaml').safe_load((EXAM/'compose.yaml').read_text())))['services'].items() if profile in cfg.get('profiles',[])],profiles=True)


if __name__=='__main__':main()
