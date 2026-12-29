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
        self.stderr = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(self.stderr):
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
        self.assertEqual(bom['dependencies'], [{'ref': subject, 'dependsOn': [purl]}])
        self.assertEqual(jar['evidence']['occurrences'], [{'location': path}])
        packages = {p['externalRefs'][0]['referenceLocator']: p for p in doc['packages']}
        self.assertEqual({key: p['checksums'][0]['checksumValue'] for key, p in packages.items()}, expected)
        self.assertEqual(packages[purl]['sourceInfo'], path)
        war_id = packages[subject]['SPDXID']
        self.assertCountEqual([(r['spdxElementId'], r['relationshipType'], r['relatedSpdxElement'])
                               for r in doc['relationships']],
                              [(doc['SPDXID'], 'DESCRIBES', war_id), (war_id, 'CONTAINS', packages[purl]['SPDXID']),
                               (war_id, 'DEPENDS_ON', packages[purl]['SPDXID'])])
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

    def test_rehashed_disagreements_are_diagnosed_not_repaired(self):
        self.cli('--output')
        folder = self.output / 'baseline'
        originals = {path.name: path.read_bytes() for path in folder.iterdir()}
        for change, reason in [('purl', '식별자'), ('checksum', 'SHA-256'), ('path', '내장 경로'),
                               ('duplicate', '식별자'), ('missing', '구성 누락'),
                               ('contains', '포함 관계'), ('depends', '포함 관계'),
                               ('dangling', '포함 관계'), ('repeated', '포함 관계'),
                               ('cdx', 'WAR 의존 관계')]:
            with self.subTest(change=change):
                bom = json.loads(originals[sbom.CDX])
                doc = json.loads(originals[sbom.SPDX])
                receipt = json.loads(originals[sbom.RECEIPT])
                war, jar = doc['packages']
                edge = next(r for r in doc['relationships'] if r['relationshipType'] == 'DEPENDS_ON')
                if change == 'purl':
                    jar['externalRefs'][0]['referenceLocator'] = 'pkg:maven/org.example/lib@1'
                elif change == 'checksum':
                    jar['checksums'][0]['checksumValue'] = war['checksums'][0]['checksumValue']
                elif change == 'path':
                    jar['sourceInfo'] = 'WEB-INF/lib/other.jar'
                elif change == 'duplicate':
                    jar['SPDXID'] = war['SPDXID']
                elif change == 'missing':
                    doc['packages'].remove(jar)
                elif change == 'contains':
                    doc['relationships'] = [r for r in doc['relationships'] if r['relationshipType'] != 'CONTAINS']
                elif change == 'depends':
                    edge['spdxElementId'], edge['relatedSpdxElement'] = jar['SPDXID'], war['SPDXID']
                elif change == 'dangling':
                    edge['relatedSpdxElement'] = 'SPDXRef-Unknown'
                elif change == 'repeated':
                    doc['relationships'].append(edge)
                else:
                    bom['dependencies'][0]['dependsOn'] *= 2
                for name, data in ((sbom.CDX, bom), (sbom.SPDX, doc)):
                    raw = provenance.encode(data)
                    (folder / name).write_bytes(raw)
                    receipt['files'][name] = provenance.fingerprint(raw)
                (folder / sbom.RECEIPT).write_bytes(provenance.encode(receipt))
                self.reject()
                self.assertIn(reason, self.stderr.getvalue())
                self.assertEqual((folder / sbom.SPDX).read_bytes(), raw)

    def test_agreeing_documents_with_wrong_jar_hash_fail_war_replay(self):
        self.cli('--output')
        folder = self.output / 'baseline'
        for name in (sbom.CDX, sbom.SPDX):
            path = folder / name
            data = json.loads(path.read_bytes())
            if name == sbom.CDX:
                data['components'][0]['hashes'][0]['content'] = '0' * 64
            else:
                data['packages'][1]['checksums'][0]['checksumValue'] = '0' * 64
            path.write_bytes(provenance.encode(data))
        self.reject()
        self.assertIn('WAR에서 재계산', self.stderr.getvalue())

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
