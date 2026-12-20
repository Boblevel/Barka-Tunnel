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



def test_service_holds_no_read_transaction(env,monkeypatch):
    import sqlite3
    from app import main
    db=env[0]
    opened=[]
    def open_keeper():
        c=db.connect()
        opened.append(c)
        return c
    monkeypatch.setattr(main,'connect',open_keeper)
    monkeypatch.setattr(main,'init_db',db.init_db)
    monkeypatch.setattr(main,'transaction',db.transaction)
    async def run():
        async with main.lifespan(main.app):
            conn=opened[0]
            assert not conn.in_transaction
            assert conn.execute('PRAGMA query_only').fetchone()[0]==1
            with db.transaction() as writer:
                writer.execute("INSERT INTO devices(device_id,created_at,last_seen_at) VALUES ('probe',1,1)")
            assert conn.execute("SELECT last_seen_at FROM devices WHERE device_id='probe'").fetchone()[0]==1
            with closing(db.connect()) as rw:
                assert rw.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]==0
            assert (await main.health())['ok']
        try:
            conn.execute('SELECT 1')
        except sqlite3.ProgrammingError:
            pass
        else:
            raise AssertionError('connection not closed')
    asyncio.run(run())


def test_overlapping_device_events_share_commit_and_isolate_failure(env,monkeypatch):
    import time
    from concurrent.futures import ThreadPoolExecutor
    db=env[0]
    opened=[]
    connect=db.connect
    def record():
        c=connect()
        opened.append(c)
        return c
    monkeypatch.setattr(db,'connect',record)
    def send(i):
        def write(cx):
            cx.execute("INSERT INTO devices(device_id,created_at,last_seen_at) VALUES (?,1,1)",(f'ticket-{i}',))
            if i==2:
                raise ValueError('isolated')
        db.device_write(write)
    with ThreadPoolExecutor(6) as pool:
        with db._lock:
            tasks=[pool.submit(send,i) for i in range(6)]
            end=time.monotonic()+5
            while time.monotonic()<end:
                with db._device_gate:
                    count=len(db._device_pending or [])
                if count==6:
                    break
                time.sleep(.005)
            assert count==6 and not any(t.done() for t in tasks)
        for i,t in enumerate(tasks):
            if i==2:
                assert isinstance(t.exception(timeout=5),ValueError)
            else:
                t.result(timeout=5)
    assert len(opened)==1
    with closing(connect()) as cx:
        ids={r[0] for r in cx.execute("SELECT device_id FROM devices WHERE device_id LIKE 'ticket-%'")}
        assert ids=={'ticket-0','ticket-1','ticket-3','ticket-4','ticket-5'}


def test_redeem_race_and_no_duplicate_credit(env):
    from concurrent.futures import ThreadPoolExecutor
    from uuid import uuid4
    from test_saspay_resellers_updates import client_for
    db,svc,_,_,_,main,_=env
    code=svc.issue_activation_code('ADMIN:'+uuid4().hex,'1m')
    devices=[uuid4().hex for _ in range(6)]
    with client_for(main) as client:
        def activate(uid):
            r=client.post('/v1/activation/redeem',json={'device_id':uid,'code':code})
            assert r.status_code==200
            return r.json()
        with ThreadPoolExecutor(6) as pool:
            responses=list(pool.map(activate,devices))
        winners=[i for i,v in enumerate(responses) if v['success']]
        assert len(winners)==1
        idx=winners[0]
        assert responses[idx]['access']['allowed']
        replay=activate(devices[idx])
        assert replay['success'] and replay['access']['expires_at']==responses[idx]['access']['expires_at']
        with closing(db.connect()) as cx:
            row=cx.execute("SELECT redeemed_device_id,applied_until-applied_from,duration_seconds FROM activation_codes WHERE status='redeemed'").fetchone()
            assert row[0]==devices[idx] and row[1]==row[2]
        assert client.get('/v1/admin/stats').json()['codes_redeemed']==1


def test_busy_writer_does_not_starve_panel_reads(env):
    from concurrent.futures import ThreadPoolExecutor
    from test_saspay_resellers_updates import client_for
    import time
    db,_,_,_,_,main,_=env
    with client_for(main) as c, ThreadPoolExecutor(44) as pool:
        with db._lock:
            tasks=[pool.submit(c.post,'/v1/access/check',json={'device_id':f'queued-device-{i}'}) for i in range(44)]
            until=time.monotonic()+5
            while time.monotonic()<until:
                with db._device_gate:
                    if db._device_pending:
                        break
                time.sleep(.01)
            assert db._device_pending
            with ThreadPoolExecutor(2) as other:
                admin=other.submit(c.get,'/v1/admin/stats')
                health=other.submit(c.get,'/health')
                assert admin.result(timeout=5).status_code==200
                assert health.result(timeout=5).json()['ok']
        assert all(t.result(timeout=10).status_code==200 for t in tasks)
