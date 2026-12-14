import pytest
from app.vpn_profiles import validate_v3

def test_switched_udp():
    cfg = dict(host="test.invalid", username="fixture", password="fixture")
    validate_v3("orange_bf", "UDP", cfg, switched=True)
    assert cfg["port"] == 22
    for invalid in ({"port":0}, {"udpgw_port":65536}, {"username":""}):
        with pytest.raises(ValueError):
            validate_v3("orange_bf", "UDP", {**cfg, **invalid}, switched=True)

def test_orange_v3_uri():
    uri = "vless://00000000-0000-4000-8000-000000000001@new.invalid:443?type=ws&security=tls"
    validate_v3("orange_bf_v3", "VLESS", {"uri":uri})
    for invalid in ({"port":22}, {"address":"old.invalid"}, {"uri":uri+"&type=tcp"}, {"uri":uri.replace("ws","tcp")}):
        with pytest.raises(ValueError):
            validate_v3("orange_bf_v3", "VLESS", {"uri":uri, **invalid})

from test_saspay_resellers_updates import env, client_for
from test_vpn_drafts import ROOT, save

def test_switch_one_profile_and_deliver_to_device(env):
    _, service, _, _, _, main, _ = env
    device = 'protocol-67-test-device'
    service.start_trial(device)
    with client_for(main) as client:
        before = {p['network_id']:p for p in client.get(ROOT+'/profiles').json()}
        state = client.get(ROOT+'/drafts').json()
        state = save(client, state, 'moov_bf_v3', priority=9, enabled=False)
        state = save(client, state, 'orange_bf_v3', protocol='UDP', enabled=True, maintenance=False,
                     config=dict(host='test.invalid', username='fixture', password='fixture'))
        response = client.post(ROOT+'/apply', json=dict(revision=state['revision'], network_ids=['orange_bf_v3']))
        assert response.status_code == 200 and response.json()['pending_count'] == 1
        for p in client.get(ROOT+'/profiles').json():
            if p['network_id'] != 'orange_bf_v3':
                assert p == before[p['network_id']]
        result = client.post('/v1/vpn/profile',json=dict(device_id=device,network_id='orange_bf_v3')).json()
        assert result['protocol']=='UDP' and result['config']['port']==22
