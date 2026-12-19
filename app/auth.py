"""Opaque expiring sessions and database-backed user-role-permission mapping."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field
from prometheus_client import Counter
from .common import db, make_app

app = make_app('auth')
AUTH_FAILURES = Counter('musichub_auth_failures_total', 'Failed authentication attempts')


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 300000).hex()
    return 'pbkdf2_sha256$300000$' + salt + '$' + digest


def password_matches(password, encoded):
    try:
        algorithm, rounds, salt, digest = encoded.split('$')
        if algorithm != 'pbkdf2_sha256' or rounds != '300000':
            return False
        return hmac.compare_digest(password_hash(password, salt), encoded)
    except (ValueError, TypeError):
        return False


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


class NewUser(Login):
    password: str = Field(min_length=12, max_length=200)
    role: str = Field(pattern='^(viewer|editor|admin)$')


class Check(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    permission: str = Field(max_length=80)


def check_session(token, permission=None):
    digest = hashlib.sha256(token.encode()).hexdigest()
    with db() as con:
        row = con.execute('''SELECT u.id,u.username,u.role FROM identity.users u
            JOIN identity.sessions s ON s.user_id=u.id
            WHERE s.token_hash=%s AND s.expires_at>now() AND u.active''', (digest,)).fetchone()
        if not row:
            raise HTTPException(401, 'Invalid or expired session')
        if permission and not con.execute('''SELECT 1 FROM identity.role_permissions
            WHERE role=%s AND permission=%s''', (row['role'], permission)).fetchone():
            raise HTTPException(403, 'Permission denied')
    return row


def administrator(authorization):
    if not authorization.startswith('Bearer '):
        raise HTTPException(401, 'Login required')
    return check_session(authorization[7:], 'users:manage')


@app.post('/login')
def login(body: Login):
    with db() as con:
        row = con.execute('SELECT * FROM identity.users WHERE username=%s AND active',
                          (body.username,)).fetchone()
        # Keep a costly password operation even for unknown accounts.
        encoded = row['password_hash'] if row else password_hash('unknown-account')
        if not password_matches(body.password, encoded) or not row:
            AUTH_FAILURES.inc()
            print('{"event":"auth_failed","severity":"warning","service":"auth"}', flush=True)
            raise HTTPException(401, 'Invalid credentials')
        token = secrets.token_urlsafe(32)
        expires = datetime.now(timezone.utc) + timedelta(hours=1)
        con.execute('INSERT INTO identity.sessions(token_hash,user_id,expires_at) VALUES(%s,%s,%s)',
                    (hashlib.sha256(token.encode()).hexdigest(), row['id'], expires))
    return {'access_token': token, 'token_type': 'bearer', 'role': row['role'], 'expires_at': expires}


@app.post('/internal/check')
def internal(body: Check, x_service_token: str = Header(default='')):
    expected = os.getenv('SERVICE_TOKEN', '')
    if not expected or not hmac.compare_digest(expected, x_service_token):
        raise HTTPException(403, 'Service identity required')
    return check_session(body.token, body.permission)


@app.get('/me')
def me(authorization: str = Header(default='')):
    if not authorization.startswith('Bearer '):
        raise HTTPException(401, 'Login required')
    return check_session(authorization[7:])


@app.get('/users')
def users(authorization: str = Header(default='')):
    administrator(authorization)
    with db() as con:
        return con.execute('SELECT id,username,role,active FROM identity.users ORDER BY id').fetchall()


@app.post('/users', status_code=201)
def create_user(body: NewUser, authorization: str = Header(default='')):
    administrator(authorization)
    with db() as con:
        exists = con.execute('SELECT 1 FROM identity.users WHERE username=%s', (body.username,)).fetchone()
        if exists:
            raise HTTPException(409, 'Username already exists')
        return con.execute('''INSERT INTO identity.users(username,password_hash,role)
            VALUES(%s,%s,%s) RETURNING id,username,role''',
                           (body.username, password_hash(body.password), body.role)).fetchone()


@app.put('/users/{user_id}/role')
def set_role(user_id: int, role: str, authorization: str = Header(default='')):
    admin = administrator(authorization)
    if role not in ('viewer', 'editor', 'admin'):
        raise HTTPException(422, 'Unknown role')
    if user_id == admin['id']:
        raise HTTPException(409, 'Cannot change own administrator role')
    with db() as con:
        row = con.execute('UPDATE identity.users SET role=%s WHERE id=%s RETURNING id,username,role',
                          (role, user_id)).fetchone()
    if not row:
        raise HTTPException(404, 'User not found')
    return row


def bootstrap():
    with db() as con:
        for username, role in [('admin', 'admin'), ('editor', 'editor'), ('viewer', 'viewer')]:
            con.execute('''INSERT INTO identity.users(username,password_hash,role) VALUES(%s,%s,%s)
                ON CONFLICT(username) DO NOTHING''',
                        (username, password_hash(os.environ[username.upper() + '_PASSWORD']), role))


if __name__ == '__main__':
    bootstrap()
