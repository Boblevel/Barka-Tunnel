"""Persistent, atomic throttling for credential guessing and paid-service creation."""
import hashlib
import hmac
import time
from urllib.parse import urlsplit
from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool
from .config import settings
from .db import transaction
from fastapi import Header
from anyio import CapacityLimiter, to_thread
from anyio.lowlevel import RunVar
from functools import partial
from .security import require_admin


def consume_limits(limits, now=None, *, activation_device=None):
    now = int(time.time()) if now is None else now
    retry = 0
    with transaction() as cx:
        cx.execute('CREATE TABLE IF NOT EXISTS security_rate_limits (key TEXT PRIMARY KEY, count INTEGER NOT NULL, expires INTEGER NOT NULL)')
        if activation_device is not None:
            from .moderation import app_blocked
            if app_blocked(cx, activation_device):
                raise HTTPException(403, 'Accès suspendu. Contact : barkatunnel@gmail.com')
        cx.execute('DELETE FROM security_rate_limits WHERE expires <= ?', (now,))
        for scope, identity, maximum, seconds in limits:
            key = hashlib.sha256((scope + ':' + identity).encode()).hexdigest()
            row = cx.execute('SELECT count,expires FROM security_rate_limits WHERE key=?', (key,)).fetchone()
            if row and row['count'] >= maximum:
                retry = max(retry, row['expires'] - now)
            else:
                cx.execute('INSERT INTO security_rate_limits(key,count,expires) VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=count+1', (key, now + seconds))
    if retry:
        raise HTTPException(429, 'Trop de tentatives. Réessayez plus tard.', headers={'Retry-After': str(retry)})


def origin_tuple(value):
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
            return None
        return parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == 'https' else 80)
    except ValueError:
        return None


# Bound panel work independently from file transfers and device traffic.
# RunVar keeps each event loop's waiters separate, including in tests.
_panel_readers = RunVar("panel_readers")
_panel_logins = RunVar("panel_logins")


async def _limited(slot, capacity, fn, *args, **kwargs):
    limiter = slot.get(None)
    if limiter is None:
        limiter = CapacityLimiter(capacity)
        slot.set(limiter)
    return await to_thread.run_sync(partial(fn, *args, **kwargs), limiter=limiter)


async def panel_read(fn, *args, **kwargs):
    return await _limited(_panel_readers, 4, fn, *args, **kwargs)


async def panel_login(fn, *args):
    return await _limited(_panel_logins, 2, fn, *args)


async def panel_admin(x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)


async def protect_request(request: Request):
    path = request.url.path
    if not path.startswith('/v1/'):
        return
    if request.method in ('POST', 'PUT', 'PATCH', 'DELETE') and 'origin' in request.headers:
        origin = origin_tuple(request.headers['origin'])
        if origin is None or origin != origin_tuple(settings.public_base_url):
            raise HTTPException(403, 'Origine de la requête refusée')
    ip = request.client.host if request.client else 'unknown'
    if path.startswith('/v1/admin/'):
        supplied = request.headers.get('x-admin-token', '')
        if not settings.admin_token or not hmac.compare_digest(supplied.encode(), settings.admin_token.encode()):
            await run_in_threadpool(consume_limits, [('admin', ip, 20, 300)])
        return
    rules = {
        '/v1/reseller/login': ('username', 10, 300, 60),
        '/v1/reseller-purchases/restore': ('username', 10, 300, 60),
        '/v1/activation/redeem': ('device_id', 20, 300, 120),
        '/v1/trial/start': ('device_id', 10, 300, 120),
        '/v1/payments/start': ('device_id', 10, 60, 120),
        '/v1/reseller-purchases/start': ('owner_key', 10, 60, 120),
    }
    if request.method != 'POST' or path not in rules:
        return
    field, maximum, seconds, ip_maximum = rules[path]
    dispatch = panel_login if path == '/v1/reseller/login' else run_in_threadpool
    await dispatch(consume_limits, [(path + ':ip', ip, ip_maximum, seconds)])
    raw = await request.body()
    if len(raw) > 16384:
        raise HTTPException(413, 'Requête trop volumineuse')
    try:
        body = await request.json()
    except ValueError:
        return
    # Keep SQLite waits off the async loop shared by all requests.
    await dispatch(_check_body, body, path, field, maximum, seconds)


def _check_body(body, path, field, maximum, seconds):
    # Keep the IP check before reading the body. Validate moderation and
    # charge the same device limit in a single transaction before redemption.
    if path == '/v1/activation/redeem' and isinstance(body, dict) and isinstance(body.get('device_id'), str):
        device = body['device_id']
        consume_limits([(path + ':identity', device, maximum, seconds)], activation_device=device.strip())
        return
    if isinstance(body, dict) and isinstance(body.get('device_id'), str):
        from .moderation import app_blocked
        with transaction() as cx:
            if app_blocked(cx, body['device_id'].strip()):
                raise HTTPException(403, 'Accès suspendu. Contact : barkatunnel@gmail.com')
    if isinstance(body, dict) and isinstance(body.get(field), str):
        identity = body[field].strip().casefold() if field == 'username' else body[field]
        consume_limits([(path + ':identity', identity, maximum, seconds)])
