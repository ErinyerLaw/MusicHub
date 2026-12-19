import os
from uuid import uuid4
import httpx
from fastapi import HTTPException, Response
from pydantic import BaseModel, Field
from psycopg.types.json import Jsonb
from .common import db, make_app

app = make_app('playlist')


class Playlist(BaseModel):
    name: str = Field(min_length=1, max_length=120)


def event(con, kind, playlist_id, track_id):
    event_id = str(uuid4())
    con.execute('''INSERT INTO playlist.outbox(event_id,payload)
        VALUES (%s,%s)''', (event_id, Jsonb({'event_id': event_id, 'type': kind,
                          'playlist_id': playlist_id, 'track_id': track_id})))


@app.get('/playlists')
def list_playlists():
    with db() as con:
        return con.execute('SELECT * FROM playlist.playlists ORDER BY id').fetchall()


@app.post('/playlists', status_code=201)
def create_playlist(body: Playlist):
    with db() as con:
        return con.execute('INSERT INTO playlist.playlists(name) VALUES (%s) RETURNING *',
                           (body.name,)).fetchone()


@app.get('/playlists/{playlist_id}/tracks')
def playlist_tracks(playlist_id: int):
    with db() as con:
        if not con.execute('SELECT id FROM playlist.playlists WHERE id=%s', (playlist_id,)).fetchone():
            raise HTTPException(404, 'Плейлист не найден')
        return con.execute('''SELECT track_id,title_snapshot FROM playlist.playlist_tracks
                              WHERE playlist_id=%s ORDER BY track_id''', (playlist_id,)).fetchall()


@app.post('/playlists/{playlist_id}/tracks/{track_id}', status_code=201)
def add_track(playlist_id: int, track_id: int):
    try:
        response = httpx.get(f"{os.getenv('CATALOG_URL', 'http://catalog:8000')}/tracks/{track_id}",
                             headers={'X-Service-Token': os.getenv('SERVICE_TOKEN', '')}, timeout=3)
        if response.status_code == 404:
            raise HTTPException(404, 'Трек не найден в каталоге')
        response.raise_for_status()
        title = response.json()['title']
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(503, 'Каталог временно недоступен')
    with db() as con:
        # Lock playlist to serialize concurrent membership changes and deletion.
        if not con.execute('SELECT id FROM playlist.playlists WHERE id=%s FOR UPDATE', (playlist_id,)).fetchone():
            raise HTTPException(404, 'Плейлист не найден')
        row = con.execute('''INSERT INTO playlist.playlist_tracks(playlist_id,track_id,title_snapshot)
            VALUES (%s,%s,%s) ON CONFLICT DO NOTHING RETURNING track_id''',
                          (playlist_id, track_id, title)).fetchone()
        if not row:
            raise HTTPException(409, 'Трек уже в плейлисте')
        event(con, 'track_added', playlist_id, track_id)
    return {'playlist_id': playlist_id, 'track_id': track_id, 'statistics': 'pending'}


@app.delete('/playlists/{playlist_id}/tracks/{track_id}', status_code=204)
def remove_track(playlist_id: int, track_id: int):
    with db() as con:
        con.execute('SELECT id FROM playlist.playlists WHERE id=%s FOR UPDATE', (playlist_id,)).fetchone()
        row = con.execute('''DELETE FROM playlist.playlist_tracks
            WHERE playlist_id=%s AND track_id=%s RETURNING track_id''', (playlist_id, track_id)).fetchone()
        if not row:
            raise HTTPException(404, 'Трека нет в плейлисте')
        event(con, 'track_removed', playlist_id, track_id)
    return Response(status_code=204)
