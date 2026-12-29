from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.reactor51 import ROOT, report


def log(body='', status='SUCCESS'):
    return f'''[INFO] {ROOT} [pom]
[INFO] sample [jar]
[INFO] Building {ROOT} 5.1.0 [1/2]
[INFO] --- clean:3.2.0:clean (default-clean) @ root ---
[INFO] Building sample 5.1.0 [2/2]
[INFO] --- clean:3.2.0:clean (default-clean) @ sample-id ---
{body}
[INFO] Reactor Summary for {ROOT} 5.1.0:
[INFO] {ROOT} .... SUCCESS [ 1 s]
[INFO] sample .... {status} [ 1 s]
[INFO] ----
[INFO] BUILD {status}
'''


class Reactor51Test(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.modules = {ROOT: root, 'sample': root / 'sample'}
        self.xml = root / 'sample/target/surefire-reports/TEST-Example.xml'
        self.xml.parent.mkdir(parents=True)

    def suite(self, outcomes, *, failures=0, errors=0, skipped=0):
        cases = ''.join(f'<testcase classname="Example" name="t{i}">{outcome}</testcase>'
                        for i, outcome in enumerate(outcomes))
        self.xml.write_text(f'<testsuite name="Example" tests="{len(outcomes)}" failures="{failures}" '
                            f'errors="{errors}" skipped="{skipped}"><properties>'
                            '<property name="java.version" value="17.0.21.1"/></properties>'
                            f'{cases}</testsuite>', encoding='utf-8')
        return f'[INFO] Tests run: {len(outcomes)}, Failures: {failures}, Errors: {errors}, Skipped: {skipped}'

    def sample(self, text):
        return report(text.splitlines(), self.modules)['projects']['sample']

    def test_module_success_without_execution_never_counts_as_pass(self):
        for body, reason in [('', 'no-xml'), ('[INFO] Tests are skipped.', 'tests-skipped'),
                             ('[INFO] No tests to run.', 'no-tests')]:
            with self.subTest(reason=reason):
                row = self.sample(log(body))
                self.assertEqual(reason, row['classification'])
                self.assertEqual(0, row['passed'])
        row = self.sample(log(self.suite(['<skipped/>'], skipped=1)))
        self.assertEqual('all-skipped', row['classification'])
        self.assertEqual(0, row['passed'])

    def test_exception_cases_and_environment_signal_do_not_inflate_passes(self):
        body = self.suite(['', '<skipped/>', '<error type="IOException">Connection refused</error>',
                           '<failure type="AssertionError"/>'], failures=1, errors=1, skipped=1)
        data = report(log(body, 'FAILURE').splitlines(), self.modules)
        self.assertEqual({'tests': 4, 'passed': 1, 'failures': 1, 'errors': 1, 'skipped': 1, 'xml': 1},
                         data['totals'])
        sample = data['projects']['sample']
        self.assertEqual('test-issues', sample['classification'])
        skipped, error, failure = sample['exceptions']
        self.assertEqual('Example#t1', skipped['case'])
        self.assertTrue(error['environment_signal'])
        self.assertFalse(failure['environment_signal'])

    def test_compile_and_resolution_failures_without_xml(self):
        body = '[INFO] --- compiler:3.16.0:testCompile (default-testCompile) @ sample-id ---\n' \
               '[ERROR] COMPILATION ERROR :'
        self.assertEqual('testCompile', self.sample(log(body, 'FAILURE'))['classification'])
        text = log(status='FAILURE') + '[ERROR] Failed on project sample-id: Could not resolve dependencies'
        self.assertEqual('environment-signal', self.sample(text)['classification'])

    def test_failed_dependency_skips_a_module_but_keeps_the_next_test_result(self):
        modules = {**self.modules, 'blocked': self.xml.parent / 'blocked', 'other': self.xml.parent / 'other'}
        target = modules['other'] / 'target/surefire-reports'
        target.mkdir(parents=True)
        self.xml = target / self.xml.name
        body = self.suite([''])
        text = f'''[INFO] {ROOT} [pom]
[INFO] sample [jar]
[INFO] blocked [jar]
[INFO] other [jar]
[INFO] Building {ROOT} 5.1.0 [1/4]
[INFO] --- clean:3.2.0:clean (default-clean) @ root ---
[INFO] Building sample 5.1.0 [2/4]
[INFO] --- clean:3.2.0:clean (default-clean) @ sample ---
[INFO] Skipping blocked
[INFO] Building other 5.1.0 [3/4]
[INFO] --- clean:3.2.0:clean (default-clean) @ other ---
{body}
[INFO] Reactor Summary for {ROOT} 5.1.0:
[INFO] {ROOT} .... SUCCESS [ 1 s]
[INFO] sample .... FAILURE [ 1 s]
[INFO] blocked .... SKIPPED
[INFO] other .... SUCCESS [ 1 s]
[INFO] BUILD FAILURE'''
        result = report(text.splitlines(), modules)
        self.assertEqual('FAILURE', result['build'])
        self.assertEqual('reactor-skipped', result['projects']['blocked']['classification'])
        self.assertEqual(1, result['projects']['other']['passed'])
        with self.assertRaisesRegex(ValueError, '빌드 순번'):
            report(text.replace('[3/4]', '[4/4]').splitlines(), modules)

    def test_missing_stale_and_contradictory_reports(self):
        body = self.suite(['', '<skipped/>'], skipped=1)
        self.assertEqual('partial', self.sample(log(body))['classification'])
        for text in [log('[INFO] Tests are skipped.'), log(body.replace('Skipped: 1', 'Skipped: 0')),
                     log(body).replace('sample .... SUCCESS', 'other .... SUCCESS'), log(body) * 2]:
            with self.assertRaises(ValueError):
                self.sample(text)
        with self.assertRaisesRegex(ValueError, 'testcase'):
            self.sample(log(self.suite(['<error/>'])))
        self.xml.unlink()
        with self.assertRaisesRegex(ValueError, 'sample'):
            self.sample(log(body))
