"""No production endpoint, personal credential or external service is used."""
from fastapi.testclient import TestClient
from test_saspay_resellers_updates import env


def test_share_is_opaque_and_closes_at_exact_minute(env, monkeypatch):
    db, _, _, _, _, main, _ = env
    body = {"lookup": "a"*64, "blob": "b"*160, "minutes": 2}
    with TestClient(main.app) as client:
        now = [2000000000]
        monkeypatch.setattr(main, 'now_ts', lambda: now[0])
        def read(key=body['lookup']):
            return client.post('/v1/custom/import', json={'lookup': key})
        created = client.post('/v1/custom/share', json=body)
        assert created.status_code == 201 and created.json() == {'deadline': now[0]+120}
        assert client.post('/v1/custom/share', json=body).status_code == 409
        assert read('f'*64).status_code == 410
        assert read().headers['cache-control'] == 'no-store'
        now[0] += 119
        assert read().json() == {'blob': body['blob'], 'now': now[0]}
        now[0] += 1
        assert read().status_code == 410
        assert client.post('/v1/custom/share', json=dict(body,lookup='c'*64)).status_code == 201
        with db.connect() as cx:
            assert cx.execute("SELECT COUNT(*) FROM custom_shares").fetchone()[0] == 1


def test_share_validation(env):
    main = env[5]
    with TestClient(main.app) as client:
        body = {"lookup": "0"*64, "blob": "x"*120, "minutes": 10}
        for overrides in (dict(minutes=0),dict(minutes=True),dict(minutes=1.1),dict(minutes=525601),
                          dict(blob='x'*65537),dict(blob='plain text'),dict(lookup="too-short")):
            assert client.post('/v1/custom/share',json={**body,**overrides}).status_code == 422
        assert client.get('/v1/custom/import').status_code == 405
