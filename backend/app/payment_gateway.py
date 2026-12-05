"""AlphaPay checkout adapter and explicit merchant gateway selection.
No callback body can grant access. Only server-read checkout and transaction data can.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Literal
from urllib.parse import quote, urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict
from . import config, saspay
from .db import connect, transaction
from .security import require_admin

router = APIRouter()
log = logging.getLogger(__name__)
STATE = 'payment_gateway_v1'
BASE = 'https://api.alphapay.me/api/v1'
WAKE = None


def alpha_ready():
    return (os.getenv('ALPHAPAY_SECRET_KEY', '').startswith('sk_live_')
            and len(os.getenv('ALPHAPAY_WEBHOOK_SECRET', '')) >= 32
            and config.settings.public_base_url.startswith('https://')
            and 'example.com' not in config.settings.public_base_url)


def current(cx=None):
    if cx is None:
        cx = connect()
        try:
            return current(cx)
        finally:
            cx.close()
    row = cx.execute('SELECT value FROM admin_state WHERE key=?', (STATE,)).fetchone()
    return row['value'] if row and row['value'] in ('saspay', 'alphapay', 'disabled') else ('disabled' if row else 'saspay')


def require_enabled(cx=None):
    provider = current(cx)
    if provider == 'disabled':
        raise HTTPException(503, 'Les paiements sont temporairement suspendus.')
    if provider == 'alphapay' and not alpha_ready():
        raise HTTPException(503, 'AlphaPay non configuré.')
    return provider


def reserve(cx, reference, provider):
    cx.execute('UPDATE payments SET payment_provider=? WHERE reference=?', (provider, reference))


def is_alpha(payment):
    return payment['payment_provider'] == 'alphapay'


def by_reference(reference):
    cx = connect()
    try:
        return cx.execute('SELECT * FROM payments WHERE reference=?', (reference,)).fetchone()
    finally:
        cx.close()


class GatewayUpdate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    provider: Literal['saspay', 'alphapay', 'disabled']


@router.get('/v1/admin/payment-gateway', dependencies=[Depends(require_admin)])
def get_gateway(response: Response):
    response.headers['Cache-Control'] = 'no-store'
    return {'provider': current(), 'alphapay_ready': alpha_ready()}


@router.put('/v1/admin/payment-gateway', dependencies=[Depends(require_admin)])
def put_gateway(body: GatewayUpdate, response: Response):
    if body.provider == 'alphapay' and not alpha_ready():
        raise HTTPException(409, 'AlphaPay non configuré.')
    if body.provider == 'saspay' and not config.settings.payment_ready:
        raise HTTPException(409, 'Saspay non configuré.')
    with transaction() as cx:
        cx.execute('INSERT INTO admin_state(key,value,updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at',
                   (STATE, body.provider, int(time.time())))
    return get_gateway(response)


async def api(method, path, payload=None):
    if not alpha_ready():
        raise saspay.SasPayError('AlphaPay non configuré.')
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
            result = await client.request(method, BASE + path, json=payload,
                headers={'Authorization': 'Bearer ' + os.environ['ALPHAPAY_SECRET_KEY']})
        if not 200 <= result.status_code < 300:
            raise saspay.SasPayError(f'AlphaPay HTTP {result.status_code}')
        data = result.json()
        if not isinstance(data, dict) or data.get('success') is False:
            raise ValueError('invalid response')
        if 'data' in data:
            data = data['data']
        if not isinstance(data, dict):
            raise ValueError('invalid data')
        return data
    except (httpx.HTTPError, ValueError) as exc:
        raise saspay.SasPayError('Réponse AlphaPay non confirmée.') from exc


def same_amount(value, amount):
    try:
        parsed = Decimal(str(value))
        return parsed.is_finite() and parsed == Decimal(amount)
    except (InvalidOperation, ValueError, TypeError):
        return False


async def create_payment(*, amount, currency, description, external_reference, customer_name=None, customer_email=None):
    if currency != 'XOF' or amount < 200:
        raise saspay.SasPayError('AlphaPay : montant minimum 200 FCFA.')
    data = await api('POST', '/checkout-sessions/', {
        'amount': f'{amount:.2f}', 'currency': currency, 'description': description,
        'country': 'BF', 'customer_name': customer_name or 'Client Barka Tunnel',
        'customer_email': customer_email or 'paiement@rhaffservice.shop',
        'return_url': config.settings.public_base_url + '/payment-return?reference=' + quote(external_reference, safe=''),
        'metadata': {'barka_reference': external_reference, 'source': 'barka_tunnel'},
        'expires_at': (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat(),
    })
    try:
        url = urlsplit(data['checkout_url'])
        if (url.scheme != 'https' or url.hostname not in ('pay.alphapay.me', 'checkout.alphapay.me') or url.port not in (None, 443) or url.username or url.password
                or not data['id'] or not same_amount(data.get('amount'), amount)
                or data.get('currency') != currency or data.get('metadata', {}).get('barka_reference') != external_reference):
            raise ValueError('invalid checkout')
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise saspay.SasPayError('Session AlphaPay incohérente.') from exc
    return data


async def get_payment(payment):
    if not payment or not is_alpha(payment) or not payment['provider_payment_id']:
        raise saspay.SasPayError('Session AlphaPay introuvable.')
    session_id = str(payment['provider_payment_id'])
    base = '/checkout-sessions/' + quote(session_id, safe='') + '/'
    data = await api('GET', base)
    if str(data.get('id')) != session_id or not same_amount(data.get('amount'), payment['amount']) or data.get('currency') != payment['currency']:
        raise saspay.SasPayError('Session AlphaPay incohérente.')
    metadata = data.get('metadata')
    if not isinstance(metadata, dict) or metadata.get('barka_reference') != payment['reference']:
        raise saspay.SasPayError('Référence AlphaPay incohérente.')
    state = str(data.get('status', '')).upper()
    if state == 'PAID':
        detail = await api('GET', base + 'status/')
        tid = detail.get('transaction_id')
        if (str(detail.get('id')) != session_id or detail.get('status') != 'PAID'
                or detail.get('transaction_status') != 'SUCCESS' or not tid):
            raise saspay.SasPayError('Transaction AlphaPay non confirmée.')
        tx = await api('GET', '/transactions/' + quote(str(tid), safe='') + '/')
        if (str(tx.get('id')) != str(tid) or tx.get('status') != 'SUCCESS'
                or tx.get('flow_direction') != 'INBOUND' or tx.get('transaction_type') != 'PAIEMENT'
                or not same_amount(tx.get('requested_amount'), payment['amount']) or tx.get('currency') != payment['currency']):
            raise saspay.SasPayError('Montant ou transaction AlphaPay incohérent.')
        # A confirmed AlphaPay transaction may belong to exactly one local order.
        try:
            with transaction() as cx:
                updated = cx.execute('''UPDATE payments SET alphapay_transaction_id=?
                    WHERE reference=? AND payment_provider='alphapay' AND provider_payment_id=?
                    AND (alphapay_transaction_id IS NULL OR alphapay_transaction_id=?)''',
                    (str(tid), payment['reference'], session_id, str(tid)))
                if updated.rowcount != 1:
                    raise saspay.SasPayError('Transaction AlphaPay déjà associée ou incohérente.')
        except sqlite3.IntegrityError as exc:
            raise saspay.SasPayError('Transaction AlphaPay déjà associée.') from exc
    return data


async def cancel_payment(payment):
    data = await get_payment(payment)
    if data.get('status') == 'PENDING':
        try:
            await api('POST', '/checkout-sessions/' + quote(str(payment['provider_payment_id']), safe='') + '/cancel/', {})
        except saspay.SasPayError:
            pass
    return await get_payment(payment)


def signature_valid(raw, signature, timestamp, secret, now=None):
    if not secret or not signature or not timestamp or not timestamp.isascii() or not timestamp.isdigit() or len(timestamp) > 12:
        return False
    if abs((int(time.time()) if now is None else now) - int(timestamp)) > 300:
        return False
    expected = hmac.new(secret.encode(), timestamp.encode() + b'.' + raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), signature.encode())


@router.get('/api/webhooks/alphapay')
@router.head('/api/webhooks/alphapay')
def webhook_probe():
    return {'ok': True, 'service': 'alphapay-webhook'}


@router.post('/api/webhooks/alphapay')
async def webhook(request: Request):
    raw_buffer = bytearray()
    async for chunk in request.stream():
        if len(raw_buffer) + len(chunk) > 65536:
            raise HTTPException(413, 'Notification trop volumineuse.')
        raw_buffer.extend(chunk)
    raw = bytes(raw_buffer)
    if not signature_valid(raw, request.headers.get('x-webhook-signature'), request.headers.get('x-webhook-timestamp'), os.getenv('ALPHAPAY_WEBHOOK_SECRET', '')):
        raise HTTPException(401, 'Signature AlphaPay invalide.')
    try:
        body = json.loads(raw)
        event = body['event']
        if not isinstance(body, dict) or not isinstance(event, str) or not isinstance(body.get('data', {}), dict):
            raise ValueError('invalid event')
        if request.headers.get('x-webhook-event') != event:
            raise ValueError('invalid header')
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(400, 'Notification AlphaPay invalide.') from exc
    from .services import register_webhook_event
    event_id = 'alphapay:sha256:' + hashlib.sha256(raw).hexdigest()
    fresh = register_webhook_event(event_id)
    if event.startswith('transaction.'):
        if WAKE is not None:
            WAKE.set()  # a signed event is only a signal; the worker reads the provider independently
    return {'ok': True, 'duplicate': not fresh}


async def reconcile_worker():
    """Independent polling also covers missed or duplicate webhooks; bounded batches."""
    global WAKE
    WAKE = asyncio.Event()
    cursor = ''
    while True:
        try:
            if alpha_ready():
                cx = connect()
                try:
                    rows = cx.execute("SELECT * FROM payments WHERE payment_provider='alphapay' AND status='pending' AND provider_payment_id IS NOT NULL AND reference>? ORDER BY reference LIMIT 20", (cursor,)).fetchall()
                finally:
                    cx.close()
                if not rows:
                    cursor = ''
                for payment in rows:
                    cursor = payment['reference']
                    try:
                        remote = await get_payment(payment)
                        from .services import mark_payment_paid, mark_payment_failed
                        if remote.get('status') == 'PAID':
                            mark_payment_paid(payment['reference'])
                        elif remote.get('status') in ('CANCELLED', 'EXPIRED'):
                            mark_payment_failed(payment['reference'])
                    except Exception:
                        log.warning('AlphaPay reconciliation not confirmed for %s', payment['reference'])
        except Exception:
            log.exception('AlphaPay reconciliation loop failed')
        try:
            await asyncio.wait_for(WAKE.wait(), timeout=30)
        except asyncio.TimeoutError:
            pass
        WAKE.clear()
