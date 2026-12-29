from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET


timing = import_module('verification.runtime.controls.ai-timing.run')
OWNER = timing.CORE + '.document.ExtractorTest'
KEY = OWNER + '#links'
LIMITS = {KEY: dict(seconds_per_call=3, assert_line=55)}
HOST = dict(revision=timing.REVISION, machine='arm64', cpu='Apple M5', logical_cpu=8,
            macos='27.3', java='17.0.21', javac='17.0.21')


class AiTimingTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        reports = self.root / timing.MODULE / 'target/surefire-reports'
        reports.mkdir(parents=True)
        self.xml = reports / f'TEST-{OWNER}.xml'

    def measure(self, seconds, *, line=None, cause=timing.TIMEOUT, previous=None, arch='aarch64', vendor='Temurin'):
        suite = ET.Element('testsuite', name=OWNER, tests='1', errors='0', skipped='0',
                           failures='0' if line is None else '1')
        props = ET.SubElement(suite, 'properties')
        for name, value in {'os.name': 'Mac OS X', 'os.arch': arch, 'os.version': HOST['macos'],
                            'java.version': HOST['java'], 'java.vendor': vendor, 'java.runtime.version': '17.0.21+1',
                            'file.encoding': 'UTF-8', 'user.language': 'ko'}.items():
            ET.SubElement(props, 'property', name=name, value=value)
        case = ET.SubElement(suite, 'testcase', classname=OWNER, name='links(Path)', time=str(seconds))
        if line is not None:
            node = ET.SubElement(case, 'failure', type='org.opentest4j.AssertionFailedError')
            node.text = f'at {OWNER}.links(ExtractorTest.java:{line})\nCaused by: {cause}: detail'
        ET.ElementTree(suite).write(self.xml)
        return timing.measure(self.root, {KEY}, LIMITS, HOST, previous)

    def test_timeout_is_not_inferred_from_total_seconds_or_unrelated_assertion(self):
        rows = [self.measure(3.1), self.measure(3.2, line=55), self.measure(4, line=57),
                self.measure(4, line=55, cause='java.lang.IllegalStateException')]
        result = timing.summarize(rows, LIMITS)[KEY]
        self.assertEqual({'passed': [1], 'junit_timeout_signal': [2], 'failure': [3, 4]}, result['outcomes'])
        self.assertEqual((1, 3.1), (result['n'], result['median']))
        self.assertEqual(55, rows[1]['evidence'][KEY]['line'])
        self.assertIsNone(timing.summarize(rows[1:], LIMITS)[KEY]['median'])

    def test_xml_cannot_mix_host_architecture_or_jvm_vendors(self):
        jvm = self.measure(1)['jvm']
        with self.assertRaises(ValueError):
            self.measure(1, arch='x86_64')
        with self.assertRaises(ValueError):
            self.measure(1, vendor='Other', previous=jvm)

    def test_delta_requires_separate_matching_environments_and_all_passes(self):
        def batch(started, rows):
            return dict(HOST, started=started, planned=len(rows), runs=rows, case_seconds=timing.summarize(rows, LIMITS))

        before = batch('2026-12-28', [self.measure(1), self.measure(2)])
        after = batch('2026-12-29', [self.measure(1), self.measure(1.5)])
        self.assertEqual({KEY: -0.25}, timing.compare(before, after)['median_delta_seconds'])
        failed = batch('2026-12-29', [self.measure(1), self.measure(3.1, line=55)])
        self.assertEqual({}, timing.compare(before, failed)['median_delta_seconds'])
        for changed in [before, dict(after, logical_cpu=4), dict(after, javac='17.0.22'),
                        batch('2026-12-29', [self.measure(1, vendor='Other'), self.measure(2, vendor='Other')])]:
            with self.assertRaises(ValueError):
                timing.compare(before, changed)
