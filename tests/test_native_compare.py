from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import native_compare as native, reactor43
from verification.runtime.native import cases


FILE = 'org.egovframe.rte.fdl.filehandling'
EXCEL = 'org.egovframe.rte.fdl.excel'


def row(state, kind, passed=0, errors=0, skipped=0):
    tests = passed + errors + skipped
    return dict(reactor=state, classification=kind, tests=tests, passed=passed, skipped=skipped,
                errors=errors, failures=0, xml=int(tests > 0))


def fixture(variant, system, line):
    projects = {name: row('SUCCESS', 'passed', 1) for name in native.PROJECTS[line]}
    for name, kind in native.WITHOUT_XML[line].items():
        projects[name] = row('SUCCESS', kind)
    windows, issues, diagnostics = [], [], []
    if line == 'line43':
        diagnostics.append('fieldchecks-compile')
        projects[reactor43.MVC] = row('FAILURE', 'fieldchecks-compile')
        status = 'passed' if system == 'windows' else 'skipped'
        windows = [dict(module=FILE, classname=cases.WINDOWS_CLASS, name=name, status=status, type='')
                   for name in cases.WINDOWS_METHODS]
        if system == 'windows':
            projects[FILE] = row('SUCCESS', 'passed', 5)
        else:
            projects[FILE] = row('SUCCESS', 'partial', 1, skipped=4)
            issues.extend(windows)
    elif variant == 'original':
        projects[FILE] = row('FAILURE', 'test-issues', 1, errors=1, skipped=1)
        projects[EXCEL] = row('SKIPPED', 'reactor-skipped')
        projects[reactor43.MVC] = row('SKIPPED', 'reactor-skipped')
    else:
        projects[FILE] = row('SUCCESS', 'partial', 2, skipped=1)
        issues.append(dict(module=FILE, classname=FILE + '.ExampleTest', name='conditional', status='skipped', type=''))
    failed = line == 'line43' or variant == 'original'
    totals = {key: sum(item[key] for item in projects.values())
              for key in ('tests', 'passed', 'failures', 'errors', 'skipped', 'xml')}
    report = dict(line=line, stage='report', package_exit=int(line == 'line43'), provider_exit=0,
                  status='maven-failure' if failed else 'success', exit_code=int(failed),
                  build='FAILURE' if failed else 'SUCCESS', totals=totals, projects=projects, diagnostics=diagnostics)
    return report, dict(issues=issues, windows43=windows, patches=native.patches(line))


def save(path, data):
    path.write_text(json.dumps(data), encoding='utf-8')


class NativeComparisonTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.before, self.after = root / 'before', root / 'after'
        self.output = root / 'report/comparison.json'
        pins = native.sources()
        for variant, base in [('original', self.before), ('control', self.after)]:
            run = native.RUNS[variant]
            for system, os_name in native.SYSTEMS.items():
                for line, source in pins.items():
                    directory = base / f'{variant}-{system}-{line}-1'
                    work = directory / 'work'
                    work.mkdir(parents=True)
                    save(directory / 'revision.json', dict(source, LINE=line, RUNNER_OS=os_name, RUNNER_ARCH='X64',
                         GITHUB_REPOSITORY=native.REPOSITORY, GITHUB_RUN_ID=run['id'], GITHUB_SHA=run['sha'],
                         GITHUB_RUN_ATTEMPT=run['attempt']))
                    report, evidence = fixture(variant, system, line)
                    save(work / 'result.json', report)
                    if variant == 'control':
                        save(work / 'cases.json', evidence)
        self.beta = self.after / 'control-linux-line51-1'
        self.args = ['--original', str(self.before), '--control', str(self.after), '--output', str(self.output)]

    def test_maven_failure_is_comparable_but_success_with_skips_is_not_release_approval(self):
        save(self.before / 'verified.json', {})  # 보관용 메타데이터로 대체하지 않는다.
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(0, native.main(self.args))
        report = json.loads(self.output.read_bytes())
        self.assertEqual('HOLD', report['decision'])
        self.assertIn('linux line51 maven-failure -> success', out.getvalue())
        pairs = {(p['os'], p['line']): p for p in report['pairs']}
        self.assertEqual(6, len(pairs))
        pair = pairs['linux', 'line51']
        self.assertEqual(dict(SUCCESS=3, FAILURE=-1, SKIPPED=-2), pair['delta']['reactor'])
        self.assertEqual(dict(tests=2, passed=3, errors=-1, skipped=0, failures=0, xml=2), pair['delta']['totals'])
        self.assertEqual(dict(original='SKIPPED', control='SUCCESS'), pair['changes'][EXCEL])
        self.assertEqual(1, pair['control']['totals']['skipped'])
        self.assertEqual(4, pairs['macos', 'line43']['control']['totals']['skipped'])
        self.assertEqual(0, pairs['windows', 'line43']['control']['totals']['skipped'])
        self.assertEqual('maven-failure', pairs['windows', 'line43']['control']['status'])

    def test_runner_failure_does_not_become_a_zero_test_comparison(self):
        save(self.beta / 'work/result.json', dict(status='runner-failure', stage='provider'))
        (self.beta / 'work/cases.json').unlink()
        err = StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as caught:
            native.main(self.args)
        self.assertEqual(2, caught.exception.code)
        self.assertIn('runner-failure (provider)', err.getvalue())
        self.assertFalse(self.output.exists())

    def test_six_directories_do_not_substitute_for_a_missing_pair(self):
        self.beta.rename(self.after / 'diagnostic-linux-line51-1')
        with self.assertRaisesRegex(ValueError, '3 OS'):
            native.compare(self.before, self.after)

    def test_rejects_mixed_identity_and_source_even_with_six_pairs(self):
        path = self.beta / 'revision.json'
        revision = json.loads(path.read_bytes())
        for key, wrong in [('GITHUB_SHA', native.RUNS['original']['sha']), ('GITHUB_RUN_ATTEMPT', '2'),
                           ('GITHUB_RUN_ID', native.RUNS['original']['id']), ('RUNNER_OS', 'macOS'),
                           ('RUNNER_ARCH', 'ARM64'), ('tree', '0' * 40), ('archive_sha256', '0' * 64)]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'revision.json'):
                save(path, {**revision, key: wrong})
                native.compare(self.before, self.after)

    def test_rejects_inconsistent_counts_classifications_and_exit_codes(self):
        path = self.before / 'original-linux-line51-1/work/result.json'
        initial = path.read_bytes()
        for mutation in (lambda d: d.update(exit_code=0), lambda d: d.update(provider_exit=False),
                         lambda d: d['totals'].update(xml=1), lambda d: d['projects'][FILE].update(passed=True),
                         lambda d: d['projects'][EXCEL].update(classification='passed'),
                         lambda d: d['projects'][FILE].update(reactor='SUCCESS'),
                         lambda d: d['projects'].update(other=d['projects'].pop(EXCEL))):
            report = json.loads(initial)
            mutation(report)
            save(path, report)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                native.compare(self.before, self.after)

    def test_rejects_unbound_or_inconsistent_case_evidence(self):
        path = self.beta / 'work/cases.json'
        evidence = json.loads(path.read_bytes())
        for wrong in [dict(issues=[]), dict(patches={'beta-offline-io.patch': '0' * 64}), dict(diagnostic={})]:
            save(path, evidence | wrong)
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                native.compare(self.before, self.after)
        path.write_text('{"issues":[],"issues":[]}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '중복 JSON 키'):
            native.compare(self.before, self.after)
