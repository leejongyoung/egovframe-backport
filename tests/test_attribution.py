import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools import attribution, notices


class AttributionTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.gav = ('org.springframework.data', 'spring-data-jpa', '3.5.13-egov.2')

    def test_unreviewed_child_is_not_assigned_parent_by_coordinate(self):
        path = self.root / 'module.pom'
        raw = (b'<project><groupId>org.springframework.data</groupId><artifactId>spring-data-jpa</artifactId>'
               b'<version>3.5.13-egov.2</version></project>')
        pin = {'status': 'found', 'sha256': hashlib.sha256(raw).hexdigest(), 'license': '', 'license_url': ''}
        self.assertEqual(attribution.pom_evidence(path, self.gav, pin)[0], 'unknown')
        path.write_bytes(raw)
        self.assertEqual(attribution.pom_evidence(path, self.gav, pin), ('absent', '', '', '', ''))
        pin['license'] = 'Apache 2.0'
        with self.assertRaisesRegex(ValueError, '원장'):
            attribution.pom_evidence(path, self.gav, pin)
        path.write_bytes(raw + b'\n')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            attribution.pom_evidence(path, self.gav, pin)

    def row(self, binary, sources):
        archives = []
        for label, entries in (('binary', binary), ('sources', sources)):
            path = self.root / f'{label}.jar'
            with ZipFile(path, 'w') as archive:
                for name, text in entries.items():
                    archive.writestr(name, text)
            pin = {'status': 'found', 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
            archives.append((label, pin['sha256'], notices.audit(path, pin)))
        pom = ('', 'unknown', '', '', '', '')
        return dict(zip(attribution.HEADER, attribution.attribution(self.gav, pom, archives), strict=True))

    def test_notice_does_not_supply_missing_main_license(self):
        supplemental = b'Redistributions in binary form must reproduce'
        row = self.row({'NOTICE': b'Apache License, Version 2.0'}, {'JSCH_LICENSE.txt': supplemental})
        self.assertEqual(row['binary_license'], 'absent')
        self.assertEqual(row['sources_notice'], 'absent')
        self.assertEqual(row['third_party_terms'], 'reproduce-binary-terms')
        digest = hashlib.sha256(supplemental).hexdigest()
        self.assertEqual(row['sources_texts'], f'license:JSCH_LICENSE.txt:{digest}:unidentified')
        self.assertIn('sources-license:check-apache-text', row['evidence_gaps'])
        self.assertIn('pom:unknown', row['evidence_gaps'])
        self.assertIn('mark-changes', row['review'])
        self.assertIn('notice-attribution', row['review'])

    def test_readable_entry_does_not_hide_unreadable_supplement(self):
        row = self.row({'A_LICENSE.txt': b'\xff', 'LICENSE': b'Apache License, Version 2.0'}, {})
        self.assertEqual(row['binary_license'], 'unknown')
        self.assertIn('binary-license:unknown:unreadable', row['evidence_gaps'])
        self.assertIn('license:A_LICENSE.txt:', row['binary_texts'])
        self.assertIn('license:LICENSE:', row['binary_texts'])
        self.assertIn('sources-license:absent', row['evidence_gaps'])
