from contextlib import redirect_stderr, redirect_stdout
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools import native_compare as native, reactor43, receipt_archive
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
        self.populate('original', self.before, native.RUNS['original'])
        self.populate('control', self.after, native.RUNS['control'])
        self.beta = self.after / 'control-linux-line51-1'
        self.args = ['--original', str(self.before), '--control', str(self.after), '--output', str(self.output)]

    def populate(self, variant, base, run):
        pins = native.sources()
        for system, os_name in native.SYSTEMS.items():
            for line, source in pins.items():
                if variant == 'diagnostic' and (system, line) not in receipt_archive.DIAGNOSTIC:
                    continue
                directory = base / f'{variant}-{system}-{line}-1'
                work = directory / 'work'
                work.mkdir(parents=True)
                save(directory / 'revision.json', dict(source, LINE=line, RUNNER_OS=os_name, RUNNER_ARCH='X64',
                     GITHUB_REPOSITORY=native.REPOSITORY, GITHUB_RUN_ID=run['id'], GITHUB_SHA=run['sha'],
                     GITHUB_RUN_ATTEMPT=run['attempt']))
                report, evidence = fixture(variant, system, line)
                if variant == 'diagnostic':
                    evidence.update(diagnostic={}, patches=native.patches(line, diagnostic=system))
                    report['projects'][FILE]['passed'] += 1
                    report['projects'][FILE]['tests'] += 1
                    report['totals']['passed'] += 1
                    report['totals']['tests'] += 1
                save(work / 'result.json', report)
                if variant != 'original':
                    save(work / 'cases.json', evidence)

    def capture(self):
        self.diagnostic = self.before.parent / 'diagnostic'
        self.populate('diagnostic', self.diagnostic, native.DIAGNOSTIC)
        self.args.extend(['--diagnostic', str(self.diagnostic)])
        self.enterContext(patch.object(receipt_archive, 'LEDGER', self.before.parent / 'runs.csv'))
        self.folders = (self.before, self.after, self.diagnostic)
        self.pack()

    def pack(self):
        with receipt_archive.LEDGER.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, receipt_archive.HEADER)
            writer.writeheader()
            identifier = 100
            for folder in self.folders:
                metadata = []
                for directory in sorted(p for p in folder.iterdir() if p.is_dir()):
                    variant = directory.name.split('-')[0]
                    pin = native.DIAGNOSTIC if variant == 'diagnostic' else native.RUNS[variant]
                    report = json.loads((directory / 'work/result.json').read_bytes())
                    path = directory.with_suffix('.zip')
                    with ZipFile(path, 'w') as archive:
                        for member in directory.rglob('*.json'):
                            archive.write(member, member.relative_to(directory))
                    digest = sha256(path.read_bytes()).hexdigest()
                    identifier += 1
                    writer.writerow(dict(run=pin['id'], attempt=pin['attempt'], commit=pin['sha'],
                                         artifact=directory.name, id=identifier, zip_sha256=digest,
                                         maven_exit=report['exit_code'], **report['totals']))
                    metadata.append(dict(name=directory.name, id=identifier, digest='sha256:' + digest,
                                         size_in_bytes=path.stat().st_size,
                                         workflow_run=dict(id=int(pin['id']), head_sha=pin['sha'])))
                save(folder / 'artifacts.json', dict(total_count=len(metadata), artifacts=metadata))

    def test_archives_keep_diagnostic_results_out_of_pairs(self):
        self.capture()
        baseline = native.compare(self.before, self.after)
        with redirect_stdout(StringIO()):
            self.assertEqual(0, native.main(self.args))
        report = json.loads(self.output.read_bytes())
        archives = report.pop('archives')
        matrix = report.pop('matrix')
        self.assertEqual(baseline, report)
        for item in matrix:
            system, line = item['os'], item['line']
            for variant in ('original', 'control', 'diagnostic'):
                artifact = item['jobs'][variant]
                if variant == 'diagnostic' and (system, line) not in receipt_archive.DIAGNOSTIC:
                    self.assertIsNone(artifact)
                    continue
                job = archives[variant]['jobs'][artifact]
                self.assertEqual((system, line), (job['os'], job['line']))
                self.assertEqual('retained', job['origin'])
                failed = line == 'line43' or variant == 'original'
                self.assertEqual('maven-failure' if failed else 'success', job['status'])
                self.assertEqual([reactor43.MVC] if line == 'line43' else [FILE] if failed else [],
                                 job['failed_projects'])
                self.assertEqual([EXCEL, reactor43.MVC] if line == 'line51' and failed else [],
                                 job['skipped_projects'])
        self.assertEqual({(os, line) for os in native.SYSTEMS for line in native.SOURCES},
                         {(item['os'], item['line']) for item in matrix})
        name = 'diagnostic-windows-line51-1'
        diagnostic = archives['diagnostic']['jobs'][name]
        control = archives['control']['jobs']['control-windows-line51-1']
        self.assertEqual(control['totals']['passed'] + 1, diagnostic['totals']['passed'])
        self.assertEqual(sha256((self.diagnostic / f'{name}.zip').read_bytes()).hexdigest(), diagnostic['zip_sha256'])

    def test_join_preserves_partial_all_skipped_and_missing_xml_per_job(self):
        self.capture()
        folder = self.diagnostic / 'diagnostic-macos-line51-1/work'
        data = json.loads((folder / 'result.json').read_bytes())
        data['projects'][FILE] = row('SUCCESS', 'all-skipped', skipped=1)
        data['projects'][EXCEL] = row('FAILURE', 'compile')
        data['projects'][reactor43.MVC] = row('SKIPPED', 'reactor-skipped')
        data.update(status='maven-failure', exit_code=1, build='FAILURE')
        for field in data['totals']:
            data['totals'][field] = sum(p[field] for p in data['projects'].values())
        save(folder / 'result.json', data)
        self.pack()

        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(0, native.main(self.args))
        archives = json.loads(self.output.read_bytes())['archives']
        original = archives['original']['jobs']['original-macos-line51-1']
        control = archives['control']['jobs']['control-macos-line51-1']
        diagnostic = archives['diagnostic']['jobs']['diagnostic-macos-line51-1']
        self.assertEqual({}, original['coverage']['partial'])  # 오류와 건너뜀이 함께 있으면 test-issues
        self.assertEqual({FILE: dict(passed=2, tests=3, skipped=1)}, control['coverage']['partial'])
        gaps = diagnostic['coverage']
        self.assertEqual({}, gaps['partial'])
        self.assertEqual({FILE: dict(passed=0, tests=1, skipped=1)}, gaps['all-skipped'])
        self.assertEqual(native.WITHOUT_XML['line51'] | {EXCEL: 'compile', reactor43.MVC: 'reactor-skipped'},
                         gaps['without_xml'])
        text = out.getvalue()
        self.assertIn('보관본 15건 · 신규 실행 없음 · HOLD', text)
        self.assertIn('Linux · v5.1.0-Beta-2 | 별도 진단 | 대상 아님 | —', text)
        self.assertIn('macOS · v5.1.0-Beta-2 | 대조군 | 성공 | 34/0/0 | 24/34 | 25/26 | 0/0/1 | '
                      f'{FILE} partial 2/3', text)
        self.assertIn('macOS · v5.1.0-Beta-2 | 별도 진단 | 실패 | 32/1/1 | 22/34 | 21/22 | 0/0/1 | '
                      f'{FILE} all-skipped 0/1', text)

    def test_first_divergence_uses_reactor_order_even_without_state_change(self):
        before, _ = fixture('original', 'windows', 'line43')
        after, _ = fixture('control', 'windows', 'line43')
        self.assertIsNone(native.first_divergence('line43', before, after))
        access = 'org.egovframe.rte.psl.dataaccess'
        batch = 'org.egovframe.rte.bat.core'
        for data, passed in ((before, 1), (after, 2)):
            data['projects'][access] = row('FAILURE', 'test-issues', passed, errors=1)
            data['projects'] = dict(sorted(data['projects'].items()))
        after['projects'][batch] = row('SKIPPED', 'reactor-skipped')
        self.assertEqual(dict(position=4, project=access, fields={'tests': [2, 3], 'passed': [1, 2]}),
                         native.first_divergence('line43', before, after))

    def test_hosted_cancellation_is_not_a_maven_failure_or_an_absent_job(self):
        self.capture()
        pin = native.DIAGNOSTIC
        path = self.diagnostic / 'execution.json'
        execution = dict(url=f"https://github.com/{native.REPOSITORY}/actions/runs/{pin['id']}",
                         headSha=pin['sha'], jobs=[
                             dict(name=f'Diagnostic / {system} / {line}', status='completed', conclusion='cancelled')
                             for system, line in receipt_archive.DIAGNOSTIC])
        save(path, execution)
        report = native.compare(self.before, self.after, diagnostic=self.diagnostic)
        jobs = report['archives']
        job = jobs['diagnostic']['jobs']['diagnostic-windows-line51-1']
        self.assertEqual(('cancelled', 'success', []), (job['hosted_conclusion'], job['status'], job['unexecuted']))
        original = jobs['original']['jobs']['original-windows-line51-1']
        self.assertIsNone(original['hosted_conclusion'])
        self.assertEqual({FILE: 1}, original['xml_skips'])
        self.assertEqual({FILE: 'test-issues'}, original['failure_reasons'])
        self.assertEqual(FILE, original['first_failure'])
        self.assertEqual([EXCEL, reactor43.MVC], original['unexecuted'])
        matrix = {(cell['os'], cell['line']): cell for cell in report['matrix']}
        self.assertNotIn('diagnostic_vs_control', matrix['linux', 'line51'])
        diff = matrix['windows', 'line51']['diagnostic_vs_control']
        self.assertEqual(dict(position=14, project=FILE, fields={'tests': [3, 4], 'passed': [2, 3]}), diff)
        execution['jobs'].pop()
        save(path, execution)
        with self.assertRaisesRegex(ValueError, '작업 목록 불일치'):
            native.compare(self.before, self.after, diagnostic=self.diagnostic)

    def test_cancelled_without_result_is_not_zero_tests(self):
        save(self.beta / 'work/result.json', dict(status='cancelled', stage='test'))
        with self.assertRaisesRegex(ValueError, 'cancelled'):
            native.compare(self.before, self.after)

    def test_missing_scheduled_diagnostic_is_not_an_unscheduled_cell(self):
        self.capture()
        with receipt_archive.LEDGER.open(encoding='utf-8') as stream:
            rows = list(csv.DictReader(stream))
        with receipt_archive.LEDGER.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, receipt_archive.HEADER)
            writer.writeheader()
            writer.writerows(row for row in rows if row['artifact'] != 'diagnostic-macos-line51-1')
        with self.assertRaisesRegex(ValueError, '조합 누락'):
            native.compare(self.before, self.after, diagnostic=self.diagnostic)

    def test_equivalent_json_does_not_substitute_for_extracted_bytes(self):
        self.capture()
        for path in (self.before / 'original-linux-line43-1/revision.json', self.beta / 'work/result.json',
                     self.diagnostic / 'diagnostic-macos-line51-1/work/cases.json'):
            raw = path.read_bytes()
            path.write_bytes(raw + b' ')
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, '바이트'):
                native.compare(self.before, self.after, diagnostic=self.diagnostic)
            path.write_bytes(raw)

    def test_repacked_diagnostic_still_needs_pinned_attempt_and_patches(self):
        self.capture()
        folder = self.diagnostic / 'diagnostic-windows-line51-1'
        for path, change in ((folder / 'revision.json', dict(GITHUB_RUN_ATTEMPT='2')),
                             (folder / 'work/cases.json', dict(patches=native.patches('line51'))),
                             (folder / 'work/cases.json', dict(diagnostic={'conditional': ['resolve']}))):
            raw = path.read_bytes()
            save(path, json.loads(raw) | change)
            self.pack()
            with self.subTest(change=change), self.assertRaises(ValueError):
                native.compare(self.before, self.after, diagnostic=self.diagnostic)
            path.write_bytes(raw)

    def test_wrong_download_id_or_extra_zip_does_not_write_report(self):
        self.capture()
        path = self.before / 'artifacts.json'
        data = json.loads(path.read_bytes())
        data['artifacts'][0]['id'] += 1
        save(path, data)
        with self.assertRaisesRegex(ValueError, 'artifacts.json'):
            native.compare(self.before, self.after, diagnostic=self.diagnostic)
        data['artifacts'][0]['id'] -= 1
        save(path, data)
        (self.diagnostic / 'diagnostic-windows-line51-2.zip').write_bytes(b'')
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as caught:
            native.main(self.args)
        self.assertEqual(2, caught.exception.code)
        self.assertFalse(self.output.exists())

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
