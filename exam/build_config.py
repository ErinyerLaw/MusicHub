"""Regenerate the separate final-defense deployment without touching original volumes."""
from pathlib import Path
import json
import yaml

HERE = Path(__file__).resolve().parent
def write(path, value):
    dest = HERE / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(value if isinstance(value, str) else yaml.safe_dump(value, sort_keys=False), encoding='utf-8')

def network(n, ip): return {n: {'ipv4_address': f'172.28.{n}.{ip}'}}
def nets(**values): return {n: {'ipv4_address': f'172.28.{n}.{ip}'} for n,ip in values.items()}
def mount(src, dst): return f'{src}:{dst}:ro'
health = {'test':['CMD','python','-c',"import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"], 'interval':'5s','timeout':'4s','retries':30}
baseenv = {'DB_HOST':'${EXAM_DB_HOST:-postgres}','DB_NAME':'musichub','JSON_LOGS':'1'}
security = {'RBAC_ENABLED':'1','AUTH_URL':'http://auth:8000','SERVICE_TOKEN':'${SERVICE_TOKEN}'}
services = {}
def app(name, module, role, password, networks, extra=None):
    services[name] = {'image':'musichub-exam-app:local','build':'..','pull_policy':'never','init':True,
        'command':['uvicorn',f'app.{module}:app','--host','0.0.0.0','--port','8000'],
        'environment':dict(baseenv,DB_USER=role,DB_PASSWORD='${'+password+'}',**(extra or {})),
        'networks':networks,'healthcheck':health,'restart':'unless-stopped','mem_limit':'256m',
        'read_only':True,'tmpfs':['/tmp'],'cap_drop':['ALL'],'security_opt':['no-new-privileges:true']}
app('auth','auth','auth_app','AUTH_PASSWORD',nets(**{'61':40,'62':60,'66':40}),
    {'SERVICE_TOKEN':'${SERVICE_TOKEN}','ADMIN_PASSWORD':'${ADMIN_PASSWORD}',
     'EDITOR_PASSWORD':'${EDITOR_PASSWORD}','VIEWER_PASSWORD':'${VIEWER_PASSWORD}'})
app('playlist','playlist','playlist_app','PLAYLIST_PASSWORD',nets(**{'61':30,'62':30,'66':30}),
    dict(security,CATALOG_URL='http://haproxy:8080'))
for name,role,password,ip in [('publisher','playlist_app','PLAYLIST_PASSWORD',40),('worker','worker_app','WORKER_PASSWORD',50)]:
    services[name]={'image':'musichub-exam-app:local','pull_policy':'never','init':True,
        'command':['python','-m','app.'+name], 'environment':dict(baseenv,DB_USER=role,
        DB_PASSWORD='${'+password+'}',RABBITMQ_USER='musichub',RABBITMQ_PASS='${RABBITMQ_PASS}',MQ_HOSTS='rabbit1,rabbit2,rabbit3',METRICS_PORT='8001'),
        'networks':nets(**{'62':ip,'64':ip,'66':ip+30}), 'restart':'unless-stopped','mem_limit':'160m'}
services['postgres']={'image':'postgres:17-alpine','environment':{
    'POSTGRES_DB':'musichub','POSTGRES_PASSWORD':'${POSTGRES_PASSWORD}',
    **{x:'${'+x+'}' for x in ['CATALOG_PASSWORD','PLAYLIST_PASSWORD','WORKER_PASSWORD','REPLICATION_PASSWORD','AUTH_PASSWORD','MONITOR_PASSWORD']}},
    'command':['postgres','-c','wal_level=replica','-c','max_wal_senders=8','-c','wal_keep_size=128MB',
               '-c','log_connections=on','-c','log_disconnections=on','-c','shared_buffers=64MB'],
    'volumes':['pgdata:/var/lib/postgresql/data',mount('../infrastructure/postgres/01-init.sh','/docker-entrypoint-initdb.d/01-init.sh'),
               mount('../infrastructure/postgres/schema.sql','/schema.sql'),mount('./postgres/02-security.sh','/docker-entrypoint-initdb.d/02-security.sh')],
    'networks':nets(**{'62':10}), 'healthcheck':{'test':['CMD-SHELL','pg_isready -U postgres -d musichub'],'interval':'3s','timeout':'3s','retries':40},
    'mem_limit':'256m','restart':'unless-stopped'}
