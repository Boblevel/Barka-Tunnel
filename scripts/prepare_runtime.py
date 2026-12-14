"""Fetch only the native Robolectric runtime used by LOT67."""
from pathlib import Path
import hashlib
import http.client
import urllib.error
import sys
import time
import urllib.request

MODULE = 'org/robolectric/nativeruntime-dist-compat/1.0.16'
DIGESTS = {
    'pom': '053dc5be36c03495d157186588b73952f4098cb9890f75cbd6ee26e36fd83d04',
    'jar': '2f4e879b00eed634d0e43353ecff80db4d5ce24b3b213d1e6053cb21b0ced10f',
}
SOURCES = ('https://maven-central.storage-download.googleapis.com/maven2',
           'https://repo.maven.apache.org/maven2', 'https://repo1.maven.org/maven2')


def valid(path, digest):
    if not path.is_file():
        return False
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest() == digest


def prepare(root):
    directory = Path(root) / MODULE
    directory.mkdir(parents=True, exist_ok=True)
    for ext, digest in DIGESTS.items():
        name = 'nativeruntime-dist-compat-1.0.16.' + ext
        target = directory / name
        if not valid(target, digest):
            part = directory / (name + '.partial')
            for attempt in range(6):
                url = f'{SOURCES[attempt % len(SOURCES)]}/{MODULE}/{name}'
                try:
                    with urllib.request.urlopen(url, timeout=90) as src, part.open('wb') as out:
                        while chunk := src.read(1024 * 1024):
                            out.write(chunk)
                    if not valid(part, digest):
                        raise ValueError('SHA-256 incorrect')
                    part.replace(target)
                    break
                except (OSError, ValueError, urllib.error.URLError, http.client.HTTPException) as exc:
                    part.unlink(missing_ok=True)
                    print(f'{url} tentative {attempt+1}/6 : {exc}', flush=True)
                    if attempt == 5:
                        raise
                    time.sleep(min(5 * 2**attempt, 30))
        print('SHA-256 vérifié • ' + name, flush=True)


if __name__ == '__main__':
    prepare(sys.argv[1])
