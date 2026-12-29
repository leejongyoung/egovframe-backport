import csv
import hashlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools import cache, license_groups as groups


class LicenseGroupsTest(unittest.TestCase):
    def setUp(self):
        self.repository = Path(self.enterContext(TemporaryDirectory()))
        self.gav = ('org.example', 'module', '1-egov.1')
        self.member = ':'.join(self.gav)
        self.group = dict(active_lines='', priority='reconcile', tag_check='replayed',
                          members=self.member, modules='1', source_findings='no-clue',
                          review_routes='sources-copy', source_tasks='request-file-terms',
                          pom_evidence='direct', declared_spdx='Apache-2.0', parent_spdx='NOASSERTION',
                          license_pair='binary-only', notice_pair='binary-only', component_hints='',
                          third_party_terms='', public_notice='',
                          evidence_gaps='sources-license:absent;sources-notice:absent')
        self.files = io.StringIO()
        self.modules = io.StringIO()

    def inspect(self, entries):
        path = self.repository / cache.Pin(self.gav, cache.SOURCE_JAR, '').relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(path, 'w') as archive:
            for name, raw in entries.items():
                archive.writestr(name, raw)
        record = dict(self.group, group=self.gav[0], artifact=self.gav[1], version=self.gav[2],
                      tags='v4.3.2-Final', pom_sha256='a' * 64, binary_sha256='b' * 64,
                      sources_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                      parent_chain='', parent_license='', parent_license_url='', declaration_issue='',
                      assessment_sha256='c' * 64, pair='match', parent_check='', source_mapping='absent',
                      licensing='absent', redistribution='absent',
                      binary_apache_text='phrases', sources_apache_text='absent',
                      binary_notice='present', sources_notice='absent')
        row = groups.inspect_group(self.repository, 1, self.group, {self.member: record},
                                   csv.writer(self.modules), csv.writer(self.files))
        self.details = {r['source_entry']: r for r in csv.DictReader(io.StringIO(self.files.getvalue()),
                                                                     fieldnames=groups.SOURCE_HEADER)}
        self.module = next(csv.DictReader(io.StringIO(self.modules.getvalue()), fieldnames=groups.MODULE_HEADER))
        return dict(zip(groups.GROUP_HEADER, row, strict=True))

    def test_representative_package_header_does_not_hide_other_files_or_expand_priority(self):
        parser = b'\xef\xbb\xbf // Generated from test/Grammar.g4 by ANTLR 4.13.2\r\nclass Parser {}'
        row = self.inspect({'test/package-info.java': b'/** docs */', 'test/Parser.java': parser,
                            'test/package-info.groovy': b'// docs', 'test/Other.kt': b'package test',
                            'test/Ordinary.java': b'// docs\n' + parser[4:]})
        self.assertEqual(row['cohort'], 'historical')
        self.assertEqual(row['no-clue'], 5)
        self.assertEqual(row['package-info.java'], 1)
        self.assertEqual(row['package-info.groovy'], 1)
        generated = self.details['test/Parser.java']
        self.assertEqual(generated['file_sha256'], hashlib.sha256(parser).hexdigest())
        self.assertEqual(generated['sources_sha256'], self.module['sources_sha256'])
        self.assertEqual(generated['request'], 'antlr-marker')
        self.assertEqual(generated['grammar_hint'], 'test/Grammar.g4')
        self.assertEqual(generated['antlr_version_hint'], '4.13.2')
        self.assertEqual(self.details['test/Other.kt']['request'], 'kotlin')
        self.assertEqual(self.details['test/Ordinary.java']['kind'], 'other')
        self.assertEqual(self.details['test/Ordinary.java']['grammar_hint'], '')
        self.assertIn('주 LICENSE', self.module['sources_actions'])
        self.assertNotIn('주 LICENSE', self.module['binary_actions'])

    def test_shared_old_suffix_and_non_license_header_remain_separate(self):
        self.group.update(active_lines='4.3.2', source_findings='no-clue;other-clues')
        row = self.inspect({'test/Plain.java': b'package test;',
                            'test/WithTerms.java': b'// Copyright Example'})
        self.assertEqual(row['cohort'], 'priority')
        self.assertEqual(self.details['test/Plain.java']['finding'], 'no-clue')
        separate = self.details['test/WithTerms.java']
        self.assertEqual(separate['finding'], 'other-clues')
        self.assertEqual(separate['request'], 'identify-file-terms')
        self.assertEqual(separate['header_sha256'], hashlib.sha256(b'// Copyright Example').hexdigest())
        self.assertEqual(separate['author_tag'], 'not-checked')

    def test_later_hints_are_not_header_terms_or_proof_from_a_file_name(self):
        row = self.inspect({'test/package-info.java': b'/** docs\n * @author Example\n */',
                            'test/QModel.java': b'package test;\n// @Generated("test.Example")',
                            'test/Type.java': b'package test;\n@Generated("test.Example")\r\nclass Type {}',
                            'org/springframework/cglib/core/Example.java': b'package example;'})
        self.assertEqual(row['no-clue'], 4)
        self.assertEqual(row['author_tag_files'], 1)
        self.assertEqual(row['generated_annotation_files'], 1)
        self.assertIn('@author', self.details['test/package-info.java']['source_question'])
        self.assertEqual(self.details['test/QModel.java']['request'], 'file-origin')
        self.assertEqual(self.details['test/Type.java']['generator_hint'], 'test.Example')
        self.assertEqual(self.details['org/springframework/cglib/core/Example.java']['request'], 'cglib-path')
        self.assertEqual(self.module['disposition'], 'hold')

    def test_parent_declaration_and_matching_notices_do_not_resolve_wrong_version(self):
        self.group.update(pom_evidence='parent', parent_chain='g:mid:1@a;g:parent:2@b',
                          notice_pair='same', evidence_gaps='sources-notice:check-jpa-2.7-M2')
        owner, notice = groups.questions(self.group)
        self.assertIn('g:parent:2', owner)
        self.assertNotIn('g:mid:1', owner)
        self.assertIn('2.7 M2', notice)

    def test_public_title_change_is_not_a_copyright_conflict(self):
        self.group.update(public_notice='title-version-only')
        _, title = groups.questions(self.group)
        self.group.update(public_notice='conflict', component_hints='JSch')
        owner, conflict = groups.questions(self.group)
        self.assertIn('JSch', owner)
        self.assertNotIn('저작권 연도', title)
        self.assertIn('저작권 연도', conflict)
        self.assertIn('소스 NOTICE', conflict)

    def test_unreadable_comment_cannot_pass_as_missing_clue(self):
        with self.assertRaisesRegex(ValueError, '첫 주석 분류'):
            self.inspect({'test/Partial.java': b'/* unfinished'})

    def review(self, **changes):
        row = dict.fromkeys(groups.license_evidence.PRIORITY_FIELDS, '')
        row.update(group=self.gav[0], artifact=self.gav[1], version=self.gav[2], disposition='hold',
                   pom_evidence='direct', pom_sha256='a' * 64, binary_sha256='b' * 64, sources_sha256='c' * 64,
                   pair='match', assessment_sha256='d' * 64, source_mapping='absent', licensing='absent',
                   redistribution='absent')
        row.update(changes)
        return row

    def gate(self, row):
        return dict(row, pom_evidence=groups.rights.POM[row['pom_evidence']])

    def test_historical_reconcile_and_multiple_missing_replies_count_once(self):
        current = self.review(active_lines='4.3.2', tags='old;current')
        old = self.review(version='1-egov.0', pom_evidence='parent', parent_check='recorded', pair='mismatch')
        previous = 'org.example:module:1-egov.0'
        records = {self.member: current, previous: old}
        partitions = [dict(self.group, active_lines='4.3.2'), dict(self.group, members=previous)]
        totals = groups.reconcile(records, partitions, [current], [self.gate(old), self.gate(current)])
        self.assertEqual(totals['priority']['unresolved'], 1)
        self.assertEqual(totals['outside-priority']['unresolved'], 1)
        self.assertEqual(totals['historical']['parent_unverified'], 1)
        self.assertEqual(totals['historical']['pair_unmatched'], 1)
        self.assertEqual(totals['all']['source_mapping'], 2)
        self.assertEqual(totals['all']['unresolved'], 2)

    def test_same_count_cannot_mask_substituted_priority_or_source_hash(self):
        row = self.review(active_lines='4.3.2')
        records = {self.member: row}
        gate = [self.gate(row)]
        with self.assertRaisesRegex(ValueError, '현행 우선 집합'):
            groups.reconcile(records, [self.group], [row], gate)
        current = dict(self.group, active_lines='4.3.2')
        with self.assertRaisesRegex(ValueError, 'sources_sha256'):
            groups.reconcile(records, [current], [dict(row, sources_sha256='f' * 64)], gate)
        with self.assertRaisesRegex(ValueError, '우선 검토표 중복'):
            groups.reconcile(records, [current], [row, row], gate)
        with self.assertRaisesRegex(ValueError, '묶음 중복'):
            groups.reconcile(records, [current, current], [row], gate)
        with self.assertRaisesRegex(ValueError, '관문 좌표 누락'):
            groups.reconcile(records, [current], [row], [])

    def test_reordered_snapshot_is_not_renumbered(self):
        path = self.repository / 'review-groups.csv'
        path.write_bytes(b'members\nb\na\n')
        with self.assertRaisesRegex(ValueError, '묶음 번호'):
            list(groups.snapshot(path, hashlib.sha256(b'members\na\nb\n').hexdigest()))
