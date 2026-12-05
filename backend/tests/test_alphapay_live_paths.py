"""Tests of actual VPS snapshot, simulated providers; no real payments."""
import asyncio
import uuid
from dataclasses import replace
from fastapi.testclient import TestClient
from test_saspay_resellers_updates import env


def test_live_paths(monkeypatch,tmp_path,env):
    from app import db, config, payment_gateway as g, services, saspay
    main = env[5]
    monkeypatch.setattr(db,'settings',replace(config.settings,database_path=str(tmp_path/'test.db')))
    monkeypatch.setenv('ALPHAPAY_SECRET_KEY','sk_live_TEST_NOT_REAL')
    monkeypatch.setenv('ALPHAPAY_WEBHOOK_SECRET','test-secret-only'*4)
    async def no_worker():
        await asyncio.Event().wait()
    monkeypatch.setattr(g,'reconcile_worker',no_worker)
    ids={}
    async def fake_alpha(method,path,payload=None):
        if method=='POST':
            sid=uuid.uuid4().hex
            ids[sid]=payload
            return dict(id=sid,checkout_url='https://checkout.alphapay.me/demo',**{k:payload[k] for k in ('amount','currency','metadata')})
        if path.startswith('/transactions/'):
            sid=path.split('/')[2].removeprefix('tx-')
            return dict(id='tx-'+sid,status='SUCCESS',flow_direction='INBOUND',transaction_type='PAIEMENT',requested_amount=ids[sid]['amount'],currency='XOF')
        sid=path.split('/')[2]
        if path.endswith('/status/'):
            return dict(id=sid,status='PAID',transaction_status='SUCCESS',transaction_id='tx-'+sid)
        return dict(id=sid,status='PAID',**{k:ids[sid][k] for k in ('amount','currency','metadata')})
    monkeypatch.setattr(g,'api',fake_alpha)
    async def fake_create(**kw):return dict(id=uuid.uuid4().hex,checkout_url='https://example.org/checkout')
    async def fake_get(ref):return dict(id=ref,status='PAID')
    monkeypatch.setattr(main,'create_payment',fake_create)
    monkeypatch.setattr(main,'get_payment',fake_get)
    monkeypatch.setattr(saspay,'create_payment',fake_create)
    monkeypatch.setattr(saspay,'get_payment',fake_get)
    def buyer(quota=None):
        return dict(device_id='reseller-device-'+uuid.uuid4().hex,owner_key=uuid.uuid4().hex*2,request_id=uuid.uuid4().hex,months=1,quota_limit=quota)
    with TestClient(main.app,headers={'X-Admin-Token':config.settings.admin_token}) as c:
        admin='/v1/admin/payment-gateway'
        assert c.get(admin).json()['provider']=='saspay'
        assert c.put(admin,headers={'X-Admin-Token':'wrong'},json={'provider':'alphapay'}).status_code==401
        b={'device_id':'legacy-test-device-1234','plan_id':'24h'}
        r=c.post('/v1/payments/start',json=b);assert r.status_code==200,r.text
        old=r.json()['payment_reference'];assert g.by_reference(old)['payment_provider']=='saspay'
        assert c.put(admin,json={'provider':'alphapay'}).status_code==200
        b2={'device_id':'alpha-test-device-1234','plan_id':'24h'}
        r=c.post('/v1/payments/start',json=b2);assert r.status_code==200,r.text
        ref=r.json()['payment_reference'];assert g.by_reference(ref)['payment_provider']=='alphapay'
        assert c.post('/v1/payments/start',json=b2).json()['payment_reference']==ref
        order=buyer(30)
        r=c.post('/v1/reseller-purchases/start-monthly',json=order);assert r.status_code==200,r.text
        rref=r.json()['payment_reference'];assert g.by_reference(rref)['payment_provider']=='alphapay'
        assert c.put(admin,json={'provider':'disabled'}).status_code==200
        assert c.get('/v1/pricing').json()['subscription_payments_enabled'] is False
        assert c.get('/v1/pricing').json()['reseller_payments_enabled'] is False
        assert c.get('/v1/admin/pricing').json()['subscription_payments_enabled'] is True
        assert c.post('/v1/payments/start',json=b2).status_code==503
        assert c.post('/v1/reseller-purchases/start',json=buyer()).status_code==503
        assert c.post('/v1/reseller-purchases/start-monthly',json=buyer(70)).status_code==503
        for data,reference in [(b,old),(b2,ref)]:
            r=c.post('/v1/payments/status',json={**data,'payment_reference':reference});assert r.status_code==200,r.text
            assert r.json()['status']=='paid',r.text
        assert g.by_reference(ref)['alphapay_transaction_id']
        before=services.access_state(b2['device_id'])['expires_at']
        c.post('/v1/payments/status',json={**b2,'payment_reference':ref})
        services.mark_payment_failed(ref)
        assert g.by_reference(ref)['status']=='paid'
        assert services.access_state(b2['device_id'])['expires_at']==before
        r=c.post('/v1/reseller-purchases/status',json={**order,'payment_reference':rref});assert r.status_code==200,r.text
        assert r.json()['status']=='paid' and r.json()['account']
        with db.connect() as cx:
            assert cx.execute('SELECT quota_limit FROM reseller_purchases WHERE reference=?',(rref,)).fetchone()[0]==30
        assert c.put(admin,json={'provider':'saspay'}).status_code==200
        price=c.get('/v1/admin/pricing').json()
        r=c.put('/v1/admin/pricing',json={'revision':price['revision'],'prices':price['base_prices'],'promotions':price['promotions'],'subscription_payments_enabled':False,'reseller_payments_enabled':False});assert r.status_code==200,r.text
        assert c.post('/v1/payments/start',json={'device_id':'blocked-test-device-1234','plan_id':'24h'}).status_code==403
        assert c.post('/v1/reseller-purchases/start',json=buyer()).status_code==403
        assert c.get(admin).json()['provider']=='saspay'
        assert c.get('/api/webhooks/alphapay').status_code==200
        assert c.post('/api/webhooks/alphapay',json={}).status_code==401
