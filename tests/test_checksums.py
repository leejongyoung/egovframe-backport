import hashlib
import tempfile
import unittest
from pathlib import Path

from tools.checksums import compare, jar_path


class CacheVerificationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repository = Path(directory.name).resolve() / 'cache'
        self.relative = Path('org/example/lib/1.0/lib-1.0.jar')
        self.file = self.repository / self.relative
        self.file.parent.mkdir(parents=True)

    def result(self):
        return compare(self.repository, self.relative, hashlib.sha256(b'abc').hexdigest(), 3)

    def test_distinguishes_missing_truncation_and_same_size_change(self):
        self.assertEqual(self.result(), 'local-missing')
        self.file.write_bytes(b'ab')
        self.assertEqual(self.result(), 'size-mismatch')
        self.file.write_bytes(b'abd')
        self.assertEqual(self.result(), 'sha256-mismatch')
        self.file.write_bytes(b'abc')
        self.assertEqual(self.result(), 'match')

    def test_rejects_link_to_matching_file_outside_cache(self):
        outside = self.repository.parent / 'outside'
        outside.write_bytes(b'abc')
        self.file.symlink_to(outside)
        self.assertEqual(self.result(), 'outside-cache')

    def test_rejects_traversal_in_coordinates(self):
        for gav in [('org..example', 'lib', '1'), ('org', '../lib', '1'), ('org', 'lib', '/1')]:
            with self.subTest(gav=gav), self.assertRaises(ValueError):
                jar_path(*gav)
