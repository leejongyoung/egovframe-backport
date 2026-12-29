import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from tools import classpath_parity, phase2, provenance, sbom, sbom_compare, sbom_history, sbom_pair, spdx


class SbomCompareTest(unittest.TestCase):
    def setUp(self):
        scratch = phase2.ROOT / 'build/phase15/59'
        scratch.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = self.root / 'comparison.json'
        self.runs = classpath_parity.plan()
        self.pins = {line: sbom.pinned_jars(line)['org.springframework', 'spring-core'] for line in phase2.CURRENT}

    def record(self, label, extra, created='2026-12-29T06:36:56Z'):
        source, pair = self.root / f'private-{label}', self.root / f'pair-{label}'
        for run in self.runs:
            version, digest = self.pins[run.line]
            data = {f'org.springframework:spring-core:{version}': digest, run.servlet_api: 'a' * 64}
            if run.line == '4.3.2':
                data.update(extra)
            path = source / run.directory / 'parity.json'
            path.parent.mkdir(parents=True)
            path.write_bytes(provenance.encode(data))
        sbom_pair.generate(source, pair, created, parity=True)
        return ['--record', label, 'parity', str(source), str(pair), created]

    def compare(self, *args):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return sbom_compare.main([*args, '--output', str(self.output)])

    def test_same_snapshot_different_spdx_creation_and_pair_hash_are_not_component_changes(self):
        first = self.record('a', {})
        second = self.record('b', {}, '2026-12-29T06:36:57Z')
        self.assertEqual(self.compare(*first, *second, '--strict'), 0)
        raw = self.output.read_bytes()
        self.assertNotIn(b'private-', raw)
        left, right = json.loads(raw)['records']
        self.assertEqual(left['sbom_snapshot'], right['sbom_snapshot'])
        self.assertNotEqual(left['pair'], right['pair'])
        for line in phase2.CURRENT:
            previous, current = left['lines'][line], right['lines'][line]
            self.assertNotEqual(previous['spdx'], current['spdx'])
            self.assertEqual(previous['receipt'], current['receipt'])
            self.assertEqual((current['matched'], current['out_of_scope']), (1, 1))

    def test_war_bytes_link_only_to_observed_packages_and_not_to_filenames(self):
        raw = io.BytesIO()
        with ZipFile(raw, 'w') as jar:
            jar.writestr(ZipInfo('resource'), b'test')
        payload = raw.getvalue()
        war = self.root / 'private-sample.war'
        line = '4.3.2'
        version, digest = self.pins[line]
        with ZipFile(war, 'w') as archive:
            archive.writestr('WEB-INF/lib/renamed.jar', payload)
            archive.writestr(f'WEB-INF/lib/spring-core-{version}.jar', payload)
        first = self.record('a', {'org.example:driver:1': provenance.fingerprint(payload)['sha256']})
        second = self.record('b', {})
        self.assertEqual(self.compare(*first, *second, '--war', line, str(war)), 0)
        report = json.loads(self.output.read_bytes())
        before, after = [record['lines'] for record in report['records']]
        self.assertIsNone(before['5.1.0-Beta-2']['war_comparison'])
        core = before[line]['packages']['org.springframework:spring-core']
        self.assertEqual((core['scope'], core['ledger']), ('excluded', 'matched'))
        self.assertEqual(report['locked_jars']['lines'][line][core['purl']]['sha256'], digest)
        self.assertEqual(before[line]['packages']['org.example:driver']['ledger'], 'out_of_scope')
        comparison = before[line]['war_comparison']
        self.assertEqual(comparison['summary']['verification_only'], 2)
        for library in comparison['libraries']:
            self.assertEqual(library['verification_resolved'], ['pkg:maven/org.example/driver@1'])
            self.assertEqual(library['managed'], [])
        self.assertEqual(comparison['summary']['filename_conflicts'], 1)
        self.assertEqual(after[line]['war_comparison']['summary']['neither'], 2)
        self.assertEqual(report['decision'], 'HOLD')

    def test_describes_must_cover_each_package_once_from_document(self):
        record = self.record('a', {})
        doc = json.loads((Path(record[4]) / spdx.FILES['5.1.0-Beta-2']).read_bytes())
        first, second = doc['relationships']
        for edges in ([first], [first, first], [first, dict(second, relatedSpdxElement='SPDXRef-other')],
                      [first, dict(second, spdxElementId=first['relatedSpdxElement'])],
                      [first, dict(second, relationshipType='DEPENDS_ON')]):
            with self.subTest(edges=edges), self.assertRaises(ValueError):
                sbom_compare._packages(dict(doc, relationships=edges))

    def test_version_classifier_and_conflicts_after_absence_or_version_return(self):
        base = {'org.example:driver:1+build': 'b' * 64, 'org.example:driver:1+build:tests': 'c' * 64}
        first = self.record('a', base)
        second = self.record('b', {'org.example:driver:2': 'd' * 64, 'org.example:extra:1': 'e' * 64})
        third = self.record('c', {key: 'f' * 64 for key in base})
        self.assertEqual(self.compare(*first, *second), 0)
        self.assertEqual(self.compare(*first, *second, '--strict'), 1)
        self.assertEqual(self.compare(*first, *second, *third), 1)
        one, two = json.loads(self.output.read_bytes())['transitions']
        for step in (one, two):
            self.assertFalse(any(step['lines']['5.1.0-Beta-2'].values()))
        delta = one['lines']['4.3.2']
        self.assertEqual(set(delta['added']), {'org.example:extra'})
        self.assertEqual(set(delta['removed']), {'org.example:driver:tests'})
        change = delta['version_changes']['org.example:driver']
        self.assertEqual((change['before']['version'], change['after']['version']), ('1+build', '2'))
        self.assertEqual(delta['digest_conflicts'], {})
        purl = 'pkg:maven/org.example/driver@1%2Bbuild'
        self.assertEqual(two['lines']['4.3.2']['digest_conflicts'], {
            purl: {'last_seen': 'a', 'before': 'b' * 64, 'after': 'f' * 64},
            purl + '?classifier=tests': {'last_seen': 'a', 'before': 'c' * 64, 'after': 'f' * 64},
        })

    def test_rehashed_documents_and_replaced_input_are_not_accepted_as_original_receipts(self):
        first = self.record('a', {})
        second = self.record('b', {'org.example:other:1': 'e' * 64})
        pair = Path(second[4])
        index = pair / 'pair.json'
        original = index.read_bytes()
        line = '5.1.0-Beta-2'
        for name in (*sbom_history.FILES[line], spdx.FILES[line]):
            path = pair / name
            raw = path.read_bytes()
            altered = raw.replace(b'a' * 64, b'b' * 64)
            path.write_bytes(altered)
            manifest = json.loads(original)
            manifest['files'][name] = provenance.fingerprint(altered)
            index.write_bytes(provenance.encode(manifest))
            with self.subTest(name=name), self.assertRaises(SystemExit) as caught:
                self.compare(*first, *second)
            self.assertEqual(caught.exception.code, 2)
            self.assertFalse(self.output.exists())
            path.write_bytes(raw)
            index.write_bytes(original)
        job = Path(second[3]) / self.runs[0].directory / 'parity.json'
        job.write_bytes(job.read_bytes() + b'\n')
        with self.assertRaises(SystemExit):
            self.compare(*first, *second)
        self.assertFalse(self.output.exists())

    def test_duplicate_run_or_output_inside_input_is_rejected(self):
        first = self.record('a', {})
        second = self.record('b', {})
        with self.assertRaises(SystemExit):
            self.compare(*first, '--record', 'b', *first[2:])
        self.output = Path(first[4]) / 'pair.json'
        original = self.output.read_bytes()
        with self.assertRaises(SystemExit):
            self.compare(*first, *second)
        self.assertEqual(self.output.read_bytes(), original)
