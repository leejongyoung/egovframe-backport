import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

from . import replay


class CaseEvidence(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name).resolve()
        self.paths = {name: root / name for name in replay.SELECTED}
        self.module = self.paths[replay.JPA]
        self.owner = replay.JPA + '.CrudTest'
        self.suites = {self.owner: ['testInsert', 'testDelete']}
        self.report = self.module / 'target/surefire-reports' / f'TEST-{self.owner}.xml'
        self.report.parent.mkdir(parents=True)
        self.suite = ET.Element('testsuite', name=self.owner, tests='1', skipped='1', failures='0', errors='0')
        self.properties = ET.SubElement(self.suite, 'properties')
        paths = [self.module / 'target/test-classes', self.paths[replay.LOGGING] / 'target/classes',
                 self.paths[replay.DATA] / 'target/classes']
        for name, value in {'os.name': 'Windows Server 2025' if os.name == 'nt' else 'Linux', 'os.arch': 'amd64',
                            'java.version': '1.8.0_504', 'file.encoding': 'UTF-8', 'basedir': str(self.module),
                            'surefire.test.class.path': os.pathsep.join(map(str, paths))}.items():
            ET.SubElement(self.properties, 'property', name=name, value=value)
        case = ET.SubElement(self.suite, 'testcase', classname=self.owner, name='testInsert')
        ET.SubElement(case, 'skipped')

    def evidence(self, build):
        row = replay.runtime.project(self.module, {'suites': self.suites}, build, strict=True)
        return replay.target(self.paths, replay.JPA, self.suites, row, set())

    def reported(self):
        ET.ElementTree(self.suite).write(self.report, encoding='utf-8')
        return self.evidence(dict(reactor='SUCCESS', phase='test', counts=(1, 0, 0, 1)))

    def test_unreported_is_not_surefire_skipped(self):
        absent = self.evidence({'reactor': 'SKIPPED'})
        self.assertEqual(absent['cases'], {})
        self.assertIsNone(absent['observed_sha256'])
        partial = self.reported()
        self.assertEqual(partial['cases'], {self.owner + '#testInsert': 'skipped'})
        self.assertEqual(partial['unreported'], [self.owner + '#testDelete'])
        self.assertNotEqual(partial['expected_sha256'], partial['observed_sha256'])

    def test_selection_is_not_default_evidence(self):
        ET.SubElement(self.properties, 'property', name='surefire.includes', value='**/CrudTest.java')
        with self.assertRaisesRegex(ValueError, '시험 선택'):
            self.reported()

    def test_other_runs_data_access_is_not_a_prerequisite(self):
        prop = self.properties.find("property[@name='surefire.test.class.path']")
        prop.set('value', prop.get('value').replace(replay.DATA, 'other-dataaccess'))
        with self.assertRaisesRegex(ValueError, '선행 클래스'):
            self.reported()
