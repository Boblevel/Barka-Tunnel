"""Regression checks for the deployed adapter, without external payments."""
import asyncio
from dataclasses import replace
from fastapi.testclient import TestClient
import pytest
from test_saspay_resellers_updates import env
from test_alphapay_gateway import local
from app import payment_gateway as g


def test_transaction_cannot_credit_two_orders(local,monkeypatch):
    with g.transaction() as cx:
        cx.execute("INSERT INTO payments VALUES('BT-SECOND','alphapay','session-2',300,'XOF',NULL)")
    async def api(method,path,payload=None):
        if path.startswith('/transactions/'):
            return dict(id='tx-shared',status='SUCCESS',flow_direction='INBOUND',transaction_type='PAIEMENT',requested_amount='300',currency='XOF')
        sid=path.split('/')[2]
        if path.endswith('/status/'):
            return dict(id=sid,status='PAID',transaction_status='SUCCESS',transaction_id='tx-shared')
        return dict(id=sid,status='PAID',amount='300',currency='XOF',metadata={'barka_reference':'BT-TEST' if sid=='session-1' else 'BT-SECOND'})
    monkeypatch.setattr(g,'api',api)
    asyncio.run(g.get_payment(g.by_reference('BT-TEST')))
    with pytest.raises(g.saspay.SasPayError):
        asyncio.run(g.get_payment(g.by_reference('BT-SECOND')))
    assert g.by_reference('BT-SECOND')['alphapay_transaction_id'] is None


def test_missing_webhook_and_invalid_notification(local,monkeypatch):
    monkeypatch.delenv('ALPHAPAY_WEBHOOK_SECRET')
    assert local.get('/api/webhooks/alphapay').status_code==200
    assert local.put('/v1/admin/payment-gateway',json={'provider':'alphapay'}).status_code==409
    assert g.current()=='saspay'
    assert local.post('/api/webhooks/alphapay',content=b'{}').status_code==401
    assert local.post('/api/webhooks/alphapay',content=b'x'*65537).status_code==413


def test_presence_keeps_new_session_and_existing_admin_routes(env):
    db,services,*_=env;main=env[5]
    services.ensure_device('presence-test-device')
    a='11111111-1111-1111-1111-111111111111';b='22222222-2222-2222-2222-222222222222'
    with TestClient(main.app,headers={'X-Admin-Token':'test-admin-token'}) as c:
        for sid,connected in [(a,True),(b,True),(a,False)]:
            assert c.post('/v1/device/vpn-presence',json={'device_id':'presence-test-device','session_id':sid,'connected':connected}).status_code==200
        with db.connect() as cx:
            row=cx.execute('SELECT * FROM devices WHERE device_id=?',('presence-test-device',)).fetchone()
            assert row['vpn_session_id']==b and row['vpn_online_until']>services.now_ts()
        paths={r.path for r in main.app.routes}
        assert {'/v1/admin/resellers/filter-preview','/v1/admin/resellers/delete-filtered','/media/barka-guide-2e66858b2a9fa9c2.mp4'} <= paths
        assert c.get('/v1/admin/payment-gateway').json()['provider']=='saspay'
        db.init_db()
        assert c.get('/v1/admin/payment-gateway').json()['provider']=='saspay'
