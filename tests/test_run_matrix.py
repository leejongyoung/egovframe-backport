import hashlib
import tempfile
import unittest
from pathlib import Path

from tools import run_matrix


class OfflineInputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / 'verification'
        self.work = Path(tmp.name) / 'work'
        for name in ('', 'tomcat', 'database', 'sample'):
            project = self.source / name
            (project / 'src').mkdir(parents=True)
            (project / 'pom.xml').write_text('<project/>', encoding='utf-8')
        for name in ('build.gradle', 'settings.gradle'):
            (self.source / name).touch()
        self.plan = [{'profile': 'line43', 'scope': 'baseline'},
                     {'profile': 'line43', 'scope': 'exploratory'},
                     {'profile': 'line51', 'scope': 'baseline'}]
        profiles = []
        for profile, filename in [('line43', 'Image.java'), ('line51', 'Krds.java')]:
            target = self.source / 'sample/target' / profile
            target.mkdir(parents=True)
            data = filename.encode()
            (target / f'{filename}.download').write_bytes(data)
            profiles.append(f'<profile><id>{profile}</id><properties><sample.file>{filename}</sample.file>'
                            f'<sample.sha256>{hashlib.sha256(data).hexdigest()}</sample.sha256></properties></profile>')
        (self.source / 'sample/pom.xml').write_text(
            '<project xmlns="http://maven.apache.org/POM/4.0.0"><profiles>' + ''.join(profiles) + '</profiles></project>',
            encoding='utf-8')

    def prepare(self):
        run_matrix.prepare_project(self.source, self.work, True)
        run_matrix.copy_samples(self.work, self.source / 'sample/target', self.work / 'sample/target', self.plan)

    def test_isolated_cache_survives_clean_and_rejects_a_bad_refresh(self):
        cache = run_matrix.Cache.select(self.work / 'cache')
        target = self.source / 'sample/target'
        run_matrix.copy_samples(self.source, target, cache.samples, self.plan)
        original = target / 'line43/Image.java.download'
        original.write_bytes(b'bad refresh')
        with self.assertRaisesRegex(ValueError, 'line43.*SHA-256'):
            run_matrix.copy_samples(self.source, target, cache.samples, self.plan)
        original.unlink()
        run_matrix.copy_samples(self.source, cache.samples, target, self.plan)
        self.assertEqual(original.read_bytes(), b'Image.java')
        (cache.samples / 'line43/Image.java.download').unlink()
        with self.assertRaisesRegex(ValueError, 'line43.*누락'):
            run_matrix.copy_samples(self.source, cache.samples, target, self.plan)

    def test_gradle_needs_its_own_artifact_and_metadata_for_each_line(self):
        cache = run_matrix.Cache.select(self.work)
        modules = cache.gradle / 'caches/modules-2'
        plan = []
        for profile, group, version in [('line43', 'javax.servlet', '4.0.1'), ('line51', 'jakarta.servlet', '6.0.0')]:
            artifact = f'{group}-api'
            jar = f'{artifact}-{version}.jar'
            for scope in ('baseline', 'exploratory'):
                plan.append(dict(profile=profile, scope=scope, servlet_api=f'{group}:{artifact}:{version}'))
            maven = cache.repository.joinpath(*group.split('.'), artifact, version, jar)
            gradle = modules / 'files-2.1' / group / artifact / version / 'abc' / jar
            for path in (maven, gradle):
                path.parent.mkdir(parents=True)
                path.touch()
        with self.assertRaisesRegex(ValueError, '메타데이터'):
            cache.require_dependencies(plan)
        metadata = modules / 'metadata-2.107/module-metadata.bin'
        metadata.parent.mkdir()
        metadata.touch()
        cache.require_dependencies(plan)
        gradle.unlink()
        with self.assertRaisesRegex(ValueError, 'line51.*Gradle'):
            cache.require_dependencies(plan)
        maven.unlink()
        with self.assertRaisesRegex(ValueError, 'line51.*Maven'):
            cache.require_dependencies(plan)

    def test_previous_results_and_unrelated_downloads_cannot_seed_a_new_run(self):
        target = self.source / 'sample/target/line43'
        reports = target / 'surefire-reports'
        reports.mkdir()
        (reports / 'TEST-old.xml').write_bytes(b'<testsuite/>')
        (target / 'Ignored.java.download').write_bytes(b'unrelated')
        (target / 'Stale.class').touch()
        self.prepare()
        fresh = self.work / 'sample/target/line43'
        self.assertEqual({p.name for p in fresh.iterdir()}, {'Image.java.download'})
        self.assertEqual((fresh / 'Image.java.download').read_bytes(), b'Image.java')
        with self.assertRaisesRegex(ValueError, 'XML'):
            run_matrix.copy_results(fresh / 'surefire-reports', self.work / 'sample-line43')
        self.assertTrue((reports / 'TEST-old.xml').is_file())

    def test_second_baseline_cannot_reuse_another_profiles_bytes(self):
        (self.source / 'sample/target/line51/Krds.java.download').write_bytes(b'Image.java')
        with self.assertRaisesRegex(ValueError, 'line51.*SHA-256'):
            self.prepare()

    def test_missing_download_is_required_only_for_integrations(self):
        (self.source / 'sample/target/line43/Image.java.download').unlink()
        with self.assertRaisesRegex(ValueError, 'line43.*누락'):
            self.prepare()
        common = self.work / 'common'
        run_matrix.prepare_project(self.source, common, False)
        self.assertFalse((common / 'sample').exists())
