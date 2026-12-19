"""Reproducible live checks, with raw results saved separately from screenshots."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
EXAM=ROOT/'exam'


def main(mode):
    result_dir=EXAM/'evidence';result_dir.mkdir(exist_ok=True)
    if mode in ('functional','load'):
        script=(EXAM/'scenarios.py').read_bytes()
        cmd=['docker','run','--rm','-i','--memory=192m','--network','musichub-exam_61','--ip','172.28.61.90',
             '--env-file',str(EXAM/'.env'),'musichub-exam-app:local','python','-',mode]
        result=subprocess.run(cmd,input=script,capture_output=True,cwd=ROOT)
        output=result.stdout.decode('utf-8',errors='replace')+result.stderr.decode('utf-8',errors='replace')
        (result_dir/(mode+'.txt')).write_text(output,encoding='utf-8')
        print(output)
        if result.returncode:raise SystemExit(result.returncode)
    else:
        script=(EXAM/'waf_probe.py').read_bytes()
        outputs=[]
        for action,ip in [('allow',204),('acl',200),('sqli',202),('xss',203),('rate',201)]:
            cmd=['docker','run','--rm','-i','--memory=128m','--network','musichub-exam_65','--ip',f'172.28.65.{ip}',
                 '-v',str(EXAM/'runtime'/'tls'/'ca.crt')+':/ca.crt:ro','musichub-exam-app:local','python','-',action]
            result=subprocess.run(cmd,input=script,capture_output=True,cwd=ROOT)
            text=result.stdout.decode('utf-8',errors='replace')+result.stderr.decode('utf-8',errors='replace')
            outputs.append(text);print(text)
            if result.returncode:
                (result_dir/'waf.txt').write_text('\n'.join(outputs),encoding='utf-8')
                raise SystemExit(result.returncode)
        (result_dir/'waf.txt').write_text('\n'.join(outputs),encoding='utf-8')
    (result_dir/(mode+'-verified.json')).write_text(json.dumps({'mode':mode,'verified_at':datetime.now(timezone.utc).isoformat(),'exit_code':0},indent=2),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['functional','load','waf']);main(parser.parse_args().mode)
