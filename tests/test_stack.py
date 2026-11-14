"""Run against real Compose stack: RUN_STACK=1 python -m pytest tests/test_stack.py -v."""
import os
import time
from uuid import uuid4
import httpx
import pytest

pytestmark = pytest.mark.skipif(os.getenv('RUN_STACK') != '1', reason='requires running real Compose stack')
BASE = os.getenv('BASE_URL', 'http://127.0.0.1:8080')


def test_real_vertical_slice():
    token = os.environ['ADMIN_TOKEN']
    headers = {'X-Admin-Token': token}
    suffix = uuid4().hex[:10]
    body = {'title': 'Integration ' + suffix, 'artist': 'Test', 'genre': 'Test', 'duration_seconds': 90}
    with httpx.Client(base_url=BASE, timeout=10) as c:
        assert c.get('/').status_code == 200
        assert c.get('/api/catalog/health').status_code == 200
        assert c.get('/api/playlists/health').status_code == 200
        assert c.post('/api/catalog/tracks', json=body).status_code == 401
        created = c.post('/api/catalog/tracks', json=body, headers=headers)
        assert created.status_code == 201, created.text
        tid = created.json()['id']
        assert c.get(f'/api/catalog/tracks/{tid}').json()['title'] == body['title']
        q = {'q': suffix}
        first = c.get('/api/catalog/tracks', params=q)
        second = c.get('/api/catalog/tracks', params=q)
        assert first.headers['x-cache'] == 'MISS'
        assert second.headers['x-cache'] == 'HIT'
        updated = dict(body, title='Updated ' + suffix)
        assert c.put(f'/api/catalog/tracks/{tid}', json=updated, headers=headers).status_code == 200
        assert c.get('/api/catalog/tracks', params=q).json()[0]['title'] == updated['title']
        p = c.post('/api/playlists/playlists', json={'name': 'Integration ' + suffix})
        assert p.status_code == 201
        pid = p.json()['id']
        path = f'/api/playlists/playlists/{pid}/tracks/{tid}'
        assert c.post(path).status_code == 201
        assert c.post(path).status_code == 409
        assert c.get(f'/api/playlists/playlists/{pid}/tracks').json()[0]['track_id'] == tid
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            rows = c.get('/api/catalog/statistics').json()
            if any(r['id'] == tid and r['additions'] == 1 for r in rows): break
            time.sleep(.5)
        else: pytest.fail('real publisher/worker did not update statistics in 30s')
        assert c.delete(path).status_code == 204
        assert c.delete(f'/api/catalog/tracks/{tid}', headers=headers).status_code == 204
        assert c.get(f'/api/catalog/tracks/{tid}').status_code == 404
        assert c.get('/api/catalog/tracks', params=q).json() == []
