from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from tools import platform_skips as skips


class PlatformSkipsTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name)
        self.cls = skips.WINDOWS_CLASS
        self.method = min(skips.WINDOWS_METHODS)
        self.key = f'{self.cls}#{self.method}'
        self.path = self.source / skips.files.MODULE / 'target/surefire-reports' / f'TEST-{self.cls}.xml'
        self.path.parent.mkdir(parents=True)
        self.suite = ET.Element('testsuite', name=self.cls, tests='2', failures='0', errors='0', skipped='1')
        props = ET.SubElement(self.suite, 'properties')
        self.os = ET.SubElement(props, 'property', name='os.name', value='Linux')
        ET.SubElement(props, 'property', name='java.specification.version', value='1.8')
        self.target = ET.SubElement(self.suite, 'testcase', classname=self.cls, name=self.method)
        self.skip = ET.SubElement(self.target, 'skipped', message='got: <false>, expected: is <true>')
        self.other = ET.SubElement(self.suite, 'testcase', classname=self.cls, name='other')

    def read(self):
        ET.ElementTree(self.suite).write(self.path, encoding='utf-8')
        with patch.dict(skips.RUNS, line43=('1.8', 1, 2)):
            return skips.linux_skips(self.source, 'line43', {self.key: {}})

    def test_assumption_needs_exact_method_and_os(self):
        self.assertEqual(self.path.relative_to(self.source).as_posix(), self.read()[self.key]['xml'])
        self.os.set('value', 'Mac OS X')
        with self.assertRaisesRegex(ValueError, 'os.name'):
            self.read()
        self.os.set('value', 'Linux')
        self.target.remove(self.skip)
        self.other.append(self.skip)
        with self.assertRaisesRegex(ValueError, '생략 ID'):
            self.read()

    def test_matching_id_does_not_override_reason_or_duplicate(self):
        self.skip.set('message', 'Disabled on operating system: Linux')
        with self.assertRaisesRegex(ValueError, '이유'):
            self.read()
        self.skip.set('message', 'got: <false>, expected: is <true>')
        self.other.set('name', self.method)
        with self.assertRaisesRegex(ValueError, '중복'):
            self.read()

    def test_no_issue_is_not_a_recorded_windows_pass(self):
        row = dict(module=skips.files.PACKAGE, classname=self.cls, name=self.method, status='passed')
        evidence = {'windows43': [], 'issues': [dict(row, name='other', status='skipped')]}
        self.assertNotIn(self.key, skips.windows_status(evidence, {self.key}))
        evidence['windows43'].append(row)
        self.assertEqual('passed', skips.windows_status(evidence, {self.key})[self.key])
        evidence['issues'].append(dict(row, status='error'))
        with self.assertRaisesRegex(ValueError, '충돌'):
            skips.windows_status(evidence, {self.key})
