#!/usr/bin/env python3
"""Configure only the public APK route, preserving all other services."""
import fcntl
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

CONF = Path('/etc/nginx/conf.d/barka-api-com.conf')
APK = Path('/opt/Barka-Tunnel/backend/data/releases/BarkaTunnel.apk')
URL = 'https://api.rhaffservice.com/downloads/BarkaTunnel.apk'
BACKUPS = Path('/opt/Barka-Tunnel/backups')
LOCK = Path('/tmp/barka-backend-deploy.lock')
BEGIN = '    # BEGIN BARKA APK DOWNLOAD\n'
END = '    # END BARKA APK DOWNLOAD\n'


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=30).stdout


def block(direct):
    delivery = (f'        alias {APK};\n        sendfile on;\n        tcp_nopush on;\n'
                if direct else
                '        proxy_pass http://127.0.0.1:8085;\n'
                '        proxy_http_version 1.1;\n'
                '        proxy_set_header Host $host;\n'
                '        proxy_set_header X-Real-IP $remote_addr;\n'
                '        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;\n'
                '        proxy_set_header X-Forwarded-Proto $scheme;\n'
                '        proxy_buffering off;\n'
                '        proxy_max_temp_file_size 0;\n'
                '        proxy_read_timeout 120s;\n'
                '        proxy_hide_header Cache-Control;\n'
                '        proxy_hide_header Content-Disposition;\n')
    return BEGIN + '    location = /downloads/BarkaTunnel.apk {\n' + delivery + '''        default_type application/vnd.android.package-archive;
        limit_rate 0;
        send_timeout 120s;
        gzip off;
        add_header Cache-Control "public, max-age=0, must-revalidate";
        add_header Content-Disposition 'attachment; filename="BarkaTunnel.apk"';
        add_header X-Content-Type-Options nosniff always;
        add_header X-Frame-Options DENY always;
    }
''' + END


def updated(source, direct):
    if BEGIN in source or END in source:
        if source.count(BEGIN) != 1 or source.count(END) != 1:
            raise ValueError('Marqueurs de téléchargement inattendus.')
        start = source.index(BEGIN)
        end = source.index(END, start) + len(END)
        return source[:start] + block(direct) + source[end:]
    # Match only the supplied API configuration. Never edit a generic location.
    if len(re.findall(r'^\s*server_name api\.rhaffservice\.com;', source, re.M)) != 2:
        raise ValueError('Configuration API différente ; aucun remplacement automatique.')
    needle = '    location / {\n        proxy_pass http://127.0.0.1:8085;'
    if source.count(needle) != 1 or '/downloads/' in source:
        raise ValueError('Route API différente ; configuration conservée.')
    return source.replace(needle, block(direct) + '\n' + needle, 1)


def atomic(path, data, info):
    fd, name = tempfile.mkstemp(prefix='.barka-download-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            os.fchmod(stream.fileno(), info.st_mode & 0o7777)
            os.fchown(stream.fileno(), info.st_uid, info.st_gid)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def verify():
    expected = hashlib.sha256(APK.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix='barka-download-verify-') as folder:
        result = Path(folder) / 'apk'
        headers = Path(folder) / 'headers'
        common = ['curl', '--fail', '--silent', '--show-error', '--noproxy', '*',
                  '--resolve', 'api.rhaffservice.com:443:127.0.0.1',
                  '--connect-timeout', '10', '--max-time', '120',
                  '--max-filesize', '134217728']
        subprocess.run(common + ['-o', str(result), URL + '?verification=' + str(time.time_ns())], check=True, timeout=130)
        if hashlib.sha256(result.read_bytes()).hexdigest() != expected:
            raise ValueError('Le téléchargement ne correspond pas à l’APK installé.')
        subprocess.run(common + ['--range', '0-1023', '-D', str(headers), '-o', str(result),
                                URL + '?verification=' + str(time.time_ns())], check=True, timeout=130)
        if result.read_bytes() != APK.read_bytes()[:1024] or not re.search(r'^HTTP/\S+ 206\b', headers.read_text(), re.M):
            raise ValueError('Reprise HTTP Range invalide.')


def install():
    descriptor = os.open(LOCK, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if CONF.is_symlink() or not CONF.is_file() or not APK.is_file():
            raise ValueError('Configuration ou APK absent/inattendu.')
        original = CONF.read_bytes()
        info = CONF.stat()
        source = original.decode()
        config = run('nginx', '-T')
        user = re.search(r'^\s*user\s+([A-Za-z_][A-Za-z0-9_-]*)(?:\s+[^;]+)?;', config, re.M)
        direct = False
        if user and shutil.which('runuser'):
            direct = subprocess.run(['runuser', '-u', user.group(1), '--', 'test', '-r', str(APK)], timeout=10).returncode == 0
        replacement = updated(source, direct).encode()
        # Validate the existing route before touching its configuration.
        verify()
        if replacement == original:
            print('Route APK déjà configurée ; contenu et reprise vérifiés.')
            return
        backups = BACKUPS
        backups.mkdir(mode=0o700, parents=True, exist_ok=True)
        backup = Path(tempfile.mkdtemp(prefix='download-', dir=backups)) / CONF.name
        shutil.copy2(CONF, backup)
        try:
            atomic(CONF, replacement, info)
            run('nginx', '-t')
            run('systemctl', 'reload', 'nginx')
            time.sleep(1)
            verify()
        except Exception:
            atomic(CONF, original, info)
            run('nginx', '-t')
            run('systemctl', 'reload', 'nginx')
            raise
        print('Route APK : ' + ('fichier direct Nginx' if direct else 'flux backend sans fichier temporaire') + '; SHA256 et reprise HTTP vérifiés.')
        print('Sauvegarde : ' + str(backup))


if __name__ == '__main__':
    install()
