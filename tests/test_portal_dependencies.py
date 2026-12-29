import json
import os
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools import phase2, sbom
from verification.transition.portal import dependencies


ROOT = phase2.ROOT / 'build/phase13/37'


def make_run(base: Path) -> Path:
    run = base.resolve() / 'run-test'
    for phase in dependencies.PHASES:
        target = run / phase / 'portal/target'
        target.mkdir(parents=True)
        repo = run.parent / phase / 'repository/org/example/lib/1'
        repo.mkdir(parents=True)
        paths = [repo / 'lib-1.jar', repo / 'lib-1-linux-x86_64.jar']
        for path in paths:
            with ZipFile(path, 'w') as jar:
                jar.writestr('version', phase + path.name)
        (target / 'classpath.txt').write_text(os.pathsep.join(map(str, paths)), encoding='utf-8')
        with ZipFile(target / 'portal-1.war', 'w') as archive:
            archive.write(paths[1], 'WEB-INF/lib/a.jar')
    return run


class PortalDependenciesTest(unittest.TestCase):
    def setUp(self):
        ROOT.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(temp.cleanup)
        self.source = make_run(Path(temp.name))
        self.target = self.source / 'baseline/portal/target'
        self.classpath = self.target / 'classpath.txt'
        self.plain, self.classified = map(Path, self.classpath.read_text().split(os.pathsep))
        self.war = self.target / 'portal-1.war'

    def test_renamed_jar_is_identified_by_bytes_not_name_or_test_scope(self):
        output = self.source.parent / 'out'
        dependencies.main(['--run', str(self.source), '--output', str(output)])
        report = json.loads((output / 'baseline/dependencies.json').read_bytes())
        self.assertEqual(report['sha256'], sbom.sha256(self.war))
        self.assertEqual(report['classpath_sha256'], sbom.sha256(self.classpath))
        self.assertEqual(report['packaged'], [{'path': 'WEB-INF/lib/a.jar',
                         'purl': 'pkg:maven/org.example/lib@1?classifier=linux-x86_64',
                         'sha256': sbom.sha256(self.classified)}])
        self.assertEqual(report['classpath_only'], [{'purl': 'pkg:maven/org.example/lib@1',
                                                     'sha256': sbom.sha256(self.plain)}])
        other = json.loads((output / 'migrated/dependencies.json').read_bytes())
        self.assertNotEqual(report['packaged'][0]['sha256'], other['packaged'][0]['sha256'])

    def test_two_coordinates_for_one_digest_are_ambiguous(self):
        self.plain.write_bytes(self.classified.read_bytes())
        with self.assertRaisesRegex(ValueError, '여러 Maven 좌표'):
            dependencies.inventory(self.source, 'baseline')

    def test_duplicate_packaged_bytes_under_another_name(self):
        with ZipFile(self.war, 'a') as archive:
            archive.write(self.classified, 'WEB-INF/lib/b.jar')
        with self.assertRaisesRegex(ValueError, '중복'):
            dependencies.inventory(self.source, 'baseline')

    def test_same_filename_but_other_bytes_do_not_match(self):
        with ZipFile(self.war, 'w') as archive:
            archive.writestr('WEB-INF/lib/' + self.classified.name, 'different')
        with self.assertRaisesRegex(ValueError, '시험 클래스 경로에 없거나'):
            dependencies.inventory(self.source, 'baseline')

    def test_other_phase_repository_is_not_an_alternative_source(self):
        self.classpath.write_bytes((self.source / 'migrated/portal/target/classpath.txt').read_bytes())
        with self.assertRaisesRegex(ValueError, '지정한 Maven 저장소'):
            dependencies.inventory(self.source, 'baseline')
