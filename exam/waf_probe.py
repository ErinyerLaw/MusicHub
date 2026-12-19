"""Actual TLS requests from a client with a controlled IP in the ingress subnet."""
import json
import ssl
import sys
from urllib.request import urlopen
from urllib.error import HTTPError

mode=sys.argv[1]
context=ssl.create_default_context(cafile='/ca.crt')
def request(path):
    try:
        with urlopen('https://waf'+path,context=context,timeout=10) as response:
            return response.status,response.read().decode()
    except HTTPError as error:return error.code,error.read().decode()

if mode=='rate':
    results=[request('/api/catalog/hello')[0] for _ in range(11)]
    print(json.dumps({'scenario':'8.1 sliding-window limit','statuses':results,'expected':'10 x 200, then 429'}))
    assert results==[200]*10+[429]
elif mode=='sqli':
    status,body=request('/api/catalog/tracks?q=%27%20OR%201%3D1--')
    print(json.dumps({'scenario':'8.2 SQL injection','status':status,'body':body}))
    assert status==403 and 'SQLI_SIGNATURE' in body
elif mode=='xss':
    status,body=request('/api/catalog/tracks?q=%3Cscript%3Ealert(1)%3C/script%3E')
    print(json.dumps({'scenario':'8.3 XSS','status':status,'body':body}))
    assert status==403 and 'XSS_SIGNATURE' in body
elif mode=='acl':
    status,body=request('/api/catalog/hello')
    print(json.dumps({'scenario':'7.2 IP ACL deny','status':status,'body':body}))
    assert status==403 and 'ACL_DENY' in body
else:
    status,body=request('/api/catalog/hello')
    print(json.dumps({'scenario':'7.3 trusted TLS and ACL allow','status':status,'body':body}))
    assert status==200
