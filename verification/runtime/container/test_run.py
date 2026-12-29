import io
import tarfile
import tempfile
import unittest
from pathlib import Path

from verification.runtime.container.run import FINGERPRINTS, unpack


class PairOutputTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dest = Path(temp.name) / 'a'
        self.dest.mkdir()

    def archive(self, name, *, link=False):
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w') as archive:
            for key, data in [('maven.exit', b'1\n'), *((key, b'a' * 64) for key in FINGERPRINTS)]:
                member = tarfile.TarInfo(key)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
            member = tarfile.TarInfo(name)
            if link:
                member.type = tarfile.SYMTYPE
                member.linkname = '../outside'
            archive.addfile(member)
        stream.seek(0)
        return stream

    def test_partial_result_survives_maven_failure(self):
        name = 'source/Boot/org.egovframe.boot.starter.access/target/egovframe-boot-starter-access-5.1.0.jar'
        unpack(self.archive(name), self.dest, 1)
        self.assertTrue((self.dest / name).is_file())

    def test_no_parent_write(self):
        with self.assertRaises(ValueError):
            unpack(self.archive('../outside'), self.dest, 1)
        self.assertFalse((self.dest.parent / 'outside').exists())

    def test_no_link_even_at_allowed_path(self):
        with self.assertRaises(ValueError):
            unpack(self.archive('source/pom.xml', link=True), self.dest, 1)

    def test_docker_success_does_not_mask_maven_failure(self):
        with self.assertRaisesRegex(ValueError, '종료 코드'):
            unpack(self.archive('source/pom.xml'), self.dest, 0)
