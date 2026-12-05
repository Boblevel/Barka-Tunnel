"""Preload verified test SDKs sequentially, before Robolectric starts its tests."""
import hashlib
from pathlib import Path
import sys
import time
import urllib.request

VERSIONS = ('6.0.1_r3-robolectric-r1-i7', '9-robolectric-4913185-2-i7',
            '10-robolectric-5803371-i7', '13-robolectric-9030017-i7',
            '15-robolectric-12650502-i7')
REPOS = ('https://repo.maven.apache.org/maven2', 'https://repo1.maven.org/maven2')

def valid(path, digest):
    if not path.is_file(): return False
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha512').hexdigest() == digest

def prepare(root):
    for version in VERSIONS:
        folder = Path(root) / 'org/robolectric/android-all-instrumented' / version
        folder.mkdir(parents=True, exist_ok=True)
        for extension in ('pom', 'jar'):
            name = f'android-all-instrumented-{version}.{extension}'
            target = folder / name
            checksum = folder / (name + '.sha512')
            tokens = checksum.read_text(errors='replace').split() if checksum.is_file() else []
            digest = tokens[0].lower() if tokens else ''
            if len(digest) == 128 and valid(target, digest):
                print('Cache vérifié : ' + name, flush=True)
                continue
            partial = folder / (name + '.partial')
            for attempt in range(6):
                base = REPOS[attempt % len(REPOS)]
                url = base + '/org/robolectric/android-all-instrumented/' + version + '/' + name
                try:
                    with urllib.request.urlopen(url + '.sha512', timeout=60) as response:
                        digest = response.read(2048).decode('ascii').strip().split()[0].lower()
                    if len(digest) != 128 or any(c not in '0123456789abcdef' for c in digest):
                        raise ValueError('Empreinte SHA512 invalide')
                    with urllib.request.urlopen(url, timeout=120) as response, partial.open('wb') as output:
                        while chunk := response.read(1024 * 1024): output.write(chunk)
                    if not valid(partial, digest): raise ValueError('Téléchargement incomplet ou empreinte incorrecte')
                    partial.replace(target)
                    checksum.write_text(digest + '\n')
                    print('Dépendance vérifiée : ' + name, flush=True)
                    break
                except Exception as error:
                    partial.unlink(missing_ok=True)
                    print(f'Tentative {attempt+1}/6 : {name} : {error}', flush=True)
                    if attempt == 5: raise
                    time.sleep(min(5 * 2**attempt, 30))

if __name__ == '__main__': prepare(Path(sys.argv[1]))
