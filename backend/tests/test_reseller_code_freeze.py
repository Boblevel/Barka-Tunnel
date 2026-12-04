from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from test_saspay_resellers_updates import env


def test_freeze_matches_admin_and_is_owner_scoped(env):
    db, svc, rs, ops, _, main, a = env
    b = rs.create_reseller('vendeur-b', datetime.now(timezone.utc) + timedelta(days=30))
    own = rs.generate_reseller_test(a['id'])
    other = rs.generate_reseller_test(b['id'])
    admin = svc.issue_activation_code('MANUAL:freeze-test', '24h')
    device = 'device-freeze-owner-1234'
    assert svc.redeem_activation_code(device, own)[0]
    expiry = svc.access_state(device)['expires_at']
    quota = rs.reseller_quota(a['id'])
    token = rs.login_reseller(a['username'], a['password'])['token']
    with TestClient(main.app) as client:
        assert client.post('/v1/reseller/codes/revoke', json={'code':own}).status_code == 401
        client.headers['Authorization'] = 'Bearer '+token
        for action in ('revoke', 'reactivate'):
            for code in (other, admin, 'UNKNOWN-CODE'):
                r = client.post('/v1/reseller/codes/'+action, json={'code':code})
                assert r.status_code == 200 and not r.json()['success']
        for _ in range(2):
            assert client.post('/v1/reseller/codes/revoke', json={'code':own}).json()['success']
        assert not svc.access_state(device)['allowed']
        assert not svc.redeem_activation_code('device-new-12345678', own)[0]
        assert next(c for c in rs.list_reseller_codes(a['id']) if c['code']==own)['status']=='revoked'
        for _ in range(2):
            assert client.post('/v1/reseller/codes/reactivate', json={'code':own}).json()['success']
        assert svc.access_state(device)['allowed']
        assert svc.access_state(device)['expires_at']==expiry
        assert rs.reseller_quota(a['id'])['used']==quota['used']
        assert svc.redeem_activation_code('device-other-1234567',other)[0]
        rs.freeze_reseller(a['id'])
        assert client.post('/v1/reseller/codes/revoke', json={'code':own}).status_code==401


def test_unused_deleted_and_other_revocations(env):
    _, svc, rs, ops, _, _, a=env
    code=rs.generate_reseller_test(a['id'])
    assert ops.revoke_activation_code(code,reseller_id=a['id'])[0]
    assert not svc.redeem_activation_code('device-freeze-unused-123',code)[0]
    assert ops.reactivate_activation_code(code,reseller_id=a['id'])[0]
    device='device-freeze-unused-123'
    assert svc.redeem_activation_code(device,code)[0]
    another=svc.issue_activation_code('MANUAL:other-revocation','24h')
    assert svc.redeem_activation_code(device,another)[0]
    assert ops.revoke_activation_code(another)[0]
    assert ops.revoke_activation_code(code,reseller_id=a['id'])[0]
    assert ops.reactivate_activation_code(code,reseller_id=a['id'])[0]
    assert not svc.access_state(device)['allowed']
    assert ops.reactivate_activation_code(another)[0]
    assert svc.access_state(device)['allowed']
    assert ops.delete_activation_code(code)[0]
    assert not ops.reactivate_activation_code(code,reseller_id=a['id'])[0]
    assert not ops.revoke_activation_code(code,reseller_id=a['id'])[0]
