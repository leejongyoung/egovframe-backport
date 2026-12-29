import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from shutil import copyfile

from tools import classpath_parity, phase2, provenance, sbom, sbom_history, sbom_pair, spdx


class SbomPairTest(unittest.TestCase):
    def setUp(self):
        scratch = phase2.ROOT / 'build/phase10/31'
        scratch.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / 'private-run'
        self.output = Path(tmp.name) / 'pair'
        self.created = '2026-12-29T06:36:56Z'
        self.runs = classpath_parity.plan()
        self.key = ('org.springframework', 'spring-core')
        pins = {line: sbom.pinned_jars(line)[self.key] for line in phase2.CURRENT}
        for run in self.runs:
            version, digest = pins[run.line]
            data = {':'.join((*self.key, version)): digest, run.servlet_api: 'a' * 64,
                    'org.example:driver:1+build:tests': 'b' * 64, 'org.example:driver:1+build': 'c' * 64}
            path = self.source / run.directory / 'parity.json'
            path.parent.mkdir(parents=True)
            path.write_bytes(provenance.encode(data))

    def cli(self, action, created=None):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return sbom_pair.main(['--parity-input', str(self.source), '--created', created or self.created,
                                   action, str(self.output)])

    def test_raw_jobs_produce_both_pairs_with_classifier_hash_and_scope(self):
        self.assertEqual(self.cli('--output'), 0)
        self.assertEqual(self.cli('--verify'), 0)
        manifest = json.loads((self.output / 'pair.json').read_bytes())
        self.assertEqual(manifest['sbom_snapshot'], sbom_history.identify(self.output))
        self.assertEqual(set(manifest['jobs']), {run.directory for run in self.runs})
        for line, (name, receipt) in sbom_history.FILES.items():
            for filename in (name, receipt, spdx.FILES[line]):
                raw = (self.output / filename).read_bytes()
                self.assertNotIn(b'private-run', raw)
                self.assertEqual(manifest['files'][filename], provenance.fingerprint(raw))
            bom = json.loads((self.output / name).read_bytes())
            packages = json.loads((self.output / spdx.FILES[line]).read_bytes())['packages']
            hashes = {item['purl']: item['hashes'][0]['content'] for item in bom['components']}
            self.assertEqual(hashes['pkg:maven/org.example/driver@1%2Bbuild?classifier=tests'], 'b' * 64)
            self.assertEqual(hashes['pkg:maven/org.example/driver@1%2Bbuild'], 'c' * 64)
            self.assertEqual(hashes, {p['externalRefs'][0]['referenceLocator']: p['checksums'][0]['checksumValue']
                                      for p in packages})
            self.assertTrue(all(c['scope'] == 'excluded' for c in bom['components']))
            self.assertTrue(all('scope: excluded' in p['comment'] for p in packages))

    def test_rehashed_metadata_scope_and_digest_changes_are_rejected_without_repair(self):
        self.cli('--output')
        index = self.output / 'pair.json'
        original = index.read_bytes()
        cdx, _ = sbom_history.FILES['4.3.2']
        other = spdx.FILES['5.1.0-Beta-2']
        for name, key, value in ((cdx, 'scope', 'required'), (other, 'created', '2026-12-29T06:36:57Z'),
                                 (other, 'checksumValue', 'd' * 64)):
            path = self.output / name
            raw = path.read_bytes()
            doc = json.loads(raw)
            if key == 'scope':
                doc['components'][0][key] = value
            elif key == 'created':
                doc['creationInfo'][key] = value
            else:
                doc['packages'][0]['checksums'][0][key] = value
            changed = (json.dumps(doc, ensure_ascii=False, indent=2) + '\n').encode()
            path.write_bytes(changed)
            manifest = json.loads(original)
            manifest['files'][name] = provenance.fingerprint(changed)
            index.write_bytes(provenance.encode(manifest))
            with self.subTest(key=key), self.assertRaises(SystemExit):
                self.cli('--verify')
            self.assertEqual(path.read_bytes(), changed)
            path.write_bytes(raw)
        index.write_bytes(original)
        with self.assertRaises(SystemExit):
            self.cli('--verify', '2026-12-29T06:36:57Z')
        (self.output / other).unlink()
        for action in ('--verify', '--output'):
            with self.assertRaises(SystemExit):
                self.cli(action)
        self.assertFalse((self.output / other).exists())

    def test_disagreement_or_wrong_managed_hash_in_all_beta_jobs_cannot_publish_half_a_pair(self):
        for run in self.runs:
            if run.line == '5.1.0-Beta-2':
                path = self.source / run.directory / 'parity.json'
                jobs = json.loads(path.read_bytes())
                key = next(k for k in jobs if k.startswith('org.springframework:spring-core:'))
                jobs[key] = 'e' * 64
                path.write_bytes(provenance.encode(jobs))
                with self.subTest(last_changed=run.directory), self.assertRaises(SystemExit):
                    self.cli('--output')
                self.assertFalse(self.output.exists())

    def test_stale_source_receipt_and_reformatted_job_do_not_match(self):
        self.cli('--output')
        path = self.source / self.runs[0].directory / 'parity.json'
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaises(SystemExit):
            self.cli('--verify')
        folder = self.source / 'sbom'
        folder.mkdir()
        for names in sbom_history.FILES.values():
            for name in names:
                copyfile(self.output / name, folder / name)
        receipt = folder / sbom_history.FILES['5.1.0-Beta-2'][1]
        receipt.write_bytes(receipt.read_bytes() + b'\n')
        self.output = self.output.with_name('new')
        with self.assertRaises(SystemExit):
            self.cli('--output')
        self.assertFalse(self.output.exists())
