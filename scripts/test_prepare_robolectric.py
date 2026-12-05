import hashlib, io, tempfile, unittest, urllib.error
from pathlib import Path
from unittest.mock import patch
import prepare_robolectric as loader

class DownloadTest(unittest.TestCase):
    def test_rate_limit_retry_and_valid_cache(self):
        data=b'verified test artifact';digest=hashlib.sha512(data).hexdigest();calls=[]
        def fetch(url,**kwargs):
            calls.append(url)
            if len(calls)==1:raise urllib.error.HTTPError(url,429,'rate limit',None,None)
            return io.BytesIO(digest.encode() if url.endswith('.sha512') else data)
        with tempfile.TemporaryDirectory() as d,patch.object(loader,'VERSIONS',('fixture',)),patch.object(loader.urllib.request,'urlopen',side_effect=fetch),patch.object(loader.time,'sleep'):
            loader.prepare(Path(d));self.assertGreater(len(calls),4)
            before=len(calls);loader.prepare(Path(d));self.assertEqual(len(calls),before)
    def test_wrong_checksum_never_installs_file(self):
        def fetch(url,**kwargs):return io.BytesIO(b'0'*128 if url.endswith('.sha512') else b'bad')
        with tempfile.TemporaryDirectory() as d,patch.object(loader,'VERSIONS',('fixture',)),patch.object(loader.urllib.request,'urlopen',side_effect=fetch),patch.object(loader.time,'sleep'):
            with self.assertRaises(ValueError):loader.prepare(Path(d))
            self.assertFalse(list(Path(d).rglob('*.pom')))
            self.assertFalse(list(Path(d).rglob('*.partial')))
if __name__=='__main__':unittest.main()
