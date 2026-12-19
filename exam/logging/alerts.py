"""Local security notifications generated from actual indexed ELK events."""
import json
import os
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.request import Request, urlopen

ROOT='/alerts'
os.makedirs(ROOT,exist_ok=True)
notifications=[]
counts=0
state={}


def query(body):
    request=Request('http://elasticsearch:9200/musichub-logs-v2-*/_search',
                    data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urlopen(request,timeout=5) as response:
        return json.load(response)


def collect():
    global counts
    rules=[('application_failure','alert',{'range':{'event_data.status':{'gte':500}}}),
           ('security_rejection','warning',{'terms':{'event_data.event.keyword':['auth_failed','security_block']}})]
    while True:
        try:
            counts=query({'size':0,'track_total_hits':True})['hits']['total']['value']
            for name,severity,condition in rules:
                result=query({'size':0,'track_total_hits':True,'query':{'bool':{'filter':[
                    {'range':{'@timestamp':{'gte':'now-2m'}}},condition]}}})
                hits=result['hits']['total']['value']
                active=hits>0
                if active and not state.get(name,False):
                    event={'event':'security_notification','rule':name,'severity':severity,'matches':hits,
                           'timestamp':datetime.now(timezone.utc).isoformat(),'source':'elasticsearch-query'}
                    notifications.append(event)
                    with open(ROOT+'/notifications.jsonl','a') as f: f.write(json.dumps(event)+'\n')
                    print(json.dumps(event),flush=True)
                state[name]=active
        except Exception as error:
            print(json.dumps({'event':'monitor_wait','reason':type(error).__name__}),flush=True)
        time.sleep(10)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type','text/plain' if self.path=='/metrics' else 'application/json')
        self.end_headers()
        if self.path=='/metrics':
            self.wfile.write(f'# TYPE musichub_log_documents gauge\nmusichub_log_documents {counts}\n'.encode())
        else:
            persisted=[]
            try:
                with open(ROOT+'/notifications.jsonl') as f: persisted=[json.loads(line) for line in f]
            except FileNotFoundError: pass
            self.wfile.write(json.dumps(persisted).encode())
    def log_message(self,*args): pass


threading.Thread(target=collect,daemon=True).start()
HTTPServer(('0.0.0.0',9300),Handler).serve_forever()
