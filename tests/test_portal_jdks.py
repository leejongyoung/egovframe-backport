import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

from verification.transition.portal import jdks


class PortalJdkTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for version in ('17.0.17', '21.0.9', '25.0.1'):
            for phase, boot in jdks.portal.PHASES.items():
                self.rows.append({'phase': phase, 'runtime': {'java.version': version}, 'pid': len(self.rows) + 1,
                                  'me': {'username': 'editor', 'role': 'EDITOR', 'boot': boot},
                                  'sha256': {'bytecode': 'app', 'config': 'settings', 'dependencies': phase}})
        jdks.check(self.rows)

    def test_missing_last_runtime_or_repeating_a_jdk_is_not_coverage(self):
        with self.assertRaises(ValueError):
            jdks.check(self.rows[:-1])
        self.rows[-1]['runtime']['java.version'] = '21.0.9'
        with self.assertRaisesRegex(ValueError, 'JDK 25 / migrated'):
            jdks.check(self.rows)

    def test_correct_jdk_but_wrong_portal_or_account(self):
        row = self.rows[2]
        for field, value in [('boot', self.rows[3]['me']['boot']), ('username', 'approver'), ('role', 'APPROVER')]:
            with self.subTest(field=field):
                original = row['me'][field]
                row['me'][field] = value
                with self.assertRaisesRegex(ValueError, 'JDK 21 / baseline: /api/me'):
                    jdks.check(self.rows)
                row['me'][field] = original

    def test_jdk_switch_must_preserve_each_phases_own_inputs(self):
        hashes = self.rows[-1]['sha256']
        for key in hashes:
            with self.subTest(key=key):
                original = hashes[key]
                hashes[key] = 'changed'
                with self.assertRaisesRegex(ValueError, 'JDK 25 / migrated: JDK 교체'):
                    jdks.check(self.rows)
                hashes[key] = original

    def test_different_boot_labels_cannot_reuse_the_same_classpath(self):
        for row in self.rows:
            row['sha256']['dependencies'] = 'baseline'
        with self.assertRaisesRegex(ValueError, '의존성 미전환'):
            jdks.check(self.rows)

    def test_reused_process_is_not_a_new_jvm(self):
        self.rows[4]['pid'] = self.rows[0]['pid']
        with self.assertRaisesRegex(ValueError, '프로세스'):
            jdks.check(self.rows)


class BusinessReportTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.module = Path(directory.name)
        target = self.module / 'target'
        reports = target / 'surefire-reports'
        reports.mkdir(parents=True)
        self.xml = reports / 'TEST-FlowTest.xml'
        self.row = {'boot': '4.1.4', 'counts': dict(tests=2, failures=0, errors=0, skipped=0)}
        self.runtime = {'java.version': '21.0.9', 'java.runtime.version': '21.0.9+10',
                        'java.vendor': 'Vendor', 'java.vm.vendor': 'Vendor',
                        'java.vm.name': 'Server VM', 'java.vm.version': '21.0.9+10'}
        self.home = self.module / 'jdk'
        jar = str(self.module / 'test.jar')
        (target / 'classpath.txt').write_text(jar)
        (self.module / 'maven.log').write_text('[INFO] Tests run: 2, Failures: 0, Errors: 0, Skipped: 0\n')
        self.suite = ET.Element('testsuite', name='FlowTest', tests='2', failures='0', errors='0', skipped='0')
        props = ET.SubElement(self.suite, 'properties')
        values = {**self.runtime, 'java.home': str(self.home), 'boot.version': self.row['boot'],
                  'war.file': str(target / 'portal-1.war'),
                  'surefire.test.class.path': os.pathsep.join([str(target / 'classes'),
                                                               str(target / 'test-classes'), jar])}
        for key, value in values.items():
            ET.SubElement(props, 'property', name=key, value=value)
        for name in ('approve', 'submit'):
            self.case = ET.SubElement(self.suite, 'testcase', classname='FlowTest', name=name)
        self.check()

    def check(self):
        ET.ElementTree(self.suite).write(self.xml)
        jdks.check_reports(self.module, self.row, ['FlowTest#approve', 'FlowTest#submit'],
                           21, (self.home, self.runtime))

    def test_equal_count_cannot_hide_missing_method(self):
        for replacement in ('approve', 'other'):
            self.case.set('name', replacement)
            with self.assertRaisesRegex(ValueError, '시험 ID'):
                self.check()

    def test_success_totals_cannot_hide_outcomes(self):
        for tag in ('skipped', 'error', 'failure', 'flakyFailure', 'rerunError'):
            outcome = ET.SubElement(self.case, tag)
            with self.assertRaisesRegex(ValueError, '생략'):
                self.check()
            self.case.remove(outcome)

    def test_surefire_must_match_probed_installation(self):
        for key, other in [('java.home', str(self.module / 'other')), ('java.vm.version', '21.0.9+11'),
                           ('java.vendor', 'Other'), ('java.version', '25.0.1')]:
            prop = self.suite.find(f"properties/property[@name='{key}']")
            original = prop.get('value')
            prop.set('value', other)
            with self.assertRaisesRegex(ValueError, '불일치'):
                self.check()
            prop.set('value', original)
