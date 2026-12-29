import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import reactor43, reactor51
from verification.runtime.native import run


def package43():
    modules = {reactor43.ROOT: 'pom', reactor43.VALIDATION: 'jar', reactor43.MVC: 'jar'}
    lines = [f'[INFO] {name} [{packaging}]' for name, packaging in modules.items()]
    for index, name in enumerate(modules, 1):
        lines.extend([f'[INFO] Building {name} {reactor43.project_version(name)} [{index}/3]',
                      f'[INFO] --- clean:3.4.1:clean (default-clean) @ {name} ---'])
    lines.append('[INFO] Reactor Summary:')
    for name in modules:
        status = 'FAILURE' if name == reactor43.MVC else 'SUCCESS'
        lines.append(f'[INFO] {name} {reactor43.project_version(name)} .... {status} [ 1 s]')
    file = reactor43.CONSUMER.as_posix()
    lines.extend(['[INFO] ----', '[INFO] BUILD FAILURE',
                  '[ERROR] Failed to execute goal org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile '
                  f'(default-compile) on project {reactor43.MVC}: Compilation failure:',
                  f'[ERROR] {file}:[21,44] package org.springmodules.validation.commons does not exist',
                  f'[ERROR] {file}:[43,37] cannot find symbol', '[ERROR]   symbol: class FieldChecks',
                  '[ERROR] -> [Help 1]'])
    return modules, '\n'.join(lines)


class NativeRuntimeTest(unittest.TestCase):
    def test_only_exact_mvc_failure_can_supply_the_original_cache(self):
        modules, text = package43()
        run.check_package('line43', modules, text, 1)
        for changed in (text.replace('class FieldChecks', 'class Other'),
                        text.replace('0.9 .... SUCCESS', '0.9 .... FAILURE'),
                        text.replace('[INFO] Reactor Summary:',
                                     '[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0\n[INFO] Reactor Summary:')):
            with self.assertRaises(run.RunnerError):
                run.check_package('line43', modules, changed, 1)

    def test_bom_timeout_keeps_coordinate_but_not_credentials_or_paths(self):
        codes = run.diagnostics('[ERROR] Non-resolvable import POM: Could not transfer artifact '
                                'org.example:platform-bom:pom:3.2.1 from https://user:private@example.invalid: '
                                'Read timed out @ /local/private/pom.xml\n[ERROR] secret: ignored')
        self.assertEqual({'import-pom', 'artifact-resolution', 'timeout', 'gav:org.example:platform-bom:3.2.1'},
                         set(codes))

    def test_test_failure_preserves_xml_counts_without_private_details(self):
        root = reactor43.ROOT
        text = f'''[INFO] {root} [pom]
[INFO] sample [jar]
[INFO] Building {root} 5.1.0 [1/2]
[INFO] --- clean:3.4.1:clean (default-clean) @ root ---
[INFO] Building sample 5.1.0 [2/2]
[INFO] --- clean:3.4.1:clean (default-clean) @ sample ---
[ERROR] Tests run: 2, Failures: 1, Errors: 0, Skipped: 1
[INFO] Reactor Summary for {root} 5.1.0:
[INFO] {root} .... SUCCESS [ 1 s]
[INFO] sample .... FAILURE [ 1 s]
[INFO] ----
[INFO] BUILD FAILURE'''
        with TemporaryDirectory() as tmp:
            source = Path(tmp)
            xml = source / 'sample/target/surefire-reports/TEST-Example.xml'
            xml.parent.mkdir(parents=True)
            xml.write_text('<testsuite name="Example" tests="2" failures="1" errors="0" skipped="1">'
                           '<properties><property name="java.version" value="17.0.21"/></properties>'
                           '<testcase classname="Example" name="private"><failure type="Private"/></testcase>'
                           '<testcase classname="Example" name="second"><skipped/></testcase></testsuite>',
                           encoding='utf-8')
            data = reactor51.report(text.splitlines(), {root: source, 'sample': source / 'sample'})
        result = dict(line='line51', exit_code=1, diagnostics=[])
        run.summarize(result, data)
        self.assertEqual('maven-failure', result['status'])
        self.assertEqual('FAILURE', result['projects']['sample']['reactor'])
        self.assertEqual(dict(tests=2, failures=1, errors=0, skipped=1, passed=0, xml=1), result['totals'])
        self.assertNotIn('private', json.dumps(result).lower())
        result['exit_code'] = 0
        with self.assertRaisesRegex(run.RunnerError, 'maven-exit-mismatch'):
            run.summarize(result, data)

    def test_skips_only_and_offline_cache_failure_are_not_completed_results(self):
        counts = dict(tests=3, skipped=3, errors=0, failures=0, passed=0, xml=1)
        data = dict(build='SUCCESS', totals=counts,
                    projects={'sample': dict(reactor='SUCCESS', classification='all-skipped', **counts)})
        with self.assertRaisesRegex(run.RunnerError, 'no-executed-tests'):
            run.summarize(dict(line='line51', exit_code=0), data)
        counts.update(passed=1, skipped=2)
        data['build'] = 'FAILURE'
        data['projects']['sample'].update(classification='partial', **counts)
        data['projects']['other'] = dict(reactor='FAILURE', classification='environment-signal',
                                        **dict.fromkeys(run.COUNTS, 0))
        result = dict(line='line51', exit_code=1)
        with self.assertRaisesRegex(run.RunnerError, 'unclassified-build-failure'):
            run.summarize(result, data)
        self.assertEqual('environment-signal', result['projects']['other']['classification'])
        self.assertEqual(1, result['totals']['passed'])
