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
                          review_routes='sources-copy', source_tasks='request-file-terms')
        self.files = io.StringIO()

    def inspect(self, entries):
        path = self.repository / cache.Pin(self.gav, cache.SOURCE_JAR, '').relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(path, 'w') as archive:
            for name, raw in entries.items():
                archive.writestr(name, raw)
        pin = cache.Pin(self.gav, cache.SOURCE_JAR, hashlib.sha256(path.read_bytes()).hexdigest())
        return groups.inspect_group(self.repository, 1, self.group, {self.member: pin}, csv.writer(self.files))

    def test_representative_package_header_does_not_hide_other_files_or_expand_priority(self):
        parser = b'\xef\xbb\xbf // Generated from test/Grammar.g4 by ANTLR 4.13.2\r\nclass Parser {}'
        row = self.inspect({'test/package-info.java': b'/** docs */', 'test/Parser.java': parser,
                            'test/package-info.groovy': b'// docs', 'test/Other.kt': b'package test',
                            'test/Ordinary.java': b'// docs\n' + parser[4:]})
        self.assertEqual(row[1], 'historical')
        counts = dict(zip((*groups.FINDINGS, *groups.KINDS), row[5:-2], strict=True))
        self.assertEqual(counts['no-clue'], 5)
        self.assertEqual(counts['package-info.java'], 1)
        self.assertEqual(counts['package-info.groovy'], 1)
        details = {r[-5]: r[-4:] for r in csv.reader(io.StringIO(self.files.getvalue()))}
        self.assertEqual(details['test/Parser.java'], [hashlib.sha256(parser).hexdigest(),
                                                     'antlr-marker', 'test/Grammar.g4', '4.13.2'])
        self.assertEqual(details['test/Other.kt'][1:], ['no-leading-comment', '', ''])
        self.assertEqual(details['test/Ordinary.java'][1:], ['other', '', ''])

    def test_shared_old_suffix_and_non_license_header_remain_separate(self):
        self.group.update(active_lines='4.3.2', source_findings='no-clue;other-clues')
        row = self.inspect({'test/Plain.java': b'package test;',
                            'test/WithTerms.java': b'// Copyright Example'})
        self.assertEqual(row[1], 'priority')
        self.assertEqual([r[-5] for r in csv.reader(io.StringIO(self.files.getvalue()))], ['test/Plain.java'])

    def test_unreadable_comment_cannot_pass_as_missing_clue(self):
        with self.assertRaisesRegex(ValueError, '첫 주석 분류'):
            self.inspect({'test/Partial.java': b'/* unfinished'})

    def test_reordered_snapshot_is_not_renumbered(self):
        path = self.repository / 'review-groups.csv'
        path.write_bytes(b'members\nb\na\n')
        with self.assertRaisesRegex(ValueError, '묶음 번호'):
            list(groups.snapshot(path, hashlib.sha256(b'members\na\nb\n').hexdigest()))
