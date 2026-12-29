import hashlib
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from zipfile import ZipFile

from tools import cache, jar_compare, phase2, rebuild_report, repeat_build


GROUP = 'org.egovframe.rte'


def jar(path, files):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, 'w') as archive:
        for name, payload in files.items():
            archive.writestr(name, payload)
    return path


class RebuildReportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.artifacts = self.root / 'artifacts'
        self.artifacts.mkdir()
        self.repo = self.root / 'center'
        self.line43 = self.root / 'source43'
        self.line51 = self.root / 'source51'
        self.pins = []
        self.digests = {}
        self.markdown = self.root / 'build/report.md'
        self.data = self.root / 'build/report.json'
        self.reactor(self.line43, '4.3.2', 'v4.3.2-Final', ['Presentation/mvc'])
        self.reactor(self.line51, '5.1.0', 'v5.1.0-Beta-2', ['Boot/starter'])
        self.mvc = self.line43 / 'Presentation/mvc'
        self.starter = self.line51 / 'Boot/starter'
        self.project(self.mvc, '<parent><groupId>org.egovframe.rte</groupId><artifactId>root</artifactId>'
                     '<version>4.3.2</version></parent><artifactId>mvc</artifactId>')
        self.project(self.starter, '<groupId>org.egovframe.boot</groupId><artifactId>boot-starter</artifactId>'
                     '<version>5.1.0</version>')

    def project(self, directory, body):
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'pom.xml').write_text(f'<project xmlns="{phase2.NS[""]}">{body}</project>', encoding='utf-8')

    def reactor(self, directory, version, tag, modules):
        declarations = ''.join(f'<module>{m}</module>' for m in modules)
        self.project(directory, f'<groupId>{GROUP}</groupId><artifactId>root</artifactId><version>{version}</version>'
                     f'<packaging>pom</packaging><modules>{declarations}</modules>')
        self.digests[tag] = hashlib.sha256((directory / 'pom.xml').read_bytes()).hexdigest()

    def pin(self, files, gav=(GROUP, 'mvc', '4.3.2'), suffix='.jar', metadata_only=False):
        relative = cache.Pin(gav, suffix, '').relative
        path = jar(self.repo / relative, files)
        self.pins.append({'url': phase2.MAVEN + relative.as_posix(), 'bytes': path.stat().st_size,
                          'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'metadata_only': metadata_only})
        return path

    def ledgers(self):
        (self.artifacts / 'build-inputs.json').write_text(json.dumps({'runtime_comparisons': self.pins}),
                                                          encoding='utf-8')
        rows = ['tag,commit,sha256']
        for n, tag in enumerate(('v4.3.1-Final', 'v4.3.2-Final', 'v5.1.0-Beta', 'v5.1.0-Beta-2')):
            rows.append(f'{tag},{str(n) * 40},{self.digests.get(tag, "0" * 64)}')
        (self.artifacts / 'releases.csv').write_text('\n'.join(rows), encoding='utf-8')

    def render(self):
        self.ledgers()
        return rebuild_report.report(self.line43, self.line51, self.repo, self.root)

    def export(self):
        self.ledgers()
        rebuild_report.main(['--line43', str(self.line43), '--line51', str(self.line51),
                             '--repository', str(self.repo), '--output', str(self.markdown),
                             '--json-output', str(self.data)], root=self.root)
        return json.loads(self.data.read_text(encoding='utf-8'))['lines']

    def linux_pair(self, *, second=True):
        work = self.root / 'pair'
        name = 'boot-starter'
        gav = ('org.egovframe.boot', name, '5.1.0')
        files = {'A.class': b'a', f'META-INF/maven/{gav[0]}/{name}/pom.xml': (self.starter / 'pom.xml').read_bytes()}
        official = self.pin(files, gav)
        self.ledgers()
        release = {'tag': 'v5.1.0-Beta-2', 'sha256': self.digests['v5.1.0-Beta-2'], 'commit': '3' * 40}
        for arm in ('a', 'b'):
            run = work / arm
            shutil.copytree(self.line51, run / 'source')
            (run / 'build.log').write_text(arm, encoding='ascii')
            target = run / 'source/Boot/starter/target' / official.name
            if arm == 'a':
                target.parent.mkdir()
                shutil.copyfile(official, target)
            elif second:
                jar(target, {**files, 'A.class': b'different'})
        receipt = {'target': 'line51',
                   'comparison': repeat_build.compare('line51', work / 'a/source', work / 'b/source', root=self.root)}
        (work / 'pair.json').write_text(json.dumps(receipt), encoding='utf-8')
        return 'line51', work, release, self.repo, {':'.join(gav): cache.runtime_pins(self.root)[0]}, self.root

    def projection(self, *, second=True):
        _, work, release, repo, pins, _ = self.linux_pair(second=second)
        comparison = json.loads((work / 'pair.json').read_bytes())['comparison']
        rows = repeat_build.projects(work / 'a/source', release['sha256'])
        pairs = rebuild_report.pair_rows(work, rows, comparison, repo, pins)
        return rows, pairs[rows[1].gav]

    def test_original_pair_cannot_use_matching_first_jar_to_hide_different_second(self):
        rows, pair = self.projection()
        self.assertEqual(pair['center_match'], {'a': True, 'b': False})
        self.assertEqual(rows[1].target['sha256'], pair['b']['sha256'])
        self.assertFalse(rows[1].binary['identical'])
        self.assertEqual(rebuild_report.summary(rows)['identical'], 0)

    def test_missing_second_jar_blocks_even_if_first_matches_center(self):
        rows, pair = self.projection(second=False)
        self.assertEqual(pair['center_match'], {'a': True, 'b': None})
        self.assertIsNone(rows[1].target)
        self.assertEqual(rebuild_report.payloads(rows)['missing_targets'], [rows[1].gav])
        self.assertEqual(rebuild_report.summary(rows)['jar_projects'], 1)

    def test_same_zip_payload_is_not_raw_reproduction_and_failed_exit_cannot_pass(self):
        _, work, release, repo, pins, _ = self.linux_pair()
        pin = next(iter(pins.values()))
        target = Path('source/Boot/starter/target') / pin.relative.name
        for arm in ('a', 'b'):
            shutil.copyfile(repo / pin.relative, work / arm / target)

        def verdict(code):
            comparison = repeat_build.compare('line51', work / 'a/source', work / 'b/source', root=self.root)
            rows = repeat_build.projects(work / 'a/source', release['sha256'])
            modules = rebuild_report.pair_rows(work, rows, comparison, repo, pins)
            pair = {'modules': modules, 'summary': comparison, 'exit': {'a': 0, 'b': code},
                    'platform': 'linux/arm64', 'goals': 'clean verify', 'receipt_sha256': '1' * 64}
            record = {'tag': release['tag'], 'modules': [vars(row) for row in rows], 'original_pair': pair}
            result = rebuild_report.raw_verdict(record)
            return result[0], rebuild_report.verdict_markdown([record], [result])

        self.assertTrue(verdict(0)[0])
        self.assertFalse(verdict(1)[0])
        for arm in ('a', 'b'):
            with ZipFile(work / arm / target, 'a') as archive:
                archive.comment = b'local'
        passed, text = verdict(0)
        self.assertFalse(passed)
        self.assertIn('원본 전체 반복 충족', text)
        self.assertIn('두 벌 모두 센터 일치 0/1', text)
        self.assertIn('| 일치 | 다름 | 다름 | 비압축 파일 일치: ZIP', text)
        (work / 'b' / target).unlink()
        passed, text = verdict(0)
        self.assertFalse(passed)
        self.assertIn('센터 일치/생성 A 0/1 · B 0/0', text)
        self.assertIn('| 비교 불가 | 다름 | 미생성 | B 미생성', text)

    def test_supplemented_validation_rejected_even_when_other_arm_is_missing(self):
        gav = (GROUP, 'spring-modules-validation', '0.9')
        self.project(self.mvc, f'<groupId>{GROUP}</groupId><artifactId>{gav[1]}</artifactId><version>0.9</version>')
        files = {'FieldChecks.class': b'added', f'META-INF/maven/{GROUP}/{gav[1]}/pom.xml':
                 (self.mvc / 'pom.xml').read_bytes()}
        official = self.pin(files, gav)
        self.ledgers()
        work = self.root / 'pair'
        for arm in ('a', 'b'):
            shutil.copytree(self.line43, work / arm / 'source')
        jar(work / 'b/source/Presentation/mvc/target' / official.name, files)
        comparison = repeat_build.compare('line43', work / 'a/source', work / 'b/source', root=self.root)
        rows = repeat_build.projects(work / 'a/source', self.digests['v4.3.2-Final'])
        with self.assertRaisesRegex(ValueError, 'b 원본 validation에 클래스 보충'):
            rebuild_report.pair_rows(work, rows, comparison, self.repo, {':'.join(gav): cache.runtime_pins(self.root)[0]})

    def test_shared_output_or_log_is_not_a_second_build(self):
        args = self.linux_pair()
        work = args[1]
        for relative in ('source/Boot/starter/target/boot-starter-5.1.0.jar', 'build.log'):
            with self.subTest(relative=relative):
                path = work / 'b' / relative
                original = path.rename(path.with_suffix('.saved'))
                path.hardlink_to(work / 'a' / relative)
                with self.assertRaisesRegex(ValueError, '같은 JAR 재사용|독립된 두 원본'):
                    rebuild_report.original_pair(*args)
                original.replace(path)

    def test_derived_receipts_cannot_stand_in_for_originals(self):
        args = self.linux_pair()
        work = args[1]
        (work / 'pair.json').write_text('{"mode":"repack"}', encoding='ascii')
        with self.assertRaisesRegex(ValueError, 'Linux 원본 전체'):
            rebuild_report.original_pair(*args)
        (work / 'result.json').write_text('{"comparison":"derived-validation-builds"}', encoding='ascii')
        with self.assertRaisesRegex(ValueError, 'Validation 보충본'):
            rebuild_report.original_pair('line43', *args[1:])

    def test_changed_output_disagrees_with_saved_pair(self):
        args = self.linux_pair()
        target = Path('source/Boot/starter/target/boot-starter-5.1.0.jar')
        shutil.copyfile(args[1] / 'a' / target, args[1] / 'b' / target)
        with self.assertRaisesRegex(ValueError, '기록과 원본 JAR 불일치'):
            rebuild_report.original_pair(*args)

    def test_beta_reference_and_observed_pom_are_separate_from_jar_evidence(self):
        gav = ('org.egovframe.boot', 'boot-starter', '5.1.0')
        files = {'A.class': b'a', 'B.class': b'b', 'META-INF/MANIFEST.MF': b'Created-By: official\n'}
        official = self.pin(files, gav)
        target = jar(self.starter / 'target/boot-starter-5.1.0.jar',
                     {**files, 'META-INF/MANIFEST.MF': b'Created-By: local\n'})
        _, beta = self.export()
        self.assertEqual(beta['reference_commit'], '3' * 40)
        self.assertEqual(beta['root_pom_sha256'], self.digests['v5.1.0-Beta-2'])
        row = beta['modules'][1]
        self.assertEqual(row['gav'], ':'.join(gav))
        self.assertEqual(row['path'], 'Boot/starter')
        self.assertEqual(row['pom_sha256'], hashlib.sha256((self.starter / 'pom.xml').read_bytes()).hexdigest())
        self.assertEqual(row['binary'], jar_compare.compare(official, target))
        self.assertEqual(row['official']['url'], self.pins[0]['url'])
        self.assertEqual(row['target']['sha256'], hashlib.sha256(target.read_bytes()).hexdigest())
        self.assertEqual(beta['summary']['matched_class_files'], 2)
        self.assertEqual(beta['summary']['identical'], 0)
        self.assertNotIn(str(self.root), self.data.read_text(encoding='utf-8'))
        self.assertEqual(self.markdown.read_text(encoding='utf-8'), self.render())

    def test_failed_second_line_does_not_publish_partial_comparisons(self):
        self.pin({'A.class': b'a'})
        self.export()
        previous = self.data.read_bytes(), self.markdown.read_bytes()
        jar(self.mvc / 'target/mvc-4.3.2.jar', {'A.class': b'b'})
        with (self.line51 / 'pom.xml').open('ab') as stream:
            stream.write(b'<!-- changed -->')
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            self.export()
        self.assertEqual(error.exception.code, 1)
        self.assertEqual((self.data.read_bytes(), self.markdown.read_bytes()), previous)

    def test_json_cannot_replace_a_comparison_input(self):
        self.pin({'A.class': b'a'})
        self.data = self.artifacts / 'build-inputs.json'
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            self.export()
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(json.loads(self.data.read_text(encoding='utf-8'))['runtime_comparisons'], self.pins)
        self.assertFalse(self.markdown.exists())

    def test_missing_target_still_compares_git_and_pinned_sources(self):
        self.pin({'A.class': b'a'})
        jar(self.mvc / 'target/mvc-4.3.2-tests.jar', {'A.class': b'a'})
        self.pin({'A.java': b'a', 'B.java': b'b', 'C.java': b'c', 'D.java': b'd'}, suffix='-sources.jar')
        java = self.mvc / 'src/main/java'
        java.mkdir(parents=True)
        for name in ('A', 'B', 'E'):
            (java / f'{name}.java').write_bytes(b'a')
        row = self.export()[0]['modules'][1]
        self.assertIsNone(row['binary'])
        self.assertIsNone(row['target'])
        self.assertEqual(row['sources']['sha256'], self.pins[1]['sha256'])
        self.assertEqual(row['source_counts'], {'equal': 1, 'changed': 1, 'missing': 1, 'extra': 2})
        report = self.markdown.read_text(encoding='utf-8')
        self.assertIn('`org.egovframe.rte:mvc:4.3.2` | jar | 확인 | 없음 | — | — | — | — | — | 1/1/1/2 |', report)
        self.assertIn('| v4.3.2-Final | 2 | 1 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 |', report)

    def test_metadata_only_jar_has_no_bytecode_evidence_even_if_identical(self):
        prefix = f'META-INF/maven/{GROUP}/mvc/'
        files = {'META-INF/MANIFEST.MF': b'Manifest-Version: 1.0\n', prefix + 'pom.xml': b'<project/>',
                 prefix + 'pom.properties': b'version=4.3.2'}
        path = self.pin(files, metadata_only=True)
        target = self.mvc / 'target/mvc-4.3.2.jar'
        target.parent.mkdir()
        target.write_bytes(path.read_bytes())
        report = self.render()
        self.assertIn('| v4.3.2-Final | 2 | 1 | 0 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 0 |', report)
        self.assertIn('| 일치 | 양쪽 없음 | 양쪽 없음 | 일치 3/3 |', report)

    def test_class_equality_is_independent_of_resources_and_archive_equality(self):
        files = {'A.class': b'unchanged', 'config.xml': b'original'}
        self.pin(files, ('org.egovframe.boot', 'boot-starter', '5.1.0'))
        jar(self.starter / 'target/boot-starter-5.1.0.jar', {**files, 'config.xml': b'changed'})
        report = self.render()
        self.assertIn('| v5.1.0-Beta-2 | 2 | 1 | 0 | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |', report)
        self.assertIn('`org.egovframe.boot:boot-starter:5.1.0` | jar | 확인 | 있음 | 다름 | 일치 1/1 | 다름 1/1', report)

    def test_validation_without_namespace_or_classes_is_a_difference(self):
        (self.mvc / 'pom.xml').write_text('<project><groupId>org.egovframe.rte</groupId><artifactId>validation'
                                          '</artifactId><version>0.9</version></project>', encoding='utf-8')
        self.pin({'FieldChecks.class': b'c', 'r': b'a'}, (GROUP, 'validation', '0.9'))
        jar(self.mvc / 'target/validation-0.9.jar', {'r': b'a'})
        report = self.render()
        self.assertIn('| 다름 | 다름 1/0 | 일치 1/1 |', report)
        self.assertIn('| v4.3.2-Final | 2 | 1 | 0 | 1 | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |', report)

    def test_missing_pom_and_pom_only_not_counted_as_jar_targets(self):
        self.pin({'A.class': b'a'})
        self.reactor(self.line43, '4.3.2', 'v4.3.2-Final', ['Parent/bom', 'Missing/module'])
        self.project(self.line43 / 'Parent/bom', '<groupId>org.egovframe.rte</groupId><artifactId>bom</artifactId>'
                     '<version>4.3.2</version><packaging>pom</packaging>')
        report = self.render()
        self.assertIn('`Missing/module` | POM 누락 |', report)
        self.assertIn('| v4.3.2-Final | 3 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |', report)

    def test_no_fallback_to_previous_version_or_unpinned_cache_bytes(self):
        files = {'A.class': b'a'}
        self.pin(files, (GROUP, 'mvc', '4.3.1'))
        jar(self.repo / cache.Pin((GROUP, 'mvc', '4.3.2'), '.jar', '').relative, files)
        target = jar(self.mvc / 'target/mvc-4.3.2.jar', files)
        self.pin(files, ('org.egovframe.boot', 'boot-starter', '5.1.0')).unlink()
        line43, line51 = self.export()
        mvc, starter = line43['modules'][1], line51['modules'][1]
        self.assertEqual(mvc['official'], {'status': 'unpinned'})
        self.assertEqual(mvc['target']['sha256'], hashlib.sha256(target.read_bytes()).hexdigest())
        self.assertEqual(starter['official']['status'], 'cache-missing')
        self.assertEqual(starter['official']['sha256'], self.pins[1]['sha256'])
        self.assertIsNone(mvc['binary'])
        self.assertIsNone(starter['binary'])
        report = self.markdown.read_text(encoding='utf-8')
        self.assertIn('`org.egovframe.rte:mvc:4.3.2` | jar | 원장 없음 | 있음 | —', report)
        self.assertIn('`org.egovframe.boot:boot-starter:5.1.0` | jar | 캐시 없음 | 없음 | —', report)

    def test_official_digest_checked_even_without_target(self):
        path = self.pin({'A.class': b'a'})
        path.write_bytes(b'0' * path.stat().st_size)
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.render()

    def test_source_size_checked_independently_of_binary(self):
        self.pin({'A.class': b'a'})
        path = self.pin({'A.java': b'a'}, suffix='-sources.jar')
        path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, '크기'):
            self.render()

    def test_same_maven_version_does_not_authorize_other_beta_root(self):
        self.pin({'A.class': b'a'})
        with (self.line51 / 'pom.xml').open('ab') as f:
            f.write(b'<!-- different beta -->')
        with self.assertRaisesRegex(ValueError, 'POM SHA-256'):
            self.render()
