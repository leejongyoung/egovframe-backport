import csv
import hashlib
import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import attribution, phase2, rights, rights_gate as gate


class RightsGateTest(unittest.TestCase):
    def setUp(self):
        scratch = gate.OUTPUT.parent / '28'
        scratch.mkdir(parents=True, exist_ok=True)
        self.root = Path(self.enterContext(TemporaryDirectory(dir=scratch)))
        self.today = date(2026, 12, 29)
        self.gav = ('example.org', 'module', '1.0.0-egov.1')
        pom = ('1' * 64, 'direct', 'Apache 2.0', rights.APACHE, '', '')
        entries = [('license', 'present', 'LICENSE', 'a' * 64, 'Apache-2.0', 1, ';'.join(attribution.APACHE)),
                   ('notice', 'present', 'NOTICE', 'b' * 64, '', 1, '')]
        archives = [('binary', '2' * 64, entries), ('sources', '3' * 64, entries)]
        values = attribution.attribution(self.gav, pom, archives)
        self.evidence = dict(zip(attribution.HEADER, values, strict=True))
        self.pair = dict(zip(phase2.GAV, self.gav, strict=True), status='match', tags='v4.3.2-Final',
                         pom_sha256=pom[0], binary_sha256='2' * 64, source_sha256='3' * 64)
        self.records = {}
        scope = self.assess()
        for check in gate.CHECKS:
            record = {k: scope[k] for k in gate.SCOPE}
            record.update(check=check, scope='pom+binary+sources', requester='author', reviewer='reviewer',
                          decision='approved', reviewed_on='2026-12-28', expires_on='2026-12-29')
            self.attach(record, self.document(record))
            self.records[(*self.gav, check)] = record
        self.release = self.records[(*self.gav, 'redistribution')]

    def document(self, record):
        fields = {k: v for k, v in record.items() if k != 'evidence_sha256'}
        findings = {k: {'sha256': record[f'{k}_sha256'], 'basis': f'test {k} {record["check"]}'}
                    for k in ('pom', 'binary', 'sources')}
        return dict(fields, kind='rights-review', findings=findings)

    def attach(self, record, document):
        body = json.dumps(document).encode()
        digest = hashlib.sha256(body).hexdigest()
        (self.root / digest).write_bytes(body)
        record['evidence_sha256'] = digest

    def test_supplier_reply_or_different_approval_is_not_a_review(self):
        for key, value in [('kind', 'supplier-reply'), ('decision', 'revoked'), ('version', '1.0.0-egov.2'),
                           ('scope', 'binary'), ('check', 'licensing'), ('reviewer', 'someone-else'),
                           ('assessment_sha256', 'f' * 64)]:
            with self.subTest(key=key):
                document = self.document(self.release)
                document[key] = value
                self.attach(self.release, document)
                self.assertEqual(self.assess()['blockers'], 'redistribution:evidence-scope-mismatch')

    def test_file_findings_are_not_interchangeable(self):
        for form in ('pom', 'binary', 'sources'):
            for bad in (None, {'sha256': 'f' * 64, 'basis': 'other file'},
                        {'sha256': self.release[f'{form}_sha256'], 'basis': '  '}):
                with self.subTest(form=form, bad=bad):
                    document = self.document(self.release)
                    if bad is None:
                        del document['findings'][form]
                    else:
                        document['findings'][form] = bad
                    self.attach(self.release, document)
                    self.assertEqual(self.assess()['blockers'], 'redistribution:evidence-scope-mismatch')

    def assess(self):
        return gate.assess(self.pair, self.evidence, self.records.copy(), self.root, self.today)

    def test_review_does_not_extend_to_missing_check(self):
        self.assertEqual(self.assess()['status'], 'approved')
        for key in tuple(self.records):
            record = self.records.pop(key)
            self.assertEqual(self.assess()['blockers'], f'{key[-1]}:absent')
            self.records[key] = record

    def test_each_artifact_hash_and_full_version_must_match(self):
        for key in gate.HASHES + ('version',):
            with self.subTest(key=key):
                original = self.release[key]
                self.release[key] = '1.0.0-egov.2' if key == 'version' else 'f' * 64
                self.assertEqual(self.assess()['blockers'], 'redistribution:stale')
                self.release[key] = original

    def test_new_notice_finding_invalidates_all_prior_reviews(self):
        self.evidence['evidence_gaps'] = 'binary-notice:check-jpa-2.7-M2'
        row = self.assess()
        self.assertEqual([row[k] for k in gate.CHECKS], ['stale'] * 3)

    def test_narrowed_or_revoked_permission_is_not_reused(self):
        for scope in ('binary', 'pom+sources', '*', ''):
            self.release['scope'] = scope
            self.assertEqual(self.assess()['blockers'], 'redistribution:scope-mismatch')
        self.release.update(scope=gate.FULL_SCOPE, decision='revoked')
        self.assertEqual(self.assess()['blockers'], 'redistribution:not-approved')

    def test_self_review_future_and_expired_decisions_are_held(self):
        for key, value in [('reviewer', 'AUTHOR'), ('requester', ''), ('reviewed_on', '2026-12-30'),
                           ('expires_on', '2026-12-28'), ('expires_on', '2026-02-29')]:
            with self.subTest(key=key):
                original = self.release[key]
                self.release[key] = value
                self.assertEqual(self.assess()['status'], 'hold')
                self.release[key] = original

    def test_review_reference_is_not_proof_of_contents(self):
        path = self.root / self.release['evidence_sha256']
        path.write_bytes(b'different package')
        self.assertEqual(self.assess()['blockers'], 'redistribution:evidence-mismatch')
        path.unlink()
        self.assertEqual(self.assess()['blockers'], 'redistribution:evidence-missing')

    def test_manual_reviews_cannot_override_inconsistent_pair(self):
        self.pair.update(status='mismatch', source_sha256='f' * 64)
        for record in self.records.values():
            record['assessment_sha256'] = self.assess()['assessment_sha256']
            self.attach(record, self.document(record))
        self.assertEqual(self.assess()['blockers'], 'pair:mismatch;unverified-hash')

    def test_duplicate_decisions_do_not_resolve_by_file_order(self):
        path = self.root / 'reviews.csv'
        with path.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, gate.REVIEWS)
            writer.writeheader()
            writer.writerows([self.release, dict(self.release, decision='revoked')])
        with self.assertRaisesRegex(ValueError, '중복'):
            gate.read_reviews(path)

    def test_missing_files_and_absent_reviews_keep_full_ledger_on_hold(self):
        cache = self.root / 'cache'
        cache.mkdir()
        output = self.root / 'gate.csv'
        total, held = gate.export(cache, output)
        tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
        pins = phase2.coordinates(phase2.ROOT / 'artifacts/coordinates.csv', tags)
        expected = {gav for gav in pins if not gav[1].endswith('-bom')}
        self.assertEqual((total, held), (len(expected), len(expected)))
        for row in phase2.rows(output, gate.HEADER):
            expected.remove(tuple(row[k] for k in phase2.GAV))
            self.assertIn('unverified-hash', row['blockers'])
            self.assertIn('license-unresolved', row['blockers'])
            self.assertEqual([row[k] for k in gate.CHECKS], ['absent'] * 3)
        self.assertFalse(expected)
