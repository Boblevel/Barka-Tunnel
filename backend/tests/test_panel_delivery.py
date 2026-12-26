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


def test_public_apk_is_one_stream_even_when_parallel_ranges_are_requested(env, tmp_path, monkeypatch):
    *_, main, _ = env
    path = tmp_path / 'BarkaTunnel.apk'
    payload = bytes(range(256)) * 4801
    path.write_bytes(payload)
    monkeypatch.setattr(main, 'release_apk_path', lambda: path)
    url = '/downloads/BarkaTunnel.apk'
    with client_for(main) as c:
        head = c.head(url)
        assert head.status_code == 200 and not head.content
        assert int(head.headers['content-length']) == len(payload)
        for offset in (0, len(payload)//3, 2*(len(payload)//3)):
            result = c.get(url, headers={'Range': f'bytes={offset}-', 'If-Range': '"old"'})
            assert result.status_code == 200 and result.content == payload
            assert result.headers['accept-ranges'] == 'none'
            assert 'content-range' not in result.headers
            assert 'attachment' in result.headers['content-disposition']
        path.unlink()
        assert c.get(url).status_code == 404


def test_resume_requires_current_apk_and_correct_offset(env, tmp_path, monkeypatch):
    *_, main, _ = env
    path = tmp_path / "release.apk"
    payload = bytes(range(256)) * 5000
    path.write_bytes(payload)
    monkeypatch.setattr(main, "release_apk_path", lambda: path)
    url = "/downloads/BarkaTunnel.apk"
    with client_for(main) as client:
        full = client.get(url)
        tag = full.headers["etag"]
        assert client.head(url).headers["etag"] == tag
        assert client.get(url, headers={"Range": "bytes=100-"}).content == payload
        for offset in (1, 524293, len(payload) - 1):
            req = {"If-Match": tag, "Range": f"bytes={offset}-"}
            tail = client.get(url, headers=req)
            assert tail.status_code == 206 and tail.headers["etag"] == tag
            assert tail.headers["content-range"] == f"bytes {offset}-{len(payload)-1}/{len(payload)}"
            assert int(tail.headers["content-length"]) == len(payload) - offset
            assert full.content[:offset] + tail.content == payload
        for bad in ("bytes=-5", "bytes=1-,6-", f"bytes={len(payload)}-"):
            assert client.get(url, headers={"If-Match": tag, "Range": bad}).status_code == 416
        replacement = tmp_path / "new.apk"
        replacement.write_bytes(payload[::-1])
        replacement.replace(path)
        assert client.get(url, headers=req).status_code == 412
        assert client.get(url).headers["etag"] != tag
