import hashlib
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools import pairs


class PairEvidenceTest(unittest.TestCase):
    gav = ('org.example', 'demo', '1.2.3-egov.2')
    tags = {'v5.1.0-Beta-2', 'v5.1.0-Beta'}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        directory = self.root / 'org/example/demo/1.2.3-egov.2'
        directory.mkdir(parents=True)
        self.files = {ext: directory / f'demo-1.2.3-egov.2{ext}' for ext in pairs.phase2.EVIDENCE}
        self.tables = {ext: {self.gav: {'status': 'found'}} for ext in self.files}
        self.pom()
        self.jar('.jar', 'Demo.class', 'Implementation-Version: 1.2.3-egov.2\r\n')
        self.jar('-sources.jar', 'Demo.java', '')

    def pin(self, ext):
        raw = self.files[ext].read_bytes()
        row = self.tables[ext][self.gav]
        row['sha256'] = hashlib.sha256(raw).hexdigest()
        if ext == '.jar':
            row['bytes'] = str(len(raw))
        return row

    def pom(self, artifact='demo', scm=''):
        self.files['.pom'].write_text(
            '<project xmlns="http://maven.apache.org/POM/4.0.0"><parent>'
            '<groupId>org.example</groupId><version>1.2.3-egov.2</version></parent>'
            f'<artifactId>{artifact}</artifactId>{scm}</project>', encoding='utf-8')
        self.pin('.pom')['scm'] = ''

    def jar(self, ext, member, headers):
        with ZipFile(self.files[ext], 'w') as archive:
            archive.writestr(member, b'x')
            if headers is not None:
                archive.writestr('META-INF/MANIFEST.MF', 'Manifest-Version: 1.0\r\n' + headers)
        row = self.pin(ext)
        if ext == '-sources.jar':
            row['license_evidence'] = ''

    def result(self):
        values = pairs.pair(self.root, self.gav, self.tags, self.tables)
        return dict(zip(pairs.HEADER, values, strict=True))

    def test_absent_declarations_are_not_derived_from_release_tags(self):
        row = self.result()
        self.assertEqual(row['status'], 'match')
        self.assertEqual(row['tags'], 'v5.1.0-Beta;v5.1.0-Beta-2')
        self.assertEqual(row['binary_version'], self.gav[2])
        for key in ('source_version', 'scm', 'scm_tag', 'source_revision'):
            self.assertEqual(row[key], 'not-declared')
        self.jar('-sources.jar', 'Demo.java', None)
        self.assertEqual(self.result()['source_version'], 'no-manifest')

    def test_swapped_archives_report_both_hashes_even_without_source_entries(self):
        binary, source = self.files['.jar'], self.files['-sources.jar']
        original = self.result()
        raw = binary.read_bytes()
        binary.write_bytes(source.read_bytes())
        source.write_bytes(raw)
        row = self.result()
        self.assertEqual(row['status'], 'mismatch')
        self.assertEqual(row['binary'], 'sha256-mismatch')
        self.assertEqual(row['source'], 'sha256-mismatch')
        self.assertEqual(row['binary_sha256'], original['source_sha256'])
        self.assertEqual(row['source_sha256'], original['binary_sha256'])
        self.assertEqual(row['binary_version'], '')

    def test_pinned_bytes_do_not_override_gav_or_scm_conflict(self):
        self.pom('other')
        self.assertEqual(self.result()['pom'], 'gav-mismatch')
        self.pom(scm='<scm><connection>scm:git:example</connection><tag>HEAD</tag></scm>')
        self.assertEqual(self.result()['pom'], 'scm-mismatch')
        self.tables['.pom'][self.gav]['scm'] = 'scm:git:example'
        row = self.result()
        self.assertEqual((row['status'], row['scm'], row['scm_tag']), ('match', 'match', 'HEAD'))

    def test_only_main_section_counts_and_continuation_is_unfolded(self):
        self.jar('.jar', 'Demo.class', 'implementation-VERSION: 1.2.3-\r\n egov.2\r\n\r\n'
                 'Name: Demo.class\r\nImplementation-Version: other\r\n')
        self.assertEqual(self.result()['binary_version'], self.gav[2])
        self.jar('-sources.jar', 'Demo.kt', 'Implementation-Version: 1.2.3\n')
        row = self.result()
        self.assertEqual((row['status'], row['source']), ('mismatch', 'version-mismatch'))

    def test_two_different_revision_claims_conflict_independently_of_gav(self):
        self.jar('.jar', 'Demo.class', 'Full-Change: ' + 'a' * 40 + '\n')
        self.jar('-sources.jar', 'Demo.kt', 'Full-Change: ' + 'b' * 40 + '\n')
        row = self.result()
        self.assertEqual(row['status'], 'mismatch')
        self.assertNotEqual(row['binary_revision'], row['source_revision'])

    def test_absent_file_is_distinct_from_unreadable_zip_and_reference_gap(self):
        self.files['.jar'].write_bytes(b'not a ZIP')
        self.pin('.jar')
        row = self.result()
        self.assertEqual((row['status'], row['binary']), ('unknown', 'invalid-jar'))
        self.tables['.pom'][self.gav] = {'status': 'missing'}
        self.assertEqual(self.result()['pom'], 'reference-missing')
        self.files['-sources.jar'].unlink()
        row = self.result()
        self.assertEqual((row['status'], row['source']), ('missing', 'local-missing'))
        self.assertEqual(row['source_version'], '')

    def test_only_role_appropriate_nonempty_entries_count(self):
        self.jar('.jar', 'Demo.java', '')
        self.jar('-sources.jar', 'Demo.class', '')
        row = self.result()
        self.assertEqual((row['status'], row['binary'], row['source']),
                         ('unknown', 'no-class', 'invalid-source'))

    def test_digest_match_does_not_mask_size_or_notice_difference(self):
        self.tables['.jar'][self.gav]['bytes'] = '1'
        self.tables['-sources.jar'][self.gav]['license_evidence'] = 'META-INF/NOTICE'
        row = self.result()
        self.assertEqual((row['status'], row['binary'], row['source']),
                         ('mismatch', 'size-mismatch', 'notice-mismatch'))
