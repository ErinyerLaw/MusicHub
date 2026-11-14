"""Isolated tests: dependencies are doubles, not running infrastructure."""
import json
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
import redis
from fastapi.testclient import TestClient
from app import catalog, playlist, worker, publisher, messaging


class QueryResult:
    def __init__(self, value): self.value = value
    def fetchone(self): return self.value
    def fetchall(self): return self.value


def connection(monkeypatch, module, values):
    con = Mock()
    con.execute.side_effect = [QueryResult(v) for v in values]
    state = []
    @contextmanager
    def fake_db():
        state.append('begin')
        try:
            yield con
        except Exception:
            state.append('rollback')
            raise
        else:
            state.append('commit')
    monkeypatch.setattr(module, 'db', fake_db)
    return con, state


def payload():
    return {'event_id': str(uuid4()), 'type': 'track_added', 'playlist_id': 1,
            'track_id': 3, 'occurred_at': '2026-11-11T12:00:00+00:00'}


def test_admin_and_validation(monkeypatch):
    monkeypatch.setenv('ADMIN_TOKEN', 'secret')
    c = TestClient(catalog.app)
    assert c.post('/tracks', json={}).status_code == 401
    assert c.post('/tracks', headers={'X-Admin-Token': 'secret'}, json={
        'title': '', 'artist': 'x', 'genre': 'x', 'duration_seconds': -1}).status_code == 422


def test_cache_hit_does_not_query_db(monkeypatch):
    cache = Mock()
    cache.get.side_effect = ['v1', '[{"id":1}]']
    monkeypatch.setattr(catalog, 'cache', cache)
    database = Mock(side_effect=AssertionError('cache hit must not use database'))
    monkeypatch.setattr(catalog, 'db', database)
    result = TestClient(catalog.app).get('/tracks')
    assert result.headers['x-cache'] == 'HIT'
    assert result.json() == [{'id': 1}]
    database.assert_not_called()


def test_cache_miss_writes_with_ttl_and_parameterized_search(monkeypatch):
    cache = Mock()
    cache.get.side_effect = ['v1', None]
    monkeypatch.setattr(catalog, 'cache', cache)
    con, state = connection(monkeypatch, catalog, [[{'id': 1}]])
    query = "' OR 1=1 --"
    r = TestClient(catalog.app).get('/tracks', params={'q': query})
    assert r.status_code == 200 and r.headers['x-cache'] == 'MISS'
    sql, params = con.execute.call_args.args
    assert query not in sql and params == (f'%{query}%',) * 3
    assert cache.set.call_args.kwargs['ex'] == 30


def test_redis_failure_falls_back(monkeypatch):
    cache = Mock()
    cache.get.side_effect = redis.ConnectionError('down')
    monkeypatch.setattr(catalog, 'cache', cache)
    connection(monkeypatch, catalog, [[{'id': 9}]])
    r = TestClient(catalog.app).get('/tracks')
    assert r.status_code == 200 and r.headers['x-cache'] == 'BYPASS'
    assert r.json() == [{'id': 9}]


def test_update_commits_before_invalidation(monkeypatch):
    monkeypatch.setenv('ADMIN_TOKEN', 'secret')
    con, state = connection(monkeypatch, catalog, [{'id': 1}])
    def invalidate(): assert state[-1] == 'commit'
    monkeypatch.setattr(catalog, 'invalidate', invalidate)
    r = TestClient(catalog.app).put('/tracks/1', headers={'X-Admin-Token': 'secret'},
        json={'title': 'new', 'artist': 'a', 'genre': 'g', 'duration_seconds': 12})
    assert r.status_code == 200
    assert con.execute.call_args.args[1][-1] == 1


def test_add_track_membership_and_outbox_same_transaction(monkeypatch):
    monkeypatch.setattr(playlist.httpx, 'get', lambda *a, **k: SimpleNamespace(
        status_code=200, raise_for_status=lambda: None, json=lambda: {'title': 'Track'}))
    con, state = connection(monkeypatch, playlist, [{'id': 1}, {'track_id': 3}, None])
    r = TestClient(playlist.app).post('/playlists/1/tracks/3')
    assert r.status_code == 201 and state == ['begin', 'commit']
    assert 'playlist.outbox' in con.execute.call_args.args[0]


