import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import lot64_install_backend as deploy

ROOT=Path(__file__).resolve().parents[1]
PATCHES=json.loads((ROOT/'scripts/lot64_backend_patch.json').read_text())

def lot64_source(name):
    # Rebuild the pre-LOT67 fixture so the legacy installer still tests its exact inputs.
    source=(ROOT/'backend/app'/name).read_text()
    for change in reversed(json.loads((ROOT/'scripts/lot67_backend_patch.json').read_text())):
        if change['file']==name:
            assert source.count(change['new'])==1
            source=source.replace(change['new'],change['old'][0],1)
    return source

class DeploymentTest(unittest.TestCase):
    def fixture(self,root):
        (root/'app').mkdir()
        for name in deploy.FILES:
            source=lot64_source(name)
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
                self.assertEqual(source,lot64_source(name)+'\n# live-only change\n')
                (root/'app'/name).write_text(source)
            self.assertEqual(deploy.merge(root,PATCHES),result)
            self.assertEqual((root/'app/reseller_panel.py').read_text(),'# Payment and VPN sentinel\n')
    def test_changes_inside_neighbouring_live_sections_are_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            name='admin_panel.py';p=root/'app'/name
            # Production reference differs here; neither change belongs to LOT64.
            changes=[("if(name==='codes'&&TOKEN)loadCodes().catch(()=>{});",''),
                     ('Les nouveaux tarifs s’actualisent automatiquement',
                      'Les nouveaux tarifs se synchronisent automatiquement')]
            source=p.read_text();expected=lot64_source(name)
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
            def run(*args,**kwargs):return json.dumps(hashes) if args[:2]==('docker','exec') and 'hashlib' in args[-1] else '[]'
            with patch.object(deploy,'run',side_effect=run),patch.object(deploy,'restart',side_effect=RuntimeError('test health failure')):
                with self.assertRaises(RuntimeError):deploy.install(ROOT/'scripts/lot64_backend_patch.json',root)
            self.assertTrue(all(p.read_bytes()==s for p,s in before.items()))

if __name__=='__main__':unittest.main()
