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
        (root/'app/reseller_panel.py').write_text('# Payment and VPN sentinel\n')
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
            self.assertEqual((root/'app/reseller_panel.py').read_text(),'# Payment and VPN sentinel\n')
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
                if args[:2]==('docker','inspect'):return str(data)
                if args[:2]==('docker','exec'):
                    return json.dumps(hashes) if 'hashlib' in args[-1] else '/app/data/barka.db'
                return '[]'
            with patch.object(deploy,'run',side_effect=run),patch.object(deploy,'restart',side_effect=RuntimeError('test health failure')):
                with self.assertRaises(RuntimeError):deploy.install(ROOT/'scripts/lot67_backend_patch.json',root)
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

    def test_unmounted_database_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(deploy,'run',side_effect=['','/app/data/barka.db']):
                with self.assertRaises(ValueError):deploy.backup_db(Path(d),Path(d))
            self.assertFalse(list(Path(d).iterdir()))

if __name__=='__main__':unittest.main()
