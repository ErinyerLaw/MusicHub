"""Measure actual HTTP samples; never infer month-long SLO from a short run."""
import argparse
import csv
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
import httpx

p = argparse.ArgumentParser()
p.add_argument('--url', default='http://127.0.0.1:8080/api/catalog/tracks')
p.add_argument('--count', type=int, default=100)
p.add_argument('--interval', type=float, default=.2)
p.add_argument('--output', default='docs/evidence/probe.csv')
a = p.parse_args()
if a.count < 1 or a.interval < 0: p.error('count must be positive; interval nonnegative')
rows = []
with httpx.Client(timeout=5) as c:
    for i in range(a.count):
        started = time.monotonic()
        try:
            r = c.get(a.url)
            status = r.status_code
            ok = status == 200 and isinstance(r.json(), list)
        except (httpx.HTTPError, ValueError):
            status, ok = 0, False
        rows.append({'utc': datetime.now(timezone.utc).isoformat(), 'status': status,
                     'ok': int(ok), 'latency_ms': round((time.monotonic()-started)*1000, 3)})
        if i < a.count-1: time.sleep(max(0, a.interval - (time.monotonic()-started)))
target = Path(a.output)
target.parent.mkdir(parents=True, exist_ok=True)
with target.open('w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
latencies = sorted(r['latency_ms'] for r in rows if r['ok'])
print(json.dumps({'samples': len(rows), 'successes': len(latencies),
    'availability_sli': len(latencies)/len(rows),
    'successful_p95_ms': latencies[math.ceil(.95*len(latencies))-1] if latencies else None,
    'note': 'Observed window only; not a 30-day SLO result'}, indent=2))