services['standby']={'image':'postgres:17-alpine','user':'postgres','entrypoint':['sh','/standby.sh'],
    'environment':{'PGDATA':'/var/lib/postgresql/data','REPLICATION_PASSWORD':'${REPLICATION_PASSWORD}'},
    'volumes':['standby:/var/lib/postgresql/data',mount('../infrastructure/postgres/standby.sh','/standby.sh')],
    'networks':nets(**{'62':11}),'depends_on':{'postgres':{'condition':'service_healthy'}},
    'healthcheck':{'test':['CMD-SHELL','pg_isready -U postgres -d musichub'],'interval':'3s','timeout':'3s','retries':60},
    'mem_limit':'256m','restart':'unless-stopped'}
services['redis']={'image':'redis:7.4-alpine','environment':{'REDIS_PASSWORD':'${REDIS_PASSWORD}'},
    'command':['sh','-c','exec redis-server --requirepass "$$REDIS_PASSWORD" --maxmemory 64mb --maxmemory-policy allkeys-lru'],
    'networks':nets(**{'63':10}),'mem_limit':'128m','restart':'unless-stopped'}
for name,ip in [('replacement',12),('replica',13)]:
    services[name]={'image':'postgres:17-alpine','user':'postgres','entrypoint':['sh','/replica.sh'],
        'profiles':['recovery'],'environment':{'PGDATA':'/var/lib/postgresql/data','REPLICATION_PASSWORD':'${REPLICATION_PASSWORD}',
            'REPLICATION_SOURCE':'${EXAM_DB_HOST:-postgres}'},
        'volumes':[name+':/var/lib/postgresql/data',mount('./postgres/replica.sh','/replica.sh')],
        'networks':nets(**{'62':ip}),'mem_limit':'256m','restart':'unless-stopped',
        'healthcheck':{'test':['CMD-SHELL','pg_isready -U postgres -d musichub'],'interval':'3s','timeout':'3s','retries':60}}
for i in range(1,4):
    services['rabbit'+str(i)]={'image':'rabbitmq:4.1-management-alpine','hostname':'rabbit'+str(i),
        'environment':{'RABBITMQ_DEFAULT_USER':'musichub','RABBITMQ_DEFAULT_PASS':'${RABBITMQ_PASS}',
            'RABBITMQ_ERLANG_COOKIE':'${RABBITMQ_ERLANG_COOKIE}','RABBITMQ_NODENAME':'rabbit@rabbit'+str(i),
            'RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS':'+S 2:2'},
        'volumes':[f'rabbit{i}:/var/lib/rabbitmq',mount('../infrastructure/rabbitmq/rabbitmq.conf','/etc/rabbitmq/rabbitmq.conf'),
                   mount('./rabbitmq/enabled_plugins','/etc/rabbitmq/enabled_plugins')],
        'networks':nets(**{'64':9+i,'66':10+i}),
        'healthcheck':{'test':['CMD','rabbitmq-diagnostics','-q','ping'],'interval':'5s','timeout':'5s','retries':50},
        'mem_limit':'320m','restart':'unless-stopped'}
services['frontend']={'image':'nginx:1.28-alpine','volumes':[mount('../services/frontend','/usr/share/nginx/html'),mount('./nginx/frontend.conf','/etc/nginx/conf.d/default.conf')],
    'networks':nets(**{'60':20}),'mem_limit':'64m','restart':'unless-stopped'}
services['gateway']={'image':'nginx:1.28-alpine','volumes':[mount('./nginx/gateway.conf','/etc/nginx/conf.d/default.conf')],
    'networks':nets(**{'60':10,'61':10,'66':10}),'mem_limit':'64m','restart':'unless-stopped'}
