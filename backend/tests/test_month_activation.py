from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from test_saspay_resellers_updates import env, client_for


def test_month_receipt_and_gift_are_not_interchangeable(env):
    db, svc, _, _, _, main, _ = env
    first, second = uuid4().hex, uuid4().hex
    code = svc.issue_activation_code("ADMIN:"+uuid4().hex, "1m")
    with client_for(main) as c:
        def status():
            return next(item for item in c.get("/v1/admin/codes").json() if item["code"] == code)
        assert status()["status"] == "issued"
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(svc.start_trial, [first, first]))
        assert sum(started for _,started,_ in results) == 1
        assert status()["status"] == "issued"
        result = c.post("/v1/activation/redeem",json={"device_id":first,"code":code}).json()
        assert result["success"] and result["access"]["allowed"]
        assert status()["status"] == "redeemed"
        end = result["access"]["expires_at"]
        assert svc.redeem_activation_code(first,code)[2]["expires_at"] == end
        assert not svc.redeem_activation_code(second,code)[0]
        with db.transaction() as cx:
            assert cx.execute("SELECT COUNT(*) FROM weekly_trial_claims WHERE device_id=?",(first,)).fetchone()[0] == 1
