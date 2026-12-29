from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET


timing = import_module('verification.runtime.controls.ai-timing.run')
intel = import_module('verification.runtime.controls.ai-timing.intel')
OWNER = timing.CORE + '.document.ExtractorTest'
KEY = OWNER + '#links'
LIMITS = {KEY: dict(seconds_per_call=3, assert_line=55)}
HOST = dict(revision=timing.REVISION, machine='arm64', cpu='Apple M5', logical_cpu=8,
            macos='27.3', java='17.0.21', javac='17.0.21')


class AiTimingTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / '1'
        reports = self.root / timing.MODULE / 'target/surefire-reports'
        reports.mkdir(parents=True)
        self.xml = reports / f'TEST-{OWNER}.xml'

    def measure(self, seconds, *, line=None, cause=timing.TIMEOUT, previous=None, arch='aarch64', vendor='Temurin',
                origin=None):
        home = origin or self.root
        suite = ET.Element('testsuite', name=OWNER, tests='1', errors='0', skipped='0',
                           failures='0' if line is None else '1')
        props = ET.SubElement(suite, 'properties')
        for name, value in {'os.name': 'Mac OS X', 'os.arch': arch, 'os.version': HOST['macos'],
                            'java.version': HOST['java'], 'java.vendor': vendor, 'java.runtime.version': '17.0.21+1',
                            'file.encoding': 'UTF-8', 'user.language': 'ko', 'user.home': str(home),
                            'basedir': str(home / timing.MODULE), 'user.dir': str(home / timing.MODULE),
                            'java.io.tmpdir': str(home / 'tmp')}.items():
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

    def test_archive_unknown_and_arm64_timeout_are_not_intel_reproduction(self):
        row = self.measure(3.2, line=55)
        history = dict(original=dict(issues=None), control=dict(issues={}),
                       diagnostic=dict(issues=row['evidence']))
        batch = dict(HOST, runs=[row], case_seconds=timing.summarize([row], LIMITS))
        deadline = intel.deadlines(history, LIMITS, batch)[KEY]
        self.assertEqual(dict(original=None, control='no_issue_recorded', diagnostic='junit_timeout_signal'),
                         deadline['archived'])
        self.assertIsNone(deadline['matching_intel_runs'])

    def test_missing_archive_ids_and_interrupted_local_runs_are_not_changes(self):
        timed = self.measure(2.9, line=55)
        rows = [self.measure(3), timed, dict(status='incomplete')]
        history = dict(original=dict(issues=None), control=dict(issues={}),
                       diagnostic=dict(issues=timed['evidence']))
        samples = intel.deadlines(history, LIMITS, dict(HOST, planned=4, runs=rows))[KEY]['samples']
        self.assertEqual([3, 2.9, None, None], samples['local_method_seconds'])
        self.assertEqual([1], samples['local_method_at_or_above_call_limit'])
        self.assertEqual([2], samples['local_deadline_signals'])
        self.assertEqual(2, samples['local_missing_times'])
        for variant in ('original', 'control'):
            self.assertEqual(dict(compared=0, missing_outcomes=4, changed=0, missing_timing_pairs=4),
                             samples['versus_archived'][variant])
        self.assertEqual(dict(compared=2, missing_outcomes=2, changed=1, missing_timing_pairs=4),
                         samples['versus_archived']['diagnostic'])

    def test_match_requires_complete_repeats_and_same_timeout_location(self):
        timed = self.measure(3.2, line=55)
        rows = [self.measure(4), self.measure(4, line=57), timed]
        history = dict(diagnostic=dict(issues=timed['evidence']))
        batch = dict(intel_environment=dict(machine='x86_64'), runs=rows)
        self.assertIsNone(intel.deadlines(history, LIMITS, batch)[KEY]['matching_intel_runs'])
        batch['case_seconds'] = timing.summarize(rows, LIMITS)
        self.assertEqual([3], intel.deadlines(history, LIMITS, batch)[KEY]['matching_intel_runs'])
        timed['evidence'] = {KEY: dict(timed['evidence'][KEY], line=None)}
        self.assertEqual([], intel.deadlines(history, LIMITS, batch)[KEY]['matching_intel_runs'])

    def test_xml_cannot_mix_host_architecture_or_jvm_vendors(self):
        jvm = self.measure(1)['jvm']
        with self.assertRaises(ValueError):
            self.measure(1, arch='x86_64')
        with self.assertRaises(ValueError):
            self.measure(1, vendor='Other', previous=jvm)

    def test_xml_cannot_be_reused_as_an_independent_repeat(self):
        with self.assertRaises(ValueError):
            self.measure(1, origin=self.root.with_name('2'))
        with self.assertRaises(ValueError):
            self.measure(1, origin=self.root.parent.with_name('another-batch') / '1')

    def test_delta_requires_separate_matching_environments_and_all_passes(self):
        def batch(started, rows):
            return dict(HOST, started=started, planned=len(rows), runs=rows, case_seconds=timing.summarize(rows, LIMITS))

        before = batch('2026-12-28', [self.measure(1), self.measure(2)])
        after = batch('2026-12-29', [self.measure(1), self.measure(1.5)])
        self.assertEqual({KEY: -0.25}, timing.compare(before, after)['median_delta_seconds'])
        failed = batch('2026-12-29', [self.measure(1), self.measure(3.1, line=55)])
        self.assertEqual({}, timing.compare(before, failed)['median_delta_seconds'])
        longer = batch('2026-12-29', [self.measure(1), self.measure(3.1, line=55), self.measure(2)])
        self.assertEqual(dict(changed=1, changed_runs=[2], missing_pairs=1, unpaired_runs=[3]),
                         timing.compare(before, longer)['outcome_comparison'][KEY])
        for changed in [before, dict(after, logical_cpu=4), dict(after, javac='17.0.22'),
                        batch('2026-12-29', [self.measure(1, vendor='Other'), self.measure(2, vendor='Other')])]:
            with self.assertRaises(ValueError):
                timing.compare(before, changed)
