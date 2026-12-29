import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from urllib.error import HTTPError
from zipfile import ZipFile

from tools import cache, maven_changes as changes, phase2, provenance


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
                        self.pom: cache.Pin(self.gav, '.pom', provenance.fingerprint(self.original)['sha256'])}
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
        pin = cache.Pin(('org.example', 'core', '1.0'), '.jar', 'a' * 64)

        def blocked(url, limit):
            raise HTTPError(url, 400, 'Blocked', {}, None)

        self.assertEqual(changes.observe(url, pin, blocked), {'error': 'HTTP 400'})
        self.assertIn('error', changes.observe(url, pin, lambda *_: b'<html>Blocked</html>'))
        data = io.BytesIO()
        with ZipFile(data, 'w') as jar:
            jar.writestr('Example.class', b'changed')
        raw = data.getvalue()
        self.assertEqual(changes.observe(url, pin, lambda *_: raw), provenance.fingerprint(raw))

    def test_supplier_republication_is_classified_by_file_not_just_gav(self):
        gav = ('org.egovframe.rte', 'egovframe-rte-ptl-mvc', '5.1.0')
        source = cache.Pin(gav, cache.SOURCE_JAR, 'a' * 64)
        binary = cache.Pin(gav, '.jar', 'b' * 64)
        self.targets = {phase2.MAVEN + p.relative.as_posix(): p for p in (source, binary)}
        source_url, binary_url = self.targets
        data = io.BytesIO()
        with ZipFile(data, 'w') as jar:
            jar.writestr('example/Controller.java', 'class Controller {}')
        self.write(source_url, data.getvalue())
        self.write(binary_url, data.getvalue())
        report, status = self.diff(self.save())
        self.assertEqual(status, 1)
        self.assertIn(f'`{source.relative.name}` 동일 버전 SHA-256 불일치', report)
        self.assertIn(f'`{binary.relative.name}`: 응답 형식', report)

    def test_wrong_size_cannot_be_counted_as_a_ledger_match(self):
        digest = provenance.fingerprint(self.original)['sha256']
        self.targets = {self.pom: cache.Pin(self.gav, '.pom', digest, len(self.original) + 1)}
        with self.assertRaisesRegex(ValueError, '관측 크기'):
            self.diff(self.save())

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


class SupplierPairTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.history = Path(temp.name)
        self.lock, pins = changes.supplier_scope(phase2.ROOT)
        self.rows = {url: {'sha256': pin.sha256, 'bytes': pin.size} for url, pin in pins.items()}
        self.source = next(url for url in pins if url.endswith('validation-0.9-sources.jar'))
        self.binary = self.source.removesuffix('-sources.jar') + '.jar'
        self.cached = self.store('cache')
        self.online = self.store('online')

    def store(self, source, *, lock=None, duplicate=False):
        raw = provenance.encode({'version': 1, 'source': source, 'lock': lock or self.lock, 'receipts': self.rows})
        if duplicate:
            key = json.dumps(self.source).encode() + b':'
            raw = raw.replace(key, key + b' {}, ' + key)
        digest = provenance.fingerprint(raw)['sha256']
        (self.history / f'{digest}.json').write_bytes(raw)
        return digest

    def paired(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            status = changes.main(['compare', '--history', str(self.history), '--paired', *args])
        return out.getvalue(), status

    def test_explicit_pair_identifies_every_file_role(self):
        report, status = self.paired('--supplier', '--before', self.cached, self.online)
        self.assertEqual(status, 0)
        self.assertIn('양쪽 원장 일치 11/11', report)
        for role in ('4.3.2 루트 POM', '5.1.0 루트 POM'):
            self.assertIn(f'| {role} |', report)
        for module in ('V43', 'M43', 'M51'):
            for kind in ('POM', '소스 JAR', '기본 JAR'):
                self.assertIn(f'| {module} {kind} |', report)

    def test_source_order_is_required_even_when_the_bytes_match(self):
        for args in [('--supplier', self.online), ('--before', self.cached, self.online),
                     ('--supplier', '--before', self.online, self.cached),
                     ('--supplier', '--before', self.cached, self.cached),
                     ('--supplier', '--before', self.online, self.online)]:
            with self.subTest(args=args), self.assertRaises(SystemExit) as exc:
                self.paired(*args)
            self.assertEqual(exc.exception.code, 2)

    def test_classifier_swaps_on_either_or_both_sides_fail_without_strict_flag(self):
        self.rows[self.source], self.rows[self.binary] = self.rows[self.binary], self.rows[self.source]
        cached, online = self.store('cache'), self.store('online')
        for before, after in ((cached, self.online), (self.cached, online), (cached, online)):
            with self.subTest(before=before, after=after):
                report, status = self.paired('--supplier', '--before', before, after)
                self.assertEqual(status, 1)
                self.assertIn('양쪽 원장 일치 9/11 · 불일치 2', report)

    def test_unavailable_cache_does_not_count_as_a_live_match(self):
        self.rows[self.source] = {'error': '캐시 누락'}
        report, status = self.paired('--supplier', '--before', self.store('cache'), self.online)
        self.assertEqual(status, 3)
        self.assertIn('확인 불가: 캐시 누락 | 일치', report)

    def test_rehashed_invalid_receipts_are_rejected(self):
        invalid = [self.store('online', lock='0' * 64), self.store('online', duplicate=True)]
        self.rows[self.source]['classifier'] = 'javadoc'
        invalid.append(self.store('online'))
        del self.rows[self.source]['classifier']
        javadoc = self.source.replace('-sources.jar', '-javadoc.jar')
        self.rows[javadoc] = self.rows[self.source]
        invalid.append(self.store('online'))
        del self.rows[self.source]
        invalid.append(self.store('online'))
        del self.rows[javadoc]
        invalid.append(self.store('online'))
        for digest in invalid:
            with self.subTest(digest=digest), self.assertRaises(ValueError):
                changes.supplier_pair(self.history, self.cached, digest)
