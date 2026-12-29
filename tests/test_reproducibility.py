import hashlib
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from tools.checksums import jar_path
from tools.reproducibility import module


class RebuildEvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repository = Path(tmp.name).resolve()
        self.key = ('org.example', 'module', '1.0.0-egov.1')
        self.jar = self.repository / jar_path(*self.key)
        self.jar.parent.mkdir(parents=True)
        self.tables = {}
        self.change = 'a' * 40
        self.pom(self.change)
        self.archive('-sources.jar', f'Full-Change: {self.change}\n')
        self.archive('.jar', 'Created-By: private-user\r\nBuilt-By: private-user\r\n'
                     'Build-Host: private-host\r\nBuild-Java-Version: /private/path\r\n'
                     f'Full-Change: {self.change[:20]}\r\n {self.change[20:]}\r\n\r\n'
                     f'Name: entry\r\nFull-Change: {"b" * 40}\r\n')

    def pin(self, path, suffix):
        self.tables[suffix] = {self.key: {'status': 'found', 'bytes': str(path.stat().st_size),
                                          'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}}

    def pom(self, revision):
        path = self.jar.with_suffix('.pom')
        path.write_text('<project xmlns="http://maven.apache.org/POM/4.0.0"><properties>'
                        f'<nebula_Full_Change>{revision}</nebula_Full_Change></properties></project>',
                        encoding='utf-8')
        self.pin(path, '.pom')

    def archive(self, suffix, attrs):
        path = self.jar.with_name(self.jar.stem + suffix)
        with ZipFile(path, 'w') as archive:
            archive.writestr('META-INF/MANIFEST.MF', 'Manifest-Version: 1.0\n' + attrs)
            if suffix == '-sources.jar':
                archive.writestr('META-INF/maven/org.example/module/pom.xml', '<project/>')
        self.pin(path, suffix)

    def test_folded_revision_and_embedded_pom_do_not_establish_a_rebuild(self):
        row = module(self.repository, self.key, self.tables)
        self.assertEqual(row['revision_check'], 'match')
        self.assertEqual(row['source_embedded_pom'], 'present')
        self.assertEqual(row['source_root_build'], 'absent')
        self.assertEqual(row['assessment'], 'insufficient-evidence')
        self.assertEqual(row['built_by'], 'present')
        self.assertNotIn('private', str(row))

    def test_no_revision_is_not_a_match_and_zip_range_excludes_directories(self):
        self.pom('')
        self.archive('-sources.jar', '')
        with ZipFile(self.jar, 'w') as archive:
            archive.writestr(ZipInfo('META-INF/'), b'')
            archive.writestr(ZipInfo('META-INF/MANIFEST.MF', (2020, 1, 1, 0, 0, 0)), 'Manifest-Version: 1.0\n')
            archive.writestr(ZipInfo('notice', (2020, 2, 1, 0, 0, 0)), 'notice')
        self.pin(self.jar, '.jar')
        row = module(self.repository, self.key, self.tables)
        self.assertEqual(row['revision_check'], 'insufficient')
        self.assertEqual(row['zip_first'], '2020-01-01T00:00:00')
        self.assertEqual(row['zip_last'], '2020-02-01T00:00:00')

    def test_distinct_revision_despite_three_matching_file_hashes(self):
        self.pom('b' * 40)
        row = module(self.repository, self.key, self.tables)
        self.assertEqual(row['revision_check'], 'mismatch')
        self.assertEqual(row['assessment'], 'evidence-conflict')

    def test_wrong_digest_and_missing_source_are_not_public_absence(self):
        self.tables['.jar'][self.key]['sha256'] = '0' * 64
        self.jar.with_name(self.jar.stem + '-sources.jar').unlink()
        row = module(self.repository, self.key, self.tables)
        self.assertEqual(row['source_reference'], 'found')
        self.assertEqual(row['source_check'], 'local-missing')
        self.assertEqual(row['jar_check'], 'sha256-mismatch')
        self.assertFalse(row.get('jar_revision'))
        self.assertEqual(row['assessment'], 'input-unverified')
