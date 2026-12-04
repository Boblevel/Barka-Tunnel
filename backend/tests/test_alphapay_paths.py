"""Integration checks against the real Barka application (provider calls simulated)."""
import asyncio
import uuid
from test_saspay_resellers_updates import env, client_for
from test_reseller_purchases import buyer


def test_admin_switch_and_existing_payments(env, monkeypatch):
    db, services, _, _, _, main, _ = env
    from app import payment_gateway as gateway
    monkeypatch.setenv('ALPHAPAY_SECRET_KEY','sk_live_TEST_NOT_REAL')
    monkeypatch.setenv('ALPHAPAY_WEBHOOK_SECRET','testing-secret-only'*3)
    async def no_worker():
        await asyncio.Event().wait()
    monkeypatch.setattr(gateway,'reconcile_worker',no_worker)
    async def create(**kw):
        return {'id':uuid.uuid4().hex,'checkout_url':'https://pay.alphapay.me/checkout/test'}
    async def get(row):
        assert row['payment_provider']=='alphapay'
        return {'status':'PAID'}
    monkeypatch.setattr(gateway,'create_payment',create)
    monkeypatch.setattr(gateway,'get_payment',get)
    with client_for(main) as client:
        admin='/v1/admin/payment-gateway'
        assert client.get(admin).json()['provider']=='saspay'
        assert client.put(admin,headers={'X-Admin-Token':'wrong'},json={'provider':'alphapay'}).status_code==401
        assert client.put(admin,json={'provider':'alphapay'}).status_code==200
        b={'device_id':'alphapay-test-device-1234','plan_id':'24h'}
        created=client.post('/v1/payments/start',json=b)
        assert created.status_code==200,created.text
        ref=created.json()['payment_reference']
        assert services.get_payment_for_device(ref,b['device_id'])['payment_provider']=='alphapay'
        order=buyer()
        res=client.post('/v1/reseller-purchases/start',json=order)
        assert res.status_code==200,res.text
        reseller_ref=res.json()['payment_reference']
        assert gateway.by_reference(reseller_ref)['payment_provider']=='alphapay'
        assert client.put(admin,json={'provider':'disabled'}).status_code==200
        assert client.post('/v1/payments/start',json=b).status_code==503
        assert client.post('/v1/reseller-purchases/start',json=buyer()).status_code==503
        paid=client.post('/v1/payments/status',json={**b,'payment_reference':ref})
        assert paid.status_code==200,paid.text
        assert paid.json()['status']=='paid'
        before=services.access_state(b['device_id'])['expires_at']
        client.post('/v1/payments/status',json={**b,'payment_reference':ref})
        services.mark_payment_failed(ref)
        assert services.get_payment_for_device(ref,b['device_id'])['status']=='paid'
        assert services.access_state(b['device_id'])['expires_at']==before
        result=client.post('/v1/reseller-purchases/status',json={**order,'payment_reference':reseller_ref})
        assert result.status_code==200,result.text
        assert result.json()['status']=='paid' and result.json()['account']
        assert client.put(admin,json={'provider':'saspay'}).status_code==200
        assert client.get(admin).json()['provider']=='saspay'
