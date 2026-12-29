import io
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from zipfile import ZipFile

from tools import maven_changes as changes, phase2, provenance


class MavenChangesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.repository = root / 'repository'
        self.history = root / 'history'
        self.ga = ('org.example', 'sample-bom')
        self.gav = (*self.ga, '1.0')
        self.base = phase2.MAVEN + 'org/example/sample-bom/'
        self.index = self.base + 'maven-metadata.xml'
        self.pom = self.base + '1.0/sample-bom-1.0.pom'
        self.original = (b'<project><groupId>org.example</groupId><artifactId>sample-bom</artifactId>'
                         b'<version>1.0</version><packaging>pom</packaging></project>')
        self.targets = {self.index: (self.ga, {'1.0'}),
                        self.pom: (self.gav, provenance.fingerprint(self.original)['sha256'])}
        self.write(self.pom, self.original)

    def write(self, url, raw):
        path = self.repository / url.removeprefix(phase2.MAVEN)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)

    def versions(self, *versions):
        nodes = ''.join(f'<version>{version}</version>' for version in versions)
        self.write(self.index, ('<metadata><groupId>org.example</groupId><artifactId>sample-bom</artifactId>'
                                f'<versioning><versions>{nodes}</versions></versioning></metadata>').encode())

    def save(self):
        return changes.snapshot(self.history, 'lock', self.targets, self.repository)

    def diff(self, after, before=None):
        return changes.compare(self.history, 'lock', self.targets, after, before)

    def test_missing_index_does_not_hide_republication_or_become_an_empty_list(self):
        self.versions('1.0')
        before = self.save()
        self.assertEqual(self.diff(before, before)[1], 0)
        (self.repository / 'org/example/sample-bom/maven-metadata.xml').unlink()
        missing = self.save()
        report, status = self.diff(missing, before)
        self.assertEqual(status, 3)
        self.assertIn('캐시 누락', report)
        self.assertNotIn('목록에서 제외', report)
        self.write(self.pom, self.original + b'\n')
        replaced = self.save()
        report, status = self.diff(replaced, before)
        self.assertEqual(status, 1)
        self.assertIn('동일 버전 SHA-256 불일치', report)
        self.assertIn(provenance.fingerprint(self.original + b'\n')['sha256'], report)
        self.assertIn('캐시 누락', report)
        self.assertIn('동일 버전 변경', self.diff(before, replaced)[0])

    def test_versions_compare_as_sets_not_latest_or_ledger_removals(self):
        self.versions('1.0', '1.1-egov.3')
        before = self.save()
        self.assertIn('원장 밖 버전: `1.1-egov.3`', self.diff(before)[0])
        self.versions('1.1-egov.3', '1.0')
        self.assertIn('버전 집합 동일', self.diff(self.save(), before)[0])
        self.versions('1.2', '1.0')
        report, status = self.diff(self.save(), before)
        self.assertEqual(status, 1)
        self.assertIn('목록에서 제외: `1.1-egov.3`', report)
        self.assertIn('추가: `1.2`', report)

    def test_wrong_coordinates_empty_and_duplicate_versions_are_not_valid_observations(self):
        self.versions('1.0')
        before = self.save()
        self.versions()
        self.assertEqual(self.diff(self.save(), before)[1], 3)
        self.versions('1.0', '1.0')
        self.assertEqual(self.diff(self.save(), before)[1], 3)
        self.write(self.index, b'<metadata><groupId>org.other</groupId><artifactId>sample-bom</artifactId>'
                               b'<versioning><versions><version>2.0</version></versions></versioning></metadata>')
        report, status = self.diff(self.save(), before)
        self.assertEqual(status, 3)
        self.assertNotIn('추가:', report)

    def test_http_error_and_html_are_not_jar_receipts(self):
        url = phase2.MAVEN + 'org/example/core/1.0/core-1.0.jar'
        gav = ('org.example', 'core', '1.0')

        def blocked(url, limit):
            raise HTTPError(url, 400, 'Blocked', {}, None)

        self.assertEqual(changes.observe(url, gav, 'a' * 64, blocked), {'error': 'HTTP 400'})
        self.assertIn('error', changes.observe(url, gav, 'a' * 64, lambda *_: b'<html>Blocked</html>'))
        data = io.BytesIO()
        with ZipFile(data, 'w') as jar:
            jar.writestr('Example.class', b'changed')
        raw = data.getvalue()
        self.assertEqual(changes.observe(url, gav, 'a' * 64, lambda *_: raw), provenance.fingerprint(raw))

    def test_oversize_or_truncated_response_never_becomes_a_byte_receipt(self):
        with self.assertRaises(ValueError):
            changes.read_body(io.BytesIO(self.original), None, 16)
        with self.assertRaises(ValueError):
            changes.read_body(io.BytesIO(self.original), len(self.original) + 1, 4096)

    def test_history_is_bound_to_lock_and_never_overwrites_corruption(self):
        digest = self.save()
        self.assertEqual(self.save(), digest)
        with self.assertRaisesRegex(ValueError, '근거 잠금'):
            changes.load(self.history, digest, 'other', self.targets)
        path = self.history / f'{digest}.json'
        path.write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, 'ID 불일치'):
            self.diff(digest)
        with self.assertRaisesRegex(ValueError, '기록 손상'):
            self.save()
        self.assertEqual(path.read_bytes(), b'corrupt')
