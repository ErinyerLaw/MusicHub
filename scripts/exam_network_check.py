"""Prove firewall decisions with a live target and before/after packet counters."""
import json
import re
import subprocess
import time
from exam import dc, EXAM


def firewall(action):
    result=subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',str(EXAM.parent/'scripts'/'exam-firewall.ps1'),action],
                          capture_output=True,text=True,encoding='utf-8',errors='replace',check=True)
    return result.stdout


def request(path='/api/catalog/hello',body=None):
    script="""import urllib.request,urllib.error,json
r=urllib.request.Request('http://172.28.61.10%s',data=%s,headers={'Content-Type':'application/json'})
try:
 with urllib.request.urlopen(r,timeout=8) as v: print(v.status)
except urllib.error.HTTPError as e: print(e.code)
"""%(path,repr(json.dumps(body).encode()) if body is not None else 'None')
    cmd=['docker','run','--rm','-i','--network','musichub-exam_61','--ip','172.28.61.90','musichub-exam-app:local','python','-']
    return int(subprocess.check_output(cmd,input=script.encode()).decode().strip())


def counter(text):
    for line in text.splitlines():
        if line.count('172.28.61.0/24')==2 and 'REJECT' in line:
            fields=line.split()
            return int(fields[1]),line
    raise RuntimeError('Expected a deny rule with packet counters')


def main():
    evidence=EXAM/'evidence';evidence.mkdir(exist_ok=True)
    allowed=request();assert allowed==200,allowed
    # Gateway reaches a running Playlist; unauthorized is an HTTP response, not a closed port.
    listening=request('/api/playlists/playlists');assert listening==401,listening
    before=firewall('show');before_count,before_rule=counter(before)
    code="import socket,json; s=socket.socket();s.settimeout(3); r=s.connect_ex(('172.28.61.30',8000));print(json.dumps({'connect_errno':r}));assert r!=0"
    denied=dc('exec','-T','k3s','kubectl','-n','musichub','exec','catalog-0','--','python','-c',code,capture=True)
    after=firewall('show');after_count,after_rule=counter(after)
    assert after_count>before_count,(before_rule,after_rule)
    try:
        firewall('break')
        broken=request();assert broken in (502,503,504),broken
    finally:firewall('repair')
    repaired=request();assert repaired==200,repaired
    warning=request('/api/auth/login',{'username':'unknown-account','password':'deliberately-invalid'})
    assert warning==401
    report={'scenario':'4 firewall','allowed_request':allowed,'playlist_is_listening_http':listening,
        'prohibited_catalog_to_playlist':json.loads(denied),'deny_packets_before':before_count,
        'deny_packets_after':after_count,'matched_rule':after_rule,
        'legitimate_rule_disabled_http':broken,'after_repair_http':repaired,'warning_auth_failed_http':warning}
    (evidence/'network.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (evidence/'firewall-counters-before.txt').write_text(before,encoding='utf-8')
    (evidence/'firewall-counters-after.txt').write_text(after,encoding='utf-8')
    (evidence/'firewall-full.txt').write_text(firewall('dump'),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
