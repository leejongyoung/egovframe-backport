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

    def test_previous_results_and_unrelated_downloads_cannot_seed_a_new_run(self):
        target = self.source / 'sample/target/line43'
        reports = target / 'surefire-reports'
        reports.mkdir()
        (reports / 'TEST-old.xml').write_bytes(b'<testsuite/>')
        (target / 'Ignored.java.download').write_bytes(b'unrelated')
        (target / 'Stale.class').touch()
        run_matrix.prepare_offline(self.source, self.work, True, self.plan)
        fresh = self.work / 'sample/target/line43'
        self.assertEqual({p.name for p in fresh.iterdir()}, {'Image.java.download'})
        self.assertEqual((fresh / 'Image.java.download').read_bytes(), b'Image.java')
        with self.assertRaisesRegex(ValueError, 'XML'):
            run_matrix.copy_results(fresh / 'surefire-reports', self.work / 'sample-line43')
        self.assertTrue((reports / 'TEST-old.xml').is_file())

    def test_second_baseline_cannot_reuse_another_profiles_bytes(self):
        (self.source / 'sample/target/line51/Krds.java.download').write_bytes(b'Image.java')
        with self.assertRaisesRegex(ValueError, 'line51.*SHA-256'):
            run_matrix.prepare_offline(self.source, self.work, True, self.plan)

    def test_missing_download_is_required_only_for_integrations(self):
        (self.source / 'sample/target/line43/Image.java.download').unlink()
        with self.assertRaisesRegex(ValueError, 'line43.*누락'):
            run_matrix.prepare_offline(self.source, self.work, True, self.plan)
        common = self.work / 'common'
        run_matrix.prepare_offline(self.source, common, False, self.plan)
        self.assertFalse((common / 'sample').exists())