services['haproxy']={'image':'haproxy:3.0-alpine','volumes':[mount('./haproxy/haproxy.cfg','/usr/local/etc/haproxy/haproxy.cfg')],
    'networks':nets(**{'61':15,'66':15}),'mem_limit':'96m','restart':'unless-stopped'}
services['waf']={'image':'openresty/openresty:1.27.1.2-0-alpine',
    'ports':['127.0.0.1:8443:443','127.0.0.1:9443:9443'], 'environment':{'ACL_ALLOW':'${ACL_ALLOW:-127.0.0.1/32,172.28.65.0/24}','ACL_DENY':'${ACL_DENY:-192.0.2.0/24}','OPS_PASSWORD':'${GRAFANA_PASSWORD}'},
    'volumes':[mount('./waf/nginx.conf','/usr/local/openresty/nginx/conf/nginx.conf'),mount('./waf/security.lua','/etc/nginx/security.lua'),
               mount('./runtime/tls/server.crt','/etc/nginx/tls/server.crt'),mount('./runtime/tls/server.key','/etc/nginx/tls/server.key')],
    'networks':nets(**{'65':10,'61':5,'66':5}),'mem_limit':'96m','restart':'unless-stopped'}
services['k3s']={'image':'rancher/k3s:v1.32.3-k3s1','privileged':True,'hostname':'catalog-node','cgroup':'host',
    'command':['server','--disable=traefik,servicelb,metrics-server','--node-ip=172.28.61.50',
               '--advertise-address=172.28.61.50','--tls-san=k3s','--flannel-iface=eth0','--write-kubeconfig-mode=600','--disable-network-policy'],
    'tmpfs':['/run','/var/run'],'volumes':['k3s:/var/lib/rancher/k3s','kubelet:/var/lib/kubelet',
        './runtime/kube:/output','/sys/fs/cgroup:/sys/fs/cgroup:rw'],
    'environment':{'K3S_KUBECONFIG_OUTPUT':'/output/kubeconfig.yaml'},
    'networks':nets(**{'61':50,'62':70,'63':30,'66':50,'65':50}),
    'mem_limit':'1536m','restart':'unless-stopped'}
services['pod-logs']={'image':'rancher/k3s:v1.32.3-k3s1','entrypoint':['/bin/sh','-c',
    'until test -s /kube/kubeconfig.yaml; do sleep 2; done; sed "s/127.0.0.1/k3s/g" /kube/kubeconfig.yaml >/tmp/config; while true; do kubectl --kubeconfig=/tmp/config -n musichub logs -f -l app=catalog --prefix --max-log-requests=2 --since=2s; sleep 2; done'],
    'volumes':['./runtime/kube:/kube:ro'],'networks':nets(**{'61':60,'66':60}),'mem_limit':'128m','restart':'unless-stopped'}

observability={
 'prometheus':{'image':'prom/prometheus:v3.2.1','command':['--config.file=/etc/prometheus/prometheus.yml','--storage.tsdb.retention.time=3d','--web.external-url=/prometheus/','--web.route-prefix=/'],
    'volumes':[mount('./monitoring/prometheus.yml','/etc/prometheus/prometheus.yml'),mount('./runtime/metrics','/run/metrics'),'prometheus:/prometheus'],'mem_limit':'256m'},
 'grafana':{'image':'grafana/grafana:11.6.0','environment':{'GF_SECURITY_ADMIN_PASSWORD':'${GRAFANA_PASSWORD}',
    'GF_SERVER_ROOT_URL':'https://localhost:9443/grafana/','GF_SERVER_SERVE_FROM_SUB_PATH':'true','GF_USERS_ALLOW_SIGN_UP':'false'},
    'volumes':[mount('./monitoring/grafana','/etc/grafana/provisioning'),'grafana:/var/lib/grafana'],'mem_limit':'256m'},
 'node-exporter':{'image':'prom/node-exporter:v1.9.0','pid':'host','command':['--path.rootfs=/host'],
    'volumes':['/:/host:ro'],'mem_limit':'64m'},
 'cadvisor':{'image':'gcr.io/cadvisor/cadvisor:v0.49.1','privileged':True,
    'volumes':['/:/rootfs:ro','/var/run:/var/run:ro','/sys:/sys:ro','/var/lib/docker:/var/lib/docker:ro'],'mem_limit':'160m'},
 'redis-exporter':{'image':'oliver006/redis_exporter:v1.69.0','environment':{'REDIS_ADDR':'redis://redis:6379','REDIS_PASSWORD':'${REDIS_PASSWORD}'},'mem_limit':'48m'},
}
for name,target in [('pg-exporter','postgres'),('standby-exporter','standby'),('replacement-exporter','replacement'),('replica-exporter','replica')]:
    observability[name]={'image':'prometheuscommunity/postgres-exporter:v0.17.1',
        'environment':{'DATA_SOURCE_NAME':f'postgresql://monitor:${{MONITOR_PASSWORD}}@{target}:5432/musichub?sslmode=disable'},'mem_limit':'64m'}
