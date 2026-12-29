import hashlib
import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from tools import attestation, provenance
from verification.transition.portal import signature, statement
from verification.transition.starters import run as starters


class PortalSignatureTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name).resolve() / 'statement.json'
        self.doc = {
            '_type': attestation.STATEMENT,
            'predicateType': 'urn:egovframe-backport:portal-observation:v1',
            'subject': [{'name': 'migrated/portal/target/portal-1.war', 'digest': {'sha256': '1' * 64}}],
            'predicate': {'phase': 'migrated', 'boot': starters.PHASES['migrated'],
                          'starter_revision': starters.REVISION, 'status': 'UNSIGNED', 'release': 'HOLD'},
        }

    def rejected(self, reason, *flags):
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as caught:
            signature.main(['--statement', str(self.path), *flags])
        self.assertEqual(caught.exception.code, 1)
        self.assertIn('HOLD', stderr.getvalue())
        self.assertIn(reason, stderr.getvalue())

    def test_successful_build_claim_does_not_replace_a_signature(self):
        self.doc['predicate']['passed'] = True
        self.path.write_bytes(provenance.encode(self.doc))
        self.rejected('서명 번들 누락: UNSIGNED')

    def test_observation_cannot_grant_approval_or_change_context(self):
        for change, reason in (({'status': 'SIGNED'}, 'UNSIGNED'), ({'release': 'APPROVED'}, 'UNSIGNED'),
                               ({'starter_revision': '0' * 40}, '스타터 기준'),
                               ({'boot': starters.PHASES['baseline']}, 'Boot'),
                               ({'phase': 'baseline', 'boot': starters.PHASES['baseline']}, 'WAR 경로')):
            with self.subTest(change=change):
                doc = {**self.doc, 'predicate': {**self.doc['predicate'], **change}}
                self.path.write_bytes(provenance.encode(doc))
                self.rejected(reason)

    def test_other_artifact_and_ambiguous_status_are_not_portal_evidence(self):
        self.path.write_bytes(provenance.encode({**self.doc, 'predicateType': attestation.SLSA}))
        self.rejected('관측서 유형')
        raw = provenance.encode(self.doc)
        self.path.write_bytes(raw.replace(b'"status":', b'"status": "SIGNED", "status":'))
        self.rejected('중복 JSON 키')

    def test_bundle_requires_exact_checked_bytes_and_project(self):
        raw = provenance.encode(self.doc)
        self.path.write_bytes(raw)
        flags = ['--bundle', str(self.path), '--statement-sha256', hashlib.sha256(raw).hexdigest()]
        self.rejected('서명 저장소', *flags, '--repo', 'other/egovframe-backport')
        flags.extend(['--repo', 'leejongyoung/egovframe-backport'])
        self.rejected('포털 관측서 v2 또는 v3 필요', *flags)
        self.path.write_bytes(raw + b'\n')
        self.rejected('관측서 SHA-256', *flags)

    def test_legacy_recovery_cannot_replace_frozen_recovery_or_vice_versa(self):
        for kind, supplied, required in ((statement.FREEZE_TYPE, '--persistence', '--freeze-run'),
                                         (statement.PREDICATE_TYPE, '--freeze-run', '--persistence')):
            with self.subTest(kind=kind):
                self.path.write_bytes(provenance.encode({**self.doc, 'predicateType': kind}))
                folder = str(self.path.parent)
                self.rejected(f'{required} 모두 필요', '--phase', 'migrated', '--run', folder,
                              '--starters', folder, '--sbom', folder, supplied, folder)

    def test_pinned_v2_still_requires_independent_material_and_phase(self):
        raw = provenance.encode({**self.doc, 'predicateType': statement.PREDICATE_TYPE})
        self.path.write_bytes(raw)
        flags = ['--bundle', str(self.path), '--statement-sha256', hashlib.sha256(raw).hexdigest(),
                 '--repo', signature.REPOSITORY]
        self.rejected('--persistence 모두 필요', *flags)
        for option in ('--run', '--starters', '--sbom'):
            flags.extend([option, str(self.path.parent)])
        self.rejected('--persistence 모두 필요', *flags, '--phase', 'migrated')
        flags.extend(['--persistence', str(self.path.parent)])
        self.rejected('검토 대상 단계', *flags, '--phase', 'baseline')
        self.rejected('포털 통합 실행 디렉터리', *flags, '--phase', 'migrated')
