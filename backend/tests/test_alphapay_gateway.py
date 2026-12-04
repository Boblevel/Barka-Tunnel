"""Isolated adapter tests: no money movement or actual network access."""
import asyncio
import hashlib
import hmac
import json
import sqlite3
import time
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import payment_gateway as gateway


@pytest.fixture
def local(monkeypatch, tmp_path):
    db = tmp_path / 'gateway-test.db'
    def connect():
        cx = sqlite3.connect(db)
        cx.row_factory = sqlite3.Row
        return cx
    @contextmanager
    def transaction():
        cx = connect()
        try:
            with cx:
                yield cx
        finally:
            cx.close()
    with transaction() as cx:
        cx.executescript('''CREATE TABLE admin_state(key TEXT PRIMARY KEY,value TEXT,updated_at INTEGER);
            CREATE TABLE payments(reference TEXT PRIMARY KEY,payment_provider TEXT,provider_payment_id TEXT,amount INTEGER,currency TEXT,alphapay_transaction_id TEXT UNIQUE);
            INSERT INTO payments VALUES('BT-TEST','alphapay','session-1',300,'XOF',NULL);''')
    monkeypatch.setattr(gateway, 'connect', connect)
    monkeypatch.setattr(gateway, 'transaction', transaction)
    monkeypatch.setattr(gateway.config, 'settings', SimpleNamespace(public_base_url='https://api.test.local',payment_ready=True))
    monkeypatch.setenv('ALPHAPAY_SECRET_KEY','sk_live_TEST_NOT_REAL')
    monkeypatch.setenv('ALPHAPAY_WEBHOOK_SECRET','test-secret-only'*3)
    from app import services
    seen=set()
    def register(event):
        fresh=event not in seen
        seen.add(event)
        return fresh
    monkeypatch.setattr(services,'register_webhook_event',register)
    app=FastAPI()
    app.include_router(gateway.router)
    app.dependency_overrides[gateway.require_admin]=lambda:None
    return TestClient(app)


def test_default_switch_disable_and_binding(local):
    assert local.get('/v1/admin/payment-gateway').json()['provider']=='saspay'
    assert local.put('/v1/admin/payment-gateway',json={'provider':'alphapay'}).status_code==200
    assert gateway.current()=='alphapay'
    assert local.put('/v1/admin/payment-gateway',json={'provider':'disabled'}).status_code==200
    with pytest.raises(Exception) as e:
        gateway.require_enabled()
    assert e.value.status_code==503
    assert gateway.is_alpha(gateway.by_reference('BT-TEST'))
    assert local.put('/v1/admin/payment-gateway',json={'provider':'saspay'}).status_code==200
    assert gateway.current()=='saspay'


def test_webhook_reject_invalid_and_replay(local):
    endpoint='/api/webhooks/alphapay'
    assert local.get(endpoint).status_code==200
    assert local.head(endpoint).status_code==200
    assert local.post(endpoint,json={}).status_code==401
    raw=json.dumps({'event':'webhook.test','data':{}}).encode()
    def headers(ts, body=raw):
        sig=hmac.new(('test-secret-only'*3).encode(),str(ts).encode()+b'.'+body,hashlib.sha256).hexdigest()
        return {'X-Webhook-Signature':sig,'X-Webhook-Timestamp':str(ts),'X-Webhook-Event':'webhook.test','Content-Type':'application/json'}
    now=int(time.time())
    assert local.post(endpoint,content=raw,headers=headers(now-301)).status_code==401
    assert local.post(endpoint,content=raw+b' ',headers=headers(now)).status_code==401
    assert local.post(endpoint,content=raw,headers=headers(now)).json()['duplicate'] is False
    assert local.post(endpoint,content=raw,headers=headers(now)).json()['duplicate'] is True


def test_confirm_amount_and_transaction(local,monkeypatch):
    payment=gateway.by_reference('BT-TEST')
    async def api(method,path,payload=None):
        assert method=='GET'
        if path.endswith('/status/'):
            return {'id':'session-1','status':'PAID','transaction_status':'SUCCESS','transaction_id':'tx1'}
        if path.startswith('/transactions/'):
            return {'id':'tx1','status':'SUCCESS','flow_direction':'INBOUND','transaction_type':'PAIEMENT','requested_amount':'300.00','currency':'XOF'}
        return {'id':'session-1','status':'PAID','amount':'300.00','currency':'XOF','metadata':{'barka_reference':'BT-TEST'}}
    monkeypatch.setattr(gateway,'api',api)
    assert asyncio.run(gateway.get_payment(payment))['status']=='PAID'
    assert asyncio.run(gateway.get_payment(payment))['status']=='PAID'
    assert gateway.by_reference('BT-TEST')['alphapay_transaction_id']=='tx1'
    async def wrong(method,path,payload=None):
        result=await api(method,path,payload)
        if path.startswith('/transactions/'):
            result['requested_amount']='1.00'
        return result
    monkeypatch.setattr(gateway,'api',wrong)
    with pytest.raises(gateway.saspay.SasPayError):
        asyncio.run(gateway.get_payment(payment))


def test_checkout_host_and_metadata(local,monkeypatch):
    async def fake(method,path,payload=None):
        assert method=='POST' and path=='/checkout-sessions/'
        assert payload['amount']=='300.00' and payload['country']=='BF'
        return {'id':'session-1','checkout_url':'https://pay.alphapay.me/checkout/demo','amount':'300.00','currency':'XOF','metadata':payload['metadata']}
    monkeypatch.setattr(gateway,'api',fake)
    args=dict(amount=300,currency='XOF',description='Test',external_reference='BT-TEST')
    assert asyncio.run(gateway.create_payment(**args))['id']=='session-1'
    async def wrong(method,path,payload=None):
        d=await fake(method,path,payload)
        d['checkout_url']='https://evil.invalid/'
        return d
    monkeypatch.setattr(gateway,'api',wrong)
    with pytest.raises(gateway.saspay.SasPayError):
        asyncio.run(gateway.create_payment(**args))


def test_unconfigured_alpha_cannot_activate(local,monkeypatch):
    monkeypatch.delenv('ALPHAPAY_SECRET_KEY')
    assert local.put('/v1/admin/payment-gateway',json={'provider':'alphapay'}).status_code==409
    assert gateway.current()=='saspay'
