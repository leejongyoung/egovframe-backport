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

    def test_exact_maven_jvm_build_vendor_and_platform_required(self):
        text = """Apache Maven 3.9.16 (revision)
    java.home = /jdk
    java.version = 17.0.21.1
    java.runtime.version = 17.0.21.1+2
    java.vendor = Eclipse Adoptium
    java.vm.vendor = Eclipse Adoptium
    java.vm.version = 17.0.21.1+2
    java.vm.name = OpenJDK 64-Bit Server VM
    os.name = Mac OS X
    os.arch = x86_64
    os.version = 15.7.1"""
        for before, after in [('3.9.16', '3.9.15'), ('+2', '+1'), ('Eclipse Adoptium', 'Another vendor'),
                              ('/jdk', '/other/jdk'), ('x86_64', 'aarch64'), ('15.7.1', '15.7.2')]:
            with self.subTest(before=before), self.assertRaises(intel.ReplayError):
                intel.check_runtime(text.replace(before, after, 1).splitlines(), '/jdk', '15.7.1')

    def test_archived_issues_are_distinct_original_case_ids(self):
        methods = ['test.LoggingTest#first', 'test.LoggingTest#second']
        issue = dict(classname='test.LoggingTest', name='first')
        for rows in [[issue, issue], [dict(issue, classname='test.OtherTest')], [dict(issue, name='replacement')]]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                run.check_issues(methods, 2, rows)

    def test_both_agents_must_belong_to_the_same_diagnostic_fork(self):
        repo = PurePosixPath('/offline cache')
        module, java = PurePosixPath('/logging'), PurePosixPath('/jdk')
        control = (f"/bin/sh -c cd '{module}' && '/jdk/bin/java' "
                   f"'-javaagent:{repo / intel.JACOCO}=destfile={module}/target/jacoco.exec'")
        launch = ('/logging/target/surefire/surefirebooter-20261229074838528_499.jar '
                  '/logging/target/surefire 2026-12-29T07-47-24_814-jvmRun1 surefire-1tmp surefire_1tmp')
        diagnostic = f"{control} '-javaagent:{repo / intel.MOCKITO}' -jar {launch}"
        control += f' -jar {launch}'
        other = control.replace('/logging', '/excel')
        self.assertEqual(intel.startup([diagnostic, other], module, repo, java, True), launch)
        self.assertEqual(intel.startup([control, other], module, repo, java, False), launch)
        for commands, expected in [([control, other], True), ([diagnostic], False), ([diagnostic, diagnostic], True),
                                   ([diagnostic.replace('5.24', '5.23')], True),
                                   ([diagnostic.replace("cd '/logging'", "cd '/excel'")], True),
                                   ([diagnostic.replace('/jdk/', '/jdk2/')], True),
                                   ([diagnostic, diagnostic.replace('/logging', '/excel')], True),
                                   ([control.replace('-jar ', '-XX:+DisableAttachMechanism -jar ')], False),
                                   ([diagnostic.replace('-jar ', '-agentlib:jdwp -jar ')], True),
                                   ([diagnostic.replace('-jar /logging', '-jar /excel')], True)]:
            with self.subTest(commands=commands), self.assertRaises(ValueError):
                intel.startup(commands, module, repo, java, expected)

    def test_arm_jvm_or_replaced_method_cannot_supply_missing_intel_case(self):
        run.WORK.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=run.WORK) as tmp:
            module = Path(tmp)
            methods = ['org.example.LoggingTest#original']
            path = module / 'target/surefire-reports/TEST-org.example.LoggingTest.xml'
            path.parent.mkdir(parents=True)
            suite = ET.Element('testsuite')
            props = ET.SubElement(suite, 'properties')
            expected = intel.jvm('/jdk', '15.7')
            expected['basedir'] = str(module)
            expected['sun.java.command'] = 'booter-A'
            for key in ('java.class.path', 'surefire.test.class.path'):
                ET.SubElement(props, 'property', name=key, value='/classes')
            nodes = {key: ET.SubElement(props, 'property', name=key, value=value) for key, value in expected.items()}
            case = ET.SubElement(suite, 'testcase', classname='org.example.LoggingTest', name='original')
            tree = ET.ElementTree(suite)
            tree.write(path)
            self.assertEqual(intel.observed(module, expected, methods)[0]['verdicts'], {methods[0]: 'passed'})
            ET.SubElement(case, 'error', type='java.lang.IllegalStateException')
            tree.write(path)
            self.assertEqual(intel.observed(module, expected, methods)[0]['verdicts'], {methods[0]: 'error'})
            for key, value in [('os.arch', 'aarch64'), ('java.runtime.version', '17.0.21.1+1'),
                               ('os.version', '15.6'), ('basedir', '/other'), ('sun.java.command', 'booter-B')]:
                nodes[key].set('value', value)
                tree.write(path)
                with self.subTest(key=key), self.assertRaises(ValueError):
                    intel.observed(module, expected, methods)
                nodes[key].set('value', expected[key])
            case.set('name', 'replacement')
            tree.write(path)
            with self.assertRaises(ValueError):
                intel.observed(module, expected, methods)

    def test_reused_launch_or_replaced_classpath_cannot_supply_a_repeat(self):
        def pair(index):
            shared = dict(reactor={'logging': 'SUCCESS'}, matches_archive=True, tests=2,
                          classpath_sha256='cp', skip_reason_sha256={})
            return {
                'control': dict(shared, mockito_premain=False, fork_sha256=f'c{index}', maven_exit=1,
                                issues=['A'], passed=1, verdicts={'A': 'error', 'B': 'passed'}),
                'diagnostic': dict(shared, mockito_premain=True, fork_sha256=f'd{index}', maven_exit=0,
                                   issues=[], passed=2, verdicts={'A': 'passed', 'B': 'passed'}),
            }

        pairs = [pair(i) for i in range(intel.REPEATS)]
        self.assertTrue(intel.compare(pairs)['reproduced'])
        self.assertFalse(intel.compare(pairs[:-1])['reproduced'])
        for key, value in [('fork_sha256', 'c0'), ('classpath_sha256', 'other'), ('mockito_premain', False)]:
            changed = pair(9)
            changed['diagnostic'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                intel.compare([*pairs[:-1], changed])
        pairs[-1]['control'].update(verdicts={'A': 'passed', 'B': 'error'}, issues=['B'], matches_archive=False)
        result = intel.compare(pairs)
        self.assertEqual(result['changes'][-1], {'B': ['error', 'passed']})
        self.assertFalse(result['stable'])
        self.assertFalse(result['reproduced'])
