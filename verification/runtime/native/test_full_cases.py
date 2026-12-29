import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

from . import cases, full_cases


RUN = 'native-' + 'a' * 32


class FullCasesTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.module = Path(temp.name).resolve()
        reports = self.module / 'target/surefire-reports'
        reports.mkdir(parents=True)
        self.xml = reports / f'TEST-{cases.WINDOWS_CLASS}.xml'

    def write_suite(self, items, *, run_id=RUN, java='17.0.20', system='Windows Server 2025'):
        root = ET.Element('testsuite', name=cases.WINDOWS_CLASS, tests=str(len(items)))
        props = ET.SubElement(root, 'properties')
        for name, value in {full_cases.EXECUTION: run_id, 'java.version': java, 'os.name': system,
                            'os.arch': 'amd64', 'user.home': 'PRIVATE'}.items():
            ET.SubElement(props, 'property', name=name, value=value)
        for name, outcome in items:
            node = ET.SubElement(root, 'testcase', classname=cases.WINDOWS_CLASS, name=name)
            if outcome:
                node.append(ET.fromstring(outcome))
            ET.SubElement(node, 'system-out').text = 'PRIVATE'
        for outcome, count in cases.OUTCOMES.items():
            root.set(count, str(len(root.findall(f'testcase/{outcome}'))))
        ET.ElementTree(root).write(self.xml, encoding='utf-8')

    def test_red_project_retains_passes_and_distinct_calls_without_private_detail(self):
        self.write_suite([('read(Path)[PRIVATE]', ''),
                          ('read(Path)[SECRET]', '<failure message="PRIVATE">trace</failure>'),
                          ('other', '<error type="PRIVATE">trace</error>'),
                          ('disabled', '<skipped message="PRIVATE"/>'), ('unknown', '<skipped/>')])
        build = dict(status='FAILURE', packaging='jar', counts=(5, 1, 1, 2))
        row = full_cases.project(self.module, 'line51', RUN, build, set())
        self.assertNotRegex(json.dumps(row), 'PRIVATE|SECRET|trace|Path')
        self.assertEqual('test-issues', row['classification'])
        self.assertEqual(1, row['passed'])
        calls = row['suites'][0]['cases']
        self.assertEqual(['passed', 'failure', 'error', 'skipped', 'skipped'], [c['status'] for c in calls])
        self.assertNotEqual(calls[0]['invocation_sha256'], calls[1]['invocation_sha256'])
        self.assertEqual(['other', 'unspecified'], [c['reason'] for c in calls[3:]])

    def test_assumption_is_not_reactor_non_run(self):
        self.write_suite([(min(cases.WINDOWS_METHODS), '<skipped message="got: &lt;false&gt;, expected: is &lt;true&gt;"/>')],
                         java='1.8.0_504', system='Mac OS X')
        host, suite = full_cases.read_suite(self.xml, 'line43', RUN, set())
        self.assertEqual('macos', host[0])
        self.assertEqual('windows-assumption', suite['cases'][0]['reason'])
        skipped = dict(status='SKIPPED', packaging='jar')
        with self.assertRaises(ValueError):
            full_cases.project(self.module, 'line43', RUN, skipped, set())
        self.xml.unlink()
        row = full_cases.project(self.module, 'line43', RUN, skipped, set())
        self.assertEqual(('reactor-skipped', 0, []), (row['classification'], row['skipped'], row['suites']))

    def test_cross_run_duplicate_retry_or_log_gap_is_not_success(self):
        build = dict(status='SUCCESS', packaging='jar', counts=(2, 0, 0, 0))
        for items, token in [([('a', ''), ('b', '')], 'native-' + 'b' * 32),
                             ([('a', ''), ('a', '')], RUN), ([('a', ''), ('b', '<flakyError/>')], RUN),
                             ([('a', '')], RUN)]:
            self.write_suite(items, run_id=token)
            with self.subTest(items=items), self.assertRaises(ValueError):
                full_cases.project(self.module, 'line51', RUN, build, set())
