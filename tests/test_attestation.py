import argparse
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools import attestation, provenance


class LocalObservationTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.tree = self.base / 'build/private-build'
        self.module = 'Foundation/example'
        self.jar = self.tree / self.module / 'target/example-1.jar'
        self.jar.parent.mkdir(parents=True)
        root = (f'<project xmlns="http://maven.apache.org/POM/4.0.0"><modules><module>{self.module}</module>'
                '</modules></project>').encode()
        (self.tree / 'pom.xml').write_bytes(root)
        self.reference = provenance.fingerprint(root)
        self.pom = self.tree / self.module / 'pom.xml'
        self.pom.write_bytes(b'<project><groupId>local</groupId><artifactId>example</artifactId>'
                             b'<version>1</version></project>')
        with ZipFile(self.jar, 'w') as jar:
            jar.writestr('META-INF/maven/local/example/pom.xml', self.pom.read_bytes())
            jar.writestr('META-INF/MANIFEST.MF', b'Build-Jdk-Spec: 17\nCreated-By: Maven JAR Plugin 3.5.0\n\n')
        self.path = self.base / 'statement.json'

    def observe(self):
        return attestation.statement(self.tree, self.module, 'local', self.reference)

    def test_same_metadata_different_jar_bytes_break_binding(self):
        report = self.observe()
        self.assertEqual(report['subject'][0]['digest']['sha256'], hashlib.sha256(self.jar.read_bytes()).hexdigest())
        self.assertEqual(report['predicate']['status'], 'UNSIGNED')
        raw = provenance.encode(report)
        self.assertNotIn(b'private-build', raw)
        self.path.write_bytes(raw)
        with ZipFile(self.jar, 'a') as jar:
            jar.comment = b'changed'
        with self.assertRaisesRegex(ValueError, '관측서와 불일치'):
            attestation.check(self.path, provenance.encode(self.observe()))

    def test_claimed_signature_and_duplicate_keys_are_not_accepted(self):
        raw = provenance.encode(self.observe())
        for edited in (raw.replace(b'UNSIGNED', b'SIGNED'), raw.replace(b'{', b'{"predicate":{},', 1)):
            self.path.write_bytes(edited)
            with self.assertRaisesRegex(ValueError, '관측서와 불일치'):
                attestation.check(self.path, raw)

    def test_root_pin_and_embedded_pom_are_independent_checks(self):
        self.pom.write_bytes(self.pom.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, '내장 POM'):
            self.observe()
        (self.tree / 'pom.xml').write_bytes(b'<project/>')
        with self.assertRaisesRegex(ValueError, 'POM SHA-256'):
            self.observe()

    def test_only_declared_modules_and_normal_files(self):
        with self.assertRaisesRegex(ValueError, '모듈 경로'):
            attestation.statement(self.tree, '../outside', 'local', self.reference)
        external = self.base / 'external'
        self.jar.parent.rename(external)
        try:
            self.jar.parent.symlink_to(external, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f'심볼릭 링크 생성 불가: {exc}')
        with self.assertRaisesRegex(ValueError, '재빌드 JAR'):
            self.observe()

    def test_no_write_inside_inputs_or_outside_build(self):
        for path in (self.path, self.tree / 'extra.json'):
            with self.assertRaisesRegex(ValueError, 'build/'):
                attestation.save(self.base, path, self.tree, b'{}')
            self.assertFalse(path.exists())

    def test_prior_observation_cannot_be_replaced_by_new_run(self):
        path = self.base / 'build/prior.json'
        raw = provenance.encode(self.observe())
        attestation.save(self.base, path, self.tree, raw)
        with self.assertRaises(FileExistsError):
            attestation.save(self.base, path, self.tree, b'{}')
        self.assertEqual(path.read_bytes(), raw)

    def test_missing_empty_and_unsigned_bundle_cannot_substitute_for_trust(self):
        args = argparse.Namespace(bundle=self.base / 'bundle.jsonl', trusted_root=self.base / 'root.jsonl',
                                  root_sha256='0' * 64)
        for absent in (True, False):
            if not absent:
                args.bundle.touch()
            with self.assertRaisesRegex(ValueError, '서명 번들'):
                attestation.verify(args, '0' * 64)
        args.bundle.write_bytes(provenance.encode(self.observe()))
        with self.assertRaisesRegex(ValueError, '서명 번들 한 건'):
            attestation.verify(args, '0' * 64)
        for result in (b'[]', b'{}', args.bundle.read_bytes()):
            with self.assertRaisesRegex(ValueError, '서명 한 건'):
                attestation.verified_subject(result, '123', '0' * 64, self.path.name)
        args.bundle.write_bytes(b'{"dsseEnvelope":{}}\n')
        args.trusted_root.write_bytes(b'untrusted')
        with self.assertRaisesRegex(ValueError, '신뢰 루트 SHA-256'):
            attestation.verify(args, '0' * 64)
        args.bundle.write_bytes(args.bundle.read_bytes() * 2)
        with self.assertRaises(json.JSONDecodeError):
            attestation.verify(args, '0' * 64)


