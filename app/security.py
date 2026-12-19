"""Application RBAC. Disabled in the original deployment, required by exam mode."""
import os
import hmac
import httpx
from fastapi import HTTPException


def authorize(request, service):
    if os.getenv('RBAC_ENABLED', '0') != '1':
        return None
    path = request.url.path
    if path in ('/hello', '/health', '/metrics', '/openapi.json', '/docs', '/docs/oauth2-redirect'):
        return None
    if service == 'auth':
        return None  # Auth endpoints enforce their own permission boundaries.
    supplied = request.headers.get('x-service-token', '')
    expected = os.getenv('SERVICE_TOKEN', '')
    if service == 'catalog' and request.method == 'GET' and path.startswith('/tracks/'):
        if expected and hmac.compare_digest(supplied, expected):
            return {'username': 'playlist-service', 'role': 'service'}
    permission = ('statistics:read' if path == '/statistics' else
                  ('catalog:' if service == 'catalog' else 'playlist:') +
                  ('read' if request.method in ('GET', 'HEAD') else 'write'))
    bearer = request.headers.get('authorization', '')
    if not bearer.startswith('Bearer '):
        raise HTTPException(401, 'Login required')
    try:
        result = httpx.post(os.environ['AUTH_URL'] + '/internal/check',
                            json={'token': bearer[7:], 'permission': permission},
                            headers={'X-Service-Token': expected}, timeout=3)
    except httpx.HTTPError:
        raise HTTPException(503, 'Authorization service unavailable')
    if result.status_code != 200:
        raise HTTPException(result.status_code if result.status_code in (401, 403) else 503,
                            'Permission denied' if result.status_code == 403 else 'Invalid session')
    return result.json()
