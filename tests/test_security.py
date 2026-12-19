"""Authorization failures must block handlers; RBAC is separate from SQL roles."""
from unittest.mock import Mock
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app import auth, catalog, security


def req(path='/tracks',method='GET',headers=None):
    return SimpleNamespace(url=SimpleNamespace(path=path),method=method,headers=headers or {})


def test_password_hash_is_salted_and_verified():
    first=auth.password_hash('LongPassword123')
    second=auth.password_hash('LongPassword123')
    assert first!=second
    assert auth.password_matches('LongPassword123',first)
    assert not auth.password_matches('wrong',first)
    assert not auth.password_matches('LongPassword123','malformed')


def test_rbac_rejects_missing_identity_before_database(monkeypatch):
    monkeypatch.setenv('RBAC_ENABLED','1')
    database=Mock(side_effect=AssertionError('unauthorized handler must not access database'))
    monkeypatch.setattr(catalog,'db',database)
    assert TestClient(catalog.app).get('/tracks').status_code==401
    database.assert_not_called()


def test_viewer_cannot_write_even_with_legacy_admin_token(monkeypatch):
    monkeypatch.setenv('RBAC_ENABLED','1');monkeypatch.setenv('AUTH_URL','http://auth');monkeypatch.setenv('SERVICE_TOKEN','internal')
    post=Mock(return_value=SimpleNamespace(status_code=403))
    monkeypatch.setattr(security.httpx,'post',post)
    database=Mock(side_effect=AssertionError('forbidden write reached database'))
    monkeypatch.setattr(catalog,'db',database)
    result=TestClient(catalog.app).post('/tracks',headers={'Authorization':'Bearer viewer-token','X-Admin-Token':'legacy'},json={})
    assert result.status_code==403
    assert post.call_args.kwargs['json']['permission']=='catalog:write'
    database.assert_not_called()


def test_service_token_has_narrow_scope(monkeypatch):
    monkeypatch.setenv('RBAC_ENABLED','1');monkeypatch.setenv('SERVICE_TOKEN','internal')
    assert security.authorize(req('/tracks/17',headers={'x-service-token':'internal'}),'catalog')['role']=='service'
    for path,method in [('/tracks','GET'),('/tracks/17','DELETE'),('/statistics','GET')]:
        with pytest.raises(HTTPException) as error:
            security.authorize(req(path,method,{'x-service-token':'internal'}),'catalog')
        assert error.value.status_code==401


def test_auth_outage_fails_closed(monkeypatch):
    monkeypatch.setenv('RBAC_ENABLED','1');monkeypatch.setenv('AUTH_URL','http://auth')
    monkeypatch.setattr(security.httpx,'post',Mock(side_effect=security.httpx.ConnectError('offline')))
    with pytest.raises(HTTPException) as error:
        security.authorize(req(headers={'authorization':'Bearer valid-token'}),'catalog')
    assert error.value.status_code==503
