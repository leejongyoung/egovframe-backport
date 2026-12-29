import hashlib
import io
import json
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools import classpath_parity as parity


class ClasspathParityTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'private-workspace'
        self.raw = self.root / 'run'
        self.ci = self.root / 'receipts'
        self.runs = parity.plan()
        self.gradle = next(run for run in self.runs if run.scope == 'exploratory')
        self.gav = 'org.example:helper:1.0+build'

    def cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            status = parity.main(list(map(str, args)))
        text = out.getvalue()
        self.assertNotIn('private-workspace', text)
        return status, text

    def jar(self, gav, gradle, content=None):
        group, name, version, *classifier = gav.split(':')
        filename = '-'.join((name, version, *classifier)) + '.jar'
        if gradle:
            folder = self.root / 'files-2.1' / group / name / version / ('a' * 39)
        else:
            folder = self.root / 'custom-cache' / group.replace('.', '/') / name / version
        path = folder / filename
        if not path.exists() or content is not None:
            folder.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr(zipfile.ZipInfo('resource'), content or gav)
        return path

    def inputs(self, *, receipts=False):
        for run in self.runs:
            if receipts:
                path = self.ci / run.directory / 'parity.json'
                data = {run.servlet_api: 'a' * 64, self.gav: 'b' * 64, self.gav + ':tests': 'c' * 64}
                text = json.dumps(data)
            else:
                path = self.raw / run.directory / 'test-classpath.txt'
                gradle = run.scope == 'exploratory'
                dependencies = [run.servlet_api, self.gav, self.gav + ':tests']
                if gradle:
                    dependencies.reverse()
                text = os.pathsep.join(str(self.jar(gav, gradle)) for gav in dependencies)
            path.parent.mkdir(parents=True)
            path.write_text(text, encoding='utf-8')

    def test_different_cache_roots_order_and_classifiers_round_trip_without_paths(self):
        self.inputs()
        status, local = self.cli('--input', self.raw)
        self.assertEqual(status, 0, local)
        for run in self.runs:
            src = self.raw / run.directory / 'test-classpath.txt'
            dst = self.ci / run.directory / 'parity.json'
            status, text = self.cli('--classpath', src, '--output', dst)
            self.assertEqual(status, 0, text)
            self.assertEqual(json.loads(dst.read_text(encoding='utf-8')), {
                gav: hashlib.sha256(self.jar(gav, False).read_bytes()).hexdigest()
                for gav in (run.servlet_api, self.gav, self.gav + ':tests')})
        self.assertEqual(self.cli('--input', self.ci), (0, local))
        self.jar(self.gav, True, 'changed bytes at the same coordinate')
        status, text = self.cli('--input', self.raw)
        self.assertEqual(status, 1)
        self.assertIn('| 0 | 0 | 0 | 1 | 차이 있음 |', text)
        self.assertEqual(self.cli('--input', self.ci), (0, local))

    def test_one_jdk_with_missing_extra_and_changed_version(self):
        self.inputs(receipts=True)
        path = self.ci / self.gradle.directory / 'parity.json'
        path.write_text(json.dumps({self.gradle.servlet_api: 'a' * 64,
                                    'org.example:helper:2': 'd' * 64,
                                    'org.example:helper:1.0+build:sources': 'c' * 64}), encoding='utf-8')
        status, text = self.cli('--input', self.ci)
        self.assertEqual(status, 1)
        self.assertIn('| 1 | 1 | 1 | 0 | 차이 있음 |', text)
        self.assertEqual(text.count('차이 있음'), 1)

    def test_rejects_wrong_line_even_if_all_jobs_match(self):
        self.inputs(receipts=True)
        for run in self.runs:
            path = self.ci / run.directory / 'parity.json'
            path.write_text(json.dumps({self.gradle.servlet_api: 'a' * 64}), encoding='utf-8')
        status, text = self.cli('--input', self.ci)
        self.assertEqual(status, 1)
        self.assertIn('Servlet API', text)

    def test_rejects_unexpected_missing_nested_or_mixed_inputs(self):
        self.inputs(receipts=True)
        path = self.ci / self.gradle.directory / 'parity.json'
        original = path.read_bytes()
        for other in (self.ci / 'unknown' / 'parity.json', path.parent / 'copy' / 'parity.json',
                      path.with_name('test-classpath.txt')):
            with self.subTest(other=other):
                other.parent.mkdir(exist_ok=True)
                other.write_bytes(original)
                self.assertEqual(self.cli('--input', self.ci)[0], 1)
                other.unlink()
        path.unlink()
        status, text = self.cli('--input', self.ci)
        self.assertEqual(status, 1)
        self.assertIn(self.gradle.directory, text)
        self.assertIn('입력 누락', text)
        path.with_name('test-classpath.txt').write_bytes(original)
        self.assertIn('혼용', self.cli('--input', self.ci)[1])

    def test_receipts_do_not_accept_duplicate_or_malformed_data_or_echo_it(self):
        self.inputs(receipts=True)
        path = self.ci / self.gradle.directory / 'parity.json'
        original = path.read_text(encoding='utf-8')
        for bad in ('null', '{}', '[]', 'invalid', original.replace('b' * 64, 'z' * 64),
                    original.replace('"' + 'b' * 64 + '"', 'false'),
                    original[:-1] + ', "org.example:helper:2": "' + 'b' * 64 + '"}',
                    original[:-1] + ', "' + self.gav + '": "' + 'b' * 64 + '"}',
                    original[:-1] + ', "path": "/private-workspace/file"}'):
            with self.subTest(bad=bad):
                path.write_text(bad, encoding='utf-8')
                status, text = self.cli('--input', self.ci)
                self.assertEqual(status, 1)
                self.assertIn('비교 불가', text)

    def test_unidentified_entries_are_not_silently_dropped_on_export(self):
        good = self.jar(self.gav, True)
        unknown = self.root / good.name
        unknown.write_bytes(good.read_bytes())
        invalid = self.jar('org.example:bad:1', True)
        invalid.write_bytes(b'not a JAR')
        wrong = good.with_name('wrong-1.jar')
        wrong.write_bytes(good.read_bytes())
        src = self.root / 'test-classpath.txt'
        dst = self.root / 'parity.json'
        for extra in ('', 'relative.jar', unknown, invalid, wrong, good, self.root / 'missing.jar'):
            with self.subTest(extra=extra):
                src.write_text(f'{good}{os.pathsep}{extra}', encoding='utf-8')
                self.assertEqual(self.cli('--classpath', src, '--output', dst)[0], 1)
                self.assertFalse(dst.exists())
