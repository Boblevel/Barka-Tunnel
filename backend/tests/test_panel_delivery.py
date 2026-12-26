"""Regression checks for panel startup and the stable download URL."""
import uuid
from test_announcements import poster
from test_saspay_resellers_updates import env, client_for


def test_overview_requires_admin_and_contains_only_metadata(env):
    *_, main, _ = env
    url = '/v1/admin/app-update/overview'
    with client_for(main) as client:
        assert client.get(url, headers={'X-Admin-Token': 'bad'}).status_code == 401
        data = dict(request_id=uuid.uuid4().hex, title='Affiche', poster=poster())
        notice = client.post('/v1/admin/announcements', json=data).json()['id']
        response = client.get(url)
        assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
        body = response.json()
        assert body['update'] == client.get('/v1/admin/app-update').json()
        assert body['messages'] == client.get('/v1/announcements?include_home=true').json()['messages']
        assert body['messages'][0]['has_poster'] and data['poster'] not in response.text
        assert client.delete(f'/v1/admin/announcements/{notice}').json()['withdrawn']
        assert client.get(url).json()['messages'] == []


def test_panel_compression_keeps_content_and_policy(env):
    *_, main, _ = env
    with client_for(main) as client:
        for path in ('/admin', '/reseller'):
            plain = client.get(path, headers={'Accept-Encoding': 'gzip;q=0, identity'})
            compressed = client.get(path, headers={'Accept-Encoding': 'gzip, deflate'})
            assert compressed.status_code == plain.status_code == 200
            assert 'content-encoding' not in plain.headers
            assert compressed.headers['content-encoding'] == 'gzip'
            assert 'accept-encoding' in compressed.headers['vary'].lower()
            assert compressed.content == plain.content
            assert int(compressed.headers['content-length']) < len(plain.content)
            for header in ('content-type', 'cache-control', 'content-security-policy'):
                assert compressed.headers[header] == plain.headers[header]


def test_stable_download_uses_latest_file(env, tmp_path, monkeypatch):
    *_, main, _ = env
    apk = tmp_path / 'download.apk'
    monkeypatch.setattr(main, 'release_apk_path', lambda: apk)
    with client_for(main) as client:
        for payload in (b'first', b'newer'):
            apk.write_bytes(payload)
            response = client.get('/downloads/BarkaTunnel.apk')
            assert response.content == payload
            assert 'no-store' in response.headers['cache-control']
            assert response.headers['content-type'] == 'application/vnd.android.package-archive'
