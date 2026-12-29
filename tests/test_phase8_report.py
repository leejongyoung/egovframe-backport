import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools import catalog, phase8_report, platform_results


class Phase8ReportTests(unittest.TestCase):
    def setUp(self):
        scratch = catalog.ROOT / 'build/phase8/36'
        scratch.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'private-run'
        self.replay = self.root / 'private-replay'
        self.source.mkdir()
        self.replay.mkdir()
        self.evidence = json.loads(platform_results.SNAPSHOT.read_bytes())['evidence']
        for item in self.evidence['artifacts'].values():
            receipt = item['receipt']
            path = self.replay / f"{receipt['os']}-{receipt['profile']}.json"
            path.write_text(json.dumps(receipt), encoding='utf-8')

    def generate(self, output):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return phase8_report.main(['--input', str(self.source), '--platform', str(self.replay),
                                       '--output', str(output)])

    def test_hosted_pass_cannot_fill_missing_local_results(self):
        (self.source / 'summary.md').write_text('통과 · private-summary', encoding='utf-8')
        output = self.root / 'report.md'
        self.assertEqual(self.generate(output), 1)
        text = output.read_text(encoding='utf-8')
        self.assertIn('지정 실행: **미통과**', text)
        self.assertIn('교차 OS 대조: **통과**', text)
        self.assertIn(self.evidence['run']['head_sha'], text)
        self.assertIn('외부 제출은 보류', text)
        self.assertNotIn('private-', text)

    def test_other_valid_architecture_is_not_the_retained_receipt(self):
        path = self.replay / 'linux-line43.json'
        receipt = json.loads(path.read_bytes())
        receipt['arch'] = 'aarch64' if receipt['arch'] != 'aarch64' else 'amd64'
        path.write_text(json.dumps(receipt), encoding='utf-8')
        lines, matched = phase8_report.platform_status(self.replay)
        self.assertFalse(matched)
        self.assertIn('보관본과 불일치', '\n'.join(lines))

    def test_missing_raw_receipt_does_not_default_to_the_retained_one(self):
        (self.replay / 'windows-line51.json').unlink()
        lines, matched = phase8_report.platform_status(self.replay)
        self.assertFalse(matched)
        self.assertIn('자료 누락', '\n'.join(lines))

    def test_output_cannot_overwrite_replay_input_through_directory_alias(self):
        link = self.root / 'alias'
        link.symlink_to(self.replay, target_is_directory=True)
        original = self.replay / 'report.md'
        original.write_bytes(b'previous')
        with self.assertRaises(SystemExit) as error:
            self.generate(link / 'report.md')
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(original.read_bytes(), b'previous')
