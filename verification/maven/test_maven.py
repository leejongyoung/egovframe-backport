import tempfile
import unittest
from pathlib import Path

from verification.maven import run, setup


class MavenTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='maven test ')
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def test_wrong_archive_rejected_before_unpacking(self):
        archive = self.work / 'apache-maven.tar.gz'
        archive.write_bytes(b'truncated')
        output = self.work / 'installation'
        with self.assertRaisesRegex(ValueError, 'SHA-512'):
            setup.install(output, archive)
        self.assertEqual(list(self.work.iterdir()), [archive])

    def test_install_does_not_replace_an_existing_home(self):
        existing = self.work / 'bin/mvn.cmd'
        existing.parent.mkdir()
        existing.write_bytes(b'original')
        with self.assertRaises(FileExistsError):
            setup.install(self.work, self.work / 'missing.tar.gz')
        self.assertEqual(existing.read_bytes(), b'original')

    def test_only_cache_for_same_line_survives_a_session(self):
        with run.session(self.work, 'line43', self.work) as (env, repo):
            home_file = Path(env['HOME']) / 'settings.xml'
            home_file.touch()
            (repo / 'cached').touch()
        self.assertFalse(home_file.exists())
        with run.session(self.work, 'line51', self.work) as (_, repo):
            self.assertFalse((repo / 'cached').exists())
        with run.session(self.work, 'line43', self.work) as (_, repo):
            self.assertTrue((repo / 'cached').exists())

    def test_wrong_maven_or_exploratory_jvm_cannot_pass_as_baseline(self):
        banner = 'Apache Maven 3.9.16 (release)\nJava version: 17.0.21.1, vendor: Eclipse Adoptium\n'
        with self.assertRaisesRegex(ValueError, 'JDK 8'):
            run.check_versions(banner, 'line43')
        with self.assertRaisesRegex(ValueError, 'JDK 17'):
            run.check_versions(banner.replace('17.0.21.1', '1.8.0_514'), 'line51')
        with self.assertRaisesRegex(ValueError, 'Maven'):
            run.check_versions(banner.replace('3.9.16', '3.9.12'), 'line51')
