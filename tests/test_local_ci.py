import contextlib
import importlib.util
import io
import json
import py_compile
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.local_ci import (CATALOG, ROOT, WORKFLOW, Step, artifact, catalog_parity, catalog_products,
                            execute, input_digest, read_summary, retained_inputs, source_names, verify_products,
                            verify_steps)


class CatalogParityTests(unittest.TestCase):
    workflow = (ROOT / WORKFLOW).read_text(encoding='utf-8')

    def test_checked_in_workflow_including_continuations_and_summary(self):
        result = catalog_parity(self.workflow.replace('\n', '\r\n'), CATALOG)
        self.assertEqual(result['commands'], len(CATALOG))
        self.assertNotIn('build/phase5/submission.zip', result['upload_patterns'])

    def test_local_reordering_missing_output_and_lost_summary_capture(self):
        with self.assertRaisesRegex(ValueError, '명령 불일치'):
            catalog_parity(self.workflow, (CATALOG[1], CATALOG[0], *CATALOG[2:]))
        for step in CATALOG:
            if step.outputs:
                with self.subTest(step=step.command), self.assertRaisesRegex(ValueError, '산출물 불일치'):
                    catalog_parity(self.workflow, tuple(s._replace(outputs=s.outputs[:-1]) if s == step else s
                                                        for s in CATALOG))
        with self.assertRaisesRegex(ValueError, '명령 불일치'):
            catalog_parity(self.workflow, tuple(s._replace(summary=False) for s in CATALOG))

    def test_hosted_drift_distinguishes_commands_uploads_and_runner_policy(self):
        for old, new, error in (
                ('verification.runtime.validation.test_options', '', '명령 불일치'),
                ('build/sbom/managed-*.cdx.json', 'build/sbom/*', '업로드 경로 불일치'),
                ('            build/reports/index.html', '            build/phase5/submission.zip', '업로드 경로 불일치'),
                ('ubuntu-24.04', 'ubuntu-latest', '실행 환경')):
            with self.subTest(old=old), self.assertRaisesRegex(ValueError, error):
                catalog_parity(self.workflow.replace(old, new), CATALOG)


class LocalCiTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.work = self.root / 'current'
        self.work.mkdir()
        (self.work / 'input.json').write_text('{"line":"4.3.2"}', encoding='utf-8')
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))

    def test_empty_discovery_preserves_earlier_summary_but_stops_the_run(self):
        (self.work / 'tests').mkdir()
        steps = (Step('-m json.tool input.json', ('catalog.md',), summary=True),
                 Step('-m unittest discover -s tests'),
                 Step('-m json.tool input.json after.json'))
        records = []
        with self.assertRaises((subprocess.CalledProcessError, ValueError)):
            execute(self.work, steps, records)
        self.assertEqual([row['status'] for row in records], ['passed', 'failed', 'not_run'])
        self.assertEqual(records[1]['tests'], 0)
        self.assertEqual(json.loads((self.work / 'catalog.md').read_bytes()), {'line': '4.3.2'})
        self.assertFalse((self.work / 'after.json').exists())

    def test_previous_run_cannot_supply_missing_output_even_on_exit_zero(self):
        old = self.root / 'previous'
        old.mkdir()
        (old / 'summary.md').write_text('previous', encoding='utf-8')
        records = []
        with self.assertRaisesRegex(ValueError, 'summary.md'):
            execute(self.work, (Step('-m json.tool input.json result.json', ('summary.md',)),), records)
        self.assertEqual(records[0]['exit'], 0)
        self.assertEqual(records[0]['status'], 'failed')
        (self.work / 'summary.md').symlink_to(old / 'summary.md')
        with self.assertRaises(ValueError):
            artifact(self.work, 'summary.md')

    def test_git_snapshot_keeps_tracked_dotfiles_and_skips_even_tracked_cache_files(self):
        tracked = self.work / '.github/workflows/job.yml'
        tracked.parent.mkdir(parents=True)
        tracked.write_bytes(b'job')
        cache = self.work / 'pkg/__pycache__'
        cache.mkdir(parents=True)
        (cache / 'old.pyc').write_bytes(b'old')
        (cache / 'hidden.py').write_bytes(b'hidden')
        copy = self.root / 'retained'
        entries = [b'H .github/workflows/job.yml', b'? input.json', b'H pkg/__pycache__/old.pyc',
                   b'? pkg/__pycache__/hidden.py']
        digest = input_digest(self.work, source_names(entries), copy_to=copy)
        self.assertEqual((copy / '.github/workflows/job.yml').read_bytes(), b'job')
        self.assertEqual((copy / 'input.json').read_bytes(), (self.work / 'input.json').read_bytes())
        self.assertFalse((copy / 'pkg').exists())
        self.assertEqual((cache / 'old.pyc').read_bytes(), b'old')
        self.assertEqual(input_digest(copy, retained_inputs(copy)), digest)

    def test_untracked_hidden_files_and_standalone_bytecode_stop_before_copy(self):
        for entry, error in ((b'? .local', '숨김'), (b'? tools/.untracked/config.py', '숨김'),
                             (b'H tools/helper.pyc', '바이트코드'), (b'? old.PYO', '바이트코드')):
            with self.subTest(entry=entry), self.assertRaisesRegex(ValueError, error):
                input_digest(self.work, source_names([b'H input.json', entry]), copy_to=self.root / 'retained')
        self.assertFalse((self.root / 'retained').exists())

    def test_python_and_its_child_read_source_even_with_valid_unchecked_bytecode(self):
        module = self.work / 'value.py'
        module.write_bytes(b'VALUE = "old"')
        cache = self.work / '__pycache__' / Path(importlib.util.cache_from_source(str(module))).name
        py_compile.compile(str(module), cfile=str(cache), doraise=True,
                           invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
        module.write_bytes(b'VALUE = "new"')
        (self.work / 'read_value.py').write_text('''import subprocess, sys
from value import VALUE
print(VALUE, subprocess.check_output([sys.executable, "-c", "from value import VALUE; print(VALUE)"]).strip().decode())
''', encoding='utf-8')
        execute(self.work, (Step('read_value.py', ('catalog.md',), summary=True),), [])
        self.assertEqual((self.work / 'catalog.md').read_bytes().strip(), b'new new')
        self.assertTrue(cache.is_file())
        with self.assertRaisesRegex(ValueError, 'Python 캐시'):
            input_digest(self.work, retained_inputs(self.work))

    def test_retained_nested_and_hidden_material_is_not_a_build_output(self):
        original = input_digest(self.work, retained_inputs(self.work))
        for folder in ('pkg/.local', 'pkg/build', 'pkg/target', 'pkg/.gradle', 'verification/target'):
            extra = self.work / folder / 'extra.py'
            extra.parent.mkdir(parents=True)
            extra.write_bytes(b'value = 1')
            with self.subTest(folder=folder):
                self.assertNotEqual(input_digest(self.work, retained_inputs(self.work)), original)
                java_digest = input_digest(self.work, retained_inputs(self.work, integrations=True))
                self.assertEqual(java_digest == original, folder == 'verification/target')
            extra.unlink()

    def test_retained_digest_detects_changed_and_extra_inputs_not_outputs(self):
        copy = self.root / 'retained'
        digest = input_digest(self.work, [b'input.json'], copy_to=copy)
        (copy / 'catalog.md').write_bytes(b'summary')
        (copy / 'build').mkdir()
        (copy / 'build/report').write_bytes(b'report')
        self.assertEqual(input_digest(copy, retained_inputs(copy)), digest)
        extra = copy / 'extra.py'
        extra.write_bytes(b'print(1)')
        self.assertNotEqual(input_digest(copy, retained_inputs(copy)), digest)
        extra.unlink()
        (copy / 'input.json').write_bytes(b'{}')
        self.assertNotEqual(input_digest(copy, retained_inputs(copy)), digest)

    def test_failed_or_duplicate_status_is_not_a_receipt(self):
        path = self.root / 'summary.json'
        for text, error in [('{"status":"failed"}', '통과 요약'),
                            ('{"status":"failed","status":"passed"}', '중복 JSON'),
                            ('{"status":"passed"', 'Expecting')]:
            path.write_text(text, encoding='utf-8')
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, error):
                read_summary(path)

    def test_verification_rejects_missing_failed_reordered_or_misdirected_results(self):
        steps = (Step('-m json.tool input.json result.json', ('result.json',)),
                 Step('-m json.tool input.json', ('catalog.md',), summary=True))
        records = []
        execute(self.work, steps, records)
        verify_steps(self.work, steps, records)
        for changed in (records[:1], records[::-1],
                        *[[dict(records[0], **change), records[1]] for change in (
                            {'status': 'not_run'}, {'status': 'failed'}, {'exit': 1}, {'exit': False},
                            {'elapsed_ms': -1}, {'outputs': ['catalog.md']})]):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                verify_steps(self.work, steps, changed)
        (self.work / 'result.json').unlink()
        with self.assertRaisesRegex(ValueError, 'result.json'):
            verify_steps(self.work, steps, records)

    def test_verification_requires_real_test_counts(self):
        tests = self.work / 'tests'
        tests.mkdir()
        (tests / 'test_json.py').write_text('''import json, unittest
from pathlib import Path

class Test(unittest.TestCase):
    def test_line(self):
        self.assertEqual(json.loads(Path("input.json").read_bytes())["line"], "4.3.2")
''', encoding='utf-8')
        steps = (Step('-m unittest discover -s tests'),)
        records = []
        execute(self.work, steps, records)
        verify_steps(self.work, steps, records)
        for count in (0, -1, True, 1.0):
            with self.subTest(count=count), self.assertRaises(ValueError):
                verify_steps(self.work, steps, [dict(records[0], tests=count)])

    def test_product_replay_rejects_nonempty_corruption_and_extra_uploads(self):
        for name, content in catalog_products(self.work):
            path = self.work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        verify_products(self.work)
        extra = self.work / 'build/sbom/managed-old.cdx.json'
        extra.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, '목록'):
            verify_products(self.work)
        extra.unlink()
        for name in ('build/phase5/submission.zip', 'build/sbom/managed-4.3.2.cdx.json',
                     'build/sbom/lines.md', 'build/reports/index.html', 'catalog.md'):
            path = self.work / name
            original = path.read_bytes()
            path.write_bytes(original[:-1] + b'!')
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                verify_products(self.work)
            path.write_bytes(original)

    def test_matrix_report_must_be_nonempty_and_unambiguous(self):
        pattern = 'run-*/summary.md'
        first = self.work / 'run-a/summary.md'
        first.parent.mkdir()
        first.touch()
        with self.assertRaises(ValueError):
            artifact(self.work, pattern)
        first.write_text('first', encoding='utf-8')
        self.assertEqual(artifact(self.work, pattern), 'run-a/summary.md')
        second = self.work / 'run-b/summary.md'
        second.parent.mkdir()
        second.write_text('second', encoding='utf-8')
        with self.assertRaises(ValueError):
            artifact(self.work, pattern)
