"""Run inside an ephemeral client on exam_61; output only non-secret evidence."""
import collections
from concurrent.futures import ThreadPoolExecutor
import json
import os
import statistics
import sys
import time
from uuid import uuid4
import httpx

base='http://172.28.61.10/api'
client=httpx.Client(timeout=12,trust_env=False)
records=[]


def record(name,**values):
    result={'scenario':name,**values};records.append(result);print(json.dumps(result,ensure_ascii=False),flush=True)


def call(path,method='GET',token=None,data=None,expected=200):
    response=client.request(method,base+path,headers={'Authorization':'Bearer '+token} if token else {},json=data)
    assert response.status_code==expected,(path,response.status_code,response.text[:300])
    return response


def login(name):
    return call('/auth/login','POST',data={'username':name,'password':os.environ[name.upper()+'_PASSWORD']}).json()['access_token']


def functional():
    for _ in range(40):
        try:
            if client.get(base+'/catalog/hello').status_code==200:break
        except httpx.HTTPError:pass
        time.sleep(.5)
    hello=call('/catalog/hello').json();record('2.1 hello',result=hello)
    for service in ['catalog','playlists','auth']:
        assert call('/'+service+'/health').json()['status']=='ok'
    admin=login('admin');viewer=login('viewer');editor=login('editor')
    anonymous=call('/catalog/tracks',expected=401)
    denied=call('/catalog/tracks','POST',viewer,{},403)
    denied_users=call('/auth/users',token=editor,expected=403)
    username='exam_'+uuid4().hex[:8]
    user_password='ExamPassword-'+uuid4().hex
    new=call('/auth/users','POST',admin,{'username':username,'password':user_password,'role':'viewer'},201).json()
    new_token=call('/auth/login','POST',data={'username':username,'password':user_password}).json()['access_token']
    before_role=call('/catalog/tracks','POST',new_token,{},403).status_code
    call('/auth/users/'+str(new['id'])+'/role?role=editor','PUT',admin)
    granted=call('/catalog/tracks','POST',new_token,{'title':'Role check','artist':'MusicHub','genre':'Jazz','duration_seconds':60},201).json()
    call('/catalog/tracks/'+str(granted['id']),'DELETE',new_token,expected=204)
    record('7.1 RBAC',anonymous=anonymous.status_code,viewer_read=call('/catalog/tracks',token=viewer).status_code,
           viewer_write=denied.status_code,editor_manage_users=denied_users.status_code,created_user={k:new[k] for k in ['id','username','role']},
           same_session_before_role_change=before_role,same_session_after_role_change=201)
    marker='Evidence-'+uuid4().hex[:10]
    track=call('/catalog/tracks','POST',editor,{'title':marker,'artist':'MusicHub','genre':'Electronic','duration_seconds':123},201).json()
    found=call('/catalog/tracks/'+str(track['id']),token=viewer).json()
    assert found['title']==marker
    updated=call('/catalog/tracks/'+str(track['id']),'PUT',editor,dict(track,title=marker+' updated')).json()
    assert updated['title'].endswith('updated')
    first=call('/catalog/tracks?q='+marker,token=viewer)
    second=call('/catalog/tracks?q='+marker,token=viewer)
    assert first.headers.get('x-cache')=='MISS'
    assert second.headers.get('x-cache')=='HIT'
    record('3.3 Redis read write',first=first.headers['x-cache'],second=second.headers['x-cache'],ttl_seconds=30)
    playlist=call('/playlists/playlists','POST',editor,{'name':marker},201).json()
    call(f"/playlists/playlists/{playlist['id']}/tracks/{track['id']}",'POST',editor,expected=201)
    for _ in range(40):
        data=call('/catalog/statistics',token=viewer).json()
        stat=next((x for x in data if x['id']==track['id']),None)
        if stat and stat['additions']==1:break
        time.sleep(.5)
    else: raise AssertionError('event was not consumed')
    record('3.4 RabbitMQ publish consume',track_id=track['id'],playlist_id=playlist['id'],statistics=stat)
    call(f"/playlists/playlists/{playlist['id']}/tracks/{track['id']}",'DELETE',editor,expected=204)
    call('/catalog/tracks/'+str(track['id']),'DELETE',editor,expected=204)
    call('/catalog/tracks/'+str(track['id']),token=viewer,expected=404)
    record('3.1 PostgreSQL CRUD',insert=201,select=200,update=200,delete=204,select_after_delete=404)
    record('functional_result',passed=True)


def load():
    target='http://172.28.61.15:8080/hello'
    def request(_):
        started=time.perf_counter()
        try:
            r=client.get(target)
            return r.status_code,r.headers.get('x-backend','unknown'),(time.perf_counter()-started)*1000
        except httpx.HTTPError:return 0,'error',(time.perf_counter()-started)*1000
    start=time.perf_counter()
    with ThreadPoolExecutor(max_workers=8) as pool:results=list(pool.map(request,range(200)))
    duration=time.perf_counter()-start
    latencies=sorted(x[2] for x in results if x[0]==200)
    backends=dict(collections.Counter(x[1] for x in results if x[0]==200))
    report={'requests':len(results),'concurrency':8,'successes':len(latencies),
            'errors':sum(x[0]!=200 for x in results),'duration_seconds':round(duration,3),
            'requests_per_second':round(len(results)/duration,2),'p95_ms':round(latencies[int(.95*(len(latencies)-1))],2) if latencies else None,
            'backends':backends,'scope':'Internal HAProxy /hello, without external WAF quota. Not a monthly SLO.'}
    record('6.3 load',**report)
    assert report['successes']==200 and len(backends)==2,report


if __name__=='__main__':
    functional() if len(sys.argv)<2 or sys.argv[1]=='functional' else load()
