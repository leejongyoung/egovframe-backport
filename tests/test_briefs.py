import tempfile
import unittest
from pathlib import Path

from tools import briefs, catalog


class BriefTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for name in ('brief.ko.md', 'brief.en.md', 'runtime-readme.patch'):
            (self.folder / name).write_bytes((catalog.ROOT / 'contribution' / name).read_bytes())

    def change(self, name, old, new):
        path = self.folder / name
        text = path.read_text(encoding='utf-8')
        path.write_text(text.replace(old, new), encoding='utf-8')

    def test_shared_wrong_source_coordinate_is_not_parity(self):
        for name in ('brief.ko.md', 'brief.en.md', 'runtime-readme.patch'):
            self.change(name, briefs.GAV, briefs.GAV + '-SNAPSHOT')
        with self.assertRaisesRegex(ValueError, '좌표'):
            briefs.check(self.folder)

    def test_patch_version_anchor_drift(self):
        self.change('runtime-readme.patch', '#L73', '#L74')
        with self.assertRaisesRegex(ValueError, 'README 패치.*링크'):
            briefs.check(self.folder)

    def test_translated_claim_reverses_source_limit(self):
        self.change('brief.en.md', 'cannot establish', 'can establish')
        with self.assertRaisesRegex(ValueError, 'brief.en.md.*검토 문구'):
            briefs.check(self.folder)

    def test_wrong_issue_label_on_correct_url(self):
        self.change('brief.ko.md', '[#503]', '[#505]')
        with self.assertRaisesRegex(ValueError, 'brief.ko.md.*#503'):
            briefs.check(self.folder)

    def test_same_unreviewed_destination_in_both_languages(self):
        for name in ('brief.ko.md', 'brief.en.md'):
            self.change(name, 'www.egovframe.go.kr/', 'www.egovframe.go.kr.invalid/')
        with self.assertRaisesRegex(ValueError, 'brief.ko.md.*링크'):
            briefs.check(self.folder)

    def test_extra_unformatted_version(self):
        self.change('brief.en.md', 'different version', 'different version (6.2.20)')
        with self.assertRaisesRegex(ValueError, 'brief.en.md.*추가 기술 표기'):
            briefs.check(self.folder)
