import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import urllib.error
from unittest.mock import patch
import prepare_runtime as runtime


class RuntimeTest(unittest.TestCase):
    @patch.object(runtime.time, 'sleep')
    @patch.object(runtime.urllib.request, 'urlopen')
    def test_retry_integrity_and_cache(self, fetch, pause):
        data = b'fixture'
        with tempfile.TemporaryDirectory() as root, patch.object(runtime, 'DIGESTS', {'jar': hashlib.sha256(data).hexdigest()}):
            fetch.side_effect = [urllib.error.HTTPError('fixture', 429, 'limit', {}, None),
                                 io.BytesIO(b'truncated'), io.BytesIO(data)]
            runtime.prepare(root)
            runtime.prepare(root)
            self.assertEqual(fetch.call_count, 3)
            self.assertEqual(len({c.args[0] for c in fetch.call_args_list}), 3)
            self.assertEqual(pause.call_count, 2)
            target = next(Path(root).rglob('*.jar'))
            self.assertEqual(target.read_bytes(), data)
            target.write_bytes(b'corrupt')
            fetch.side_effect = [io.BytesIO(data)]
            runtime.prepare(root)
            self.assertEqual(target.read_bytes(), data)

    @patch.object(runtime.time, 'sleep')
    @patch.object(runtime.urllib.request, 'urlopen')
    def test_failure_blocks_tests(self, fetch, pause):
        with tempfile.TemporaryDirectory() as root:
            fetch.side_effect = lambda *a, **kw: io.BytesIO(b'bad')
            with self.assertRaises(ValueError):
                runtime.prepare(root)
            self.assertEqual(fetch.call_count, 6)
            self.assertFalse(any(p.is_file() for p in Path(root).rglob('*')))


if __name__ == '__main__':
    unittest.main()