def test_duplicate_membership_rolls_back_without_event(monkeypatch):
    monkeypatch.setattr(playlist.httpx, 'get', lambda *a, **k: SimpleNamespace(
        status_code=200, raise_for_status=lambda: None, json=lambda: {'title': 'Track'}))
    con, state = connection(monkeypatch, playlist, [{'id': 1}, None])
    assert TestClient(playlist.app).post('/playlists/1/tracks/3').status_code == 409
    assert state[-1] == 'rollback' and con.execute.call_count == 2


@pytest.mark.parametrize('data', [[], {}, {'event_id': 'bad'},
    dict(payload(), track_id=True), dict(payload(), type='unknown'),
    dict(payload(), occurred_at='2026-11-11'), dict(payload(), event_id=123),
    dict(payload(), event_id=None)])
def test_malformed_events_rejected(data):
    with pytest.raises((ValueError, TypeError, KeyError)):
        worker.validate_event(data)


def test_worker_duplicate_does_not_increment():
    con = Mock()
    con.execute.return_value = QueryResult(None)
    assert worker.apply_event(con, payload()) is False
    assert con.execute.call_count == 1


def test_worker_acks_only_after_commit(monkeypatch):
    con, state = connection(monkeypatch, worker, [{'event_id': 'x'}, None])
    channel = Mock()
    channel.basic_ack.side_effect = lambda **k: state.append('ack')
    worker.callback(channel, SimpleNamespace(delivery_tag=7), None, json.dumps(payload()).encode())
    assert state == ['begin', 'commit', 'ack']
    channel.basic_nack.assert_not_called()


def test_failed_db_does_not_ack(monkeypatch):
    con, state = connection(monkeypatch, worker, [])
    con.execute.side_effect = RuntimeError('database down')
    monkeypatch.setattr(worker.time, 'sleep', lambda n: None)
    channel = Mock()
    worker.callback(channel, SimpleNamespace(delivery_tag=8), None, json.dumps(payload()).encode())
    assert state[-1] == 'rollback'
    channel.basic_ack.assert_not_called()
    channel.basic_nack.assert_called_once_with(delivery_tag=8, requeue=True)


def test_poison_message_dead_letter(monkeypatch):
    channel = Mock()
    worker.callback(channel, SimpleNamespace(delivery_tag=9), None, b'{invalid')
    channel.basic_nack.assert_called_once_with(delivery_tag=9, requeue=False)


def test_publish_failure_keeps_outbox_pending(monkeypatch):
    data = payload()
    from datetime import datetime, timezone
    con, state = connection(monkeypatch, publisher, [dict(event_id=data['event_id'],payload=data,
        occurred_at=datetime.now(timezone.utc))])
    channel = Mock()
    channel.basic_publish.side_effect = RuntimeError('broker unavailable')
    with pytest.raises(RuntimeError): publisher.publish_one(channel)
    assert state[-1] == 'rollback' and con.execute.call_count == 1


def test_publish_uses_persistent_confirm_path(monkeypatch):
    data = payload()
    from datetime import datetime, timezone
    con, state = connection(monkeypatch, publisher, [dict(event_id=data['event_id'],payload=data,
        occurred_at=datetime.now(timezone.utc)), None])
    channel = Mock()
    assert publisher.publish_one(channel)
    args = channel.basic_publish.call_args.kwargs
    assert args['mandatory'] is True and args['properties'].delivery_mode == 2
    assert json.loads(args['body'])['event_id'] == data['event_id']
    assert state[-1] == 'commit'


def test_broker_dns_failure_tries_next_node(monkeypatch):
    import socket
    monkeypatch.setenv('RABBITMQ_USER', 'test')
    monkeypatch.setenv('RABBITMQ_PASS', 'test')
    monkeypatch.setenv('MQ_HOSTS', 'down,alive')
    good = Mock()
    connect = Mock(side_effect=[socket.gaierror('down node has no DNS record'), good])
    monkeypatch.setattr(messaging.pika, 'BlockingConnection', connect)
    con, channel = messaging.connect()
    assert con is good and channel is good.channel.return_value
    assert [call.args[0].host for call in connect.call_args_list] == ['down', 'alive']
