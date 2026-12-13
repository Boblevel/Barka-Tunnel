import uuid
from test_saspay_resellers_updates import env, client_for


def test_announcements(env):
    db, _, _, _, _, main, _ = env
    path = '/v1/admin/announcements'
    public = '/v1/announcements'
    data = dict(request_id=uuid.uuid4().hex, title='Infos', message='Bonjour 🟢')
    with client_for(main) as c:
        assert c.get(public).json() == {'messages': []}
        assert c.post(path, headers={'X-Admin-Token':'wrong'}, json=data).status_code == 401
        for bad in [dict(title=' '), dict(message='x'*501), dict(request_id='bad')]:
            assert c.post(path, json={**data, **bad}).status_code == 422
        sent = c.post(path, json=data)
        assert sent.status_code == 200
        assert c.post(path, json=data).json() == sent.json()
        assert c.post(path, json=dict(data, title='Autre')).status_code == 409
        c.headers.clear()
        result = c.get(public)
        assert result.headers['cache-control'] == 'no-store'
        assert result.json()['messages'] == [dict(sent.json(), title='Infos', message='Bonjour 🟢')]
        with db.transaction() as cx:
            cx.execute('UPDATE app_announcements SET created=0')
        assert c.get(public).json()['messages'] == []
