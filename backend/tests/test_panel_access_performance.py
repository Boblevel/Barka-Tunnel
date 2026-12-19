"""Exercise the exact lookup paths used by both login and Android access."""
import asyncio
import threading
from contextlib import closing
from test_saspay_resellers_updates import env


def test_new_indexes_preserve_access_and_totals(env):
    db, svc, _, ops, _, _, _ = env
    uid='test-registered-device-000001'
    code=svc.issue_activation_code('TEST:LOOKUP','1m')
    assert svc.redeem_activation_code(uid,code)[0]
    with db.transaction() as cx:
        cx.execute('DROP INDEX idx_activation_device_status')
        cx.execute('DROP INDEX idx_redeem_device')
    before=ops.admin_stats_extended()
    access=svc.access_state(uid)
    db.init_db()
    db.init_db()
    assert ops.admin_stats_extended() == before
    current=svc.access_state(uid)
    for key in ('allowed','access_type','expires_at','access_revision'):
        assert current[key]==access[key]
    with closing(db.connect()) as cx:
        for query,index in [
            ("""SELECT 1 FROM activation_codes WHERE redeemed_device_id=?
                AND status='redeemed' AND deleted_at IS NULL AND plan_id='unlimited'
                AND created_by_reseller_id IS NULL""",'idx_activation_device_status'),
            ('SELECT 1 FROM redeem_usages WHERE device_id=? AND id>0','idx_redeem_device'),
        ]:
            plan=' '.join(row[3] for row in cx.execute('EXPLAIN QUERY PLAN '+query,(uid,)))
            assert index in plan,plan


def test_sqlite_protection_runs_outside_event_loop(env, monkeypatch):
    from app import request_protection as guard
    from starlette.requests import Request
    loop_thread=threading.get_ident()
    seen=[]
    def record(limits):
        assert threading.get_ident()!=loop_thread
        seen.append(limits[0][0])
    monkeypatch.setattr(guard,'consume_limits',record)
    async def receive():
        return {'type':'http.request','body':b'{"device_id":"fixture-device-00001"}'}
    req=Request({'type':'http','method':'POST','headers':[],
                 'path':'/v1/trial/start','client':('127.0.0.1',1)},receive)
    asyncio.run(guard.protect_request(req))
    assert seen==['/v1/trial/start:ip','/v1/trial/start:identity']
