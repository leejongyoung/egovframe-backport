import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.runtime43_tests import PARAMETERIZED, project, reactor, reactor43, rebuilt_classes, recovery43, validation_inputs


class Surefire43Test(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.xml = self.root / 'target/surefire-reports/TEST-example.SampleTest.xml'
        self.xml.parent.mkdir(parents=True)
        self.module = {'packaging': 'jar', 'suites': {'example.SampleTest': ['one', 'two']}}
        self.build = {'phase': 'test', 'reactor': 'SUCCESS'}

    def write_suite(self, cases, *, tests=2, failures=0, errors=0, skipped=0, java='1.8.0_514'):
        self.build['counts'] = tests, failures, errors, skipped
        self.xml.write_text(
            f'<testsuite name="example.SampleTest" tests="{tests}" failures="{failures}" '
            f'errors="{errors}" skipped="{skipped}"><properties><property name="java.version" value="{java}"/>'
            f'<property name="basedir" value="{self.root}"/></properties>' +
            ''.join(f'<testcase classname="example.SampleTest" name="{name}">{outcome}</testcase>'
                    for name, outcome in cases) + '</testsuite>', encoding='utf-8')

    def test_empty_or_partial_evidence_cannot_pass_successful_project(self):
        self.assertEqual('incomplete', project(self.root, self.module, self.build)['classification'])
        self.write_suite([], tests=0)
        self.assertEqual('incomplete', project(self.root, self.module, self.build)['classification'])
        self.write_suite([('one[a]', ''), ('one[b]', '')])
        row = project(self.root, self.module, self.build)
        self.assertEqual('incomplete', row['classification'])
        self.assertEqual({'example.SampleTest': ['two']}, row['missing'])
        self.assertEqual(2, row['passed'])

    def test_counts_instances_without_counting_skips_or_connection_errors_as_passes(self):
        self.build['reactor'] = 'FAILURE'
        self.write_suite([('one[1]', ''), ('one[2]', '<skipped/>'),
                          ('two', '<error type="RuntimeException">Caused by: java.net.ConnectException</error>')],
                         tests=3, errors=1, skipped=1)
        row = project(self.root, self.module, self.build)
        self.assertEqual('test-issues', row['classification'])
        self.assertEqual((1, 1, 1), (row['passed'], row['skipped'], row['errors']))
        self.assertTrue(row['exceptions'][1]['environment_signal'])
        self.assertEqual({}, row['missing'])

    def test_runner_error_does_not_turn_an_unrelated_case_into_a_pass(self):
        self.write_suite([('initializationError', '<error/>')], tests=1, errors=1)
        row = project(self.root, self.module, self.build, strict=True)
        self.assertEqual(self.module['suites'], row['missing'])
        self.assertEqual(0, row['passed'])
        self.write_suite([('initializationError', '<error/>'), ('unknown', '')], errors=1)
        with self.assertRaisesRegex(ValueError, '메서드'):
            project(self.root, self.module, self.build, strict=True)

    def test_service_run_rejects_partial_parameter_list_and_invented_instances(self):
        self.write_suite([('one[0]', ''), ('two', '')])
        with self.assertRaisesRegex(ValueError, '매개변수'):
            project(self.root, self.module, self.build, strict=True)
        self.write_suite([('vector[1]', '')], tests=1)
        renamed = self.xml.with_name(f'TEST-{PARAMETERIZED}.xml')
        renamed.write_text(self.xml.read_text(encoding='utf-8').replace('example.SampleTest', PARAMETERIZED),
                           encoding='utf-8')
        self.xml.unlink()
        self.module['suites'] = {PARAMETERIZED: ['vector']}
        with self.assertRaisesRegex(ValueError, '매개변수'):
            project(self.root, self.module, self.build, strict=True)

    def test_services_require_matching_class_bytes_not_just_the_rebuild_label(self):
        source = self.root / 'source43'
        target = source / 'target/classes'
        field = target / (validation_inputs.FIELD + '.class')
        field.parent.mkdir(parents=True)
        field.write_bytes(b'\xca\xfe\xba\xbe')
        prepared = {'commit': recovery43.COMMIT, 'derived': True,
                    'supplement': {'kind': 'javac', 'module_sha256': validation_inputs.MODULE_SHA256,
                                   'classes': 1, 'tree_sha256': {'classes': '0' * 64}}}
        (self.root / 'prepared.json').write_text(json.dumps(prepared), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '불일치'):
            rebuilt_classes(source, target)

    def test_enclosed_runner_requires_the_declaring_inner_class(self):
        self.module['enclosed'] = {'example.SampleTest': {'one': 'example.SampleTest$Inner'}}
        self.write_suite([('one', ''), ('two', '')])
        with self.assertRaises(ValueError):
            project(self.root, self.module, self.build)
        self.xml.write_text(self.xml.read_text(encoding='utf-8').replace(
            'classname="example.SampleTest"', 'classname="example.SampleTest$Inner"', 1), encoding='utf-8')
        self.assertEqual('passed', project(self.root, self.module, self.build)['classification'])

    def test_rejects_duplicate_inconsistent_and_unmatched_xml(self):
        for cases, options in [([('one', ''), ('one', '')], {}),
                               ([('one', '<failure/>'), ('two', '')], {}),
                               ([('one', ''), ('two', '')], {'java': '17'}),
                               ([('one', '<error/><skipped/>'), ('two', '')], {'errors': 1})]:
            with self.subTest(cases=cases, options=options), self.assertRaises(ValueError):
                self.write_suite(cases, **options)
                project(self.root, self.module, self.build)
        self.write_suite([('one', ''), ('two', '')])
        for change in ({'counts': (1, 0, 0, 0)}, {'phase': 'compile'}, {'reactor': 'SKIPPED'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                project(self.root, self.module, self.build | change)


class Reactor43Test(unittest.TestCase):
    modules = {reactor43.ROOT: {'packaging': 'pom'}, 'sample': {'packaging': 'jar'},
               'dependent': {'packaging': 'jar'}}
    log = f'''[INFO] {reactor43.ROOT} [pom]
[INFO] sample [jar]
[INFO] dependent [jar]
[INFO] Building {reactor43.ROOT} 4.3.2 [1/3]
[INFO] Building sample 4.3.2 [2/3]
[INFO] --- compiler:3.13.0:testCompile (default-testCompile) @ sample ---
[ERROR] COMPILATION ERROR :
[INFO] Reactor Summary:
[INFO] {reactor43.ROOT} 4.3.2 .... SUCCESS
[INFO] sample 4.3.2 .... FAILURE
[INFO] dependent 4.3.2 .... SKIPPED
[INFO] ------------------------------------------------------------------------
[INFO] BUILD FAILURE
'''

    def test_failed_test_compile_and_skipped_dependency_are_separate(self):
        result, builds = reactor(self.log, self.modules, 1)
        self.assertEqual('FAILURE', result)
        self.assertEqual('testCompile', builds['sample']['reason'])
        self.assertEqual('SKIPPED', builds['dependent']['reactor'])

    def test_service_clean_evidence_tracks_only_started_projects(self):
        with self.assertRaisesRegex(ValueError, 'clean'):
            reactor(self.log, self.modules, 1, require_clean=True)
        text = self.log
        for name in (reactor43.ROOT, 'sample'):
            marker = f'[INFO] Building {name} 4.3.2'
            line = next(line for line in text.splitlines() if line.startswith(marker))
            text = text.replace(line, f'{line}\n[INFO] --- clean:3.2.0:clean (default-clean) @ {name} ---')
        _, builds = reactor(text, self.modules, 1, require_clean=True)
        self.assertEqual('SKIPPED', builds['dependent']['reactor'])

    def test_dependent_skip_does_not_advance_the_next_build_number(self):
        modules = self.modules | {'independent': {'packaging': 'jar'}}
        text = (self.log.replace('/3]', '/4]')
                .replace('[INFO] dependent [jar]', '[INFO] dependent [jar]\n[INFO] independent [jar]')
                .replace('[INFO] Reactor Summary:', '[INFO] Skipping dependent\n'
                         '[INFO] Building independent 4.3.2 [3/4]\n[INFO] Reactor Summary:')
                .replace('.... SKIPPED', '.... SKIPPED\n[INFO] independent 4.3.2 .... SUCCESS'))
        _, builds = reactor(text, modules, 1)
        self.assertEqual('SUCCESS', builds['independent']['reactor'])
        with self.assertRaisesRegex(ValueError, '순번'):
            reactor(text.replace('[3/4]', '[4/4]'), modules, 1)

    def test_rejects_missing_project_mixed_runs_and_incorrect_exit(self):
        for text, code in ((self.log, 0), (self.log * 2, 1),
                           (self.log.replace('[INFO] dependent 4.3.2 .... SKIPPED\n', ''), 1),
                           (self.log.replace('sample [jar]', 'sample [pom]'), 1)):
            with self.subTest(text=text, code=code), self.assertRaises(ValueError):
                reactor(text, self.modules, code)
