"""Panel-only checks with a disposable database."""
import base64
import json
import struct
import uuid

from test_announcements import poster
from test_saspay_resellers_updates import client_for, env


def test_poster_upload_and_confirmation_after_lost_response(env):
    *_, main, _ = env
    meta = dict(title="Affiche", message="Alerte 🚨", request_id=uuid.uuid4().hex)
    path = "/v1/admin/announcements"
    receipt = path + "/receipt/" + meta["request_id"]
    raw = base64.b64decode(poster())
    headers = {"X-Notice-Meta": base64.b64encode(json.dumps(meta, ensure_ascii=False).encode()).decode(),
               "Content-Type": "image/png"}
    with client_for(main) as client:
        assert client.get(receipt).json()["id"] is None
        bad = {"X-Admin-Token": "invalid"}
        assert client.get(receipt, headers=bad).status_code == 401
        assert client.post(path + "/poster", headers={**headers, **bad}, content=raw).status_code == 401
        for data, status in [(b"", 422), (raw[:-3], 422), (b"x" * 600001, 413)]:
            assert client.post(path + "/poster", content=data, headers=headers).status_code == status
        assert client.post(path + "/poster", content=raw,
                           headers={**headers, "X-Notice-Meta": "!"}).status_code == 422
        for _ in range(2):
            response = client.post(path + "/poster", content=raw, headers=headers)
            assert response.status_code == 200
            assert client.get(receipt).json() == response.json()
        assert client.post(path, json={**meta, "poster": poster()}).json() == response.json()
        public = "/v1/announcements"
        assert client.get(public).json()["messages"] == []
        messages = client.get(public + "?include_home=true").json()["messages"]
        assert len(messages) == 1 and messages[0]["show_home"] and messages[0]["has_poster"]
        assert messages[0]["message"] == meta["message"]
        assert client.delete(path + "/" + str(messages[0]["id"])).status_code == 200
        assert client.get(receipt).json()["id"] is None


def test_reseller_overview_is_private_and_consistent(env):
    _, _, rs, _, _, main, account = env
    token = rs.login_reseller(account["username"], account["password"])["token"]
    headers = {"Authorization": "Bearer " + token}
    with client_for(main) as c:
        path = "/v1/reseller/"
        assert c.get(path + "overview").status_code == 401
        for _ in range(10):
            rs.generate_reseller_subscription(account["id"], "1w")
        response = c.get(path + "overview", headers={**headers, "Accept-Encoding": "gzip"})
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        assert response.headers["content-encoding"] == "gzip"
        assert not c.get(path + "overview", headers={**headers, "Accept-Encoding": "gzip;q=0"}).headers.get("content-encoding")
        data = response.json()
        assert set(data) == {"account", "codes", "stats", "quota"}
        for key in data:
            assert data[key] == c.get(path + key, headers=headers).json()
        assert "password" not in response.text and token not in response.text
        assert c.post(path + "logout", headers=headers).status_code == 200
        assert c.get(path + "overview", headers=headers).status_code == 401


def test_panel_installations_have_distinct_scopes_and_no_private_cache(env):
    *_, main, _ = env
    with client_for(main) as c:
        for path in ["/admin", "/reseller"]:
            html = c.get(path)
            assert 'href="' + path + '/manifest.webmanifest"' in html.text
            assert "worker-src 'self'" in html.headers["content-security-policy"]
            manifest = c.get(path + "/manifest.webmanifest").json()
            assert manifest["id"] == manifest["start_url"] == manifest["scope"] == path
            assert manifest["display"] == "standalone"
            for entry, size in zip(manifest["icons"], [192, 512], strict=True):
                response = c.get(entry["src"])
                assert response.headers["content-type"] == "image/png"
                assert struct.unpack(">II", response.content[16:24]) == (size, size)
            assert c.get(path + "/icon-22.png").status_code == 404
            worker = c.get(path + "/sw.js")
            assert worker.headers["service-worker-allowed"] == path
            assert "caches." not in worker.text and "no-store" in worker.text
