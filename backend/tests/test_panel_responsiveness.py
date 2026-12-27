"""Panel reads stay available while the API handles device writes or files."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import anyio
from test_saspay_resellers_updates import env, client_for


def test_panel_reads_during_write(env):
    db, _, rs, _, _, main, account = env
    token = rs.login_reseller(account["username"], account["password"])["token"]
    headers = {"Authorization": "Bearer " + token}
    with client_for(main) as client, ThreadPoolExecutor(1) as pool:
        assert client.get("/v1/admin/session", headers={"X-Admin-Token": "wrong"}).status_code == 401
        assert client.get("/v1/reseller/overview").status_code == 401
        with db.transaction() as cx:
            cx.execute("INSERT INTO suggestions(device_id,request_id,message,created_at) VALUES('a','1','test',1)")
            cx.execute("INSERT INTO device_moderation VALUES('a',0,1,1)")
        ready, release = Event(), Event()

        def writer():
            with db.transaction() as cx:
                cx.execute("UPDATE suggestions SET read_at=2")
                ready.set()
                assert release.wait(8)

        worker = pool.submit(writer)
        try:
            assert ready.wait(3)
            assert client.get("/v1/admin/session").json() == {"authenticated": True}
            page = client.get("/v1/admin/suggestions").json()
            assert page["unread"] == 1 and page["items"][0]["read_at"] is None
            assert page["items"][0]["suggestions_blocked"] is True
            assert page["items"][0]["app_blocked"] is False
            assert client.get("/v1/admin/moderation").status_code == 200
            assert client.get("/v1/admin/suggestions/unread").json()["unread"] == 1
            quota = client.get("/v1/reseller/quota", headers=headers).json()
            assert quota["remaining"] == 30
            assert client.get("/v1/reseller/overview", headers=headers).json()["quota"] == quota
            assert not worker.done()
        finally:
            release.set()
        worker.result()
        assert client.get("/v1/admin/suggestions/unread").json()["unread"] == 0


def test_panel_worker_capacity(env):
    _, _, _, _, _, main, account = env
    with client_for(main) as client:
        async def occupy_default_pool():
            pool = anyio.to_thread.current_default_thread_limiter()
            holds = [object() for _ in range(pool.available_tokens)]
            for hold in holds:
                pool.acquire_on_behalf_of_nowait(hold)
            try:
                await anyio.sleep(6)
            finally:
                for hold in holds:
                    pool.release_on_behalf_of(hold)

        task = client.portal.start_task_soon(occupy_default_pool)
        try:
            for url in ["/admin", "/reseller", "/v1/admin/session", "/v1/admin/stats",
                        "/v1/admin/resellers", "/v1/admin/codes", "/v1/admin/suggestions",
                        "/v1/admin/support/config", "/v1/admin/vpn/drafts", "/v1/admin/pricing",
                        "/v1/admin/app-update/overview", "/v1/admin/redeem-codes"]:
                assert client.get(url).status_code == 200
            login = client.post("/v1/reseller/login", json={
                "username": account["username"], "password": account["password"]})
            assert login.status_code == 200
            headers = {"Authorization": "Bearer " + login.json()["token"]}
            assert client.get("/v1/reseller/overview", headers=headers).status_code == 200
            assert not task.done()
        finally:
            task.cancel()


def test_quota_still_repairs_usage_and_honours_resets(env):
    db, _, rs, _, _, _, account = env
    owner = account['id']
    with db.transaction() as cx:
        cx.execute("UPDATE reseller_quota_periods SET used=10 WHERE reseller_id=?", (owner,))
    quota = rs.reseller_quota(owner)
    assert quota['used'] == 0 and quota['revision'] > 0
    with db.transaction() as cx:
        assert cx.execute("SELECT used FROM reseller_quota_periods WHERE reseller_id=?", (owner,)).fetchone()[0] == 0
    reset = rs.adjust_reseller_quota(owner, reset=True)
    assert rs.reseller_quota(owner) == reset
