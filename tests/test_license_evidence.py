import unittest

from tools import attribution, license_evidence, notices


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
