#!/usr/bin/env python3
"""Apply only reviewed VPN profile sections, preserving all other live code."""
import ast
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

FILES = {'db.py', 'request_protection.py', 'services.py', 'reseller_access.py', 'suggestions.py', 'admin_panel.py', 'vpn_profiles.py', 'vpn_drafts.py'}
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
    return subprocess.run(args, cwd=root, check=True, text=True, capture_output=True, timeout=600).stdout


def backup_db(root, saved):
    """Create a consistent online snapshot outside the Docker build context."""
    import sqlite3
    import time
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


def restart(root):
    run('docker','compose','up','-d','--build','--no-deps','barka-backend',root=root)
    raw = run('curl','-fsS','--noproxy','*','--retry','12','--retry-delay','2','--retry-all-errors',
              '--connect-timeout','5','--max-time','10','http://127.0.0.1:8085/health',root=root)
    if not json.loads(raw).get('ok'):
        raise RuntimeError('Contrôle santé du backend échoué')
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


    # Exercise the login query without exporting credentials or returning customer data.
    check = """from app.config import settings
import http.client, json
conn = http.client.HTTPConnection('127.0.0.1', 8085, timeout=10)
conn.request('GET', '/v1/admin/stats', headers={'X-Admin-Token': settings.admin_token})
res = conn.getresponse()
if res.status != 200 or 'devices' not in json.loads(res.read()):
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
            print('Correctifs panel déjà installés.');return
        backups=root.parent/'backups';backups.mkdir(mode=0o700,exist_ok=True)
        saved=Path(tempfile.mkdtemp(prefix='lot67-panel-',dir=backups))
        for name in changed: shutil.copy2(root/'app'/name,saved/name)
        if 'db.py' in changed:
            backup_db(root, saved)
        print('Sauvegarde panel : '+str(saved),flush=True)
        if any((root/'app'/name).read_text()!=text for name,text in before.items()):
            raise ValueError('Source modifiée pendant la sauvegarde. Aucun fichier remplacé.')
        try:
            for name,source in changed.items(): replace(root/'app'/name,source)
            restart(root)
        except BaseException:
            for name in changed: replace(root/'app'/name,before[name])
            run('docker','compose','up','-d','--build','--no-deps','barka-backend',root=root)
            raise
        print('LOT67 : éditeur de protocoles installé et santé vérifiée.',flush=True)


if __name__=='__main__':
    try: install(sys.argv[1])
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        sys.exit('Publication interrompue. Contrôler Docker et la santé de l’API sur le VPS.')
    except Exception as exc:
        # Never print subprocess stderr that might contain environment credentials.
        sys.exit('Publication panel arrêtée : '+str(exc))
