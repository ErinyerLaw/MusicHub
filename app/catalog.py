import hashlib
import json
import os
from uuid import uuid4

import redis
from fastapi import Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from .common import db, make_app, require_admin

app = make_app('catalog')
cache = redis.Redis(host=os.getenv('REDIS_HOST', 'localhost'),
                    password=os.getenv('REDIS_PASSWORD'), decode_responses=True,
                    socket_connect_timeout=.3, socket_timeout=.3)
CACHE_TTL = 30


class Track(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    artist: str = Field(min_length=1, max_length=120)
    genre: str = Field(min_length=1, max_length=60)
    duration_seconds: int = Field(ge=1, le=36000)


def invalidate():
    try:
        cache.set('catalog:version', uuid4().hex)
    except redis.RedisError:
        pass  # Existing cache entries expire within CACHE_TTL.


@app.get('/tracks')
def tracks(response: Response, q: str = Query(default='', max_length=120)):
    key = None
    try:
        version = cache.get('catalog:version') or 'initial'
        key = f'catalog:{version}:{hashlib.sha256(q.encode()).hexdigest()}'
        value = cache.get(key)
        if value is not None:
            response.headers['X-Cache'] = 'HIT'
            return json.loads(value)
    except (redis.RedisError, json.JSONDecodeError):
        key = None
    with db() as con:
        result = con.execute('''SELECT * FROM catalog.tracks
            WHERE title ILIKE %s OR artist ILIKE %s OR genre ILIKE %s
            ORDER BY id LIMIT 200''', (f'%{q}%',) * 3).fetchall()
    response.headers['X-Cache'] = 'BYPASS'
    if key:
        try:
            cache.set(key, json.dumps(result), ex=CACHE_TTL)
            response.headers['X-Cache'] = 'MISS'
        except redis.RedisError:
            pass
    return result


@app.get('/tracks/{track_id}')
def track(track_id: int):
    with db() as con:
        row = con.execute('SELECT * FROM catalog.tracks WHERE id=%s', (track_id,)).fetchone()
    if not row:
        raise HTTPException(404, 'Трек не найден')
    return row


@app.post('/tracks', status_code=201, dependencies=[Depends(require_admin)])
def create_track(body: Track):
    with db() as con:
        row = con.execute('''INSERT INTO catalog.tracks(title,artist,genre,duration_seconds)
            VALUES (%s,%s,%s,%s) RETURNING *''', tuple(body.model_dump().values())).fetchone()
    invalidate()
    return row


@app.put('/tracks/{track_id}', dependencies=[Depends(require_admin)])
def update_track(track_id: int, body: Track):
    with db() as con:
        row = con.execute('''UPDATE catalog.tracks SET title=%s,artist=%s,genre=%s,duration_seconds=%s
            WHERE id=%s RETURNING *''', (*body.model_dump().values(), track_id)).fetchone()
    if not row:
        raise HTTPException(404, 'Трек не найден')
    invalidate()
    return row


@app.delete('/tracks/{track_id}', status_code=204, dependencies=[Depends(require_admin)])
def delete_track(track_id: int):
    with db() as con:
        row = con.execute('DELETE FROM catalog.tracks WHERE id=%s RETURNING id', (track_id,)).fetchone()
    if not row:
        raise HTTPException(404, 'Трек не найден')
    invalidate()
    return Response(status_code=204)


@app.get('/statistics')
def statistics():
    with db() as con:
        return con.execute('''SELECT t.id,t.title,t.artist,COALESCE(s.additions,0) AS additions
            FROM catalog.tracks t LEFT JOIN statistics.track_stats s ON s.track_id=t.id
            ORDER BY additions DESC,t.id LIMIT 200''').fetchall()
