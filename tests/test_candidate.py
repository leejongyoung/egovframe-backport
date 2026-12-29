import csv
import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from tools import (cache, candidate, catalog, classpath_parity, jar_compare, matrix, phase2, platform_results,
                   provenance, rebuild_report, reviews, sbom, upgrade_compatibility, verification_summary)
from verification.maven.run import VERSION


class CandidateTests(unittest.TestCase):
    def setUp(self):
        scratch = catalog.ROOT / 'build/phase15/62'
        scratch.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / 'private-run'
        self.source.mkdir()
        self.output = self.source.parent / 'candidate.md'
        self.runs = classpath_parity.plan()

    def xml(self, run, directory, project, source_set='test'):
        path = self.source / directory
        path.mkdir(exist_ok=True)
        for suite, methods in verification_summary.inventory(project, source_set).items():
            name = matrix.PACKAGE + suite
            root = ET.Element('testsuite', name=name, tests=str(len(methods)), errors='0', failures='0', skipped='0')
            if run.tool == 'Maven':
                props = ET.SubElement(root, 'properties')
                ET.SubElement(props, 'property', name='java.version', value=run.test_jdk)
                ET.SubElement(props, 'property', name='egov.line', value=run.line)
            elif suite == 'FrameworkTest':
                ET.SubElement(root, 'system-out').text = f'EGOV_TEST_RUNTIME {run.line} {run.test_jdk}'
            for method in methods:
                ET.SubElement(root, 'testcase', name=method, classname=name)
            ET.ElementTree(root).write(path / f'TEST-{suite}.xml')

    def complete_run(self):
        folder = self.source / 'sbom'
        folder.mkdir()
        _, pins, jars = provenance.check(catalog.ROOT)
        project = verification_summary.PROJECT
        for run in self.runs:
            self.xml(run, run.directory, project)
            key = next(k for k in pins if k[1] == 'spring-core' and phase2.CURRENT[run.line] in pins[k])
            data = {':'.join(key): jars[key]['sha256'], run.servlet_api: 'a' * 64}
            (self.source / run.directory / 'parity.json').write_text(json.dumps(data), encoding='utf-8')
            if run.scope == 'baseline':
                for module in ('tomcat', 'database', 'sample'):
                    self.xml(run, f'{module}-{run.profile}', project / module,
                             run.profile if module == 'sample' else 'test')
                components = [dict(sbom.library(*gav.split(':')), hashes=sbom.hashes(digest))
                              for gav, digest in data.items()]
                doc = sbom.document(run.line, 'verification-resolved', 'build', {}, components)
                path = folder / f'verification-resolved-{run.line}.cdx.json'
                path.write_bytes(provenance.encode(doc))
                receipt = provenance.receipt(catalog.ROOT, run.line, path)
                (folder / f'receipt-{run.line}.json').write_bytes(provenance.encode(receipt))

    def test_green_verification_cannot_supply_missing_evidence_or_approve_a_patch(self):
        self.complete_run()
        args = ['--input', str(self.source), '--output', str(self.output)]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(candidate.main(args), 0)
            text = self.output.read_text(encoding='utf-8')
            self.output.unlink()
            self.assertEqual(candidate.main([*args, '--strict']), 1)
        self.assertEqual(self.output.read_text(encoding='utf-8'), text)
        self.assertEqual(text.count('기준 Maven ↔ 검증 SBOM: 일치'), 2)
        self.assertIn('4.3.2 · 보류', text)
        self.assertIn('5.1.0-Beta-2 · 보류', text)
        self.assertEqual(text.count('실행환경 재빌드: 미대조'), 2)
        self.assertEqual(text.count('소스 대응·라이선스·재배포: 미대조'), 2)
        self.assertEqual(text.count('이식 패치와 독립 검토 승인 없음'), 2)
        self.assertNotIn('private-run', text)
        self.assertIn('후보 진입: 보류(HOLD)', text)
        self.assertIn('후보 채택·외부 전달·배포는 각각 별도 결정', text)
        self.assertEqual(text.count('공개 전환: 기존 소비자'), 2)
        self.assertEqual(text.count('시험용 SBOM·미서명 관측서는 제외'), 2)
        old, new = text.split('## 5.1.0-Beta-2')
        self.assertIn('validation 조립 입력', old)
        self.assertNotIn('validation 조립 입력', new)
        self.assertIn('게시 시점별 수정 커밋', new)
        self.assertNotIn('스타터', old)
        self.assertIn('미대조(`--starters`)', new)
        self.assertNotIn('포털', old)
        self.assertIn('미대조(`--portal`)', new)
        self.assertIn('영속 DB 전환·복원 미대조(`--persistence`)', new)
        self.assertIn('쓰기 중지 후 복귀 미대조(`--freeze-run`)', new)
        self.assertEqual(text.count('원본 JAR 재현 미대조로 배포 차단'), 2)

    def portal(self):
        return dict(revision=candidate.starter_run.REVISION, starters='run-a', runs=[
            dict(phase=phase, boot=boot, passed=True, war_sha256=digit * 64,
                 counts=dict(tests=2, failures=0, errors=0, skipped=0))
            for phase, boot, digit in [('baseline', '3.5.16', 'a'), ('migrated', '4.1.4', 'b')]])

    def test_migrated_portal_does_not_cover_skipped_baseline_or_missing_starters(self):
        self.complete_run()
        evidence = self.portal()
        baseline = evidence['runs'][0]
        baseline['passed'] = False
        baseline['counts']['skipped'] = 1
        with patch.object(candidate.portal_run, 'verify', return_value=evidence):
            text, complete, verified = candidate.evaluate(self.source, portal=self.source.parent / 'portal')
        self.assertTrue(verified)
        self.assertFalse(complete)
        old, new = text.split('## 5.1.0-Beta-2')
        self.assertNotIn('포털', old)
        self.assertIn('미대조(`--starters`)', new)
        self.assertIn('Boot 3.5.16 기준 업무 시험 미통과', new)
        self.assertIn('| Boot 3.5.16 기준 | 2 | 0 / 0 / 1 |', new)
        self.assertIn('| Boot 4.1.4 이행 후 | 2 | 0 / 0 / 0 |', new)
        self.assertNotIn('이행 후 업무 시험 미통과', new)

    def test_portal_requires_matching_pair_revision_and_starter_run(self):
        evidence = self.portal()
        baseline, migrated = evidence['runs']
        for changed, starters in [
            (dict(runs=[baseline]), None),
            (dict(runs=[migrated, migrated]), None),
            (dict(runs=[baseline, dict(migrated, boot=baseline['boot'])]), None),
            (dict(revision='wrong'), None),
            ({}, candidate.starter_run.BASE / 'run-b'),
        ]:
            with self.subTest(changed=changed, starters=starters), \
                    patch.object(candidate.portal_run, 'verify', return_value=evidence | changed), \
                    self.assertRaises(ValueError):
                candidate.portal_evidence(self.source, starters, evidence['revision'])

    def test_portal_summary_alone_cannot_replace_report(self):
        folder = self.source.parent / 'portal'
        folder.mkdir()
        (folder / 'results.json').write_text(json.dumps(self.portal()), encoding='utf-8')
        self.output.write_bytes(b'previous')
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            candidate.main(['--input', str(self.source), '--portal', str(folder), '--output', str(self.output)])
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.output.read_bytes(), b'previous')

    def test_persistence_is_scoped_to_beta_and_cannot_replace_other_evidence(self):
        self.complete_run()
        portal = self.source.parent / 'run-portal'
        evidence = self.portal()
        hashes = {row['phase']: row['war_sha256'] for row in evidence['runs']}
        engines = [dict(engine=name, version='1', passed=True, restored=True, stages=['before', 'switch', 'restore'])
                   for name in ('postgres', 'mysql', 'mariadb')]
        args = ['--input', str(self.source), '--portal', str(portal), '--persistence', str(self.source.parent / 'db'),
                '--output', str(self.output), '--strict']
        for count in (2, 3):
            proof = dict(run=portal.name, war_sha256=hashes, engines=engines[:count], complete=count == 3, release='HOLD')
            with self.subTest(count=count), patch.object(candidate.portal_run, 'verify', return_value=evidence), \
                    patch.object(candidate.persistent_run, 'verify', return_value=proof), redirect_stdout(io.StringIO()):
                self.assertEqual(candidate.main(args), 1)
                old, new = self.output.read_text(encoding='utf-8').split('## 5.1.0-Beta-2')
                self.assertNotIn('영속 DB', old)
                self.assertIn(f'영속 DB 전환·복원 통과: {count}/3', new)
                if count == 2:
                    self.assertIn('영속 DB 전환·복원 미대조 — MariaDB', new)
                else:
                    self.assertNotIn('영속 DB 전환·복원 미대조', new)
                self.assertIn('미대조(`--starters`)', new)
                self.assertIn('원본 JAR 재현 미대조로 배포 차단', new)
                self.assertIn('이식 패치와 독립 검토 승인 없음', new)
                self.output.unlink()

    def test_persistence_requires_same_portal_and_does_not_overwrite_evidence(self):
        portal = self.source.parent / 'run-portal'
        db = self.source.parent / 'db'
        db.mkdir()
        self.output.write_bytes(b'previous')
        args = ['--input', str(self.source), '--persistence', str(db)]
        for extra, target in (([], self.output), (['--portal', str(portal)], db / 'report.md')):
            with self.subTest(extra=extra), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                candidate.main([*args, *extra, '--output', str(target)])
            self.assertEqual(error.exception.code, 2)
        self.assertFalse((db / 'report.md').exists())
        with patch.object(candidate.portal_run, 'verify', return_value=self.portal()), \
                patch.object(candidate.persistent_run, 'verify', return_value=dict(run=portal.name, war_sha256={})), \
                redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            candidate.main([*args, '--portal', str(portal), '--output', str(self.output)])
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.output.read_bytes(), b'previous')

    def test_freeze_reports_only_observed_trials_and_never_replaces_other_gates(self):
        self.complete_run()
        portal = self.source.parent / 'run-portal'
        evidence = self.portal()
        hashes = {row['phase']: row['war_sha256'] for row in evidence['runs']}
        trials = [dict(jdk=jdk, engine=engine, cut=cut, recovery_ns=123456789, window_ns=987654321,
                       lost=0, duplicates=0, sha256='c' * 64)
                  for jdk, engine, cut in candidate.freeze.MATRIX]
        args = ['--input', str(self.source), '--portal', str(portal), '--freeze-run', str(self.source.parent / 'freeze'),
                '--output', str(self.output), '--strict']
        for count in (1, 12):
            proof = dict(run=portal.name, war_sha256=hashes, trials=trials[:count], complete=count == 12, release='HOLD')
            with self.subTest(count=count), patch.object(candidate.portal_run, 'verify', return_value=evidence), \
                    patch.object(candidate.freeze, 'verify', return_value=proof), redirect_stdout(io.StringIO()):
                self.assertEqual(candidate.main(args), 1)
                old, new = self.output.read_text(encoding='utf-8').split('## 5.1.0-Beta-2 · 보류')
                self.assertIn('4.3.2 · 보류', old)
                self.assertNotIn('쓰기 중지', old)
                self.assertIn(f'조합 대조: {count}/12', new)
                self.assertIn('| 21 | PostgreSQL | backup | 123456789 | 987654321 | 0 | 0 |', new)
                self.assertIn('영속 DB 전환·복원 미대조', new)
                self.assertIn('원본 JAR 재현 미대조로 배포 차단', new)
                if count == 1:
                    self.assertIn('쓰기 중지 후 복귀 부분 대조', new)
                    self.assertIn('JDK 25 0/6', new)
                    self.assertIn('MariaDB 0/4', new)
                    self.assertIn('조회 전용 전환 후 0/6', new)
                    self.assertNotIn('| switch |', new)
                else:
                    self.assertNotIn('쓰기 중지 후 복귀 부분 대조', new)
                    self.assertIn('JDK 25 6/6', new)
                    self.assertIn('MariaDB 4/4', new)
                    self.assertIn('조회 전용 전환 후 6/6', new)
                self.output.unlink()

    def test_freeze_rejects_mixed_portal_hashes_and_output_inside_input(self):
        portal = self.source.parent / 'run-portal'
        folder = self.source.parent / 'freeze'
        folder.mkdir()
        args = ['--input', str(self.source), '--freeze-run', str(folder)]
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            candidate.main([*args, '--output', str(self.output)])
        self.assertEqual(error.exception.code, 2)
        evidence = self.portal()
        hashes = {row['phase']: row['war_sha256'] for row in evidence['runs']}
        with patch.object(candidate.portal_run, 'verify', return_value=evidence):
            for run, wars in [('other', hashes), (portal.name, hashes | {'baseline': hashes['migrated']})]:
                with self.subTest(run=run), patch.object(candidate.freeze, 'verify',
                                                          return_value=dict(run=run, war_sha256=wars)), \
                        self.assertRaisesRegex(ValueError, 'WAR 해시 불일치'):
                    candidate.report(self.source, portal=portal, freeze_run=folder)
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                candidate.main([*args, '--portal', str(portal), '--output', str(folder / 'candidate.md')])
            self.assertEqual(error.exception.code, 2)
            self.assertFalse((folder / 'candidate.md').exists())

    def test_starter_migration_cannot_replace_partial_or_failed_steps(self):
        self.complete_run()
        evidence = {'revision': candidate.starter_run.REVISION, 'runs': []}
        for module in candidate.starter_run.SOURCES:
            for phase, boot in candidate.starter_run.PHASES.items():
                compile_only = phase == 'unchanged'
                code = int(compile_only and module == 'access')
                skipped = int(phase == 'baseline' and module == 'logging')
                counts = dict(tests=0 if compile_only else 2, failures=0, errors=0, skipped=skipped)
                evidence['runs'].append(dict(module=module, phase=phase, boot=boot, exit=code, counts=counts,
                                             passed=not (code or skipped), jar_sha256=None if compile_only else 'a' * 64))
        with patch.object(candidate.starter_run, 'verify', return_value=evidence), \
                patch.object(candidate.portal_run, 'verify', return_value=self.portal()):
            text, complete, verified = candidate.evaluate(self.source, starters=candidate.starter_run.BASE / 'run-a',
                                                          portal=self.source.parent / 'portal')
        self.assertFalse(complete)
        self.assertTrue(verified)
        old, new = text.split('## 5.1.0-Beta-2')
        self.assertNotIn('스타터', old)
        self.assertNotIn('미대조(`--portal`)', new)
        self.assertIn('### Beta-2 포털 · 업무 시험', new)
        self.assertIn('Boot 3.5.16 기준 패키징·시험 미통과 — logging', new)
        self.assertIn('Boot 4.1.4 무수정 컴파일 미통과 — access', new)
        self.assertNotIn('이행 후 패키징·시험 미통과', new)
        size = len(candidate.starter_run.SOURCES)
        self.assertIn(f'| Boot 4.1.4 이행 후 패키징·시험 | {size}/{size} | 없음 | {2 * size} | 0 / 0 / 0 |', new)
        self.assertIn('이식 패치와 독립 검토 승인 없음', new)

    def test_starter_summary_alone_cannot_replace_evidence_or_overwrite_report(self):
        folder = self.source.parent / 'starters'
        folder.mkdir()
        (folder / 'results.json').write_text('{"runs": []}', encoding='utf-8')
        self.output.write_bytes(b'previous')
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            candidate.main(['--input', str(self.source), '--starters', str(folder), '--output', str(self.output)])
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.output.read_bytes(), b'previous')

    def test_incomplete_or_duplicated_line_cannot_establish_readiness(self):
        self.complete_run()
        data = candidate.assess(self.source)
        self.assertTrue(data.verified)
        data.lines[1] = data.lines[0]
        self.assertFalse(data.verified)
        data.lines.clear()
        self.assertFalse(data.complete)

    def test_transition_requires_all_targets_once_and_protects_existing_report(self):
        args = ['--input', str(self.source), '--transition', str(self.source.parent / 'trial'),
                '--output', str(self.output)]
        trial = self.source.parent / 'trial'
        trial.mkdir()
        self.output.write_bytes(b'previous')
        targets = [{'boot': boot} for boot in upgrade_compatibility.TARGETS]
        for rows in (targets[:-1], [targets[0]] * len(targets)):
            (trial / 'results.json').write_text(json.dumps(rows), encoding='utf-8')
            with self.subTest(rows=rows), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                candidate.main(args)
            self.assertEqual(error.exception.code, 2)
            self.assertEqual(self.output.read_bytes(), b'previous')

    def test_adapted_pass_does_not_cover_compile_failure_or_stale_xml(self):
        boot = upgrade_compatibility.TARGETS[0]
        folder = self.source / boot
        reports = folder / 'target/surefire-reports'
        reports.mkdir(parents=True)
        expected = verification_summary.inventory(verification_summary.PROJECT)
        run = matrix.Run(boot, 'public', '17', '17', '6.1.0', 'baseline')
        self.xml(run, reports, verification_summary.PROJECT)
        versions = {'egov.framework': '7.0.0'}
        (folder / 'pom.xml').write_text(f'''<project xmlns="http://maven.apache.org/POM/4.0.0">
          <properties><egov.line>{boot}</egov.line><maven.compiler.release>17</maven.compiler.release>
          <egov.framework>7.0.0</egov.framework></properties>
          <dependencyManagement><dependencies><dependency><groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId><version>{boot}</version><type>pom</type>
            <scope>import</scope></dependency></dependencies></dependencyManagement></project>''', encoding='utf-8')
        for path in reports.glob('TEST-*.xml'):
            tree = ET.parse(path)
            ET.SubElement(tree.find('properties'), 'property', name='egov.framework', value='7.0.0')
            tree.write(path)
        size = sum(map(len, expected.values()))
        banner = (f'Apache Maven {VERSION} (test)\nJava version: 17.0.1, vendor: test\n'
                  '[INFO] --- clean:3:clean (default-clean) @ verification ---\n'
                  '[INFO] --- compiler:3:testCompile (default-testCompile) @ verification ---\n')
        (folder / 'unchanged.log').write_text(banner + '[ERROR] COMPILATION ERROR\n[INFO] BUILD FAILURE\n')
        (folder / 'adapted.log').write_text(banner + f'[INFO] Tests run: {size}, Failures: 0, Errors: 0, '
                                            'Skipped: 0\n[INFO] BUILD SUCCESS\n')
        row = dict(versions=versions, unchanged=1, adapted=0, counts=dict(tests=size, failures=0, errors=0, skipped=0),
                   same_methods=True, adapted_passed=True)
        trial = candidate.transition_trial(folder, row, versions, expected)
        self.assertFalse(trial.unchanged)
        self.assertTrue(trial.adapted)
        with self.assertRaisesRegex(ValueError, '빌드 기록'):
            candidate.transition_trial(folder, dict(row, unchanged=0), versions, expected)
        with self.assertRaisesRegex(ValueError, '재집계'):
            candidate.transition_trial(folder, dict(row, same_methods=False), versions, expected)
        xml = next(reports.glob('TEST-*.xml'))
        tree = ET.parse(xml)
        tree.find('testcase').set('name', 'differentMethod')
        tree.write(xml)
        with self.assertRaisesRegex(ValueError, '재집계'):
            candidate.transition_trial(folder, row, versions, expected)
        xml.unlink()
        with self.assertRaisesRegex(ValueError, '재집계'):
            candidate.transition_trial(folder, row, versions, expected)

    def test_platform_failure_is_scoped_to_its_line_and_not_the_local_run(self):
        self.complete_run()
        snapshot = json.loads(platform_results.SNAPSHOT.read_bytes())
        evidence = snapshot['evidence']
        evidence['inputs_sha256'] = platform_results.inputs_digest()
        tests = len(platform_results.methods())
        for artifact in evidence['artifacts'].values():
            cell = artifact['receipt']
            cell.update(tests=tests, inventory=True, clean=True, maven='success', failures=0, errors=0,
                        skipped=int(cell['os'] == 'windows' and cell['profile'] == 'line43'))
        snapshot['sha256'] = provenance.fingerprint(provenance.encode(evidence))['sha256']
        path = self.source.parent / 'os.json'
        path.write_bytes(provenance.encode(snapshot))
        with patch.object(platform_results, 'SNAPSHOT', path):
            text, complete, verified = candidate.evaluate(self.source)
            self.assertFalse(complete)
            self.assertTrue(verified)
            old, new = text.split('## 5.1.0-Beta-2')
            self.assertIn('windows 공통 시험 미통과', old)
            self.assertIn('교차 OS 공통 시험: 통과', new)
            path.unlink()
            missing, _ = candidate.report(self.source)
            self.assertEqual(missing.count('교차 OS 공통 시험: 보류'), 2)

    def test_missing_cache_files_hold_both_lines_and_reviews_need_the_cache(self):
        self.complete_run()
        repository = self.source.parent / 'empty-cache'
        repository.mkdir()
        text, complete = candidate.report(self.source, repository=repository)
        self.assertFalse(complete)
        self.assertEqual(text.count('캐시 일치 0/'), 2)
        self.assertEqual(text.count('세 항목 모두 충족 0/'), 2)
        with self.assertRaisesRegex(ValueError, '--repository'):
            candidate.report(self.source, reviews_file=self.source / 'reviews.csv')

    def test_reviewed_row_cannot_outlive_its_independent_history(self):
        root = self.source.parent
        for folder in ('advisories', 'history', 'artifacts', 'compatibility', 'upstream'):
            (root / folder).symlink_to(catalog.ROOT / folder, target_is_directory=True)
        directory = root / 'reviews'
        directory.mkdir()
        for product in (*reviews.PRODUCTS.values(), 'boot'):
            name = f'{product}.csv'
            (directory / name).symlink_to(catalog.ROOT / 'reviews' / name)
        (root / reviews.HISTORY).write_text(','.join(reviews.EVENT_FIELDS) + '\n', encoding='utf-8')
        _, current, _ = catalog.load(root)
        notes = reviews.load_reviews(current, root)
        key = next(iter(notes))
        with (directory / 'decisions.csv').open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(reviews.DECISION_FIELDS)
            writer.writerow((*key, 'reviewed', '검토', notes[key]['advisory']))
        digest = reviews.revisions(current, notes, reviews.load_decisions(notes, root), root)[key]
        with patch.object(catalog, 'ROOT', root):
            with self.assertRaisesRegex(ValueError, '검토 이력 누락'):
                candidate.report(self.source)
            reviews.record(root, key, 'reviewed', digest, 'owner', '12', '검토')
            reviews.record(root, key, 'approved', digest, 'peer', '12', '확인')
            text, _ = candidate.report(self.source)
            self.assertIn('핵심 공개 권고 독립 승인: 1/', text)
            reviews.record(root, key, 'retracted', digest, 'peer', '12', '철회')
            with self.assertRaisesRegex(ValueError, '철회됨'):
                candidate.report(self.source)

    def test_missing_target_and_class_only_match_do_not_establish_jar_reproducibility(self):
        for name in ('official', 'rebuilt'):
            with ZipFile(self.source / name, 'w') as jar:
                jar.writestr('A.class', b'unchanged')
                jar.writestr('config.xml', name)
        pair = jar_compare.compare(self.source / 'official', self.source / 'rebuilt')
        gav = ('org.egovframe.rte', 'mvc', '4.3.2')
        pin = cache.Pin(gav, '.jar', pair['official']['sha256'], pair['official']['bytes'])
        release = {'commit': 'c' * 40, 'sha256': 'd' * 64}
        root = rebuild_report.Row('.', 'org.egovframe.rte:root:4.3.2', 'pom', release['sha256'])
        module = rebuild_report.Row('mvc', ':'.join(gav), 'jar', 'f' * 64,
                                    dict(status='verified', url=phase2.MAVEN + pin.relative.as_posix(),
                                         sha256=pin.sha256, bytes=pin.size))
        record = {'tag': phase2.CURRENT['4.3.2'], 'reference_commit': release['commit'],
                  'root_pom_sha256': release['sha256'], 'modules': [vars(root), vars(module)],
                  'summary': rebuild_report.summary([root, module])}
        pins = {module.gav: pin}
        totals, blocked = candidate.rebuild_summary(record, release, pins)
        self.assertEqual((totals['compared'], blocked), (0, {module.gav: 'target 누락'}))
        module.target = dict(path='target/' + pin.relative.name, sha256=pair['rebuilt']['sha256'],
                             bytes=pair['rebuilt']['bytes'])
        module.binary = pair
        record['summary'] = rebuild_report.summary([root, module])
        totals, blocked = candidate.rebuild_summary(record, release, pins)
        self.assertEqual((totals['bytecode_match'], totals['identical']), (1, 0))
        self.assertEqual(blocked, {module.gav: '전체 SHA-256 불일치'})
        with patch.object(candidate, 'rebuilds', return_value={record['tag']: (totals, blocked)}), \
                redirect_stdout(io.StringIO()) as output:
            code = candidate.main(['--input', str(self.source), '--output', str(self.output), '--strict'])
        self.assertEqual(code, 1)
        self.assertIn('4.3.2 · 원본 JAR 배포 차단 1/1', output.getvalue())
        old, new = self.output.read_text(encoding='utf-8').split('## 5.1.0-Beta-2')
        self.assertIn(f'| `{module.gav}` | 전체 SHA-256 불일치 |', old)
        self.assertIn('실행환경: 원본 JAR 배포 차단 1/1', old)
        self.assertNotIn(module.gav, new)
        with self.assertRaisesRegex(ValueError, '범위 불일치'):
            candidate.rebuild_summary(record, release, {**pins, 'org.egovframe.rte:extra:4.3.2': pin})
        with self.assertRaisesRegex(ValueError, '커밋'):
            candidate.rebuild_summary(record, dict(release, commit='e' * 40), pins)
        record['summary']['identical'] = 1
        with self.assertRaisesRegex(ValueError, '요약'):
            candidate.rebuild_summary(record, release, pins)
        pair['identical'] = True
        with self.assertRaisesRegex(ValueError, '결과 불일치'):
            candidate.rebuild_summary(record, release, pins)
        module.target.update(sha256=pin.sha256, bytes=pin.size)
        module.binary = None
        module.official['status'] = 'cache-missing'
        record['summary'] = rebuild_report.summary([root, module])
        _, blocked = candidate.rebuild_summary(record, release, pins)
        self.assertEqual(blocked, {module.gav: '센터 JAR 미대조'})
        module.official['status'] = 'verified'
        with self.assertRaisesRegex(ValueError, '결과 불일치'):
            candidate.rebuild_summary(record, release, pins)
        (self.source / 'rebuilt').write_bytes((self.source / 'official').read_bytes())
        module.binary = jar_compare.compare(self.source / 'official', self.source / 'rebuilt')
        record['summary'] = rebuild_report.summary([root, module])
        totals, blocked = candidate.rebuild_summary(record, release, pins)
        self.assertEqual((totals['identical'], blocked), (1, {}))

    def test_identical_dependency_change_in_both_tools_does_not_match_an_old_sbom(self):
        self.complete_run()
        for run in self.runs:
            if run.line == '4.3.2':
                path = self.source / run.directory / 'parity.json'
                data = json.loads(path.read_text())
                data[run.servlet_api] = 'b' * 64
                path.write_text(json.dumps(data), encoding='utf-8')
        text, complete, verified = candidate.evaluate(self.source)
        self.assertFalse(complete)
        self.assertFalse(verified)
        self.assertIn('Maven·Gradle 시험 JAR: 일치', text)
        old, new = text.split('## 5.1.0-Beta-2')
        self.assertIn('기준 Maven ↔ 검증 SBOM: 불일치', old)
        self.assertIn('기준 Maven ↔ 검증 SBOM: 일치', new)

    def test_stale_summary_cannot_mask_missing_tomcat_xml_or_gradle_receipt(self):
        self.complete_run()
        (self.source / 'summary.md').write_text('private stale success', encoding='utf-8')
        next((self.source / 'tomcat-line43').glob('TEST-*.xml')).unlink()
        run = next(run for run in self.runs if run.scope == 'exploratory' and run.line == '5.1.0-Beta-2')
        (self.source / run.directory / 'parity.json').unlink()
        text, complete = candidate.report(self.source)
        self.assertFalse(complete)
        self.assertIn('XML 누락', text)
        self.assertIn(f'`{run.directory}`: 입력 누락', text)
        self.assertNotIn('private', text)
        self.assertNotIn('기준 Maven ↔ 검증 SBOM: 일치', text)

    def test_same_advisory_may_be_reviewed_deferred_or_pending_per_line(self):
        _, current, _ = catalog.load()
        row = next(r for r in catalog.select(current, 'core', '4.3.2') if r['decision_51'] == catalog.CANDIDATE)
        decisions = {(row['cve'], '4.3.2'): {'state': 'reviewed'}}
        product = row['project']
        self.assertEqual(candidate.review_counts([row], decisions, '4.3.2')[product], {'reviewed': 1})
        self.assertEqual(candidate.review_counts([row], decisions, '5.1.0-Beta-2')[product], {'pending': 1})
        decisions[row['cve'], '5.1.0-Beta-2'] = {'state': 'deferred'}
        self.assertEqual(candidate.review_counts([row], decisions, '5.1.0-Beta-2')[product], {'deferred': 1})

    def test_output_cannot_replace_input_or_follow_an_alias(self):
        original = self.source / 'summary.md'
        original.write_text('original', encoding='utf-8')
        self.output.symlink_to(original)
        for target in (original, self.output, self.source.parent / 'wrong.csv'):
            with self.subTest(target=target), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                candidate.main(['--input', str(self.source), '--output', str(target)])
            self.assertEqual(error.exception.code, 2)
            self.assertEqual(original.read_text(encoding='utf-8'), 'original')
