#!/usr/bin/env python3
"""Apply only reviewed VPN profile sections, preserving all other live code."""
import ast
import fcntl
import hashlib
import json
import os
import re
import time
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

FILES = {'apk_release.py', 'admin_ops.py', 'models.py', 'resellers.py', 'reseller_quotas.py', 'pricing.py', 'support_config.py', 'reseller_purchases.py', 'main.py', 'db.py', 'request_protection.py', 'services.py', 'reseller_access.py', 'reseller_panel.py', 'suggestions.py', 'admin_panel.py', 'vpn_profiles.py', 'vpn_drafts.py'}
ROOT = Path('/opt/Barka-Tunnel/backend')


def merge(root, patches):
    result = {}
    for number, patch in enumerate(patches, 1):
        name = patch['file']
        if name not in FILES:
            raise ValueError('Fichier non autorisé : '+name)
        path = root / 'app' / name
        if not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError('Fichier régulier requis : '+name)
        source = result.get(name, path.read_text())
        new = patch['new']
        if source.count(new) == 1:
            result[name] = source
            continue
        matches = [old for old in patch['old'] if source.count(old) == 1]
        if len(matches) != 1:
            fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
            raise ValueError(f'Source différente : {name}, bloc {number}, SHA256 {fingerprint}. Aucun fichier modifié.')
        result[name] = source.replace(matches[0], new, 1)
    for name, source in result.items():
        ast.parse(source, filename=name)
    return result


