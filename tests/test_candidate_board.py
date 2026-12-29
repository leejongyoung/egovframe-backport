import io
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools import candidate, candidate_board, catalog


class CandidateBoardTests(unittest.TestCase):
    def setUp(self):
        scratch = catalog.ROOT / 'build/phase9/39'
        scratch.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / 'private-input'
        self.source.mkdir()
        self.output = self.source.parent / 'candidate.html'

    def generate(self, *options):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return candidate_board.main(['--input', str(self.source), '--output', str(self.output), *options])

    def test_missing_inputs_stay_unchecked_even_with_stale_passing_summary(self):
        (self.source / 'summary.md').write_text('통과 · private log', encoding='utf-8')
        self.assertEqual(self.generate('--strict'), 1)
        page = self.output.read_text(encoding='utf-8')
        self.assertIn('지정 실행</dt><dd>미통과', page)
        for title in ('기준 Maven ↔ 검증 SBOM', '관리 모듈 캐시 일치', '권리 세 항목 모두 충족', '센터 대조 / 대상 JAR'):
            self.assertEqual(page.count(f'{title}</dt><dd>미대조'), 2)
        self.assertEqual(page.count('이식 패치와 독립 검토 승인 없음'), 1)
        self.assertNotIn('private log', page)
        self.assertNotIn(str(self.source.parent), page)

    def test_missing_target_does_not_inflate_comparison_or_leak_to_other_line(self):
        data = candidate.assess(self.source)
        older, newer = data.lines
        older['rebuild'] = (dict(jar_projects=4, targets=3, compared=2, identical=1), ['g:mvc:1'])
        older['holds'].append('실행환경 target 누락: `g:mvc:1`')
        newer['permissions'] = Counter(match=newer['modules'], approved=0)
        data.verification = data.parity = 'private run: ' + str(self.source)
        page = candidate_board.dashboard(data)
        self.assertIn('재빌드 target / 대상 JAR</dt><dd>3/4', page)
        self.assertIn('센터 대조 / 대상 JAR</dt><dd>2/4', page)
        self.assertIn('전체 SHA-256 일치 / 대조</dt><dd>1/2', page)
        self.assertIn(f'관리 모듈 캐시 일치</dt><dd>{newer["modules"]}/{newer["modules"]}', page)
        self.assertIn(f'권리 세 항목 모두 충족</dt><dd>0/{newer["modules"]}', page)
        self.assertIn('<small>4.3.2</small>실행환경 target 누락: <code>g:mvc:1</code>', page)
        self.assertIn('<small>4.3.2 · 5.1.0-Beta-2</small>패치:', page)
        self.assertNotIn('private run', page)
        self.assertNotIn(str(self.source), page)

    def test_hold_text_is_not_executable_markup(self):
        item = candidate_board.item('누락: `</code><script>run()</script>`', ['4.3.2'])
        self.assertNotIn('<script>', item)
        self.assertIn('&lt;/code&gt;&lt;script&gt;run()&lt;/script&gt;', item)

    def test_invalid_input_cannot_replace_report_or_write_to_inputs(self):
        self.output.write_bytes(b'previous')
        malformed = self.source / 'invalid.json'
        malformed.write_text('{}', encoding='utf-8')
        with self.assertRaises(SystemExit) as error:
            self.generate('--rebuild', str(malformed))
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.output.read_bytes(), b'previous')
        self.output = self.source / 'inside.html'
        with self.assertRaises(SystemExit) as error:
            self.generate()
        self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.output.exists())
