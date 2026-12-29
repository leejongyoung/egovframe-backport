import hashlib
import io
import json
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from tools import matrix, platform_results as platform, verification_summary


class PlatformResultsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / '한글 경로'
        self.inputs = self.root / 'surefire-reports'
        self.inputs.mkdir(parents=True)
        self.results = self.root / 'results'
        self.plan = platform.baselines()
        self.expected = platform.methods()

    def write_suites(self, system='linux', profile='line43'):
        version, vendor = ('1.8.0_504', 'Temurin') if profile == 'line43' else ('17.0.20.1', 'Eclipse Adoptium')
        name, arch = {'linux': ('Linux', 'aarch64'), 'windows': ('Windows Server 2025', 'amd64'),
                      'macos': ('Mac OS X', 'x86_64')}[system]
        props = {'java.version': version, 'java.vendor': vendor, 'egov.line': self.plan[profile]['line'],
                 'os.name': name, 'os.arch': arch, 'user.home': 'privatePath'}
        for suite, methods in verification_summary.inventory(verification_summary.PROJECT).items():
            name = matrix.PACKAGE + suite
            root = ET.Element('testsuite', name=name, tests=str(len(methods)), errors='0', failures='0', skipped='0')
            properties = ET.SubElement(root, 'properties')
            for key, value in props.items():
                ET.SubElement(properties, 'property', name=key, value=value)
            for method in methods:
                ET.SubElement(root, 'testcase', name=method, classname=name)
            ET.SubElement(root, 'system-out').text = 'privateOutput'
            ET.ElementTree(root).write(self.inputs / f'TEST-{suite}.xml')

    def collect(self, system='linux', profile='line43', maven='success'):
        return platform.main(['collect', '--os', system, '--profile', profile, '--maven', maven,
                              '--input', str(self.inputs), '--output', str(self.results)])

    def report(self):
        return platform.report(self.results, self.plan, len(self.expected))

    def test_both_baselines_on_all_three_systems_publish_only_projected_values(self):
        for system in ('linux', 'windows', 'macos'):
            for profile in ('line43', 'line51'):
                self.write_suites(system, profile)
                self.assertEqual(self.collect(system, profile), 0)
        text, ok = self.report()
        self.assertTrue(ok, text)
        self.assertIn('통과 6/6', text)
        self.assertIn('macos / x86_64 | 1.8.0_504', text)
        self.assertIn('macos / x86_64 | 17.0.20.1', text)
        self.assertIn('windows / amd64 | 1.8.0_504', text)
        self.assertIn('linux / aarch64 | 17.0.20.1', text)
        for path in self.results.iterdir():
            self.assertNotRegex(path.read_text(), 'private|testcase|FrameworkTest')

    def test_missing_cells_cannot_inherit_linux_results_or_replace_existing_evidence(self):
        self.write_suites()
        self.assertEqual(self.collect(), 0)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(self.collect(maven='failure'), 1)
        self.assertEqual(self.collect('windows'), 1)
        output = self.root / 'report.md'
        self.assertEqual(platform.main(['report', '--input', str(self.results), '--output', str(output)]), 1)
        text = output.read_text(encoding='utf-8')
        self.assertIn('통과 1/6', text)
        self.assertEqual(text.count('자료 누락'), 4)
        self.assertIn('OS·아키텍처 확인 필요', text)

    def test_skips_reduce_the_executed_count_and_fail_even_with_green_maven(self):
        self.write_suites()
        path = self.inputs / 'TEST-JdbcTest.xml'
        tree = ET.parse(path)
        tree.getroot().set('skipped', '1')
        ET.SubElement(tree.find('testcase'), 'skipped').text = 'privateReason'
        tree.write(path)
        self.assertEqual(self.collect(), 1)
        text, _ = self.report()
        total = len(self.expected)
        self.assertIn(f'| {total} | {total - 1} | 0 | 0 | 1 |', text)
        self.assertNotIn('private', (self.results / 'linux-line43.json').read_text())

    def test_same_count_with_replaced_method_and_wrong_profile_are_not_coverage(self):
        self.write_suites()
        path = self.inputs / 'TEST-MvcTest.xml'
        tree = ET.parse(path)
        tree.find('testcase').set('name', 'privateMethod')
        tree.write(path)
        self.assertEqual(self.collect(), 1)
        self.write_suites()
        self.assertEqual(self.collect(profile='line51'), 1)
        text, _ = self.report()
        self.assertIn('소스 목록 불일치', text)
        self.assertIn('Temurin·JDK 불일치', text)
        self.assertNotIn('private', text)

    def test_mixed_vendor_and_malformed_suite_cannot_be_hidden_by_good_cases(self):
        self.write_suites()
        path = self.inputs / 'TEST-SecurityTest.xml'
        tree = ET.parse(path)
        tree.find("properties/property[@name='java.vendor']").set('value', 'privateVendor')
        tree.write(path)
        self.assertEqual(self.collect(), 1)
        self.write_suites('windows')
        (self.inputs / 'TEST-extra.xml').write_text('<testsuite')
        self.assertEqual(self.collect('windows'), 1)
        text, _ = self.report()
        self.assertIn('Temurin·JDK 불일치', text)
        self.assertIn('XML 집계', text)
        self.assertNotIn('private', text)

    def test_hosted_report_rejects_other_runs_attempts_revisions_and_local_receipts(self):
        env = {'GITHUB_REPOSITORY': platform.weekly_health.REPO, 'GITHUB_RUN_ID': '11',
               'GITHUB_RUN_ATTEMPT': '2', 'GITHUB_SHA': 'a' * 40}
        with patch.dict(os.environ, env):
            for system in platform.SYSTEMS:
                for profile in self.plan:
                    self.write_suites(system, profile)
                    self.assertEqual(platform.main(['collect', '--actions', '--os', system, '--profile', profile,
                                                    '--maven', 'success', '--input', str(self.inputs),
                                                    '--output', str(self.results)]), 0)
            output = self.root / 'summary.md'
            args = ['report', '--actions', '--input', str(self.results), '--output', str(output)]
            self.assertEqual(platform.main(args), 0)
            for key, value in [('GITHUB_RUN_ID', '12'), ('GITHUB_RUN_ATTEMPT', '3'), ('GITHUB_SHA', 'b' * 40)]:
                with patch.dict(os.environ, {key: value}):
                    self.assertEqual(platform.main(args), 1)
                    self.assertIn('통과 0/6', output.read_text(encoding='utf-8'))
            (self.results / 'windows-line43.json').unlink()
            self.write_suites('windows')
            self.assertEqual(self.collect('windows'), 0)
            self.assertEqual(platform.main(args), 1)
            self.assertIn('통과 5/6', output.read_text(encoding='utf-8'))

    def archive(self, filename, data):
        buffer = io.BytesIO()
        with ZipFile(buffer, 'w') as archive:
            archive.writestr(filename, json.dumps(data))
        raw = buffer.getvalue()
        return raw, {'digest': 'sha256:' + hashlib.sha256(raw).hexdigest(), 'size_in_bytes': len(raw)}

    def test_archive_requires_the_exact_download_digest_and_single_expected_member(self):
        raw, item = self.archive('linux-line43.json', {})
        with self.assertRaisesRegex(ValueError, '해시'):
            platform.unpack(raw, dict(item, digest='sha256:' + '0' * 64), 'linux-line43.json')
        with self.assertRaisesRegex(ValueError, '구성'):
            platform.unpack(raw, item, 'windows-line43.json')

    def evidence(self):
        run = platform.identity(123, 1, 'a' * 40)
        artifacts = {}
        for system in platform.SYSTEMS:
            for profile, baseline in self.plan.items():
                self.write_suites(system, profile)
                receipt = platform.collect(self.inputs, system, baseline, 'success', self.expected)
                receipt['run'] = run.copy()
                name = f'{system}-{profile}.json'
                raw, item = self.archive(name, receipt)
                artifacts[f'platform-1-{system}-{profile}'] = platform.unpack(raw, dict(item, id=len(artifacts) + 1), name)
        return {'scope': platform.SCOPE, 'run': run, 'inputs_sha256': platform.inputs_digest(),
                'artifacts': artifacts}

    def store(self, evidence):
        digest = hashlib.sha256(platform.provenance.encode(evidence)).hexdigest()
        path = self.root / 'snapshot.json'
        path.write_text(json.dumps({'evidence': evidence, 'sha256': digest}))
        return path

    def test_missing_macos_cannot_change_the_scope_and_historical_check_is_explicit(self):
        evidence = self.evidence()
        for profile in self.plan:
            del evidence['artifacts'][f'platform-1-macos-{profile}']
        path = self.store(evidence)
        args = ['check', '--input', str(path)]
        with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(platform.main(args), 1)
            self.assertEqual(platform.main([*args, '--historical']), 1)
            del evidence['scope']
            evidence['inputs_sha256'] = platform.inputs_digest(historical=True)
            for item in evidence['artifacts'].values():
                del item['receipt']['run'], item['receipt']['scope']
            self.store(evidence)
            self.assertEqual(platform.main(args), 1)
            with patch.object(platform, 'SNAPSHOT', path):
                self.assertTrue(platform.platform_hold('line51'))
            self.assertEqual(platform.main([*args, '--historical']), 0)
            self.assertIn('현행 근거 아님', output.getvalue())
            self.assertIn('통과 4/4', output.getvalue())
            path.write_text(path.read_text().replace('amd64', 'x86_64'))
            self.assertEqual(platform.main([*args, '--historical']), 1)

    def test_current_evidence_expires_when_runner_or_collector_changes_but_old_hash_keeps_its_scope(self):
        project = self.root / 'verification'
        project.mkdir()
        workflow = self.root / '.github' / 'workflows' / 'platform.yml'
        collector = self.root / 'tools' / 'platform_results.py'
        for path in (workflow, collector, project / 'pom.xml', project / 'jdks.csv', project / 'src' / 'Test.java'):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'original\r\n')
        with patch.object(platform, 'PROJECT', project):
            old = platform.inputs_digest(historical=True)
            evidence = self.evidence()
            with patch.object(platform, 'SNAPSHOT', self.store(evidence)):
                for path in (workflow, collector):
                    path.write_bytes(b'changed\n')
                    self.assertTrue(platform.platform_hold('line43'))
                    self.assertEqual(platform.inputs_digest(historical=True), old)
                    path.write_bytes(b'original\n')
                    self.assertIsNone(platform.platform_hold('line43'))
                (project / 'src' / 'Test.java').write_bytes(b'changed\n')
                self.assertNotEqual(platform.inputs_digest(historical=True), old)
                self.assertTrue(platform.platform_hold('line51'))

    def test_untagged_or_wrong_scope_receipts_cannot_pass_even_if_all_six_are_present(self):
        evidence = self.evidence()
        with patch.object(platform, 'SNAPSHOT', self.root / 'snapshot.json'):
            mac = evidence['artifacts']['platform-1-macos-line51']['receipt']
            with patch.dict(mac, scope='v1-linux-windows'):
                self.store(evidence)
                self.assertTrue(platform.platform_hold('line51'))
            for item in evidence['artifacts'].values():
                del item['receipt']['run']
            self.store(evidence)
            self.assertTrue(platform.platform_hold('line43'))

    def test_offline_holds_cover_content_drift_mixed_groups_and_per_line_failures(self):
        evidence = self.evidence()
        artifacts = evidence['artifacts']
        path = self.root / 'snapshot.json'

        with patch.object(platform, 'SNAPSHOT', path):
            self.assertTrue(platform.platform_hold('line43'))
            self.store(evidence)
            self.assertIsNone(platform.platform_hold('line43'))
            self.assertIsNone(platform.platform_hold('line51'))
            path.write_text(path.read_text().replace('amd64', 'x86_64'))
            self.assertTrue(platform.platform_hold('line43'))
            cell = artifacts['platform-1-macos-line43']
            cell['receipt']['skipped'] = 1
            self.store(evidence)
            self.assertIn('건너뜀', platform.platform_hold('line43'))
            self.assertIsNone(platform.platform_hold('line51'))
            cell['receipt']['skipped'] = 0
            with patch.dict(cell['receipt']['run'], run_id=124):
                self.store(evidence)
                self.assertTrue(platform.platform_hold('line43'))
            with patch.dict(evidence['run'], run_attempt=2):
                self.store(evidence)
                self.assertTrue(platform.platform_hold('line43'))
            with patch.dict(cell, id=artifacts['platform-1-linux-line43']['id']):
                self.store(evidence)
                self.assertTrue(platform.platform_hold('line43'))
            with patch.dict(evidence, inputs_sha256='0' * 64):
                self.store(evidence)
                self.assertTrue(platform.platform_hold('line43'))

    def test_no_xml_is_not_execution_and_green_xml_does_not_override_build_failure(self):
        self.assertEqual(self.collect(maven='skipped'), 1)
        self.write_suites('windows')
        self.assertEqual(self.collect('windows', maven='failure'), 1)
        text, _ = self.report()
        self.assertIn('시험 기록 1개', text)
        self.assertIn('통과 0/6', text)
        self.assertIn('Maven failure', text)
        self.assertIn('Maven skipped', text)

    def test_renamed_and_corrupt_summaries_are_rejected_without_interpolation(self):
        self.write_suites()
        self.assertEqual(self.collect(), 0)
        path = self.results / 'linux-line43.json'
        data = json.loads(path.read_text())
        path.rename(self.results / 'windows-line43.json')
        path.write_text(json.dumps(dict(data, jdk='8\n# privateHeading')))
        (self.results / 'linux-line51.json').write_text('{')
        text, _ = self.report()
        self.assertEqual(text.count('자료 오류'), 3)
        self.assertNotIn('private', text)