def signed_fixture(directory):
    """별도 실행: GitHub CLI 2.108.0의 공개 시험 자료만 검증한다."""
    pins = {
        'custom-issuer-artifact': 'afa27b44d43b02a9fea41d13cedc2e4016cfcf87c5dbf990e593669aa8ce286d',
        'custom-issuer.sigstore.json': 'c4ce45401067b13850e76fabc1b23e018a0187f0529d435af829b83f26bc5fca',
        'trusted_root.json': '455b3fe53e2678889f093d66ebbfda5f12ebb9d682b146c3535fa04e97689787',
    }
    test = unittest.TestCase()
    for name, expected in pins.items():
        path = attestation.regular(directory / name, name)
        test.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)
    artifact, bundle, root = (directory / name for name in pins)
    args = argparse.Namespace(statement=artifact, bundle=bundle, trusted_root=root, root_sha256=pins[root.name],
                              repo='too-legit/attest', repo_id='851894824', run_id='10818226125', attempt='1',
                              commit='283bf967fa3c591925dd25e6a6e8e781542117bf')
    workflow = '.github/workflows/integration.yml'
    policy = ('--repo', args.repo, '--cert-identity', f'https://github.com/{args.repo}/{workflow}@refs/heads/main',
              '--cert-oidc-issuer', 'https://token.actions.githubusercontent.com/hammer-time',
              '--deny-self-hosted-runners', '--source-ref', 'refs/heads/main',
              '--source-digest', args.commit, '--signer-digest', args.commit)
    output = attestation.gh_attestation(artifact, bundle, root, *policy)
    digest = pins[artifact.name]
    result = attestation.verified_subject(output, args.repo_id, digest, 'artifact')
    run = attestation.check_workflow(result, args, workflow)
    test.assertEqual(run, 'https://github.com/too-legit/attest/actions/runs/10818226125/attempts/1')
    with test.assertRaisesRegex(ValueError, '저장소 ID'):
        attestation.verified_subject(output, '1', digest, 'artifact')
    with test.assertRaisesRegex(ValueError, '서명 대상'):
        attestation.verified_subject(output, args.repo_id, digest, 'other')
    with test.assertRaisesRegex(ValueError, '인증서'):
        attestation.check_workflow(result, argparse.Namespace(**{**vars(args), 'attempt': '2'}), workflow)
    result['statement']['predicate']['buildDefinition']['resolvedDependencies'][0]['digest']['gitCommit'] = '0' * 40
    with test.assertRaisesRegex(ValueError, 'SLSA'):
        attestation.check_workflow(result, args, workflow)
    with tempfile.TemporaryDirectory() as temp:
        changed = Path(temp) / 'artifact'
        changed.write_bytes(artifact.read_bytes() + b'\n')
        with test.assertRaisesRegex(ValueError, 'gh attestation verify 실패'):
            attestation.gh_attestation(changed, bundle, root, *policy)
    with test.assertRaisesRegex(ValueError, 'gh attestation verify 실패'):
        attestation.verify(args, digest)
    print('공개 시험 서명 확인 · 변경본 및 비공개 검증 경로 거부 · 실제 관측서는 미서명 · HOLD')


if __name__ == '__main__':
    signed_fixture(Path(sys.argv[1]))
