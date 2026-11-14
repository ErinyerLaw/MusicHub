"""Shared transport helpers, without shared business tables."""
import os
import time
from contextlib import contextmanager
from secrets import compare_digest

import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI, Header, HTTPException, Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

REQUESTS = Counter('musichub_http_requests_total', 'HTTP responses', ['service', 'method', 'route', 'status'])
LATENCY = Histogram('musichub_http_seconds', 'HTTP latency', ['service', 'route'])


@contextmanager
def db():
    # Each context commits on success and rolls back on exceptions.
    with psycopg.connect(host=os.getenv('DB_HOST', 'localhost'),
                          port=int(os.getenv('DB_PORT', '5432')),
                          dbname=os.getenv('DB_NAME', 'musichub'),
                          user=os.environ['DB_USER'], password=os.environ['DB_PASSWORD'],
                          connect_timeout=3, options='-c statement_timeout=5000',
                          row_factory=dict_row) as connection:
        yield connection


def require_admin(x_admin_token: str = Header(default='')):
    expected = os.getenv('ADMIN_TOKEN', '')
    if not expected or not compare_digest(x_admin_token.encode(), expected.encode()):
        raise HTTPException(401, 'Нужен корректный X-Admin-Token')


def make_app(service):
    prefix = 'catalog' if service == 'catalog' else 'playlists'
    app = FastAPI(title=f'MusicHub {service}', root_path=f'/api/{prefix}')

    @app.get('/hello')
    def hello():
        return {'message': 'Hello, MusicHub!', 'service': service}

    @app.middleware('http')
    async def metrics(request, call_next):
        start = time.monotonic()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get('route')
            name = getattr(route, 'path', 'unmatched')
            REQUESTS.labels(service, request.method, name, str(status)).inc()
            LATENCY.labels(service, name).observe(time.monotonic() - start)

    @app.get('/health')
    def health():
        try:
            with db() as con:
                con.execute('SELECT 1').fetchone()
            return {'status': 'ok', 'service': service}
        except psycopg.Error:
            raise HTTPException(503, 'БД недоступна')

    @app.get('/metrics')
    def export_metrics():
        return Response(generate_latest(), headers={'Content-Type': CONTENT_TYPE_LATEST})

    @app.exception_handler(psycopg.OperationalError)
    async def db_unavailable(request, exc):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=503, content={'detail': 'БД временно недоступна'})

    return app
