import csv
import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from tools import attribution, cache, integration_origins, license_evidence, notice_audit, notices, rights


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
        self.assertEqual(row['license_pair'], 'both-missing')
        self.assertEqual(row['triage'], 'both-copies')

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
        self.assertEqual(row['parent_declaration_gav'], '')
        self.assertEqual(row['parent_license_sha256'], '')
        self.assertIn('declaration-not-replayed', row['parent_unresolved'])
        self.assertIn('sources-license:absent', row['parent_unresolved'])
        self.assertIn('parent-chain', row['review_routes'])
        self.assertIn('supplier-notice', row['review_routes'])
        self.assertIn('binary-notice:check-jpa-2.7-M2', row['evidence_gaps'])
        self.assertEqual(row['notice_pair'], 'same')
        self.assertEqual(row['triage'], 'conflict')
        row['active_lines'] = '5.1.0-Beta-2'
        group = license_evidence.review_group(row, {'apache-phrases'})
        review = license_evidence.priority_review(row, group, {'apache-phrases': 3}, {})
        report = dict(zip(license_evidence.PRIORITY_HEADER, review, strict=True))
        for jar in ('binary', 'sources'):
            self.assertIn('2.7 M2', report[f'{jar}_actions'])
            self.assertIn('부모 선언', report[f'{jar}_actions'])
        self.assertEqual(report['disposition'], 'hold')

    def test_license_phrases_cannot_resolve_ambiguous_or_conflicting_pom(self):
        license_entry = ('present', 'LICENSE', 'e' * 64, 'Apache-2.0', 1, ';'.join(attribution.APACHE))
        url = 'https://www.apache.org/licenses/LICENSE-2.0'
        for name, link, issue in [('Apache 2.0;MIT', url, 'multiple'),
                                  ('Apache 2.0', url + '-other', 'name-url-mismatch'),
                                  ('MIT', url, 'name-url-mismatch'), ('', url, 'incomplete'),
                                  ('MIT', 'https://example.org/MIT', 'unrecognized')]:
            with self.subTest(name=name, link=link):
                row = self.assess(('a' * 64, 'direct', name, link, '', ''), license_entry, self.notice)
                self.assertEqual(row['binary_apache_text'], 'phrases')
                self.assertEqual(row['declared_spdx'], 'NOASSERTION')
                self.assertIn('unresolved-declaration', row['review_reasons'])
                self.assertEqual(row['declaration_issue'], issue)
                self.assertEqual(row['triage'], 'conflict' if issue == 'name-url-mismatch' else 'declaration')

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
        self.assertEqual(row['license_pair'], 'unknown')
        self.assertEqual(row['triage'], 'recover-cache')

    def test_supplement_does_not_hide_source_copy_gap_or_imply_binary_gap(self):
        main = ('license', 'present', 'LICENSE', 'e' * 64, 'Apache-2.0', 1, ';'.join(attribution.APACHE))
        supplement = ('license', 'present', 'JSCH_LICENSE.txt', 'f' * 64, 'unidentified', 1, 'no-endorsement')
        notice = ('notice', *self.notice)
        pom = ('a' * 64, 'direct', 'Apache 2.0', rights.APACHE, '', '')
        archives = [('binary', 'b' * 64, [main, supplement, notice]), ('sources', 'c' * 64, [supplement, notice])]
        evidence = attribution.attribution(('org.example', 'module', '1'), pom, archives)
        row = license_evidence.assess(dict(zip(attribution.HEADER, evidence, strict=True)))
        self.assertEqual(set(row['review_routes'].split(';')),
                         {'compare-texts', 'sources-copy', 'unidentified-license', 'third-party'})
        self.assertEqual(row['license_pair'], 'overlap')
        self.assertEqual(row['triage'], 'compare-texts')
        self.assertIn('추천·홍보 제한', row['follow_up'])
        row['active_lines'] = '4.3.2'
        group = license_evidence.review_group(row, {'no-clue'})
        review = license_evidence.priority_review(row, group, {'no-clue': 2}, {})
        report = dict(zip(license_evidence.PRIORITY_HEADER, review, strict=True))
        for jar in ('binary', 'sources'):
            self.assertIn('JSCH_LICENSE.txt', report[f'{jar}_actions'])
        self.assertIn('주 LICENSE', report['sources_actions'])
        self.assertNotIn('주 LICENSE', report['binary_actions'])

    def test_priority_requires_replay_inputs_instead_of_silently_omitting_public_conflicts(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(license_evidence, 'OUTPUT_ROOTS', (root,)))
        repository = root / 'cache'
        repository.mkdir()
        with self.assertRaisesRegex(ValueError, '--central'):
            license_evidence.export(repository, root / 'modules.csv', [repository], release_poms=repository,
                                    priority_report=root / 'current.csv')

    def test_public_sources_keep_missing_copies_and_changed_files_despite_identical_headers(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        public = root / integration_origins.relative('demo', '1.0.0', '-sources.jar')
        public.parent.mkdir(parents=True)
        center = root / 'demo-1.0.0-egov.2-sources.jar'
        header = b'// SPDX-License-Identifier: Apache-2.0'
        for path, body, extra in ((public, b'class A {}', 'Old.java'), (center, b'class A { int x; }', 'New.java')):
            with ZipFile(path, 'w') as jar:
                jar.writestr('A.java', header + b'\n' + body)
                jar.writestr('B.java', b'class B {}')
                jar.writestr(extra, b'package example;')
        pin = hashlib.sha256(public.read_bytes()).hexdigest()
        sha = hashlib.sha256(center.read_bytes()).hexdigest()
        row = {'artifact': 'demo', 'version': '1.0.0-egov.2', 'public_gav': 'org.springframework.integration:demo:1.0.0',
               'sources_sha256': sha}
        archive = notice_audit.public_archive(center, sha, row['version'])
        reference = {'sources_sha256': pin, 'jar_sha256': 'b' * 64}
        report = license_evidence.public_form(root, row, 'sources', center, archive, reference)
        self.assertEqual(report['public_jar_sha256'], pin)
        self.assertEqual((report['public_license'], report['public_notice']), ('absent', 'absent'))
        self.assertEqual((report['equal_code'], report['changed_code']), (1, 'A.java'))
        self.assertEqual((report['public_only'], report['center_only']), ('Old.java', 'New.java'))
        clue = 'spdx-apache:' + hashlib.sha256(header).hexdigest()
        self.assertEqual(report['changed_source_headers'], f'A.java:{clue}:{clue}')
        with self.assertRaises(ValueError):
            license_evidence.public_form(root, row, 'sources', center, archive, dict(reference, sources_sha256=sha))

    def test_unlocated_classes_and_unreferenced_sources_have_separate_requests(self):
        row = self.assess(('a' * 64, 'direct', 'Apache 2.0', rights.APACHE, '', ''), self.missing, self.notice)
        links = {'linked_classes': 3, 'referenced_sources': 2, 'unlocated': {'X.class': 'X.java'},
                 'no_source_file': ['Y.class'], 'versioned_root_only': {}, 'unreferenced': ['package-info.java']}
        archive = {'notice': [{'path': 'NOTICE', 'title_version': '1.2', 'version_check': 'base', 'raw_sha256': 'd' * 64}]}
        binary = license_evidence.form_review(row, 'binary', archive, links, {'changed_code': 'A.class'}, '고지 확인')
        sources = license_evidence.form_review(row, 'sources', archive, links, {}, '고지 확인')
        self.assertEqual((binary['linked_entries'], binary['trace_entries']), (3, 'X.class;Y.class'))
        self.assertEqual((sources['linked_entries'], sources['trace_entries']), (2, 'package-info.java'))
        self.assertIn('센터 수정판', binary['form_requests'])
        self.assertIn('빌드 도구', binary['form_requests'])
        self.assertNotIn('빌드 도구', sources['form_requests'])
        self.assertIn('빌드 포함 범위', sources['form_requests'])
        self.assertNotIn('빌드 포함 범위', binary['form_requests'])
        self.assertIn('동봉 문서', binary['delivery_requests'])
        self.assertIn('소스 파일별', sources['delivery_requests'])

    def test_same_identifier_different_bytes_require_comparison_without_a_missing_file(self):
        pom = ('a' * 64, 'direct', 'Apache 2.0', rights.APACHE, '', '')
        archives = []
        for label, digest in (('binary', 'b'), ('sources', 'c')):
            entries = [('license', 'present', 'LICENSE', digest * 64, 'Apache-2.0', 1, ';'.join(attribution.APACHE)),
                       ('notice', *self.notice)]
            archives.append((label, digest * 64, entries))
        evidence = attribution.attribution(('org.example', 'module', '1'), pom, archives)
        row = license_evidence.assess(dict(zip(attribution.HEADER, evidence, strict=True)))
        self.assertEqual(row['evidence_gaps'], '')
        self.assertEqual(row['license_pair'], 'different')
        self.assertEqual(row['triage'], 'compare-texts')
        self.assertIn('manual-review', row['review_reasons'])

    def test_index_counts_paths_and_roles_but_not_unknown_or_duplicate_modules(self):
        index = {}
        pom = ('a' * 64, 'absent', '', '', '', '')
        entries = [('license', 'present', 'LICENSE', *self.notice[2:]),
                   ('license', 'present', 'other/LICENSE', *self.notice[2:]),
                   ('notice', *self.notice)]
        unknown = ('notice', 'unknown', 'other/NOTICE', 'e' * 64, '', '', 'unreadable')
        archives = [('binary', 'b' * 64, entries), ('sources', 'c' * 64, [*entries, unknown])]
        for version in ('1', '2'):
            evidence = attribution.attribution(('org.example', 'module', version), pom, archives)
            row = license_evidence.assess(dict(zip(attribution.HEADER, evidence, strict=True)), index=index)
            self.assertEqual(row['notice_pair'], 'unknown')
            self.assertEqual(row['declaration_issue'], 'absent')
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'index.csv'
            license_evidence.write_index(index, path)
            with path.open(encoding='utf-8', newline='') as stream:
                text, = csv.DictReader(stream)
        self.assertEqual(text['text_sha256'], 'd' * 64)
        self.assertEqual((text['modules'], text['occurrences']), ('2', '12'))
        self.assertEqual((text['binary_notice'], text['sources_license']), ('2', '4'))
        self.assertEqual((text['example_gav'], text['example_jar_sha256']), ('org.example:module:1', 'b' * 64))

    def test_index_cannot_replace_module_report(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(license_evidence, 'OUTPUT_ROOTS', (root,)))
        repository = root / 'cache'
        repository.mkdir()
        report = root / 'modules.csv'
        report.write_bytes(b'previous report')
        with self.assertRaisesRegex(ValueError, '별도 CSV'):
            license_evidence.export(repository, report, text_index=report)
        self.assertEqual(report.read_bytes(), b'previous report')

    def test_same_first_request_does_not_merge_different_evidence_or_parallel_work(self):
        pom = ('a' * 64, 'direct', 'Apache 2.0', rights.APACHE, '', '')
        row = self.assess(pom, self.missing, self.notice)
        group = license_evidence.review_group
        findings = {'apache-phrases', 'no-clue'}
        original = group(row, findings)
        self.assertEqual(original[-1], 'check-file-scope;request-file-terms')
        self.assertNotEqual(original, group(row, {'apache-phrases'}))
        other = self.assess(pom, self.missing, ('present', 'NOTICE', 'e' * 64, *self.notice[3:]))
        self.assertEqual(row['triage'], other['triage'])
        self.assertNotEqual(original, group(other, findings))
        self.assertNotEqual(original, group(self.assess(pom, self.missing, self.missing), findings))
        self.assertEqual(row['sources_apache_text'], 'absent')

    def test_active_tag_not_version_suffix_separates_shared_from_historical_modules(self):
        pom = ('a' * 64, 'direct', 'Apache 2.0', rights.APACHE, '', '')
        archives = [(side, 'b' * 64, [('license', *self.missing), ('notice', *self.notice)])
                    for side in ('binary', 'sources')]
        evidence = attribution.attribution(('org.example', 'module', '1.0.0-egov.1'), pom, archives)
        row = dict(zip(attribution.HEADER, evidence, strict=True))
        current = license_evidence.assess(row, assigned={'v5.1.0-Beta', 'v5.1.0-Beta-2'})
        old = license_evidence.assess(row, assigned={'v5.1.0-Beta'})
        self.assertEqual(current['active_lines'], '5.1.0-Beta-2')
        self.assertEqual(old['active_lines'], '')
        self.assertNotEqual(license_evidence.review_group(current, {'apache-phrases'}),
                            license_evidence.review_group(old, {'apache-phrases'}))
        self.assertEqual(license_evidence.review_group(current, {'other-clues'})[0], 'scope')
        self.assertEqual(license_evidence.review_group(current, {'other-clues'}, {'resolve-apache-url'})[0],
                         'reconcile')
        counts = {'other-clues': 1}
        exceptions = {'Example.java': ('e' * 64, 'other-clues', 'f' * 64, 'resolve-apache-url')}
        for row in (old, current):
            group = license_evidence.review_group(row, counts, {'resolve-apache-url'})
            review = license_evidence.priority_review(row, group, counts, exceptions)
            if row is old:
                self.assertIsNone(review)
            else:
                report = dict(zip(license_evidence.PRIORITY_HEADER, review, strict=True))
                self.assertIn('resolve-apache-url:Example.java:', report['file_requests'])
                self.assertIn('https//', report['sources_actions'])
                self.assertNotIn('https//', report['binary_actions'])
        scope = license_evidence.review_group(current, counts)
        self.assertIsNone(license_evidence.priority_review(current, scope, counts, {}))
        recover = license_evidence.review_group(current, {'archive-unknown'})
        with self.assertRaisesRegex(ValueError, '복구'):
            license_evidence.priority_review(current, recover, {'archive-unknown': 0}, {})

    def test_public_title_change_alone_does_not_hide_or_invent_copyright_difference(self):
        repository = Path(self.enterContext(TemporaryDirectory()))
        gav = ('org.springframework.integration', 'example', '1.0.0-egov.1')
        binary = repository / cache.Pin(gav, '.jar', '').relative
        binary.parent.mkdir(parents=True)

        def write_jar(version, year):
            with ZipFile(binary, 'w') as archive:
                archive.writestr('NOTICE', f'Example {version}\nCopyright (c) 2001-{year} Example')
            return hashlib.sha256(binary.read_bytes()).hexdigest()

        public_sha = write_jar('1.0.0', 2020)
        public = {('example', '1.0.0'): notice_audit.public_archive(binary, public_sha, '1.0.0')}
        for year, expected in ((2020, 'title-version-only'), (2026, 'conflict')):
            sha = write_jar(gav[2], year)
            archive = list(notices.audit(binary, {'status': 'found', 'sha256': sha}))
            pom = ('a' * 64, 'direct', 'Apache 2.0', rights.APACHE, '', '')
            values = attribution.attribution(gav, pom, [('binary', sha, archive), ('sources', sha, archive)])
            row = license_evidence.assess(dict(zip(attribution.HEADER, values, strict=True)), repository, public=public)
            self.assertEqual(row['public_notice'], expected)
            self.assertEqual(row['public_binary_sha256'], public_sha)
            self.assertEqual('compare-public-notice' in row['review_routes'], year == 2026)
            self.assertNotIn('supplier-notice', row['review_routes'])
            self.assertEqual(license_evidence.review_group(row, {'apache-phrases'})[0],
                             'reconcile' if year == 2026 else 'copies')

    def test_source_index_cannot_replace_another_index_even_on_case_insensitive_filesystems(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(license_evidence, 'OUTPUT_ROOTS', (root,)))
        repository = root / 'cache'
        repository.mkdir()
        with self.assertRaisesRegex(ValueError, '별도 CSV'):
            license_evidence.export(repository, root / 'modules.csv', source_index=root / 'Source.csv',
                                    review_groups=root / 'source.csv')


class SourceHeadersTest(unittest.TestCase):
    gav = ('org.example', 'module', '1')

    def setUp(self):
        self.repository = Path(self.enterContext(TemporaryDirectory()))
        self.jar = self.repository / 'org/example/module/1/module-1-sources.jar'
        self.jar.parent.mkdir(parents=True)

    def headers(self, entries):
        with ZipFile(self.jar, 'w') as archive:
            for path, raw in entries.items():
                archive.writestr(path, raw)
        digest = hashlib.sha256(self.jar.read_bytes()).hexdigest()
        return list(license_evidence.source_headers(self.repository, self.gav, digest))

    def test_shared_header_same_hash_different_bodies_and_line_endings(self):
        header = b'/*\n * SPDX-License-Identifier: Apache-2.0\n */'
        crlf = header.replace(b'\n', b'\r\n')
        first = b'\xef\xbb\xbf ' + header + b'\nclass Example {}'
        rows = self.headers({'X.java': first, 'Y.kt': header + b'\nclass Other',
                             'Aspect.aj': crlf, 'readme.txt': crlf})
        by_digest = {row[1]: row for row in rows}
        first_digest = hashlib.sha256(header).hexdigest()
        self.assertEqual(by_digest[first_digest], ('spdx-apache', first_digest, 2, 'X.java',
                                                   hashlib.sha256(first).hexdigest()))
        self.assertEqual(by_digest[hashlib.sha256(crlf).hexdigest()][2], 1)

    def test_header_scope_and_ambiguous_expressions(self):
        rows = self.headers({
            'Mixed.java': b'// SPDX-License-Identifier: Apache-2.0 OR MIT',
            'Two.kt': b'// SPDX-License-Identifier: Apache-2.0\n// SPDX-License-Identifier: MIT',
            'Body.groovy': b'package demo;\n// SPDX-License-Identifier: Apache-2.0',
            'Later.aj': b'/* doc */ /* SPDX-License-Identifier: Apache-2.0 */',
            'Bad.java': b'/*\xff*/',
            'Truncated.java': b'/* SPDX-License-Identifier: Apache-2.0',
            'Partial.java': b'/* Licensed under the Apache License, Version 2.0 */',
            'Named.java': (b'/* Licensed under the Apache License, Version 2.0\n'
                           b' * https://www.apache.org/licenses/LICENSE-2.0 */'),
        })
        self.assertCountEqual([(finding, bool(digest), count) for finding, digest, count, *_ in rows],
                              [('spdx-review', True, 1), ('spdx-review', True, 1), ('no-clue', False, 2),
                               ('unreadable', False, 2), ('other-clues', True, 1), ('apache-phrases', True, 1)])

    def test_absent_jar_and_no_matching_files_are_not_a_clean_header_scan(self):
        self.assertEqual(list(license_evidence.source_headers(self.repository, self.gav, 'b' * 64)),
                         [('archive-unknown', '', 0, '', '')])
        self.assertEqual(self.headers({'LICENSE': b'not source'}), [('no-jvm-source', '', 0, '', '')])
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            list(license_evidence.source_headers(self.repository, self.gav, 'b' * 64))

    def test_file_review_keeps_all_shared_header_paths_and_does_not_match_by_basename(self):
        raw = b'// Permission to copy\nclass A {}'
        entries = {'a/A.java': raw, 'b/A.java': raw, 'A.kt': b'// SPDX-License-Identifier: MIT'}
        self.headers(entries)
        digest = hashlib.sha256(self.jar.read_bytes()).hexdigest()
        files = {}
        list(license_evidence.source_headers(self.repository, self.gav, digest, file_reviews=files))
        binary = self.jar.with_name('module-1.jar')
        code = bytes.fromhex('cafebabe00000034')
        with ZipFile(binary, 'w') as archive:
            archive.writestr('a/A.class', code)
            archive.writestr('b/A$Inner.class', code)
        row = dict(active_lines='', sources_sha256=digest, binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                   binary_license='absent', binary_notice='absent')

        def records():
            items = license_evidence.file_rows(self.repository, self.gav, row, files)
            return {item[5]: dict(zip(license_evidence.FILE_HEADER, item, strict=True)) for item in items}

        result = records()
        self.assertEqual(result['a/A.java']['class_sha256'], hashlib.sha256(code).hexdigest())
        self.assertEqual(result['a/A.java']['request'], 'identify-file-terms')
        self.assertEqual(result['b/A.java']['class_check'], 'absent')
        self.assertEqual(result['A.kt']['class_check'], 'not-checked')
        self.assertEqual(result['A.kt']['request'], 'review-spdx-expression')
        row['binary_sha256'] = 'b' * 64
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            records()
        row['binary_notice'] = 'unknown'
        self.assertEqual(records()['a/A.java']['class_check'], 'unknown')

    def test_ambiguous_paths_are_not_exported_as_representatives(self):
        with self.assertRaisesRegex(ValueError, '소스 경로'):
            self.headers({'../other.java': b'// SPDX-License-Identifier: Apache-2.0'})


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

    def test_original_declaration_bytes_are_bound_to_the_declaring_revision_not_the_middle(self):
        evidence = self.evidence()
        path = self.parents[1] / 'org/example/base/1/base-1.pom'
        before = license_evidence.assess(evidence, self.repository, self.parents)
        raw = path.read_bytes()
        text = raw[raw.index(b'<license>'):raw.index(b'</license>') + len(b'</license>')]
        self.assertEqual(before['parent_declaration_gav'], 'org.example:base:1')
        self.assertEqual(before['parent_declaration_pom_sha256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual(before['parent_license_offset'], raw.index(text))
        self.assertEqual(before['parent_license_bytes'], len(text))
        self.assertEqual(before['parent_license_sha256'], hashlib.sha256(text).hexdigest())
        self.assertEqual(before['parent_unresolved'], 'source-revision;modified-scope')
        changed = text.replace(b'</name>', b'</name>\r\n\t')
        updated = raw.replace(text, b'<!--' + text + b'-->' + changed)
        path.write_bytes(updated)
        digest = hashlib.sha256(updated).hexdigest()
        chain = (*attribution.PARENTS[evidence['pom_sha256']][:-1], f'org.example:base:1@{digest}')
        with patch.dict(attribution.PARENTS, {evidence['pom_sha256']: chain}):
            after = license_evidence.assess(dict(evidence, parent_chain=';'.join(chain)), self.repository, self.parents)
        self.assertEqual(after['parent_license_sha256'], hashlib.sha256(changed).hexdigest())
        self.assertEqual(after['parent_declaration_pom_sha256'], digest)
        self.assertEqual(after['parent_license_offset'], updated.index(changed))
        self.assertEqual(after['declared_spdx'], 'NOASSERTION')

    def test_form_difference_and_missing_source_identity_remain_unresolved(self):
        evidence = self.evidence()
        evidence['sources_texts'] = evidence['sources_texts'].replace('e' * 64, 'f' * 64)
        row = license_evidence.assess(evidence, self.repository, self.parents)
        self.assertIn('license-bytes-differ', row['parent_unresolved'])
        self.assertIn('source-revision', row['parent_unresolved'])
        with self.assertRaisesRegex(ValueError, '부모 근거'):
            license_evidence.assess(dict(evidence, pom_sha256='0' * 64), self.repository, self.parents)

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
