import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from tools import jar_compare
from verification.runtime.repro51 import run


class CopyTest(unittest.TestCase):
    def setUp(self):
        root = run.BUILD / 'phase12/36'
        root.mkdir(parents=True, exist_ok=True)
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory(dir=root))) / 'sample.jar'
        self.original = self.archive()

    def archive(self, *, data=b'payload', mode=0o755, skew=False):
        entry = ZipInfo('script.sh', (2026, 1, 1, 0, 0, 0))
        entry.create_system = 3
        entry.external_attr = (0o100000 | mode) << 16
        with ZipFile(self.path, 'w') as jar:
            jar.writestr(entry, data)
        if skew:
            # 같은 중앙 시각으로도 로컬 헤더만 2초 다를 수 있다.
            with self.path.open('r+b') as stream:
                stream.seek(10)
                stream.write(b'\x01')
        return jar_compare.inventory(self.path)

    def test_same_drift_in_both_copies_is_not_a_repeat(self):
        with self.assertRaisesRegex(ValueError, '파일 내용'):
            run.check_copy(self.original, self.archive(data=b'changed'), 1767225601)

    def test_dropped_execute_bit(self):
        with self.assertRaisesRegex(ValueError, '권한'):
            run.check_copy(self.original, self.archive(mode=0o644), 1767225601)

    def test_local_timestamp_skew(self):
        with self.assertRaisesRegex(ValueError, '시각'):
            run.check_copy(self.original, self.archive(skew=True), 1767225601)
