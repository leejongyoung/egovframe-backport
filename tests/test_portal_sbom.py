import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from zipfile import ZipFile

from tests.test_portal_dependencies import make_run
from tools import provenance
from verification.transition.portal import sbom


CREATED = '2026-12-29T09:30:00Z'


class PortalSbomTest(unittest.TestCase):
    def setUp(self):
        sbom.ROOT.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=sbom.ROOT)
        self.addCleanup(temp.cleanup)
        self.source = make_run(Path(temp.name))
        self.output = self.source.parent / 'bundle'
        self.war = self.source / 'migrated/portal/target/portal-1.war'

    def cli(self, action, created=CREATED):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return sbom.main(['--run', str(self.source), '--created', created, action, str(self.output)])

    def reject(self, action='--verify', created=CREATED):
        with self.assertRaises(SystemExit) as error:
            self.cli(action, created)
        self.assertEqual(error.exception.code, 1)

    def test_packaged_classifier_not_test_classpath_and_war_contains_jar(self):
        files = sbom.documents(self.source, 'migrated', CREATED)
        bom = json.loads(files[sbom.CDX])
        doc = json.loads(files[sbom.SPDX])
        receipt = json.loads(files[sbom.RECEIPT])
        with ZipFile(self.war) as archive:
            path = 'WEB-INF/lib/a.jar'
            digest = hashlib.sha256(archive.read(path)).hexdigest()
        subject = 'pkg:maven/org.egovframe.backport/portal@1?type=war'
        purl = 'pkg:maven/org.example/lib@1?classifier=linux-x86_64'
        expected = {subject: hashlib.sha256(self.war.read_bytes()).hexdigest(), purl: digest}
        root = bom['metadata']['component']
        self.assertEqual(root['type'], 'application')
        self.assertEqual({item['purl']: item['hashes'][0]['content'] for item in [root, *bom['components']]}, expected)
        jar, = bom['components']
        self.assertEqual(jar['scope'], 'required')
        self.assertEqual(jar['evidence']['occurrences'], [{'location': path}])
        packages = {p['externalRefs'][0]['referenceLocator']: p for p in doc['packages']}
        self.assertEqual({key: p['checksums'][0]['checksumValue'] for key, p in packages.items()}, expected)
        self.assertEqual(packages[purl]['sourceInfo'], path)
        war_id = packages[subject]['SPDXID']
        self.assertCountEqual([(r['spdxElementId'], r['relationshipType'], r['relatedSpdxElement'])
                               for r in doc['relationships']],
                              [(doc['SPDXID'], 'DESCRIBES', war_id), (war_id, 'CONTAINS', packages[purl]['SPDXID'])])
        self.assertEqual(receipt['subject'], {'purl': subject, 'sha256': expected[subject]})
        self.assertEqual(receipt['files'], {k: provenance.fingerprint(files[k]) for k in (sbom.CDX, sbom.SPDX)})
        self.assertIn(receipt['files'][sbom.CDX]['sha256'], doc['comment'])

    def test_replay_requires_same_phase_timestamp_and_war_not_just_jar(self):
        self.assertEqual(self.cli('--output'), 0)
        self.reject('--output')
        self.assertEqual(self.cli('--verify'), 0)
        self.reject(created='2026-12-29T09:30:01Z')
        path = self.output / 'migrated' / sbom.CDX
        original = path.read_bytes()
        path.write_bytes((self.output / 'baseline' / sbom.CDX).read_bytes())
        self.reject()
        path.write_bytes(original)
        with ZipFile(self.war, 'a') as archive:
            archive.writestr('index.html', 'changed')
        self.reject()

    def test_rehashed_spdx_is_not_trusted_or_repaired(self):
        self.cli('--output')
        path = self.output / 'baseline' / sbom.SPDX
        altered = path.read_bytes().replace(b'CONTAINS', b'TEST_DEPENDENCY_OF')
        path.write_bytes(altered)
        manifest = path.with_name(sbom.RECEIPT)
        receipt = json.loads(manifest.read_bytes())
        receipt['files'][sbom.SPDX] = provenance.fingerprint(altered)
        manifest.write_bytes(provenance.encode(receipt))
        self.reject()
        self.assertEqual(path.read_bytes(), altered)

    def test_no_partial_output_on_non_utc_time_or_corrupt_second_war(self):
        self.reject('--output', '2026-12-29T09:30:00+00:00')
        self.war.write_bytes(b'incomplete')
        self.reject('--output')
        self.assertFalse(self.output.exists())

    def test_no_extra_or_redirected_evidence(self):
        self.cli('--output')
        receipt = self.output / 'baseline' / sbom.RECEIPT
        extra = receipt.with_name('copy.json')
        extra.write_bytes(receipt.read_bytes())
        self.reject()
        original = extra.rename(self.output.parent / 'original.json')
        receipt.unlink()
        receipt.symlink_to(original)
        self.reject()
