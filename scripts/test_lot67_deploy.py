import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import lot67_install_backend as deploy

ROOT=Path(__file__).resolve().parents[1]
PATCHES=json.loads((ROOT/'scripts/lot67_backend_patch.json').read_text())

class DeploymentTest(unittest.TestCase):
    def fixture(self,root):
        (root/'app').mkdir()
        for name in deploy.FILES:
            source=(ROOT/'backend/app'/name).read_text()
            for change in reversed(PATCHES):
                if change['file']==name:
                    assert source.count(change['new'])==1
                    source=source.replace(change['new'],change['old'][0],1)
            (root/'app'/name).write_text(source)
        (root/'app/payment_gateway.py').write_text('# Payment and VPN sentinel\n')
        for name in ('.env','docker-compose.yml','Dockerfile'):(root/name).write_text('unchanged\n')
    def test_patch_preserves_unrelated_changes_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            for name in deploy.FILES:
                p=root/'app'/name;p.write_text(p.read_text()+'\n# live-only change\n')
            result=deploy.merge(root,PATCHES)
            for name,source in result.items():
                self.assertEqual(source,(ROOT/'backend/app'/name).read_text()+'\n# live-only change\n')
                (root/'app'/name).write_text(source)
            self.assertEqual(deploy.merge(root,PATCHES),result)
            self.assertEqual((root/'app/payment_gateway.py').read_text(),'# Payment and VPN sentinel\n')
    def test_changes_inside_neighbouring_live_sections_are_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            name='admin_panel.py';p=root/'app'/name
            # Production reference differs here; neither change belongs to LOT67.
            changes=[("if(name==='codes'&&TOKEN)loadCodes().catch(()=>{});",''),
                     ('Les nouveaux tarifs s’actualisent automatiquement',
                      'Les nouveaux tarifs se synchronisent automatiquement')]
            source=p.read_text();expected=(ROOT/'backend/app'/name).read_text()
            for old,new in changes:
                self.assertEqual(source.count(old),1)
                source=source.replace(old,new,1);expected=expected.replace(old,new,1)
            p.write_text(source)
            result=deploy.merge(root,PATCHES)
            self.assertEqual(result[name],expected)
            for filename,text in result.items():(root/'app'/filename).write_text(text)
            self.assertEqual(deploy.merge(root,PATCHES),result)
    def test_unknown_source_is_rejected_without_writing(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            p=root/'app/admin_panel.py';p.write_text('unknown')
            before={p:p.read_bytes() for p in root.rglob('*') if p.is_file()}
            with self.assertRaises(ValueError):deploy.merge(root,PATCHES)
            self.assertTrue(all(p.read_bytes()==s for p,s in before.items()))
    def test_failed_restart_restores_panel_files(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'backend';root.mkdir();self.fixture(root)
            before={p:p.read_bytes() for p in root.rglob('*') if p.is_file()}
            hashes={n:hashlib.sha256((root/'app'/n).read_bytes()).hexdigest() for n in deploy.FILES}
            import sqlite3
            data=root/'data'
            data.mkdir()
            db=sqlite3.connect(data/'barka.db')
            self.addCleanup(db.close)
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('CREATE TABLE devices(device_id TEXT)')
            db.execute("INSERT INTO devices VALUES ('fixture')")
            db.commit()
            def run(*args,**kwargs):
                if args[:3]==('docker','inspect','-f'):return 'sha256:'+'1'*64
                if args[:2]==('docker','inspect'):return str(data)
                if args[:3]==('docker','compose','config'):return 'backend-barka-backend'
                if args[:3]==('docker','image','inspect'):return 'sha256:'+next(tags)*64
                if args[:3]==('docker','compose','up'):
                    self.assertIn('--no-build',args)
                    actions.append('restore')
                if args[0]=='curl':return '{"ok":true}'
                if args[:2]==('docker','exec'):
                    return json.dumps(hashes) if 'hashlib' in args[-1] else '/app/data/barka.db'
                return '[]'
            tags=iter('122')
            actions=[]
            with patch.object(deploy,'run',side_effect=run),patch.object(deploy,'restart',side_effect=RuntimeError('test health failure')):
                with self.assertRaisesRegex(RuntimeError,'test health failure'):deploy.install(ROOT/'scripts/lot67_backend_patch.json',root)
            self.assertEqual(actions,['restore'])
            self.assertTrue(all(p.read_bytes()==s for p,s in before.items()))

            snapshot,=list(root.parent.glob('backups/*/database.sqlite3'))
            self.assertEqual(snapshot.stat().st_mode & 0o777,0o600)
            copy=sqlite3.connect(snapshot)
            self.addCleanup(copy.close)
            self.assertEqual(copy.execute('SELECT * FROM devices').fetchall(),[('fixture',)])
            self.assertEqual(db.execute('SELECT * FROM devices').fetchall(),[('fixture',)])

    def test_deployed_youtube_and_timerless_layout(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            name='admin_panel.py'
            s=(ROOT/'backend/app'/name).read_text()
            for change in reversed(PATCHES):
                if change['file']==name:
                    old=change['old'][0]
                    if any(key in change['new'] for key in ('Réception des messages','async function refreshAll(initialStats)','let redeemExpiryTimer;')):
                        old=next(v for v in change['old'] if ('Guides vidéo YouTube' in v or
                            'async function loadVideoGuides(){try' in v or v.startswith('async function loadCodes(){')))
                    s=s.replace(change['new'],old,1)
            self.assertIn('Guides vidéo YouTube',s)
            self.assertNotIn('redeemExpiryTimer',s)
            (root/'app'/name).write_text(s)
            expected=(ROOT/'backend/app'/name).read_text()
            result=deploy.merge(root,PATCHES)
            self.assertEqual(result[name],expected)
            for key,source in result.items():(root/'app'/key).write_text(source)
            self.assertEqual(deploy.merge(root,PATCHES),result)

    def test_isolated_test_never_uses_original_volume(self):
        with tempfile.TemporaryDirectory() as d:
            saved=Path(d)
            original=saved/'database.sqlite3'
            original.write_bytes(b'private')
            def simulate(*args,root):
                self.assertEqual(args[args.index('--network')+1],'none')
                self.assertNotIn('--env-file',args)
                copy=Path(args[args.index('--mount')+1].split('src=')[1].split(',')[0])/'test.db'
                self.assertEqual(copy.read_bytes(),b'private')
                copy.write_bytes(b'changed')
                raise RuntimeError('isolated failure')
            with patch.object(deploy,'run',side_effect=simulate):
                with self.assertRaisesRegex(RuntimeError,'isolated failure'):
                    deploy.preflight(saved,saved,'image',{})
            self.assertEqual(list(saved.iterdir()),[original])
            self.assertEqual(original.read_bytes(),b'private')

    def test_preflight_failure_keeps_container_and_files(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'backend';root.mkdir();self.fixture(root)
            before={p:p.read_bytes() for p in root.rglob('*') if p.is_file()}
            hashes={n:hashlib.sha256((root/'app'/n).read_bytes()).hexdigest() for n in deploy.FILES}
            tags=iter('12')
            calls=[]
            def run(*args,root):
                calls.append(args)
                if args[:2]==('docker','exec'):return json.dumps(hashes)
                if args[:2]==('docker','inspect'):return 'sha256:'+'1'*64
                if args[:3]==('docker','compose','config'):return 'backend-barka-backend'
                if args[:3]==('docker','image','inspect'):return 'sha256:'+next(tags)*64
            with patch.object(deploy,'run',side_effect=run),patch.object(deploy,'backup_db'),patch.object(deploy,'preflight',side_effect=RuntimeError('smoke')):
                with self.assertRaisesRegex(RuntimeError,'smoke'):
                    deploy.install(ROOT/'scripts/lot67_backend_patch.json',root)
            self.assertTrue(all(p.read_bytes()==s for p,s in before.items()))
            self.assertFalse(any(a[:3]==('docker','compose','up') for a in calls))
            self.assertEqual(calls[-1],('docker','image','tag','sha256:'+'1'*64,'backend-barka-backend'))

    def test_success_only_switches_after_real_preflight(self):
        import hashlib, subprocess, os, sys
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'backend';root.mkdir();self.fixture(root)
            hashes={n:hashlib.sha256((root/'app'/n).read_bytes()).hexdigest() for n in deploy.FILES}
            tags=iter('122')
            steps=[]
            def run(*args,root):
                if args[:2]==('docker','exec'):
                    if 'hashlib' in args[-1]:return json.dumps(hashes)
                    steps.append('admin')
                    return ''
                if args[:2]==('docker','inspect'):return 'sha256:'+('2' if 'up' in steps else '1')*64
                if args[:3]==('docker','compose','config'):return 'backend-barka-backend'
                if args[:3]==('docker','image','inspect'):return 'sha256:'+next(tags)*64
                if args[:3]==('docker','compose','build'):steps.append('build')
                if args[:2]==('docker','run'):
                    db=Path(args[args.index('--mount')+1].split('src=')[1].split(',')[0])/'test.db'
                    expected=next(a.split('=',1)[1] for a in args if a.startswith('EXPECTED_SOURCES='))
                    subprocess.run([sys.executable,'-c',args[-1]],env=dict(os.environ,EXPECTED_SOURCES=expected,DATABASE_PATH=str(db)),cwd=ROOT/'backend',capture_output=True,check=True)
                    steps.append('test')
                if args[:3]==('docker','compose','up'):steps.append('up')
                if args[0]=='curl':
                    if args[-1].endswith('health'):return '{"ok":true}'
                    if args[-1].endswith('catalog'):return json.dumps([dict(network_id=n+'_bf_v'+i) for n in ('orange','moov') for i in ('2','3')])
                    if args[-1].endswith('announcements'):return '{"messages":[]}'
                    if args[-1].endswith('pricing'):return '{"subscription_payments_enabled":true,"reseller_payments_enabled":false}'
            def fake_db(root,saved):(saved/'database.sqlite3').touch()
            with patch.object(deploy,'run',side_effect=run),patch.object(deploy,'backup_db',side_effect=fake_db):
                deploy.install(ROOT/'scripts/lot67_backend_patch.json',root)
            self.assertEqual(steps,['build','test','up','admin'])
            for n in deploy.FILES:self.assertEqual((root/'app'/n).read_bytes(),(ROOT/'backend/app'/n).read_bytes())

    def test_failure_only_returns_known_markers(self):
        import subprocess
        error=subprocess.CalledProcessError(1,['private'],output='private\nBARKA_STEP import\nBARKA_STEP admin\n',stderr='password')
        with patch.object(subprocess,'run',side_effect=error):
            with self.assertRaises(RuntimeError) as e:deploy.run('docker','run','secret')
        self.assertEqual(str(e.exception),'docker run code 1 test isolé admin')

    def test_readiness_and_timeout(self):
        with patch.object(deploy,'run',side_effect=[RuntimeError('reset'),'{"ok":false}','{"ok":true}']),patch.object(deploy.time,'sleep') as sleep:
            deploy.wait_ready(ROOT)
            self.assertEqual(sleep.call_count,2)
        with patch.object(deploy,'run',return_value='{}'),patch.object(deploy.time,'monotonic',side_effect=[0,181]):
            with self.assertRaisesRegex(RuntimeError,'/health'):deploy.wait_ready(ROOT)

    def test_real_preflight_routes(self):
        import os, sys, subprocess
        with tempfile.TemporaryDirectory() as d:
            env=dict(os.environ,DATABASE_PATH=str(Path(d)/'test.db'),EXPECTED_SOURCES='{}')
            result=subprocess.run([sys.executable,'-c',deploy.SMOKE],cwd=ROOT/'backend',env=env,capture_output=True,text=True,check=True)
            self.assertIn('BARKA_STEP admin',result.stdout)
            self.assertIn('BARKA_STEP stop',result.stdout)

    def test_unmounted_database_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(deploy,'run',side_effect=['','/app/data/barka.db']):
                with self.assertRaises(ValueError):deploy.backup_db(Path(d),Path(d))
            self.assertFalse(list(Path(d).iterdir()))

if __name__=='__main__':unittest.main()
