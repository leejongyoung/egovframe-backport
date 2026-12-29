from pathlib import Path, PurePosixPath
import tempfile
import unittest
import xml.etree.ElementTree as ET

from verification.runtime.controls.premain import intel, run


class IntelPremainTest(unittest.TestCase):
    def test_translated_process_cannot_stand_in_for_intel(self):
        for machine, cpu, translated in [('arm64', 'Apple M3', '0'), ('x86_64', 'Apple M3', ''),
                                         ('x86_64', 'Intel Core', '1')]:
            with self.subTest(machine=machine, cpu=cpu), self.assertRaises(intel.ReplayError):
                intel.require_intel('15.7', machine, cpu, translated)

    def test_both_agents_must_belong_to_the_same_diagnostic_fork(self):
        repo = PurePosixPath('/offline cache')
        dest = '/logging/target/jacoco.exec'
        control = f"/bin/sh -c cd '/logging' && 'java' '-javaagent:{repo / intel.JACOCO}=destfile={dest}'"
        diagnostic = f"{control} '-javaagent:{repo / intel.MOCKITO}'"
        other = diagnostic.replace('/logging', '/excel')
        self.assertTrue(intel.startup([diagnostic, other], dest, repo, True)['mockito_premain'])
        self.assertFalse(intel.startup([control, other], dest, repo, False)['mockito_premain'])
        for commands, expected in [([control, other], True), ([diagnostic], False),
                                   ([diagnostic, diagnostic], True), ([diagnostic.replace('5.24', '5.23')], True)]:
            with self.subTest(commands=commands), self.assertRaises(ValueError):
                intel.startup(commands, dest, repo, expected)

    def test_arm_jvm_or_replaced_method_cannot_supply_missing_intel_case(self):
        run.WORK.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=run.WORK) as tmp:
            module = Path(tmp)
            source = module / 'src/test/java/org/example/LoggingTest.java'
            source.parent.mkdir(parents=True)
            source.write_text('package org.example;\nclass LoggingTest {\n @Test void original() {}\n}\n')
            path = module / 'target/surefire-reports/TEST-org.example.LoggingTest.xml'
            path.parent.mkdir(parents=True)
            suite = ET.Element('testsuite')
            props = ET.SubElement(suite, 'properties')
            for key, value in [('java.home', '/jdk'), ('java.version', '17.0.21'), ('os.name', 'Mac OS X'),
                               ('os.version', '15.7'), ('basedir', str(module))]:
                ET.SubElement(props, 'property', name=key, value=value)
            arch = ET.SubElement(props, 'property', name='os.arch', value='x86_64')
            case = ET.SubElement(suite, 'testcase', classname='org.example.LoggingTest', name='original')
            tree = ET.ElementTree(suite)
            tree.write(path)
            self.assertEqual(intel.observed(module, '/jdk', '17.0.21'), (1, 1))
            arch.set('value', 'aarch64')
            tree.write(path)
            with self.assertRaises(ValueError):
                intel.observed(module, '/jdk', '17.0.21')
            arch.set('value', 'x86_64')
            case.set('name', 'replacement')
            tree.write(path)
            with self.assertRaises(KeyError):
                intel.observed(module, '/jdk', '17.0.21')
