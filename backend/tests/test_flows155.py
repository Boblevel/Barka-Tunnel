import uuid

import pytest
from test_saspay_resellers_updates import env, client_for


def test_home_opt_in_and_withdrawal(env):
    *_, main, _ = env
    path = "/v1/admin/announcements"
    item = dict(request_id=uuid.uuid4().hex, title="Infos", message="Nouveau", show_home=True)
    with client_for(main) as client:
        sent = client.post(path, json=item).json()
        assert client.post(path, json=item).json() == sent
        assert client.post(path, json=dict(item, show_home=False)).status_code == 409
        assert client.get("/v1/announcements").json()["messages"] == []
        assert client.get("/v1/announcements?include_home=true").json()["messages"] == [
            dict(sent, title="Infos", message="Nouveau", show_home=True)]
        assert client.delete(path + "/" + str(sent["id"])).json()["withdrawn"]
        assert client.get("/v1/announcements").json()["messages"] == []


def test_quota_frees_once_at_expiry(env, monkeypatch):
    db, services, rs, _, _, main, account = env
    rid = account["id"]
    initial = rs.adjust_reseller_quota(rid, limit=1)
    code = rs.generate_reseller_subscription(rid, "1w")
    assert services.redeem_activation_code("quota-155-device", code)[0]
    with db.transaction() as cx:
        end = cx.execute("SELECT applied_until FROM activation_codes WHERE created_by_reseller_id=?", (rid,)).fetchone()[0]
    monkeypatch.setattr(rs, "now_ts", lambda: end - 1)
    full = rs.reseller_quota(rid)
    assert (full["used"], full["remaining"]) == (1, 0)
    assert full["revision"] == initial["revision"]
    with pytest.raises(PermissionError):
        rs.generate_reseller_subscription(rid, "1w")
    monkeypatch.setattr(rs, "now_ts", lambda: end)
    released = rs.reseller_quota(rid)
    assert (released["used"], released["remaining"]) == (0, 1)
    assert released["revision"] == full["revision"] + 1
    assert rs.reseller_quota(rid) == released
    rs.generate_reseller_subscription(rid, "1w")
    refilled = rs.reseller_quota(rid)
    assert (refilled["used"], refilled["remaining"]) == (1, 0)
    assert refilled["revision"] == released["revision"]
    assert rs.reseller_quota(rid) == refilled


@pytest.mark.parametrize("panel", [False, True])
@pytest.mark.parametrize("resolution", ["CANCELLED", "PAID", "unknown"])
@pytest.mark.parametrize("manual", [False, True])
def test_resume_and_expire_only_with_confirmation(env, monkeypatch, panel, resolution, manual):
    db, services, _, _, _, main, _ = env
    from app import reseller_checkout, saspay, reseller_purchases
    calls = []

    async def create(**kwargs):
        return {"id": "session-155", "checkout_url": "https://checkout.saspay.me/example"}

    async def pending(session):
        return {"status": "PENDING"}

    async def cancel(session):
        calls.append(session)
        if resolution == "unknown":
            raise saspay.SasPayError("offline")
        return {"status": resolution}

    target = reseller_purchases.saspay if panel else main
    monkeypatch.setattr(target, "create_payment", create)
    monkeypatch.setattr(target, "get_payment", pending)
    monkeypatch.setattr(reseller_checkout, "cancel_checkout", cancel)
    owner = {"device_id": "device-155-test"}
    if panel:
        owner["owner_key"] = "a" * 48
    path = "/v1/reseller-purchases" if panel else "/v1/payments"
    with client_for(main) as client:
        order = dict(owner, months=1, quota_limit=30, request_id=uuid.uuid4().hex) if panel else dict(owner, plan_id="24h")
        start = client.post(path + ("/start-monthly" if panel else "/start"), json=order)
        assert start.status_code == 200, start.text
        ref = start.json()["payment_reference"]
        body = dict(owner, payment_reference=ref, expire_pending=True)
        assert client.post(path + "/status", json=body).json()["status"] == "pending"
        assert not calls
        if not manual:
            with db.transaction() as cx:
                cx.execute("UPDATE payments SET created_at=created_at-301 WHERE reference=?", (ref,))
        assert client.post(path + "/status", json=dict(body, expire_pending=False)).json()["status"] == "pending"
        assert not calls
        if manual and not panel:
            body["cancel_pending"] = True
        response = client.post(path + ("/cancel" if manual and panel else "/status"), json=body)
        assert calls == ["session-155"]
        if manual and panel and resolution == "unknown":
            assert response.status_code == 503
            assert client.post(path + "/status", json=body).json()["status"] == "pending"
            return
        result = response.json()
        assert result["status"] == {"CANCELLED": "failed", "PAID": "paid", "unknown": "pending"}[resolution]
        if resolution == "PAID":
            services.mark_payment_failed(ref)
            assert client.post(path + "/status", json=body).json()["status"] == "paid"


def test_migrate_existing_announcements_twice(env):
    db, _, _, _, _, main, _ = env
    with db.transaction() as cx:
        cx.execute("""CREATE TABLE IF NOT EXISTS app_announcements(
            id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL, message TEXT NOT NULL, created INTEGER NOT NULL)""")
        cx.execute("""INSERT INTO app_announcements(request_id,title,message,created)
                    VALUES ('old','Infos','Premier',strftime('%s','now'))""")
    for _ in range(2):
        with client_for(main) as client:
            assert client.get("/v1/announcements").json()["messages"] == [
                dict(id=1, title="Infos", message="Premier")]


def test_expired_slot_reused_from_panel_without_refresh(env):
    db, services, rs, _, _, main, account = env
    rid = account["id"]
    rs.adjust_reseller_quota(rid, limit=1)
    token = rs.login_reseller(account["username"], account["password"])["token"]
    headers = {"Authorization": "Bearer " + token}
    with client_for(main) as client:
        route = "/v1/reseller/codes/subscription"
        first = client.post(route, json={"plan_id": "1w"}, headers=headers).json()
        assert first["quota"]["remaining"] == 0
        assert services.redeem_activation_code("reseller-device-155", first["code"])[0]
        with db.transaction() as cx:
            cx.execute("UPDATE activation_codes SET applied_until=? WHERE created_by_reseller_id=?",
                       (services.now_ts() - 1, rid))
        second = client.post(route, json={"plan_id": "1m"}, headers=headers).json()
        assert second["code"] != first["code"]
        assert second["quota"]["used"] == 1
        fresh = client.get("/v1/reseller/quota", headers=headers)
        assert fresh.headers["cache-control"] == "no-store"
        assert fresh.json() == second["quota"]
        assert client.post(route, json={"plan_id": "2w"}, headers=headers).status_code == 403


@pytest.mark.parametrize("before", ["PAID", "PENDING", "PROCESSING"])
def test_alpha_only_cancel_pending_at_five_minutes(env, monkeypatch, before):
    import asyncio
    from app import payment_gateway
    _, services, *_ = env
    called = []

    async def cancel(row):
        called.append(row)
        return {"status": "PAID"}

    clock = services.now_ts()
    monkeypatch.setattr(services, "now_ts", lambda: clock)
    monkeypatch.setattr(payment_gateway, "cancel_payment", cancel)
    row = dict(payment_provider="alphapay", provider_payment_id="fixture", created_at=clock - 299)
    assert asyncio.run(services.expire_idle_checkout(row, before)) == before
    assert not called
    row["created_at"] -= 1
    state = asyncio.run(services.expire_idle_checkout(row, before))
    assert state == ("PAID" if before == "PENDING" else before)
    assert len(called) == int(before == "PENDING")
