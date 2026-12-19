from test_saspay_resellers_updates import env, client_for
from datetime import datetime, timezone, timedelta

def test_other_reseller_after_freeze(env, monkeypatch):
    db, svc, rs, ops, _, main, a = env
    now = svc.now_ts()
    for module in (svc, rs, ops):
        monkeypatch.setattr(module, 'now_ts', lambda:now)
    b = rs.create_reseller('vendeur-b', datetime.now(timezone.utc)+timedelta(days=30))
    device = 'device-freeze-2026'
    old = rs.generate_reseller_subscription(a['id'], '24h')
    new = rs.generate_reseller_subscription(b['id'], '24h')
    assert svc.redeem_activation_code(device, old)[0]
    with db.transaction() as cx:
        cx.execute('UPDATE reseller_accounts SET expires_at=? WHERE id=?',(now+60,a['id']))
    now += 3600
    assert not svc.access_state(device)['allowed']
    for _ in range(2):
        ok,msg,access = svc.redeem_activation_code(device,new)
        assert ok, msg
        assert access['remaining_seconds'] == 86400
    assert not svc.redeem_activation_code('other-device-test',new)[0]
    assert not svc.redeem_activation_code(device,old)[0]
    now += 86405
    assert not svc.access_state(device)['allowed']
    rs.renew_reseller_month(a['id'])
    assert svc.access_state(device)['remaining_seconds'] == 86340

def test_season_switch(env):
    with client_for(env[5]) as c:
        assert c.get('/v1/season').json()=={'theme':'off'}
        path='/v1/admin/season'
        assert c.put(path,json={'theme':'christmas'},headers={'X-Admin-Token':'bad'}).status_code==401
        assert c.put(path,json={'theme':'bad'}).status_code==422
        assert c.put(path,json={'theme':'tabaski'}).status_code==422
        with env[0].transaction() as cx:
            cx.execute("INSERT OR REPLACE INTO admin_state(key,value,updated_at) VALUES('home_season','tabaski',1)")
        assert c.get('/v1/season').json()=={'theme':'off'}
        for theme in ['christmas','ramadan','off']:
            assert c.put(path,json={'theme':theme}).status_code==200
            assert c.get('/v1/season').json()=={'theme':theme}

def test_already_redeemed_before_upgrade(env, monkeypatch):
    db, svc, rs, ops, _, _, a=env
    now=svc.now_ts()
    for module in (svc,rs,ops):
        monkeypatch.setattr(module,'now_ts',lambda:now)
    device='old-activation-2026'
    old=rs.generate_reseller_subscription(a['id'],'24h')
    new=svc.issue_activation_code('MANUAL:LEGACY','24h')
    assert svc.redeem_activation_code(device,old)[0]
    assert svc.redeem_activation_code(device,new)[0]
    with db.transaction() as cx:
        cx.execute("UPDATE reseller_accounts SET expires_at=? WHERE id=?", (now+30,a['id']))
    now+=300
    assert not svc.access_state(device)['allowed']
    assert svc.redeem_activation_code(device,new)[2]['remaining_seconds']==86400
    now+=12
    assert svc.redeem_activation_code(device,new)[2]['remaining_seconds']==86388
    assert not svc.redeem_activation_code('different-phone-2026',new)[0]