for name,target in [('nginx-exporter','gateway'),('frontend-exporter','frontend'),('waf-exporter','waf')]:
    observability[name]={'image':'nginx/nginx-prometheus-exporter:1.4.1','command':[f'--nginx.scrape-uri=http://{target}:9110/stub_status'],'mem_limit':'48m'}
observability['elk-exporter']={'image':'musichub-exam-app:local','pull_policy':'never','command':['python','/exporter.py'],
    'volumes':[mount('./elk_metrics.py','/exporter.py')],'mem_limit':'96m'}
for i,(name,config) in enumerate(observability.items(),100):
    config.update(profiles=['monitoring'],networks=nets(**{'66':i}),restart='unless-stopped')
    if name=='redis-exporter': config['networks'].update(nets(**{'63':40}))
    if name in ('pg-exporter','standby-exporter','replacement-exporter','replica-exporter'): config['networks'].update(nets(**{'62':80+i-105}))
    if name=='frontend-exporter': config['networks'].update(nets(**{'60':30}))
    services[name]=config

logs={
 'elasticsearch':{'image':'docker.elastic.co/elasticsearch/elasticsearch:8.17.3',
    'environment':{'discovery.type':'single-node','xpack.security.enabled':'false','ES_JAVA_OPTS':'-Xms256m -Xmx256m','cluster.routing.allocation.disk.threshold_enabled':'false'},
    'volumes':['elastic:/usr/share/elasticsearch/data'],'mem_limit':'1024m'},
 'logstash':{'image':'docker.elastic.co/logstash/logstash:8.17.3',
    'environment':{'LS_JAVA_OPTS':'-Xms256m -Xmx384m -XX:MaxDirectMemorySize=128m','XPACK_MONITORING_ENABLED':'false','PIPELINE_WORKERS':'2','PIPELINE_BATCH_SIZE':'50'},
    'volumes':[mount('./logging/logstash.conf','/usr/share/logstash/pipeline/logstash.conf')],'mem_limit':'768m'},
 'kibana':{'image':'docker.elastic.co/kibana/kibana:8.17.3',
    'environment':{'ELASTICSEARCH_HOSTS':'http://elasticsearch:9200','SERVER_BASEPATH':'/kibana','SERVER_REWRITEBASEPATH':'true',
        'XPACK_ENCRYPTEDSAVEDOBJECTS_ENCRYPTIONKEY':'${KIBANA_KEY}','NODE_OPTIONS':'--max-old-space-size=1024'},'mem_limit':'2048m'},
 'filebeat':{'image':'docker.elastic.co/beats/filebeat:8.17.3','user':'root','command':['filebeat','-e','--strict.perms=false'],
    'volumes':[mount('./logging/filebeat.yml','/usr/share/filebeat/filebeat.yml'),'/var/lib/docker/containers:/var/lib/docker/containers:ro','/var/run/docker.sock:/var/run/docker.sock:ro','filebeat_v2:/usr/share/filebeat/data'],
    'mem_limit':'160m'},
 'security-alerts':{'image':'musichub-exam-app:local','pull_policy':'never','command':['python','/rules.py'],
    'volumes':[mount('./logging/alerts.py','/rules.py'),'alerts:/alerts'],'mem_limit':'96m'},
}
for i,(name,config) in enumerate(logs.items(),150):
    config.update(profiles=['logging'],networks=nets(**{'66':i}),restart='unless-stopped')
    services[name]=config

