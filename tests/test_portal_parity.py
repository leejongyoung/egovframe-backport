import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from tools.repeat_build import sha256
from verification.transition.portal import parity, run


class PortalParityTests(unittest.TestCase):
    def setUp(self):
        work = run.BASE.parent / '23'
        work.mkdir(parents=True, exist_ok=True)
        temp = TemporaryDirectory(dir=work)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def trial(self, phase, extra, method='approve'):
        boot = run.PHASES[phase]
        module = self.root / phase / 'portal'
        repo = module.parent / 'repository'
        target = module / 'target'
        reports = target / 'surefire-reports'
        reports.mkdir(parents=True)
        war = target / 'portal-1.war'
        jars = []
        with ZipFile(war, 'w') as archive:
            for name, version in [('spring-boot', boot), extra]:
                jar = repo / 'org/springframework/boot' / name / version / f'{name}-{version}.jar'
                jar.parent.mkdir(parents=True)
                with ZipFile(jar, 'w') as lib:
                    lib.writestr('version.properties', f'version={version}')
                archive.write(jar, f'WEB-INF/lib/{jar.name}')
                jars.append(str(jar))
        (target / 'classpath.txt').write_text(os.pathsep.join(jars))
        (module / 'maven.log').write_text('[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0\n')
        suite = ET.Element('testsuite', name='office.FlowTest', tests='1', failures='0', errors='0', skipped='0')
        props = ET.SubElement(suite, 'properties')
        cp = os.pathsep.join([str(target / 'test-classes'), str(target / 'classes'), *jars])
        for key, value in [('boot.version', boot), ('war.file', str(war)), ('surefire.test.class.path', cp)]:
            ET.SubElement(props, 'property', name=key, value=value)
        ET.SubElement(suite, 'testcase', classname='office.FlowTest', name=method)
        ET.ElementTree(suite).write(reports / 'TEST-office.FlowTest.xml')
        row = {'boot': boot, 'counts': {'tests': 1, 'failures': 0, 'errors': 0, 'skipped': 0}}
        return module, repo, row, sha256(war)

    def test_version_and_module_changes_do_not_require_byte_identical_wars(self):
        reports, versions = {}, {}
        for phase, extra, method in [('baseline', ('legacy-module', '1'), 'approve()'),
                                     ('migrated', ('spring-boot-jdbc', '4.1.4'), 'approve')]:
            module, repo, row, digest = self.trial(phase, extra, method)
            reports[phase], jars = parity._reports(module, row)
            versions[phase] = parity._versions(module, repo, jars, digest)
        result = parity._pair(reports, versions)
        self.assertEqual(result['methods'], ['office.FlowTest#approve'])
        self.assertEqual(result['dependency_changes'], {
            'org.springframework.boot:spring-boot': {'baseline': '3.5.16', 'migrated': '4.1.4'},
            'org.springframework.boot:legacy-module': {'baseline': '1', 'migrated': None},
            'org.springframework.boot:spring-boot-jdbc': {'baseline': None, 'migrated': '4.1.4'}})

    def test_same_total_cannot_mask_replaced_method_or_stale_classpath(self):
        reports = {}
        for phase, name in [('baseline', 'approve'), ('migrated', 'read')]:
            module, repo, row, digest = self.trial(phase, ('other', '1'), name)
            reports[phase], jars = parity._reports(module, row)
        with self.assertRaisesRegex(ValueError, '메서드'):
            parity._pair(reports, {})
        (module / 'target/classpath.txt').write_text(str(jars['other-1.jar']))
        with self.assertRaisesRegex(ValueError, '클래스 경로'):
            parity._reports(module, row)

    def test_wrong_bytes_or_two_versions_of_one_packaged_module(self):
        module, repo, row, digest = self.trial('migrated', ('spring-boot', '3.5.16'))
        _, jars = parity._reports(module, row)
        with self.assertRaisesRegex(ValueError, '버전 중복'):
            parity._versions(module, repo, jars, digest)
        with ZipFile(jars['spring-boot-4.1.4.jar'], 'a') as jar:
            jar.writestr('other.properties', 'other=true')
        with self.assertRaisesRegex(ValueError, '시험 JAR'):
            parity._versions(module, repo, jars, digest)

    def test_staged_trial_pom_must_match_actual_starter(self):
        module = self.root / 'portal'
        module.mkdir()
        repo = self.root / 'repository'
        parent = run.starters.parent_pom('4.1.4')
        (self.root / 'pom.xml').write_bytes(parent)
        (module / 'pom.xml').write_bytes((run.HERE / 'pom.xml').read_bytes())
        staged = repo / run.GROUP
        (staged / 'transition/1').mkdir(parents=True)
        (staged / 'transition/1/transition-1.pom').write_bytes(parent)
        versions = {}
        for name in run.starters.SOURCES:
            pom = staged / f'trial-{name}/1/trial-{name}-1.pom'
            pom.parent.mkdir(parents=True)
            pom.write_bytes((run.starters.HERE / name / 'pom.xml').read_bytes())
            versions[f'org.egovframe.backport:trial-{name}'] = '1'
        (staged / 'trial-access/1/trial-access-1.pom').write_bytes((run.starters.HERE / 'logging/pom.xml').read_bytes())
        with self.assertRaisesRegex(ValueError, 'trial-access'):
            parity._check_pins(module, repo, run.starters.HERE, '4.1.4', versions)

    def test_incomplete_run_is_a_value_error(self):
        with self.assertRaises(ValueError):
            parity.compare(self.root)
