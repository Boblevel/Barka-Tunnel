import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('download54', Path(__file__).with_name('lot54_download.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
SOURCE = '''server {
    listen 443 ssl;
    server_name api.rhaffservice.com;
    ssl_certificate /certificate.pem;
    location = /media/guide.mp4 { alias /var/www/media/guide.mp4; }
    location / {
        proxy_pass http://127.0.0.1:8085;
        proxy_set_header Host $host;
    }
}
server {
    listen 80;
    server_name api.rhaffservice.com;
    return 301 https://$host$request_uri;
}
'''

class DownloadTests(unittest.TestCase):
    def test_only_apk_location_changes_and_repeat_is_identical(self):
        for direct in (True, False):
            result = m.updated(SOURCE, direct)
            self.assertEqual(result.replace(m.block(direct)+'\n', ''), SOURCE)
            self.assertEqual(m.updated(result, direct), result)
            self.assertIn('location = /downloads/BarkaTunnel.apk', result)
            self.assertIn('must-revalidate', result)
            self.assertNotIn('immutable', result)

    def test_unknown_route_refused(self):
        with self.assertRaises(ValueError):
            m.updated(SOURCE.replace(':8085', ':9999'), True)
        with self.assertRaises(ValueError):
            m.updated(SOURCE.replace('location / {', 'location /downloads/ {'), True)

    def test_can_switch_delivery_without_changing_api(self):
        self.assertEqual(m.updated(m.updated(SOURCE, False), True), m.updated(SOURCE, True))

    def exercise_install(self, fail):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); conf=root/'api.conf'; apk=root/'app.apk'
            conf.write_text(SOURCE); apk.write_bytes(b'fake apk for isolated installer test')
            def commands(*args):
                if fail == 'syntax' and args == ('nginx', '-t') and m.BEGIN in conf.read_text():
                    raise RuntimeError('invalid config')
                return ''
            checks = [None, RuntimeError('bad range')] if fail == 'verification' else [None, None]
            with patch.multiple(m, CONF=conf, APK=apk, LOCK=root/'lock', BACKUPS=root/'backups'), \
                 patch.object(m, 'run', side_effect=commands), patch.object(m, 'verify', side_effect=checks), \
                 patch.object(m.time, 'sleep'), patch.object(m.os, 'fchown'):
                if fail:
                    with self.assertRaises(RuntimeError): m.install()
                    self.assertEqual(conf.read_text(), SOURCE)
                else:
                    m.install()
                    self.assertEqual(conf.read_text(), m.updated(SOURCE, False))
                self.assertEqual(next((root/'backups').glob('*/api.conf')).read_text(), SOURCE)
    def test_success_preserves_backup(self): self.exercise_install(None)
    def test_invalid_nginx_restores_original(self): self.exercise_install('syntax')
    def test_failed_download_restores_original(self): self.exercise_install('verification')

if __name__ == '__main__': unittest.main()
