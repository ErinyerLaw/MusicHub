"""Read live monitoring APIs and create the Kibana view used for the defense."""
import json
import time
from urllib.request import Request,urlopen
from urllib.error import HTTPError

def get(url,data=None,method=None):
    request=Request(url,data=json.dumps(data).encode() if data is not None else None,
                    headers={'Content-Type':'application/json','kbn-xsrf':'musichub'},method=method)
    with urlopen(request,timeout=15) as response:return json.load(response)

targets=get('http://prometheus:9090/api/v1/targets')['data']['activeTargets']
print(json.dumps({'scenario':'9.1 Prometheus targets','count':len(targets),'all_up':all(t['health']=='up' for t in targets),
    'targets':[{'job':t['labels']['job'],'instance':t['labels']['instance'],'health':t['health'],'error':t.get('lastError','')} for t in targets]}))
for metric in ['musichub_http_requests_total','musichub_http_seconds_count','musichub_auth_failures_total',
               'musichub_events_processed_total','musichub_event_lag_seconds_count','musichub_events_published_total']:
    data=get('http://prometheus:9090/api/v1/query?query='+metric)['data']['result']
    print(json.dumps({'scenario':'9.2 application metric','metric':metric,'series':len(data)}))
logs=get('http://elasticsearch:9200/musichub-logs-v2-*/_search',{'size':0,'track_total_hits':True,
    'aggs':{'components':{'terms':{'field':'container.name.keyword','size':100}}}})
components=[{'name':x['key'],'documents':x['doc_count']} for x in logs['aggregations']['components']['buckets']]
print(json.dumps({'scenario':'10.2 ELK log sources','total':logs['hits']['total']['value'],'components':components}))
pods=get('http://elasticsearch:9200/musichub-logs-v2-*/_search',{'size':0,'query':{'term':{'event_data.service.keyword':'catalog'}},
    'aggs':{'pods':{'terms':{'field':'pod.source.keyword','size':10}}}})
pod_sources=pods['aggregations']['pods']['buckets']
print(json.dumps({'scenario':'10.2 Kubernetes log sources','pods':pod_sources}))
assert len(pod_sources)==2,'Both Catalog pods must contribute real application events'
view=get('http://kibana:5601/kibana/api/data_views/data_view',{'data_view':{'id':'musichub-logs',
    'title':'musichub-logs-v2-*','name':'MusicHub logs','timeFieldName':'@timestamp'},'override':True})
get('http://kibana:5601/kibana/api/data_views/default',{'data_view_id':'musichub-logs','force':True})
print(json.dumps({'scenario':'10.1 Kibana','view_id':view['data_view']['id'],'view_title':view['data_view']['title']}))
notifications=get('http://security-alerts:9300/notifications')
print(json.dumps({'scenario':'10.3 alert and warning','notifications':notifications}))
