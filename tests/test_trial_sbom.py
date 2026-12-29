import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from zipfile import ZipFile

from tools import provenance, sbom, trial_sbom


class TrialSbomTest(unittest.TestCase):
    def setUp(self):
        trial_sbom.ROOT.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=trial_sbom.ROOT)
        self.addCleanup(tmp.cleanup)
        self.run = Path(tmp.name)
        self.output = self.run / 'results'
        self.repo = self.run / 'repository'
        self.parent = self.run / 'pom.xml'
        self.pom = self.run / 'module/pom.xml'
        target = self.pom.parent / 'target'
        target.mkdir(parents=True)
        self.classpath = target / 'classpath.txt'
        self.artifact = target / 'trial-1.jar'
        coords = '<groupId>org.example</groupId><artifactId>parent</artifactId><version>1</version>'
        self.parent.write_text(f'<project>{coords}<packaging>pom</packaging></project>')
        self.pom.write_text(f'<project><parent>{coords}</parent><artifactId>trial</artifactId>'
                            '<packaging>jar</packaging></project>')
        self.package()
        self.dep = self.dependency('2')
        self.tests = self.dependency('2', '-tests')
        self.paths(self.dep, self.tests)

    def package(self):
        with ZipFile(self.artifact, 'w') as archive:
            archive.writestr('META-INF/maven/org.example/trial/pom.xml', self.pom.read_bytes())
            archive.writestr('index.html' if self.artifact.suffix == '.war' else 'trial.properties', 'trial')

    def dependency(self, version, suffix=''):
        path = self.repo / 'org/example/lib' / version / f'lib-{version}{suffix}.jar'
        path.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(path, 'w') as archive:
            archive.writestr('lib.properties', f'version={version}{suffix}')
        return path

    def paths(self, *paths):
        self.classpath.write_text(os.pathsep.join(map(str, paths)))

    def cli(self, action):
        with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            return trial_sbom.main(['--artifact', str(self.artifact), '--pom', str(self.pom),
                                    '--classpath', str(self.classpath), '--repository', str(self.repo),
                                    '--created', '2026-12-29T09:30:00Z', action, str(self.output)])

    def reject(self, action='--verify'):
        with self.assertRaises(SystemExit) as exc:
            self.cli(action)
        self.assertEqual(exc.exception.code, 1)

    def test_subject_and_resolved_classifier_bytes_are_bound_in_both_formats(self):
        self.assertEqual(self.cli('--output'), 0)
        self.assertEqual(self.cli('--verify'), 0)
        for path in self.output.iterdir():
            self.assertNotIn(str(self.run), path.read_text())
        bom = json.loads((self.output / 'trial.cdx.json').read_bytes())
        spdx = json.loads((self.output / 'trial.spdx.json').read_bytes())
        subject = bom['metadata']['component']
        self.assertEqual(subject['purl'], 'pkg:maven/org.example/trial@1')
        expected = {subject['purl']: sbom.sha256(self.artifact), 'pkg:maven/org.example/lib@2': sbom.sha256(self.dep),
                    'pkg:maven/org.example/lib@2?classifier=tests': sbom.sha256(self.tests)}
        self.assertEqual({item['purl']: item['hashes'][0]['content'] for item in [subject, *bom['components']]},
                         expected)
        self.assertEqual({item['externalRefs'][0]['referenceLocator']: item['checksums'][0]['checksumValue']
                          for item in spdx['packages']}, expected)
        root, *dependencies = spdx['packages']
        self.assertEqual({(rel['spdxElementId'], rel['relatedSpdxElement']) for rel in spdx['relationships']
                          if rel['relationshipType'] == 'TEST_DEPENDENCY_OF'},
                         {(dep['SPDXID'], root['SPDXID']) for dep in dependencies})
        self.assertTrue(all(item['scope'] == 'excluded' for item in bom['components']))

    def test_war_is_an_application_not_a_jar(self):
        self.artifact = self.artifact.with_suffix('.war')
        self.pom.write_text(self.pom.read_text().replace('jar', 'war'))
        self.package()
        self.cli('--output')
        self.assertEqual(self.cli('--verify'), 0)
        package = json.loads((self.output / 'trial.spdx.json').read_bytes())['packages'][0]
        self.assertEqual(package['primaryPackagePurpose'], 'APPLICATION')
        self.assertEqual(package['externalRefs'][0]['referenceLocator'], 'pkg:maven/org.example/trial@1?type=war')
        self.assertEqual(package['checksums'][0]['checksumValue'], sbom.sha256(self.artifact))

    def test_valid_archive_replacement_and_input_changes_do_not_verify(self):
        self.cli('--output')
        for path in (self.artifact, self.tests, self.parent, self.pom, self.classpath):
            with self.subTest(path=path.name):
                raw = path.read_bytes()
                if path.suffix == '.jar':
                    with ZipFile(path, 'a') as archive:
                        archive.writestr('extra', 'changed')
                elif path == self.classpath:
                    self.paths(self.tests, self.dep)
                else:
                    path.write_bytes(raw + b'\n')
                self.reject()
                path.write_bytes(raw)
        self.assertEqual(self.cli('--verify'), 0)

    def test_rehashed_tampering_is_neither_accepted_nor_repaired(self):
        self.cli('--output')
        path = self.output / 'trial.spdx.json'
        altered = path.read_bytes().replace(b'TEST_DEPENDENCY_OF', b'DEPENDENCY_OF')
        path.write_bytes(altered)
        receipt = self.output / 'receipt.json'
        data = json.loads(receipt.read_bytes())
        data['files'][path.name] = provenance.fingerprint(altered)
        receipt.write_bytes(provenance.encode(data))
        self.reject()
        self.reject('--output')
        self.assertEqual(path.read_bytes(), altered)

    def test_no_generation_for_mixed_versions_foreign_paths_or_wrong_embedded_pom(self):
        for paths in ((), (self.dep, self.dep), (self.dep, self.dependency('3')), (self.artifact,)):
            with self.subTest(paths=paths):
                self.paths(*paths)
                self.reject('--output')
                self.assertFalse(self.output.exists())
        self.paths(self.dep)
        self.pom.write_text(self.pom.read_text() + '\n')
        self.reject('--output')
        self.assertFalse(self.output.exists())
