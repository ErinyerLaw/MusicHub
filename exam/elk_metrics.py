"""Read-only Prometheus adapter for the built-in ELK and Filebeat statistics APIs."""
import json
import time
from urllib.request import urlopen
from prometheus_client import Gauge,start_http_server

UP=Gauge('musichub_observability_component_up','Statistics API availability',['component'])
HEAP=Gauge('musichub_observability_heap_bytes','Reported JVM heap bytes',['component'])
EVENTS=Gauge('musichub_observability_events_total','Reported events or documents',['component','direction'])
def get(url):
    with urlopen(url,timeout=4) as response:return json.load(response)
start_http_server(9400)
print(json.dumps({'event':'metrics_adapter_started','service':'elk-exporter','port':9400}),flush=True)
while True:
    for component in ['elasticsearch','logstash','kibana','filebeat']:
        try:
            if component=='elasticsearch':
                stats=get('http://elasticsearch:9200/_nodes/stats/jvm,indices')
                HEAP.labels(component).set(sum(x['jvm']['mem']['heap_used_in_bytes'] for x in stats['nodes'].values()))
                EVENTS.labels(component,'documents').set(sum(x['indices']['docs']['count'] for x in stats['nodes'].values()))
            elif component=='logstash':
                stats=get('http://logstash:9600/_node/stats')
                HEAP.labels(component).set(stats['jvm']['mem']['heap_used_in_bytes'])
                for direction in ['in','out']:EVENTS.labels(component,direction).set(stats['events'][direction])
            elif component=='filebeat':
                stats=get('http://filebeat:5066/stats')
                EVENTS.labels(component,'published').set(stats['libbeat']['pipeline']['events']['published'])
            else:
                stats=get('http://kibana:5601/kibana/api/status')
                if stats['status']['overall']['level']!='available':raise ValueError('Kibana unavailable')
            UP.labels(component).set(1)
        except Exception:UP.labels(component).set(0)
    time.sleep(10)
