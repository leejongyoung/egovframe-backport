import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools import catalog, publication, submission


class PublicationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / 'contribution').mkdir()
        for name in (*submission.DRAFTS, *publication.SEPARATE):
            (self.root / name).write_bytes((catalog.ROOT / name).read_bytes())
        self.pr = self.root / publication.PR
        self.archive = self.root / 'build/submission.zip'

    def test_pr_is_checked_separately_even_with_unchanged_zip(self):
        submission.export(self.archive, self.root)
        (self.root / 'contribution/private.log').write_text('internal', encoding='utf-8')
        with self.pr.open('a', encoding='utf-8') as stream:
            stream.write('\n문서만 변경합니다.\n')
        publication.check(self.root, self.archive)
        with self.pr.open('a', encoding='utf-8') as stream:
            stream.write('[검토 기록](../reviews/decisions.csv)\n')
        with self.assertRaisesRegex(ValueError, 'readme-pr.md') as error:
            publication.check(self.root, self.archive)
        self.assertNotIn('decisions.csv', str(error.exception))

    def test_pr_cannot_be_replaced_by_a_link_even_to_identical_bytes(self):
        other = self.pr.rename(self.root / 'copy.md')
        self.pr.symlink_to(other)
        with self.assertRaisesRegex(ValueError, 'readme-pr.md'):
            publication.check(self.root)

    def test_center_letter_has_its_own_audience_even_with_an_unchanged_archive(self):
        submission.export(self.archive, self.root)
        with (self.root / publication.LETTER).open('a', encoding='utf-8') as stream:
            stream.write('[회의 기록](../contribution/document-reviews.csv)\n')
        with self.assertRaisesRegex(ValueError, 'center-letter.md'):
            publication.check(self.root, self.archive)

    def test_separate_drafts_and_report_are_forbidden_in_the_zip(self):
        for name in (*publication.SEPARATE, 'center-report.pdf'):
            with self.subTest(name=name):
                submission.export(self.archive, self.root)
                with ZipFile(self.archive, 'a') as archive:
                    archive.writestr(name, self.pr.read_bytes())
                with self.assertRaisesRegex(ValueError, 'ZIP 불일치'):
                    publication.check(self.root, self.archive)

    def test_scope_check_does_not_replace_pins(self):
        with (self.root / 'contribution/issue-503.md').open('a', encoding='utf-8') as stream:
            stream.write('\n공개 문구 변경\n')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            publication.check(self.root)

    def test_unlisted_destinations_and_hidden_local_paths(self):
        for text in (
            'EGOVFRAME-BACKPORT', '`build/phase5/run`', '/Users/reviewer/docs',
            r'C:\work\draft', 'file:///tmp/log', 'https://127.0.0.1/report',
            '[자료](https://github.com/user/internal/issues/503)',
            '[자료](https://github.com@example.org/eGovFramework/egovframe-runtime/issues/503)',
            '[자료](https://github.com/eGovFramework/egovframe-runtime/issues/503?token=private)',
            '[자료](//intranet/path)', '[자료](%2e%2e%2freviews)',
            '[자료][ref]\n[ref]: notes.md', '<img src="local.png">',
            '[reviews/decisions](https://github.com/eGovFramework/egovframe-runtime/issues/503)',
        ):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'brief.ko.md'):
                publication.check_text('contribution/brief.ko.md', text)

    def test_patch_cannot_expand_scope_even_after_a_digest_update(self):
        patch = (self.root / publication.PATCH).read_text(encoding='utf-8')
        for changed in (
            patch.replace('+++ b/README.md', '+++ b/pom.xml'),
            patch + '--- a/pom.xml\n+++ b/pom.xml\n@@ -1,1 +1,2 @@\n context\n+change\n',
            patch + '@@ -200,1 +207,2 @@\n context\n+change\n',
            '--- a/README.md\n+++ b/README.md\n@@ -1,1 +1,1 @@\n-old\n+new\n',
            '--- a/README.md\n+++ b/README.md\n@@ -1,1 +1,2 @@\n context\n+`build/cache`\n',
        ):
            with self.subTest(change=changed[-40:]), self.assertRaises(ValueError):
                publication.check_text(publication.PATCH, changed)
