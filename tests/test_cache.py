import csv
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from urllib.request import OpenerDirector
from zipfile import BadZipFile, ZipFile

from tools import cache, phase2


GAV = ('io.micrometer', 'micrometer-commons', '1.15.12-egov.2')


def archive(entry):
    raw = io.BytesIO()
    with ZipFile(raw, 'w') as jar:
        jar.writestr(entry, b'content')
    return raw.getvalue()


def pin_for(data, suffix=cache.SOURCE_JAR):
    size = len(data) if suffix == '.jar' else None
    return cache.Pin(GAV, suffix, hashlib.sha256(data).hexdigest(), size)


class CacheTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repository = self.root / 'maven'
        self.data = archive('example/Source.java')
        self.pin = pin_for(self.data)
        self.path = self.repository / self.pin.relative
        # HTTP 핸들러가 없는 opener로 쓰기 모드의 로컬 검사도 오프라인으로 한정한다.
        self.offline = OpenerDirector()

    def store(self, data, length=None):
        with cache.directory(self.path.parent, True) as fd:
            cache.store(fd, self.path.name, self.pin, io.BytesIO(data), length)

    def test_offline_miss_creates_nothing_then_accepts_verified_file(self):
        with self.assertRaises(FileNotFoundError):
            cache.check(self.repository, self.pin, None)
        self.assertFalse(self.repository.exists())
        self.store(self.data)
        self.assertEqual(cache.check(self.repository, self.pin, None), 'match')
        self.assertEqual(self.path.read_bytes(), self.data)

    def test_damaged_local_header_not_published_even_with_matching_digest(self):
        damaged = b'bad!' + self.data[4:]
        self.pin = pin_for(damaged)
        with self.assertRaises(BadZipFile):
            self.store(damaged)
        self.assertEqual(list(self.path.parent.iterdir()), [])

    def test_archive_kind_and_pom_identity_are_not_interchangeable(self):
        binary = archive('example/Source.class')
        for raw, suffix in [(binary, cache.SOURCE_JAR), (self.data, '.jar')]:
            with self.subTest(suffix=suffix), self.assertRaises(BadZipFile):
                cache.verify(io.BytesIO(raw), pin_for(raw, suffix))
        pom = b'<project><artifactId>other</artifactId></project>'
        with self.assertRaisesRegex(ValueError, 'POM 좌표'):
            cache.verify(io.BytesIO(pom), pin_for(pom, '.pom'))

    def test_tampering_or_truncation_leaves_no_partial_file(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.store(self.data[:-1] + b'!')
        with self.assertRaisesRegex(ValueError, '크기'):
            self.store(self.data[:-1], len(self.data))
        self.assertEqual(list(self.path.parent.iterdir()), [])

    def test_unannounced_oversize_stops_after_one_extra_byte(self):
        self.pin = pin_for(archive('example/Source.class'), '.jar')
        source = io.BytesIO(self.data + b'extra bytes')
        with self.assertRaisesRegex(ValueError, '크기 초과'):
            cache.verify(source, self.pin)
        self.assertEqual(source.tell(), self.pin.size + 1)

    def test_existing_mismatch_and_concurrent_creation_are_preserved(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b'local')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            cache.check(self.repository, self.pin, self.offline)
        with self.assertRaises(FileExistsError):
            self.store(self.data)
        self.assertEqual(self.path.read_bytes(), b'local')
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_cache_root_and_subdirectory_links_cannot_create_outside_files(self):
        outside = self.root / 'outside'
        outside.mkdir()
        for link in (self.repository, self.repository / 'io'):
            with self.subTest(link=link):
                link.parent.mkdir(exist_ok=True)
                link.symlink_to(outside, target_is_directory=True)
                with self.assertRaises(OSError):
                    cache.check(self.repository, self.pin, self.offline)
                self.assertEqual(list(outside.iterdir()), [])
                link.unlink()

    def test_leaf_link_is_not_followed_even_for_matching_bytes(self):
        self.path.parent.mkdir(parents=True)
        outside = self.root / 'outside.jar'
        outside.write_bytes(self.data)
        self.path.symlink_to(outside)
        with self.assertRaises(OSError):
            cache.check(self.repository, self.pin, self.offline)
        self.assertTrue(self.path.is_symlink())
        self.assertEqual(outside.read_bytes(), self.data)

    def test_url_substitution_fails_before_cache_access(self):
        artifacts = self.root / 'artifacts'
        artifacts.mkdir()
        releases = phase2.ROOT / 'artifacts/releases.csv'
        (artifacts / 'releases.csv').write_bytes(releases.read_bytes())
        with (artifacts / 'coordinates.csv').open('w', newline='', encoding='utf-8') as stream:
            csv.writer(stream).writerows([(*phase2.GAV, 'tags'),
                                         (*GAV, ';'.join(sorted(phase2.releases(releases))))])
        (self.root / 'upstream').mkdir()
        with (self.root / 'upstream/sources.csv').open('w', newline='', encoding='utf-8') as stream:
            csv.writer(stream).writerows([(*phase2.GAV, 'status', 'url', 'sha256', 'license_evidence'),
                                         (*GAV, 'found', 'https://example.org/' + self.pin.relative.as_posix(),
                                          self.pin.sha256, '')])
        with self.assertRaisesRegex(ValueError, '출처 경로'):
            cache.pins(self.root, ':'.join(GAV), False)
