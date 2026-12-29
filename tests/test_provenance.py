import csv
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools import phase2, provenance, sbom


class EvidenceLockTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in (*provenance.LEDGERS, provenance.LOCK):
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            shutil.copyfile(phase2.ROOT / name, path)
        self.lock = self.root / provenance.LOCK

    def test_same_length_change_to_observed_jar_digest(self):
        path = self.root / 'artifacts/checksums.csv'
        with path.open(encoding='utf-8') as stream:
            digest = next(csv.DictReader(stream))['sha256'].encode()
        path.write_bytes(path.read_bytes().replace(digest, b'0' * 64, 1))
        with self.assertRaisesRegex(ValueError, 'checksums.csv'):
            provenance.check(self.root)

    def test_lock_cannot_drop_a_ledger_or_change_root_size(self):
        original = self.lock.read_bytes()
        data = json.loads(original)
        del data['files']['upstream/sources.csv']
        self.lock.write_bytes(provenance.encode(data))
        with self.assertRaisesRegex(ValueError, 'sources.csv'):
            provenance.check(self.root)
        data = json.loads(original)
        data['releases']['v4.3.1-Final']['bytes'] += 1
        self.lock.write_bytes(provenance.encode(data))
        with self.assertRaisesRegex(ValueError, '잠금 명세'):
            provenance.check(self.root)

    def test_matching_file_pin_does_not_excuse_source_binary_conflict(self):
        name = 'upstream/sources.csv'
        path = self.root / name
        with path.open(encoding='utf-8') as stream:
            row = next(r for r in csv.DictReader(stream) if r['status'] == 'found')
        with (self.root / 'artifacts/checksums.csv').open(encoding='utf-8') as stream:
            jar = next(r for r in csv.DictReader(stream) if all(r[k] == row[k] for k in phase2.GAV))
        raw = path.read_bytes().replace(row['sha256'].encode(), jar['sha256'].encode(), 1)
        path.write_bytes(raw)
        data = json.loads(self.lock.read_bytes())
        data['files'][name] = provenance.fingerprint(raw)
        del data['snapshot_sha256']
        data['snapshot_sha256'] = hashlib.sha256(provenance.encode(data)).hexdigest()
        self.lock.write_bytes(provenance.encode(data))
        with self.assertRaisesRegex(ValueError, '해시 충돌'):
            provenance.check(self.root)

    def test_candidate_cannot_overwrite_tracked_lock(self):
        with self.assertRaisesRegex(ValueError, 'build/'):
            provenance.save(self.lock, {})


class ReceiptTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / 'resolved.json'
        with (phase2.ROOT / 'artifacts/checksums.csv').open(encoding='utf-8') as stream:
            self.jar = next(row for row in csv.DictReader(stream)
                            if row['artifact'] == 'spring-core' and row['version'] == '5.3.39-egov.2')
        self.key = tuple(self.jar[k] for k in phase2.GAV)
        self.module = sbom.library(*self.key)
        self.module['hashes'] = sbom.hashes(self.jar['sha256'])
        self.external = sbom.library('junit', 'junit', '4.13.2')
        self.external['hashes'] = sbom.hashes('a' * 64)

    def issue(self, *components, line='4.3.2', kind='verification-resolved'):
        doc = sbom.document(line, kind, 'build', {}, list(components))
        self.source.write_bytes(provenance.encode(doc))
        return provenance.receipt(phase2.ROOT, line, self.source)

    def test_binds_release_and_exact_sbom_including_outside_scope(self):
        issued = self.issue(self.external, self.module)
        self.assertEqual(issued['tag'], 'v4.3.2-Final')
        with (phase2.ROOT / 'artifacts/releases.csv').open(encoding='utf-8') as stream:
            release = next(r for r in csv.DictReader(stream) if r['tag'] == issued['tag'])
        self.assertEqual(issued['runtime_pom']['commit'], release['commit'])
        self.assertEqual(issued['matched'][0]['distribution']['url'], self.jar['url'])
        self.assertEqual(issued['out_of_scope'], [{'purl': self.external['purl'], 'sha256': 'a' * 64}])
        path = self.source.with_name('receipt.json')
        path.write_bytes(provenance.encode(issued))
        self.external['hashes'] = sbom.hashes('b' * 64)
        with self.assertRaisesRegex(ValueError, '영수증 불일치'):
            provenance.verify(path, self.issue(self.external, self.module))

    def test_wrong_line_and_managed_inventory_never_count_as_resolved(self):
        with self.assertRaisesRegex(ValueError, '좌표 불일치'):
            self.issue(self.module, line='5.1.0-Beta-2')
        with self.assertRaisesRegex(ValueError, '검증 빌드 목록'):
            self.issue(self.module, kind='managed')

    def test_wrong_hash_duplicate_and_classifier_fail_closed(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256 불일치'):
            self.issue({**self.module, 'hashes': sbom.hashes('0' * 64)})
        with self.assertRaisesRegex(ValueError, '중복 구성 요소'):
            self.issue(self.module, self.module)
        source = sbom.library(*self.key, classifier='sources')
        source['hashes'] = self.module['hashes']
        with self.assertRaisesRegex(ValueError, '좌표 불일치'):
            self.issue(source)

    def test_unknown_egov_jar_cannot_be_demoted_to_outside_scope(self):
        other = sbom.library('org.example', 'other', '1.0.0-egov.2')
        other['hashes'] = sbom.hashes('b' * 64)
        with self.assertRaisesRegex(ValueError, '좌표 불일치'):
            self.issue(self.module, other)
