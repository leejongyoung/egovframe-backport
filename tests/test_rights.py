import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import attribution, checksums, phase2, rights


class RightsTest(unittest.TestCase):
    def review(self, pom, binary, sources):
        archives = [('binary', '', binary), ('sources', '', sources)]
        values = attribution.attribution(('example.group', 'module', '1.0.0-egov.1'), pom, archives)
        row = rights.review(dict(zip(attribution.HEADER, values, strict=True)))
        return dict(zip(rights.HEADER, row, strict=True))

    def test_parent_and_readable_notices_do_not_clear_version_discrepancy(self):
        pom = ('', 'parent', '', '', attribution.DATA_35, 'Apache License, Version 2.0')
        entries = [('license', 'present', 'license.txt', '', 'Apache-2.0', 0, ';'.join(attribution.APACHE)),
                   ('notice', 'present', 'notice.txt', attribution.JPA_27_M2_NOTICE, 'Apache-2.0', 0, '')]
        row = self.review(pom, entries, entries)
        self.assertEqual(row['pom_license'], '')
        self.assertIn('부모', row['pom_evidence'])
        self.assertIn('Apache', row['parent_license'])
        self.assertIn('#redistribution', row['license_url'])
        self.assertIn('2.7 M2', row['follow_up'])
        self.assertIn('보류', row['policy'])

    def test_supplement_only_and_missing_notice_require_distinct_checks(self):
        pom = ('', 'direct', 'Apache 2.0', 'https://www.apache.org/licenses/LICENSE-2.0.txt', '', '')
        supplement = ('license', 'present', 'JSCH_LICENSE.txt', '', 'unidentified', 0,
                      'retain-source-terms;reproduce-binary-terms;no-endorsement')
        row = self.review(pom, [('license', 'present', 'LICENSE', '', 'Apache-2.0', 0, ';'.join(attribution.APACHE)),
                                ('notice', 'present', 'NOTICE', '', 'Apache-2.0', 0, 'components')],
                          [supplement, ('notice', 'absent', '', '', '', '', '')])
        self.assertEqual(row['sources_license'], '본문 확인')
        self.assertEqual(row['sources_notice'], '미발견')
        self.assertIn('소스 주 라이선스', row['follow_up'])
        self.assertNotIn('바이너리 주 라이선스', row['follow_up'])
        self.assertIn('바이너리 동봉', row['third_party_terms'])
        self.assertIn('추천·홍보 제한', row['third_party_terms'])
        self.assertIn('수정한 각 파일', row['redistribution'])

    def test_apache_in_notice_does_not_resolve_conflicting_pom(self):
        pom = ('', 'direct', 'Apache 2.0', 'https://example.org/other', '', '')
        entries = [('license', 'absent', '', '', '', '', ''),
                   ('notice', 'present', 'NOTICE', '', 'Apache-2.0', 0, '')]
        row = self.review(pom, entries, entries)
        self.assertEqual(row['license_url'], '')
        self.assertNotIn('Apache', row['redistribution'])
        self.assertIn('바이너리 LICENSE', row['follow_up'])

    def test_empty_cache_preserves_module_coverage_and_mismatch_preserves_previous_export(self):
        rights.OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=rights.OUTPUT.parent) as directory:
            cache = Path(directory)
            output = cache / 'rights.csv'
            rights.export(cache, output)
            with output.open(encoding='utf-8', newline='') as stream:
                rows = list(csv.DictReader(stream))
            tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
            pins = phase2.coordinates(phase2.ROOT / 'artifacts/coordinates.csv', tags)
            gavs = [tuple(r[key] for key in phase2.GAV) for r in rows]
            self.assertEqual(gavs, sorted(k for k in pins if not k[1].endswith('-bom')))
            for row in rows:
                self.assertEqual(row['pom_evidence'], '미확인')
                self.assertEqual(row['binary_notice'], '미확인')
                self.assertEqual(row['sources_license'], '미확인')
                self.assertEqual(row['license_url'], '')
                self.assertIn('검토 필수', row['policy'])
            previous = output.read_bytes()
            jar = cache / checksums.jar_path(*gavs[-1])
            jar.parent.mkdir(parents=True)
            jar.write_bytes(b'not the pinned JAR')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                rights.export(cache, output)
            self.assertEqual(output.read_bytes(), previous)
