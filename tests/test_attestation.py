import argparse
import hashlib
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
        args.trusted_root.write_bytes(b'untrusted')
        with self.assertRaisesRegex(ValueError, '신뢰 루트 SHA-256'):
            attestation.verify(args, '0' * 64)
        for result in (b'[]', b'{}', args.bundle.read_bytes()):
            with self.assertRaisesRegex(ValueError, '서명 한 건'):
                attestation.verified_subject(result, '123', '0' * 64)
