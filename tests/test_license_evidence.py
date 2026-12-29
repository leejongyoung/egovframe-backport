import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools import attribution, license_evidence, notices, rights


class LicenseEvidenceTest(unittest.TestCase):
    def assess(self, pom, license_entry, notice_entry):
        entries = [('license', *license_entry), ('notice', *notice_entry)]
        archives = [('binary', 'b' * 64, entries), ('sources', 'c' * 64, entries)]
        evidence = attribution.attribution(('org.example', 'module', '1'), pom, archives)
        return license_evidence.assess(dict(zip(attribution.HEADER, evidence, strict=True)))

    missing = ('absent', '', '', '', '', '')
    notice = ('present', 'NOTICE', 'd' * 64, *notices.summarize('Apache License, Version 2.0'))

    def test_direct_declaration_does_not_supply_missing_license(self):
        pom = ('a' * 64, 'direct', 'Apache 2.0', 'http://www.apache.org/licenses/LICENSE-2.0.txt', '', '')
        row = self.assess(pom, self.missing, self.notice)
        self.assertEqual(row['declared_spdx'], 'Apache-2.0')
        self.assertEqual(row['binary_apache_text'], 'absent')
        self.assertIn('sources-license:absent', row['evidence_gaps'])
        self.assertIn('manual-review', row['review_reasons'])

    def test_parent_and_jpa_title_mismatch_stay_visible(self):
        digest, chain = next(iter(attribution.PARENTS.items()))
        pom = (digest, 'parent', '', '', ';'.join(chain), 'Apache License, Version 2.0')
        notice = ('present', 'NOTICE', attribution.JPA_27_M2_NOTICE, 'Apache-2.0', 1, '')
        row = self.assess(pom, self.missing, notice)
        self.assertEqual(row['declared_spdx'], 'NOASSERTION')
        self.assertEqual(row['parent_spdx'], 'Apache-2.0')
        self.assertIn('parent-only', row['review_reasons'])
        self.assertEqual(row['parent_check'], 'recorded')
        self.assertEqual(row['parent_license_url'], '')
        self.assertIn('parent-chain', row['review_routes'])
        self.assertIn('supplier-notice', row['review_routes'])
        self.assertIn('binary-notice:check-jpa-2.7-M2', row['evidence_gaps'])

    def test_license_phrases_cannot_resolve_ambiguous_or_conflicting_pom(self):
        license_entry = ('present', 'LICENSE', 'e' * 64, 'Apache-2.0', 1, ';'.join(attribution.APACHE))
        url = 'https://www.apache.org/licenses/LICENSE-2.0'
        for name, link in [('Apache 2.0;MIT', url), ('Apache 2.0', url + '-other'), ('', url)]:
            with self.subTest(name=name, link=link):
                row = self.assess(('a' * 64, 'direct', name, link, '', ''), license_entry, self.notice)
                self.assertEqual(row['binary_apache_text'], 'phrases')
                self.assertEqual(row['declared_spdx'], 'NOASSERTION')
                self.assertIn('unresolved-declaration', row['review_reasons'])

    def test_supplemental_terms_and_unreadable_files_are_not_license_copies(self):
        pom = ('a' * 64, 'unknown', '', '', '', '')
        terms = ('present', 'JSCH_LICENSE.txt', 'e' * 64, 'unidentified', 1, 'no-endorsement')
        row = self.assess(pom, terms, self.notice)
        self.assertEqual(row['sources_apache_text'], 'insufficient')
        self.assertIn('third-party-clues', row['review_reasons'])
        self.assertEqual(row['declared_spdx'], 'NOASSERTION')
        unreadable = ('unknown', 'LICENSE', '', '', '', 'unreadable')
        row = self.assess(pom, unreadable, self.missing)
        self.assertEqual(row['binary_apache_text'], 'unknown')
        self.assertIn('binary-license:unknown:unreadable', row['evidence_gaps'])
        self.assertIn('recover-cache', row['review_routes'])
        self.assertNotIn('binary-copy', row['review_routes'])

    def test_supplement_does_not_hide_source_copy_gap_or_imply_binary_gap(self):
        main = ('license', 'present', 'LICENSE', 'e' * 64, 'Apache-2.0', 1, ';'.join(attribution.APACHE))
        supplement = ('license', 'present', 'JSCH_LICENSE.txt', 'f' * 64, 'unidentified', 1, 'no-endorsement')
        notice = ('notice', *self.notice)
        pom = ('a' * 64, 'direct', 'Apache 2.0', rights.APACHE, '', '')
        archives = [('binary', 'b' * 64, [main, supplement, notice]), ('sources', 'c' * 64, [supplement, notice])]
        evidence = attribution.attribution(('org.example', 'module', '1'), pom, archives)
        row = license_evidence.assess(dict(zip(attribution.HEADER, evidence, strict=True)))
        self.assertEqual(set(row['review_routes'].split(';')), {'sources-copy', 'unidentified-license', 'third-party'})
        self.assertIn('추천·홍보 제한', row['follow_up'])


