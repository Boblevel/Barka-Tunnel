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


def test_withdraw_one_announcement_requires_admin_and_does_not_realert(env):
    *_, main, _ = env
    path = '/v1/admin/announcements'
    data = dict(request_id=uuid.uuid4().hex, title='Infos', message='Bonjour')
    with client_for(main) as c:
        first = c.post(path, json=data).json()
        other = c.post(path, json=dict(data, request_id=uuid.uuid4().hex)).json()
        url = path + '/' + str(first['id'])
        assert c.delete(url, headers={'X-Admin-Token':'wrong'}).status_code == 401
        assert len(c.get('/v1/announcements').json()['messages']) == 2
        assert c.delete(url).json()['withdrawn']
        assert c.delete(url).status_code == 200
        assert c.post(path, json=data).json() == first
        assert [m['id'] for m in c.get('/v1/announcements').json()['messages']] == [other['id']]


def poster(width=2, payload=b"\0"*7):
    import struct, zlib, base64
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind+body))
    raw = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, 1, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(payload)) + chunk(b"IEND", b""))
    return base64.b64encode(raw).decode()


def test_poster_home_only_republish_and_delete(env):
    db, _, _, _, _, main, _ = env
    admin = "/v1/admin/announcements"
    feed = "/v1/announcements"
    data = dict(request_id=uuid.uuid4().hex, title="Affiche", poster=poster())
    with client_for(main) as c:
        for invalid in ["bad", "YWJj", poster(1601), poster(payload=b"x"*30000), poster()[:-4]]:
            assert c.post(admin, json=dict(data, poster=invalid)).status_code == 422
        first = c.post(admin, json=data).json()["id"]
        assert c.post(admin, json=data).json() == {"id": first}
        assert c.post(admin, json=dict(data, poster=poster(payload=b"\1"*7))).status_code == 409
        assert c.get(feed).json()["messages"] == []
        url = f"{admin}/{first}/republish"
        assert c.post(url, headers={"X-Admin-Token":"bad"}).status_code == 401
        second = c.post(url).json()["id"]
        assert second > first and c.post(url).status_code == 404
        assert c.get(feed).json()["messages"] == []
        assert c.get(feed+"?include_home=true").json()["messages"] == [
            dict(id=second, title="Affiche", message="", show_home=True, has_poster=True)]
        assert c.get(f"{feed}/{first}/poster").status_code == 404
        assert c.get(f"{feed}/{second}/poster").json() == {"poster":poster()}
        assert c.delete(f"{admin}/{second}").json()["withdrawn"]
        assert c.get(f"{feed}/{second}/poster").status_code == 404
        assert c.post(f"{admin}/{second}/republish").status_code == 404
        with db.transaction() as cx:
            assert cx.execute("SELECT count(poster) FROM app_announcements").fetchone()[0] == 0


def test_repost_preserves_delivery_and_expiry(env):
    db, _, _, _, _, main, _ = env
    admin = "/v1/admin/announcements"
    feed = "/v1/announcements"
    with client_for(main) as c:
        for home in [True, False]:
            data = dict(request_id=uuid.uuid4().hex, title="Info", message="Texte", show_home=home)
            first = c.post(admin, json=data).json()["id"]
            second = c.post(f"{admin}/{first}/republish").json()["id"]
            assert second > first
            assert [row["id"] for row in c.get(feed).json()["messages"]] == ([] if home else [second])
            assert len(c.get(feed+"?include_home=true").json()["messages"]) == 1
            with db.transaction() as cx:
                cx.execute("UPDATE app_announcements SET created=1 WHERE id=?", (second,))
            assert c.post(f"{admin}/{second}/republish").status_code == 404
