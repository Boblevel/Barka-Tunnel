from test_saspay_resellers_updates import env, client_for
from test_vpn_drafts import ROOT, save


def test_activate_v3_independently(env):
    db, services, _, _, _, main, _ = env
    device = 'device-v3-test-12345'
    services.start_trial(device)
    with client_for(main) as c:
        state = c.get(ROOT+'/drafts').json()
        before = {p['network_id']:p for p in state['profiles']}
        for name, config in [
            ('moov_bf_v3', dict(host='moov.example', ssh_domain='ssh.example', nameserver='ns.example', dns_public_key='a'*64,
                                ssh_port=22, username='test', password='fixture', dns='192.0.2.1')),
            ('orange_bf_v3', dict(address='orange.example', port=443, network='ws', security='tls',
                                  uuid='11111111-2222-4333-8444-555555555555', path='/ws', host='orange.example', sni='orange.example'))]:
            assert not before[name]['enabled'] and before[name]['config']=={}
            request = dict(network_id=name, device_id=device)
            state = save(c,state,name,enabled=True,config=config)
            assert c.post('/v1/vpn/profile',json=request).status_code==503
            result=c.post(ROOT+'/apply',json=dict(revision=state['revision'],network_ids=[name]))
            assert result.status_code==200, result.text
            db.init_db()
            assert c.post('/v1/vpn/profile',json=request).json()['config']==config
            assert c.post('/v1/vpn/profile',json=dict(request,device_id='unauthorized-device-1234')).status_code==403
            state=c.get(ROOT+'/drafts').json()
        assert all(p==before[p['network_id']] for p in state['profiles'] if not p['network_id'].endswith('_v3'))
        catalog=c.get('/v1/vpn/catalog').json()
        assert len(catalog)==len(before)==9 and all('config' not in p for p in catalog)


def test_all_nine_profiles_can_be_selected(env):
    from app.vpn_drafts import DraftApply, EXPECTED_PROTOCOL
    ids = list(EXPECTED_PROTOCOL)
    assert len(ids)==9
    assert DraftApply(revision='a'*64,network_ids=ids).network_ids==ids


def test_v3_form_defaults_and_missing_settings(env):
    with client_for(env[5]) as c:
        state=c.get(ROOT+'/drafts').json()
        for key,config,defaults in [
            ('moov_bf_v3',dict(host='moov.example',ssh_domain='ssh.example',username='sample',
             password='fixture',nameserver='ns.example',dns_public_key='a'*64),dict(dns='1.1.1.1',ssh_port=22)),
            ('orange_bf_v3',dict(address='orange.example',host='orange.example',sni='orange.example',
             uuid='11111111-2222-4333-8444-555555555555'),dict(port=443,path='/',network='ws',security='tls'))]:
            profile=next(p for p in state['profiles'] if p['network_id']==key)
            bad=dict(profile,enabled=True,config={'host':'bad.example'})
            assert c.put(ROOT+'/drafts',json=dict(revision=state['revision'],profile=bad)).status_code==400
            state=save(c,state,key,enabled=True,config=config)
            assert next(p['config'] for p in state['profiles'] if p['network_id']==key)=={**config,**defaults}