class ParentChainTest(unittest.TestCase):
    def setUp(self):
        self.repository = Path(self.enterContext(TemporaryDirectory()))
        self.parents = (self.repository / 'center', self.repository / 'upstream')

    def write_pom(self, root, artifact, body):
        path = root / f'org/example/{artifact}/1/{artifact}-1.pom'
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = (f'<project xmlns="http://maven.apache.org/POM/4.0.0"><artifactId>{artifact}</artifactId>'
               f'{body}</project>').encode()
        path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def evidence(self, *, reference='base', intermediate='', url=rights.APACHE):
        def parent(artifact):
            return (f'<parent><groupId>org.example</groupId><artifactId>{artifact}</artifactId>'
                    '<version>1</version></parent>')

        child = self.write_pom(self.repository, 'module', parent('middle'))
        middle = self.write_pom(self.parents[0], 'middle', parent(reference) + '<packaging>pom</packaging>' + intermediate)
        base = self.write_pom(self.parents[1], 'base',
                              '<groupId>org.example</groupId><version>1</version><packaging>pom</packaging>'
                              f'<licenses><license><name>Apache 2.0</name><url>{url}</url></license></licenses>')
        chain = (f'org.example:middle:1@{middle}', f'org.example:base:1@{base}')
        self.enterContext(patch.dict(attribution.PARENTS, {child: chain}))
        pom = (child, 'parent', '', '', ';'.join(chain), 'Apache 2.0')
        entries = [('license', 'present', 'LICENSE', 'e' * 64, 'Apache-2.0', 1, ';'.join(attribution.APACHE)),
                   ('notice', *LicenseEvidenceTest.notice)]
        archives = [('binary', 'b' * 64, entries), ('sources', 'c' * 64, entries)]
        evidence = attribution.attribution(('org.example', 'module', '1'), pom, archives)
        return dict(zip(attribution.HEADER, evidence, strict=True))

    def test_verified_chain_does_not_establish_applicability(self):
        row = license_evidence.assess(self.evidence(), self.repository, self.parents)
        self.assertEqual(row['parent_check'], 'verified')
        self.assertEqual(row['parent_license_url'], rights.APACHE)
        self.assertEqual(row['declared_spdx'], 'NOASSERTION')
        self.assertEqual(row['review_routes'], 'parent-scope')
        self.assertIn('manual-review', row['review_reasons'])

    def test_missing_and_disagreeing_parent_caches_cannot_fall_back_to_recorded_chain(self):
        evidence = self.evidence()
        with self.assertRaisesRegex(ValueError, 'POM 누락'):
            license_evidence.assess(evidence, self.repository, self.parents[:1])
        self.write_pom(self.parents[0], 'base', '<version>2</version>')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            license_evidence.assess(evidence, self.repository, tuple(reversed(self.parents)))

    def test_matching_digests_do_not_excuse_redirected_parent_or_conflicting_licenses(self):
        for change in ({'reference': 'other'}, {'intermediate': '<licenses><license><name>MIT</name></license></licenses>'},
                       {'url': rights.APACHE + '-other'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                license_evidence.assess(self.evidence(**change), self.repository, self.parents)
