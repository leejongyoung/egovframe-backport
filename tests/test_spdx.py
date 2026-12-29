import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools import phase2, provenance, sbom, sbom_history, spdx


class SpdxTest(unittest.TestCase):
    def setUp(self):
        scratch = phase2.ROOT / 'build/phase9/18'
        scratch.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.history = root / 'private-history'
        self.output = root / 'spdx'
        self.created = '2026-12-29T05:23:15Z'
        self.source = root / 'private-run'
        self.source.mkdir()
        for line, (name, receipt) in sbom_history.FILES.items():
            key = ('org.springframework', 'spring-core')
            version, digest = sbom.pinned_jars(line)[key]
            components = [dict(sbom.library(*key, version), hashes=sbom.hashes(digest))]
            for classifier, char in [('tests', 'a'), (None, 'b')]:
                item = sbom.library('org.example', 'driver', '1.0+build', classifier)
                components.append(dict(item, hashes=sbom.hashes(char * 64)))
            doc = sbom.document(line, 'verification-resolved', 'build', {}, components)
            (self.source / name).write_bytes(provenance.encode(doc))
            data = provenance.receipt(phase2.ROOT, line, self.source / name)
            (self.source / receipt).write_bytes(provenance.encode(data))
        self.point = sbom_history.snapshot(self.source, self.history)

    def cli(self, mode, directory, created=None):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return spdx.main(['--history', str(self.history), '--snapshot', self.point,
                              '--created', created or self.created, mode, str(directory)])

    def test_distinct_classifiers_and_hashes_are_described_without_inventing_dependencies(self):
        self.assertEqual(self.cli('--output', self.output), 0)
        self.assertEqual(self.cli('--verify', self.output), 0)
        namespaces = set()
        for line, (name, receipt) in sbom_history.FILES.items():
            raw = (self.output / spdx.FILES[line]).read_bytes()
            self.assertNotIn(b'private-', raw)
            doc = json.loads(raw)
            namespaces.add(doc['documentNamespace'])
            self.assertIn(self.point, doc['comment'])
            for filename in (name, receipt):
                self.assertIn(sbom.sha256(self.source / filename), doc['comment'])
            packages = doc['packages']
            ids = {p['SPDXID'] for p in packages}
            self.assertEqual(len(ids), 3)
            self.assertCountEqual(doc['relationships'], [
                {'spdxElementId': 'SPDXRef-DOCUMENT', 'relationshipType': 'DESCRIBES', 'relatedSpdxElement': pid}
                for pid in ids])
            expected = json.loads((self.source / name).read_bytes())['components']
            self.assertCountEqual([(p['externalRefs'][0]['referenceLocator'], p['name'], p['versionInfo'],
                                    p['checksums']) for p in packages],
                                  [(c['purl'], c['name'], c['version'], [{'algorithm': 'SHA256',
                                    'checksumValue': c['hashes'][0]['content']}]) for c in expected])
            for package in packages:
                self.assertFalse(package['filesAnalyzed'])
                for key in ('licenseDeclared', 'licenseConcluded', 'copyrightText'):
                    self.assertEqual(package[key], 'NOASSERTION')
        self.assertEqual(len(namespaces), 2)

    def test_swapped_checksums_or_dangling_relationship_fail_without_repair(self):
        self.cli('--output', self.output)
        path = self.output / spdx.FILES['4.3.2']
        raw = path.read_bytes()
        for change in ('hashes', 'relationship'):
            doc = json.loads(raw)
            if change == 'hashes':
                a, b = doc['packages'][:2]
                a['checksums'], b['checksums'] = b['checksums'], a['checksums']
            else:
                doc['relationships'][0]['relatedSpdxElement'] = 'SPDXRef-Unknown'
            modified = provenance.encode(doc)
            path.write_bytes(modified)
            with self.subTest(change=change), self.assertRaises(SystemExit):
                self.cli('--verify', self.output)
            with self.assertRaises(SystemExit):
                self.cli('--output', self.output)
            self.assertEqual(path.read_bytes(), modified)
        path.unlink()
        with self.assertRaises(SystemExit):
            self.cli('--verify', self.output)

    def test_readdressing_changed_beta_does_not_bypass_the_receipt_or_publish_a_partial_pair(self):
        folder = self.history / self.point
        path = folder / sbom_history.FILES['5.1.0-Beta-2'][0]
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, '시점 ID'):
            spdx.documents(self.history, self.point, self.created)
        self.point = sbom_history.identify(folder)
        folder.rename(self.history / self.point)
        with self.assertRaises(SystemExit):
            self.cli('--output', self.output)
        self.assertFalse(self.output.exists())

    def test_creation_time_is_explicit_and_history_is_read_only(self):
        for created in ('2026-12-29T14:23:15+09:00', '2026-12-29T05:23:15.123456Z', '2026-02-29T00:00:00Z'):
            with self.subTest(created=created), self.assertRaises(ValueError):
                spdx.documents(self.history, self.point, created)
        directory = self.history / self.point / 'spdx'
        with self.assertRaises(SystemExit):
            self.cli('--output', directory)
        self.assertFalse(directory.exists())
        self.cli('--output', self.output)
        with self.assertRaises(SystemExit):
            self.cli('--verify', self.output, '2026-12-29T05:23:16Z')
