from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import beta_coverage as beta


EXCEL = 'org.egovframe.rte.fdl.excel'
FILES = 'org.egovframe.rte.fdl.filehandling'
OUTPUT = Path(__file__).resolve().parents[1] / 'build/phase15/29'


def row(tests, xml, kind='passed', status='SUCCESS', skipped=0, errors=0):
    return dict(tests=tests, xml=xml, reactor=status, classification=kind, skipped=skipped,
                failures=0, errors=errors, passed=tests - skipped - errors)


def report(excel, files):
    projects = {name: row(tests, xml) for name, (tests, xml) in beta.BASELINE.items()}
    projects[EXCEL] = excel
    projects[FILES] = files
    for name in beta.DEFAULT_TESTS:
        projects.setdefault(name, row(1, 1))
    for name, kind in beta.native.WITHOUT_XML['line51'].items():
        projects[name] = row(0, 0, kind)
    totals = Counter()
    for project in projects.values():
        totals.update({key: project[key] for key in beta.COUNTS})
    failed = any(project['reactor'] == 'FAILURE' for project in projects.values())
    return dict(projects=projects, totals=totals, build='FAILURE' if failed else 'SUCCESS',
                line='line51', stage='report', status='maven-failure' if failed else 'success',
                package_exit=0, provider_exit=0, exit_code=int(failed), diagnostics=[])


class BetaCoverageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        OUTPUT.mkdir(parents=True, exist_ok=True)

    def test_case_skips_outside_targets_are_not_reactor_skips(self):
        result = beta.coverage(report(row(65, 15), row(191, 17, 'partial', skipped=5)))
        self.assertTrue(result['all_passed'])
        self.assertEqual(result['skipped_cases'], {FILES: 5})
        self.assertEqual(result['totals']['skipped'], 5)

    def test_unreached_project_cannot_borrow_a_success(self):
        data = report(row(0, 0, 'reactor-skipped', 'SKIPPED'), row(191, 17, 'test-issues', 'FAILURE', errors=1))
        with TemporaryDirectory(dir=OUTPUT) as directory:
            path = Path(directory) / 'result.json'
            path.write_text(json.dumps(data), encoding='utf-8')
            result = beta.coverage(beta.native_report(path))
            self.assertFalse(result['all_reached'])
            self.assertEqual(result['targets'][EXCEL]['passed'], 0)
            self.assertFalse(result['all_passed'])
            data['line'] = 'line43'
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError):
                beta.native_report(path)

    def test_xml_is_not_proof_of_execution_or_full_coverage(self):
        for excel, reached in [
            (row(65, 15, 'all-skipped', skipped=65), False),
            (row(65, 15, 'partial', skipped=1), True),
            (row(65, 15, 'test-issues', 'FAILURE', errors=1), True),
            (row(64, 15), True), (row(65, 14), True),
        ]:
            with self.subTest(excel=excel):
                result = beta.coverage(report(excel, row(191, 17)))
                self.assertEqual(result['all_reached'], reached)
                self.assertFalse(result['all_passed'])

    def test_missing_project_is_not_a_case_skip_or_an_error(self):
        data = report(row(0, 0, 'reactor-skipped', 'SKIPPED'),
                      row(191, 17, 'test-issues', 'FAILURE', skipped=5, errors=1))
        expected = {name: data['projects'][name]['tests'] for name in beta.DEFAULT_TESTS}
        expected[EXCEL] = 65
        result = beta.coverage(data, expected)
        self.assertEqual(result['expected_tests'] - result['totals']['tests'], 65)
        self.assertEqual(result['missing_projects'], {EXCEL: 'reactor-skipped'})
        self.assertEqual(result['executed'], result['totals']['tests'] - 5)
        self.assertEqual(result['failed_projects'], {
            FILES: dict(classification='test-issues', failures=0, errors=1)})
        self.assertEqual(set(result['tests_skipped_projects']), beta.SERVICES)

    def test_offsetting_count_changes_are_not_full_coverage(self):
        data = report(row(64, 15), row(192, 17))
        expected = {name: data['projects'][name]['tests'] for name in beta.DEFAULT_TESTS}
        expected.update({EXCEL: 65, FILES: 191})
        result = beta.coverage(data, expected)
        self.assertEqual(result['expected_tests'], result['totals']['tests'])
        self.assertEqual(result['count_differences'], {
            EXCEL: dict(expected=65, reported=64), FILES: dict(expected=191, reported=192)})
        data['projects']['unrelated'] = data['projects'].pop(FILES)
        with self.assertRaises(ValueError):
            beta.coverage(data, expected)

    def test_same_counts_do_not_authorize_a_substitute_baseline(self):
        projects = {name: dict(exceptions=[]) for name in beta.DEFAULT_TESTS}
        projects[FILES]['exceptions'] = [dict(case=f'replaced#{i}', outcome='skipped') for i in range(5)]
        data = dict(projects=projects, totals=dict(tests=3104, xml=374, skipped=5))
        observed = {FILES: [f'replaced#{i}' for i in range(3104)]}
        with self.assertRaisesRegex(ValueError, '원본 기본 시험'):
            beta.default_identity(observed, data, 'original')
        control = beta.default_identity(observed, data, 'default')
        self.assertFalse(control['baseline_ids_match'])
        self.assertFalse(control['baseline_skips_match'])

    def test_xml_rejects_mixed_runs_retries_and_duplicate_ids(self):
        with TemporaryDirectory(dir=OUTPUT) as directory:
            module = Path(directory) / 'Foundation' / FILES
            reports = module / 'target/surefire-reports'
            reports.mkdir(parents=True)
            path = reports / 'TEST-Suite.xml'
            xml = f'''<testsuite name="Suite"><properties>
              <property name="basedir" value="/source/Foundation/{FILES}"/>
              <property name="os.name" value="Linux"/><property name="os.arch" value="aarch64"/>
              </properties><testcase classname="Suite" name="one"/>%s</testsuite>'''
            for extra in ('<testcase classname="Suite" name="one"/>',
                          '<testcase classname="Other" name="two"/>',
                          '<testcase classname="Suite" name="two"><flakyFailure/></testcase>'):
                path.write_text(xml % extra, encoding='utf-8')
                with self.subTest(extra=extra), self.assertRaises(ValueError):
                    beta.case_ids(module, 'default')
            path.write_text(xml % '', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'XML 실행 환경'):
                beta.case_ids(module, 'original')

    def test_same_counts_do_not_hide_changed_ids_or_swapped_skips(self):
        original = {FILES: {'a': 'passed', 'b': 'skipped', 'c': 'passed'}}
        observed = {FILES: Counter(['a', 'b', 'd'])}
        projects = {FILES: dict(exceptions=[dict(case='a', outcome='skipped')])}
        actual = {FILES: beta.outcomes(observed[FILES], projects[FILES])}
        self.assertEqual(beta.differences(original, actual), {FILES: dict(
            missing=['c'], unexpected=['d'], outcomes={
                'a': dict(expected='passed', actual='skipped'),
                'b': dict(expected='skipped', actual='passed'),
            })})

    def test_scope_does_not_borrow_same_id_from_other_module(self):
        expected = {EXCEL: {'Suite#same': 'passed'}, FILES: {'Suite#same': 'passed'}}
        observed = {EXCEL: {}, FILES: {'Suite#same': 'passed'}}
        rows = {EXCEL: dict(classification='reactor-skipped'), FILES: dict(classification='passed')}
        result = beta.scope_report(observed, expected, rows, {})
        self.assertEqual(result['unreported'], {
            EXCEL: dict(classification='reactor-skipped', ids=['Suite#same'])})
        self.assertEqual(result['differences'][EXCEL]['missing'], ['Suite#same'])
        self.assertFalse(result['skip_reasons'])

    def test_changed_or_missing_skip_reason_with_same_outcome(self):
        with TemporaryDirectory(dir=OUTPUT) as directory:
            module = Path(directory) / 'Foundation' / FILES
            reports = module / 'target/surefire-reports'
            reports.mkdir(parents=True)
            (reports / 'TEST-Suite.xml').write_text(f'''<testsuite name="Suite"><properties>
              <property name="basedir" value="/source/Foundation/{FILES}"/>
              <property name="os.name" value="Linux"/><property name="os.arch" value="aarch64"/>
              </properties><testcase classname="Suite" name="one"><skipped message="disabled"/></testcase>
              <testcase classname="Suite" name="two"><skipped/></testcase></testsuite>''')
            reasons = {}
            beta.case_ids(module, 'default', skip_reasons=reasons)
            expected = {FILES: dict.fromkeys(['Suite#one', 'Suite#two'], 'Disabled on operating system: Linux')}
            changes = beta.skip_differences(expected, {FILES: reasons})
            self.assertEqual(changes[FILES]['Suite#one']['actual'], 'disabled')
            self.assertIsNone(changes[FILES]['Suite#two']['actual'])

    def test_xml_binding_rejects_other_run_other_group_and_legacy_mix(self):
        with TemporaryDirectory(dir=OUTPUT) as directory:
            module = Path(directory) / 'Foundation' / FILES
            reports = module / 'target/surefire-reports'
            reports.mkdir(parents=True)
            path = reports / 'TEST-Suite.xml'
            xml = f'''<testsuite name="Suite"><properties>
              <property name="basedir" value="/source/Foundation/{FILES}"/>
              <property name="os.name" value="Linux"/><property name="os.arch" value="aarch64"/>
              %s</properties><testcase classname="Suite" name="one"/></testsuite>'''
            path.write_text(xml % '<property name="egovframe.backport.execution" value="run:default"/>')
            self.assertEqual(beta.case_ids(module, 'default', binding='run:default'), {'Suite#one': 1})
            for binding in ('other:default', 'run:services', ''):
                with self.subTest(binding=binding), self.assertRaisesRegex(ValueError, 'XML 실행 ID'):
                    beta.case_ids(module, 'default', binding=binding)
            path.write_text(xml % '')
            with self.assertRaisesRegex(ValueError, 'XML 실행 ID'):
                beta.case_ids(module, 'default', binding='run:default')

    def test_services_exclude_prerequisites_and_report_case_substitution(self):
        projects = {name: row(1, 1) for name in beta.SERVICES}
        projects[beta.reactor51.ROOT] = row(0, 0, 'pom')
        projects['org.egovframe.rte.fdl.logging'] = row(40, 13)
        projects['org.egovframe.rte.fdl.cmmn'] = row(123, 26)
        cases = {name: [f'{name}#original'] for name in beta.SERVICES}
        observed = {name: Counter(ids) for name, ids in cases.items()}
        data = dict(build='SUCCESS', projects=projects)
        result = beta.service_coverage(data, cases, observed)
        self.assertTrue(result['all_passed'])
        self.assertEqual(result['totals']['passed'], len(cases))
        self.assertEqual(result['reactor_totals']['passed'], len(cases) + 163)
        self.assertEqual(sum(result['excluded_prerequisites'].values()), 163)
        service = min(beta.SERVICES)
        observed[service] = Counter(['unexpected'])
        result = beta.service_coverage(data, cases, observed)
        self.assertFalse(result['all_passed'])
        self.assertEqual(result['case_differences'], {
            service: dict(missing=cases[service], unexpected=['unexpected'])})
        projects[FILES] = row(191, 17)
        with self.assertRaises(ValueError):
            beta.service_coverage(data, cases, observed)

    def test_service_receipt_cannot_set_its_own_denominator(self):
        cases = {name: [f'{name}#substitute{i}' for i in range(count)]
                 for name, count in zip(sorted(beta.SERVICES), (3, 5, 1, 28), strict=True)}
        with self.assertRaisesRegex(ValueError, '원본 시험 ID'):
            beta.service_report({}, {}, cases, [])

    def test_stale_xml_and_inconsistent_totals_are_invalid(self):
        data = report(row(65, 15, 'reactor-skipped', 'SKIPPED'), row(191, 17, 'test-issues', 'FAILURE', errors=1))
        with self.assertRaises(ValueError):
            beta.coverage(data)
        data = report(row(65, 15), row(191, 17))
        data['totals']['xml'] -= 1
        with self.assertRaises(ValueError):
            beta.coverage(data)
