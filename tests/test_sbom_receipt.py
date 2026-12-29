import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from tools import artifact_trace, classpath_parity, phase2, provenance, sbom, sbom_history, sbom_receipt


class SbomReceiptTests(unittest.TestCase):
    def setUp(self):
        scratch = phase2.ROOT / 'build/phase8/32'
        scratch.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / 'private-run'
        self.output = self.root / 'inventory.json'
        self.folder = self.source / 'sbom'
        self.folder.mkdir(parents=True)
        self.runs = classpath_parity.plan()
        self.line = self.runs[0].line
        self.helper = 'org.example:helper:1.0+build:tests'
        self.jar = self.root / 'helper.jar'
        with ZipFile(self.jar, 'w') as archive:
            archive.writestr(ZipInfo('helper'), 'test')
        _, pins, jars = provenance.check(phase2.ROOT)
        for run in self.runs:
            pin = next(key for key, tags in pins.items()
                       if key[1] == 'spring-core' and phase2.CURRENT[run.line] in tags)
            items = {':'.join(pin): jars[pin]['sha256'], run.servlet_api: 'a' * 64,
                     self.helper: sbom.sha256(self.jar)}
            path = self.source / run.directory / 'parity.json'
            path.parent.mkdir()
            path.write_bytes(provenance.encode(items))
            if run.scope == 'baseline':
                components = [dict(sbom.library(*key.split(':')), hashes=sbom.hashes(digest))
                              for key, digest in items.items()]
                name, receipt = sbom_history.FILES[run.line]
                doc = sbom.document(run.line, 'verification-resolved', 'build', {}, components)
                (self.folder / name).write_bytes(provenance.encode(doc))
                data = provenance.receipt(phase2.ROOT, run.line, self.folder / name)
                (self.folder / receipt).write_bytes(provenance.encode(data))

    def cli(self, *args):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return sbom_receipt.main(['--parity-input', str(self.source), *map(str, args)])

    def test_manifest_binds_raw_files_classifier_and_optional_war_without_paths(self):
        war = self.root / 'private-example.war'
        with ZipFile(war, 'w') as archive:
            archive.writestr(ZipInfo('WEB-INF/lib/renamed.jar'), self.jar.read_bytes())
        args = ['--war', self.line, war]
        self.assertEqual(self.cli(*args, '--output', self.output), 0)
        self.assertEqual(self.cli(*args, '--verify', self.output), 0)
        raw = self.output.read_bytes()
        self.assertNotIn(b'private-', raw)
        data = json.loads(raw)
        self.assertEqual(data['sbom_snapshot'], sbom_history.identify(self.folder))
        entry = data['lines'][self.line]
        name, receipt = sbom_history.FILES[self.line]
        self.assertEqual(entry['build_receipt'], provenance.fingerprint((self.folder / receipt).read_bytes()))
        self.assertEqual(entry['verification_resolved'], provenance.fingerprint((self.folder / name).read_bytes()))
        key = 'pkg:maven/org.example/helper@1.0%2Bbuild?classifier=tests'
        self.assertEqual(entry['jars']['out_of_scope'][key], sbom.sha256(self.jar))
        self.assertEqual(entry['war']['sha256'], sbom.sha256(war))
        trace = artifact_trace.trace(war, self.line, self.folder / name)
        self.assertEqual(entry['war']['trace'], provenance.fingerprint(provenance.encode(trace)))
        with ZipFile(war, 'a') as archive:
            archive.writestr(ZipInfo('index.html'), 'repacked')
        with self.assertRaises(SystemExit):
            self.cli(*args, '--verify', self.output)
        self.assertEqual(raw, self.output.read_bytes())

    def test_changed_outside_jar_in_all_jobs_does_not_match_old_sbom(self):
        self.cli('--output', self.output)
        previous = self.output.read_bytes()
        for run in self.runs:
            if run.line == self.line:
                path = self.source / run.directory / 'parity.json'
                data = json.loads(path.read_bytes())
                data[self.helper] = 'b' * 64
                path.write_bytes(provenance.encode(data))
        with self.assertRaises(SystemExit):
            self.cli('--output', self.output)
        self.assertEqual(previous, self.output.read_bytes())

    def test_local_check_reads_actual_jars_instead_of_trusting_consistent_reports(self):
        for run in self.runs:
            receipt = self.source / run.directory / 'parity.json'
            paths = []
            for gav in json.loads(receipt.read_bytes()):
                group, name, version, *classifier = gav.split(':')
                jar = '-'.join([name, version, *classifier]) + '.jar'
                path = self.root / 'repository' / group.replace('.', '/') / name / version / jar
                if not path.exists():
                    path.parent.mkdir(parents=True)
                    path.write_bytes(self.jar.read_bytes())
                paths.append(str(path))
            receipt.unlink()
            receipt.with_name('test-classpath.txt').write_text(os.pathsep.join(paths), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Maven 시험 JAR과 검증 SBOM'):
            sbom_receipt.manifest(self.source)

    def test_mixed_modes_missing_input_wrong_gradle_hash_and_swapped_receipts_fail(self):
        run = next(run for run in self.runs if run.scope == 'exploratory')
        path = self.source / run.directory / 'parity.json'
        original = path.read_bytes()
        other = path.with_name('test-classpath.txt')
        other.write_text('/private-run/never-read.jar', encoding='utf-8')
        with self.assertRaises(ValueError):
            sbom_receipt.manifest(self.source, parity=True)
        other.unlink()
        with self.assertRaises(ValueError):
            sbom_receipt.manifest(self.source)
        path.unlink()
        with self.assertRaises(ValueError):
            sbom_receipt.manifest(self.source, parity=True)
        path.write_bytes(original.replace(b'a' * 64, b'c' * 64))
        with self.assertRaises(ValueError):
            sbom_receipt.manifest(self.source, parity=True)
        path.write_bytes(original)
        first, second = (self.folder / receipt for _, receipt in sbom_history.FILES.values())
        first.write_bytes(second.read_bytes())
        with self.assertRaisesRegex(ValueError, '영수증 불일치'):
            sbom_receipt.manifest(self.source, parity=True)

    def test_hosted_snapshot_and_manifest_detect_stale_or_reformatted_inputs(self):
        report = self.source / 'verification-reports/snapshot.md'
        report.parent.mkdir()
        point = sbom_history.identify(self.folder)
        text = f'검증 커밋 `{"1" * 40}` · SBOM 시점 `{point}`\n'
        report.write_text(text.replace(point, '0' * 64), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '시점 불일치'):
            sbom_receipt.manifest(self.source, parity=True)
        report.write_text(text, encoding='utf-8')
        self.cli('--output', self.output)
        path = self.source / self.runs[0].directory / 'parity.json'
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaises(SystemExit):
            self.cli('--verify', self.output)

    def test_export_cannot_replace_input_directly_or_through_link(self):
        path = self.folder / sbom_history.FILES[self.line][1]
        original = path.read_bytes()
        self.output.symlink_to(path)
        for target in (path, self.output):
            with self.subTest(target=target), self.assertRaises(SystemExit):
                self.cli('--output', target)
            self.assertEqual(original, path.read_bytes())