for name,service in services.items():
    service['logging']={'driver':'json-file','options':{'max-size':'10m','max-file':'3'}}
    service['labels']={'musichub.component':name,'musichub.deployment':'exam'}
volumes={name:{} for name in ['pgdata','standby','replacement','replica','rabbit1','rabbit2','rabbit3','k3s','kubelet','prometheus','grafana','elastic','filebeat','filebeat_v2','alerts']}
write('compose.yaml',{'name':'musichub-exam','services':services,
    'networks':{str(n):{'internal':n!=65,'ipam':{'config':[{'subnet':f'172.28.{n}.0/24'}]}} for n in range(60,67)},'volumes':volumes})
write('rabbitmq/enabled_plugins','[rabbitmq_management,rabbitmq_prometheus].\n')

jobs=[]
def job(name,targets,**kw):jobs.append(dict(job_name=name,static_configs=[{'targets':targets}],**kw))
job('catalog',['k3s:32081','k3s:32082']);job('playlist',['playlist:8000']);job('auth',['auth:8000'])
job('publisher',['publisher:8001']);job('worker',['worker:8001'])
job('postgres',['pg-exporter:9187']);job('standby',['standby-exporter:9187']);job('redis',['redis-exporter:9121'])
job('replacement',['replacement-exporter:9187']);job('replica',['replica-exporter:9187'])
job('nginx',['nginx-exporter:9113','frontend-exporter:9113','waf-exporter:9113'])
job('haproxy',['haproxy:8404']);job('rabbitmq',['rabbit1:15692','rabbit2:15692','rabbit3:15692'])
job('linux',['node-exporter:9100']);job('containers',['cadvisor:8080']);job('prometheus',['localhost:9090'])
job('elasticsearch',['security-alerts:9300'])
job('elk',['elk-exporter:9400']);job('grafana',['grafana:3000'],metrics_path='/grafana/metrics')
job('kubernetes',['k3s:6443'],scheme='https',bearer_token_file='/run/metrics/token',tls_config={'ca_file':'/run/metrics/ca.crt','server_name':'k3s'})
write('monitoring/prometheus.yml',{'global':{'scrape_interval':'10s','evaluation_interval':'10s'},'scrape_configs':jobs})
write('monitoring/grafana/datasources/prometheus.yml',{'apiVersion':1,'datasources':[{'name':'Prometheus','type':'prometheus','uid':'prometheus','url':'http://prometheus:9090','access':'proxy','isDefault':True}]})
write('monitoring/grafana/dashboards/provider.yml',{'apiVersion':1,'providers':[{'name':'MusicHub','type':'file','options':{'path':'/etc/grafana/provisioning/dashboards'}}]})
panels=[]
for i,(title,expr) in enumerate([
    ('Scrape targets','up'),('HTTP requests per second','sum by(service) (rate(musichub_http_requests_total[1m]))'),
    ('HTTP failures','sum by(service) (rate(musichub_http_requests_total{status=~"5.."}[1m]))'),
    ('HTTP p95 seconds','histogram_quantile(0.95,sum by(le,service)(rate(musichub_http_seconds_bucket[1m])))'),
    ('HAProxy backend status','haproxy_server_status{state="UP"}'),('PostgreSQL','pg_up'),('Redis','redis_up'),
    ('Linux memory available','node_memory_MemAvailable_bytes'),('RabbitMQ queue messages','rabbitmq_queue_messages'),
    ('Container memory','container_memory_working_set_bytes'),('Nginx connections','nginx_connections_active'),
    ('Authentication failures','musichub_auth_failures_total'),('Elastic documents','musichub_log_documents'),
    ('Processed events','musichub_events_processed_total'),('Published events','musichub_events_published_total'),
    ('Event processing p95 seconds','histogram_quantile(0.95,sum by(le)(rate(musichub_event_lag_seconds_bucket[1m])))'),
]):
    panels.append({'id':i+1,'title':title,'type':'timeseries','gridPos':{'x':(i%2)*12,'y':(i//2)*7,'w':12,'h':7},
        'datasource':{'type':'prometheus','uid':'prometheus'},'targets':[{'expr':expr,'refId':'A'}]})
write('monitoring/grafana/dashboards/musichub.json',json.dumps({'title':'MusicHub operations','uid':'musichub','schemaVersion':40,'version':1,'refresh':'10s','time':{'from':'now-15m','to':'now'},'panels':panels},ensure_ascii=False))
overview=[]
for i,(title,expr,kind) in enumerate([
    ('Prometheus targets UP','sum(up)','stat'),('Catalog pods UP','count(up{job="catalog"} == 1)','stat'),
    ('Processed events','sum(musichub_events_processed_total)','stat'),
    ('HTTP requests per second','sum by(service) (rate(musichub_http_requests_total{route!="/metrics",route!="/health"}[1m]))','timeseries'),
    ('HTTP p95 seconds','histogram_quantile(0.95,sum by(le,service)(rate(musichub_http_seconds_bucket{route!="/metrics",route!="/health"}[1m])))','timeseries'),
    ('HAProxy backend status','haproxy_server_status{state="UP"}','timeseries'),
]):
    if i<3:pos={'x':i*8,'y':0,'w':8,'h':5}
    else:pos={'x':(i-3)*8,'y':5,'w':8,'h':11}
    overview.append({'id':i+1,'title':title,'type':kind,'gridPos':pos,'datasource':{'type':'prometheus','uid':'prometheus'},
                     'targets':[{'expr':expr,'refId':'A','legendFormat':'{{service}}{{server}}'}]})
write('monitoring/grafana/dashboards/overview.json',json.dumps({'title':'MusicHub overview','uid':'musichub-overview','schemaVersion':40,
    'version':1,'refresh':'10s','time':{'from':'now-15m','to':'now'},'panels':overview},ensure_ascii=False))
write('logging/filebeat.yml',{'filebeat.inputs':[{'type':'filestream','id':'docker-all','paths':['/var/lib/docker/containers/*/*.log'],
    'parsers':[{'container':{'stream':'all','format':'docker'}}], 'prospector.scanner.symlinks':True,'prospector.scanner.fingerprint.length':64}],
    'processors':[{'add_docker_metadata':{'host':'unix:///var/run/docker.sock'}}],
    'output.logstash':{'hosts':['logstash:5044']},'logging.level':'warning','http.enabled':True,'http.host':'0.0.0.0'})
write('logging/logstash.conf','''input { beats { port => 5044 } }
filter {
  if [container][name] !~ /^musichub-exam-/ { drop {} }
  if [container][name] =~ /pod-logs/ {
    dissect { mapping => { "message" => "[%{[pod][source]}] %{message}" } }
  }
  json { source => "message" target => "parsed" skip_on_invalid_json => true }
  ruby { code => '
    d = event.get("parsed")
    if d.is_a?(Hash) && d["event"].is_a?(String)
      clean = {}
      ["event", "service", "method", "route", "uri", "severity", "rule", "status", "client_ip"].each do |k|
        v = d[k]
        clean[k] = v if v.is_a?(String) || v.is_a?(Numeric)
      end
      event.set("event_data", clean)
    end
    event.remove("parsed")
  ' }
  mutate { add_field => { "deployment" => "musichub-exam" } }
}
output { elasticsearch { hosts => ["http://elasticsearch:9200"] index => "musichub-logs-v2-%{+YYYY.MM.dd}" } }
''')
print('Generated exam Compose and monitoring/logging configuration')
