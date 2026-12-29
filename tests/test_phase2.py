import csv
import tempfile
import unittest
from pathlib import Path

from tools.phase2 import GAV, coordinates, evidence


class ReleaseEvidenceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'artifacts').mkdir()

    def write_rows(self, filename, header, *records):
        path = self.root / 'artifacts' / filename
        with path.open('w', encoding='utf-8', newline='') as handle:
            csv.writer(handle).writerows([header, *records])
        return path

    def test_carried_pin_cannot_conflict_with_newer_version_in_one_release(self):
        first, next_tag = 'v4.3.1-Final', 'v4.3.2-Final'
        name = ('org.springframework.data', 'spring-data-mongodb')
        path = self.write_rows('coordinates.csv', (*GAV, 'tags'),
                               (*name, '3.4.18-egov.1', f'{first};{next_tag}'),
                               (*name, '3.4.18-egov.2', next_tag))
        with self.assertRaisesRegex(ValueError, '관리 버전 충돌'):
            coordinates(path, {first: '', next_tag: ''})

    def test_sources_cannot_be_counted_as_binary_evidence(self):
        key = ('org.springframework', 'spring-core', '5.3.39-egov.2')
        url = ('https://maven.egovframe.go.kr/maven/org/springframework/spring-core/'
               '5.3.39-egov.2/spring-core-5.3.39-egov.2-sources.jar')
        self.write_rows('checksums.csv', (*GAV, 'status', 'url', 'sha256', 'bytes'),
                        (*key, 'found', url, 'a' * 64, '100'))
        with self.assertRaisesRegex(ValueError, '출처 경로 불일치'):
            evidence(self.root, '.jar', {key: {'v4.3.2-Final'}})

    def test_missing_jar_cannot_retain_stale_digest(self):
        key = ('org.springframework', 'spring-core', '5.3.39-egov.2')
        url = ('https://maven.egovframe.go.kr/maven/org/springframework/spring-core/'
               '5.3.39-egov.2/spring-core-5.3.39-egov.2.jar')
        self.write_rows('checksums.csv', (*GAV, 'status', 'url', 'sha256', 'bytes'),
                        (*key, 'missing', url, 'a' * 64, ''))
        with self.assertRaisesRegex(ValueError, '미확인 자료'):
            evidence(self.root, '.jar', {key: {'v4.3.2-Final'}})