def replace(path, content):
    info = path.stat()
    fd, temp = tempfile.mkstemp(prefix='.lot67-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as out:
            out.write(content); out.flush(); os.fsync(out.fileno())
            os.fchown(out.fileno(), info.st_uid, info.st_gid)
            os.fchmod(out.fileno(), stat.S_IMODE(info.st_mode))
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def run(*args, root=ROOT):
    try:
        return subprocess.run(args, cwd=root, check=True, text=True, capture_output=True, timeout=600).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        # Never forward stderr, commands, headers or response bodies.
        reason = 'délai dépassé' if isinstance(exc, subprocess.TimeoutExpired) else f'code {exc.returncode}'
        if args[0] == 'curl':
            reason += ' ' + args[-1].split('8085')[-1]
        elif args[:2] == ('docker', 'compose') and args[2] in ('config','build','up'):
            reason += ' ' + args[2]
        elif args[:2] == ('docker', 'run'):
            marks = re.findall(r'^BARKA_STEP (import|startup|health|catalog|announcements|pricing|admin|stop|hashes)$',
                               str(exc.stdout or ''), re.M)
            reason += ' test isolé ' + (marks[-1] if marks else 'création')
        elif args[:2] == ('docker','exec') and '/v1/admin/stats' in args[-1]:
            reason += ' /v1/admin/stats'
        raise RuntimeError(f'{args[0]} {args[1] if args[0]=="docker" else ""} {reason}') from None


def backup_db(root, saved):
    """Create a consistent online snapshot outside the Docker build context."""
    import sqlite3
    from contextlib import closing
    mount = run('docker', 'inspect', '--format',
                '{{range .Mounts}}{{if eq .Destination "/app/data"}}{{.Source}}{{end}}{{end}}',
                'barka-backend', root=root).strip()
    db = Path(run('docker', 'exec', 'barka-backend', 'python', '-c',
                  'from app.config import settings; from pathlib import Path; print(Path(settings.database_path).resolve())',
                  root=root).strip())
    if not mount or not Path(mount).is_absolute() or '/app/data' not in map(str, db.parents):
        raise ValueError("Base persistante non reconnue. Arrêt avant modification.")
    volume = Path(mount).resolve()
    path = (volume / db.relative_to('/app/data')).resolve()
    if volume not in path.parents or not path.is_file():
        raise ValueError("Base persistante absente. Arrêt avant modification.")
    deadline = time.monotonic() + 90
    def progress(status, remaining, total):
        if time.monotonic() > deadline:
            raise TimeoutError("Sauvegarde SQLite trop longue. Aucun fichier déployé.")
    dest = saved/'database.sqlite3'
    dest.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as src, closing(sqlite3.connect(dest)) as dst:
        src.backup(dst, pages=512, progress=progress)
        if dst.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
            raise ValueError('Sauvegarde SQLite non validée.')
        dst.execute('SELECT device_id FROM devices LIMIT 0')


# This process never receives the production environment or the live volume.
SMOKE = """
import os, secrets, hashlib, json
from pathlib import Path
print('BARKA_STEP hashes', flush=True)
for name, digest in json.loads(os.environ['EXPECTED_SOURCES']).items():
    if hashlib.sha256((Path('app') / name).read_bytes()).hexdigest() != digest:
        raise RuntimeError('sources')
print('BARKA_STEP import', flush=True)
os.environ.update(ADMIN_TOKEN=secrets.token_hex(32), CODE_SECRET=secrets.token_hex(32))
from app.main import app
from fastapi.testclient import TestClient
print('BARKA_STEP startup', flush=True)
with TestClient(app) as c:
    for step, endpoint, key in [
        ('health','/health','ok'), ('catalog','/v1/vpn/catalog',None),
        ('announcements','/v1/announcements','messages'),
        ('pricing','/v1/pricing','subscription_payments_enabled'),
        ('admin','/v1/admin/session','authenticated'),
        ('admin','/v1/admin/suggestions?limit=1','unread'),
        ('admin','/v1/admin/support/config','whatsapp_number'),
        ('admin','/v1/admin/stats','devices')]:
        print('BARKA_STEP ' + step, flush=True)
        headers = {'X-Admin-Token':os.environ['ADMIN_TOKEN']} if step=='admin' else {}
        result = c.get(endpoint, headers=headers)
        result.raise_for_status()
        data = result.json()
        if key is None:
            ids = [v['network_id'] for v in data]
            if any(ids.count(k)!=1 for k in ('moov_bf_v2','orange_bf_v2','moov_bf_v3','orange_bf_v3')):
                raise RuntimeError(step)
        elif key not in data or (step=='health' and data[key] is not True) or (
                step=='announcements' and not isinstance(data[key],list)) or (
                step=='pricing' and not all(isinstance(data.get(k),bool) for k in (key,'reseller_payments_enabled'))):
            raise RuntimeError(step)
print('BARKA_STEP stop', flush=True)
"""


def preflight(root, saved, image, hashes):
    with tempfile.TemporaryDirectory(dir=saved, prefix='test-') as d:
        test_db = Path(d)/'test.db'
        test_db.touch(mode=0o600, exist_ok=False)
        shutil.copyfile(saved/'database.sqlite3',test_db)
        run('docker','run','--rm','--network','none','--pull','never',
            '--mount',f'type=bind,src={d},dst=/app/data',
            '-e','DATABASE_PATH=/app/data/test.db','-e','EXPECTED_SOURCES='+json.dumps(hashes),
            '--entrypoint','python',image,'-c',SMOKE,root=root)


def wait_ready(root):
    end = time.monotonic() + 180
    last = 'aucune réponse'
    while True:
        try:
            raw = run('curl','-fsS','--noproxy','*','--connect-timeout','3','--max-time','12',
                      'http://127.0.0.1:8085/health',root=root)
            if json.loads(raw).get('ok') is True:
                return
            last = 'état incorrect'
        except RuntimeError as error:
            last = str(error)
        except (ValueError, AttributeError):
            last = 'format incorrect'
        if time.monotonic() >= end:
            raise RuntimeError('Démarrage non confirmé sur /health, '+last)
        time.sleep(2)


def running_image(root):
    image = run('docker','inspect','-f','{{.Image}}','barka-backend',root=root).strip()
    if not re.fullmatch(r'sha256:[a-f0-9]{64}',image):
        raise RuntimeError('Image active non identifiée')
    return image


def activate(root, expected):
    run('docker','compose','up','-d','--no-build','--pull','never','--no-deps','barka-backend',root=root)
    if running_image(root) != expected:
        raise RuntimeError('Image active différente de la version attendue')
    wait_ready(root)


def restart(root, expected=None):
    if expected is not None:
        activate(root, expected)
    else:
        wait_ready(root)
    print('Santé confirmée. Contrôle du catalogue, des annonces et des tarifs.',flush=True)
    profiles = json.loads(run('curl','-fsS','--noproxy','*','--max-time','10',
                              'http://127.0.0.1:8085/v1/vpn/catalog',root=root))
    ids = [p['network_id'] for p in profiles]
    if any(ids.count(k) != 1 for k in ('moov_bf_v2','orange_bf_v2','moov_bf_v3','orange_bf_v3')):
        raise RuntimeError('Catalogue V2/V3 incomplet')
    feed = json.loads(run('curl','-fsS','--noproxy','*','--max-time','10',
                          'http://127.0.0.1:8085/v1/announcements',root=root))
    if not isinstance(feed.get('messages'), list):
        raise RuntimeError('Notifications indisponibles')
    catalog = json.loads(run('curl','-fsS','--noproxy','*','--max-time','10',
                            'http://127.0.0.1:8085/v1/pricing',root=root))
    if not all(isinstance(catalog.get(k), bool) for k in ('subscription_payments_enabled','reseller_payments_enabled')):
        raise RuntimeError('Contrôle des achats indisponible')


    print('Contrôle de la connexion admin.',flush=True)
    # Exercise the login query without exporting credentials or returning customer data.
    check = """from app.config import settings
import http.client, json
conn = http.client.HTTPConnection('127.0.0.1', 8085, timeout=10)
for path, key in [('/v1/admin/session','authenticated'), ('/v1/admin/stats','devices'),
                  ('/v1/admin/suggestions?limit=1','unread')]:
    conn.request('GET', path, headers={'X-Admin-Token': settings.admin_token})
    res = conn.getresponse()
    if res.status != 200 or key not in json.loads(res.read()):
        raise SystemExit(1)
conn.close()
"""
    run('docker','exec','barka-backend','python','-c',check,root=root)


def install(manifest, root=ROOT):
    patches=json.loads(Path(manifest).read_text())
    for name in ('.env','docker-compose.yml','Dockerfile'):
        if not (root/name).is_file(): raise ValueError('Installation backend non reconnue : '+name)
    fd=os.open('/tmp/barka-backend-deploy.lock',os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        merged=merge(root,patches)
        before={name:(root/'app'/name).read_text() for name in merged}
        changed={name:source for name,source in merged.items() if source!=before[name]}
        # Do not silently deploy stale disk sources over a newer running container.
        probe='import hashlib,json; from pathlib import Path; print(json.dumps({n:hashlib.sha256((Path("/app/app")/n).read_bytes()).hexdigest() for n in '+repr(sorted(merged))+'}))'
        live=json.loads(run('docker','exec','barka-backend','python','-c',probe,root=root))
        for name,source in before.items():
            if live.get(name)!=hashlib.sha256(source.encode()).hexdigest():
                raise ValueError('Sources disque/conteneur différentes : '+name+' ; arrêt sans modification.')
        if not changed:
            restart(root)
            print('Correctifs panel déjà installés et vérifiés.');return
        backups=root.parent/'backups';backups.mkdir(mode=0o700,exist_ok=True)
        saved=Path(tempfile.mkdtemp(prefix='lot67-panel-',dir=backups))
        for name in changed: shutil.copy2(root/'app'/name,saved/name)
        backup_db(root, saved)
        print('Sauvegarde panel : '+str(saved),flush=True)
        if any((root/'app'/name).read_text()!=text for name,text in before.items()):
            raise ValueError('Source modifiée pendant la sauvegarde. Aucun fichier remplacé.')
        old_image = running_image(root)
        tag = run('docker','compose','config','--images','barka-backend',root=root).strip()
        if not re.fullmatch(r'[a-z0-9][a-z0-9_.:/-]*',tag):
            raise RuntimeError('Image Compose ambiguë, arrêt sans bascule.')
        def tagged():
            return run('docker','image','inspect','-f','{{.Id}}',tag,root=root).strip()
        if tagged() != old_image:
            raise RuntimeError('Image Compose différente du service actif, arrêt sans bascule.')
        run('docker','image','tag',old_image,'barka-backup:'+saved.name,root=root)
        (saved/'image.txt').write_text(old_image+'\n')
        if any((root/'app'/name).read_text()!=text for name,text in before.items()):
            raise ValueError('Source modifiée pendant les contrôles. Aucun fichier remplacé.')
        switched = False
        written = []
        try:
            for name,source in changed.items():
                replace(root/'app'/name,source)
                written.append(name)
            print('Construction sans arrêter le backend actif.', flush=True)
            run('docker','compose','build','barka-backend',root=root)
            candidate = tagged()
            if not re.fullmatch(r'sha256:[a-f0-9]{64}',candidate) or candidate == old_image:
                raise RuntimeError('Nouvelle image non confirmée.')
            print('Test isolé sur une copie temporaire de la sauvegarde.',flush=True)
            preflight(root,saved,candidate,{n:hashlib.sha256(s.encode()).hexdigest() for n,s in merged.items()})
            if running_image(root)!=old_image or tagged()!=candidate:
                raise RuntimeError('Image modifiée pendant les tests.')
            if any((root/'app'/name).read_text()!=text for name,text in merged.items()):
                raise RuntimeError('Fichier modifié pendant les tests.')
            print('Test isolé réussi. Bascule et contrôle du backend.',flush=True)
            switched = True
            restart(root,candidate)
        except BaseException as error:
            print('Échec de la phase de publication. '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__),flush=True)
            for name in written:
                path=root/'app'/name
                if path.read_text()==changed[name]:
                    replace(path,before[name])
                else:
                    print('Modification concurrente préservée dans '+name,flush=True)
            run('docker','image','tag',old_image,tag,root=root)
            if switched:
                print('Rétablissement de l’image précédente sans reconstruction.',flush=True)
                activate(root,old_image)
                print('Ancienne image et santé locale confirmées.',flush=True)
            else:
                print('Aucune bascule du service.',flush=True)
            raise
        print('LOT67 : panel installé, santé et accès admin vérifiés.',flush=True)


if __name__=='__main__':
    try: install(sys.argv[1])
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        sys.exit('Publication interrompue. Contrôler Docker et la santé de l’API sur le VPS.')
    except Exception as exc:
        # Never print subprocess stderr that might contain environment credentials.
        sys.exit('Publication panel arrêtée : '+(str(exc) if type(exc) in (RuntimeError, ValueError) else type(exc).__name__))
