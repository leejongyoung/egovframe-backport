import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools import catalog, review_coverage, reviews


class ReviewCoverageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for folder in ('advisories', 'history', 'artifacts', 'upstream'):
            (self.root / folder).symlink_to(catalog.ROOT / folder, target_is_directory=True)
        for folder in ('compatibility', 'reviews'):
            (self.root / folder).mkdir()
        for product in reviews.PRODUCTS.values():
            path = f'reviews/{product}.csv'
            (self.root / path).symlink_to(catalog.ROOT / path)
        for names in review_coverage.SUMMARIES.values():
            for name in names.values():
                path = f'reviews/{name}.md'
                shutil.copyfile(catalog.ROOT / path, self.root / path)
        self.runtime = self.root / 'compatibility/runtime.csv'
        shutil.copyfile(catalog.ROOT / 'compatibility/runtime.csv', self.runtime)
        self.bom = self.root / 'compatibility/bom.csv'
        self.bom.write_bytes((catalog.ROOT / 'compatibility/bom.csv').read_bytes())
        self.decisions = self.root / 'reviews/decisions.csv'
        self.output = self.root / 'build/phase10/23/coverage.csv'
        self.write_decisions()
        with (self.root / reviews.HISTORY).open('w', encoding='utf-8', newline='') as stream:
            csv.writer(stream).writerow(reviews.EVENT_FIELDS)

    def write_decisions(self, *rows):
        with self.decisions.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(reviews.DECISION_FIELDS)
            writer.writerows(rows)

    def export(self, **options):
        counts = review_coverage.export(self.output, self.root, **options)
        with self.output.open(encoding='utf-8', newline='') as stream:
            rows = list(csv.DictReader(stream))
        return rows, counts

    def test_only_candidate_lines_have_questions_and_versioned_coordinates(self):
        _, current, _ = catalog.load(self.root)
        notes = reviews.load_reviews(current, self.root)
        records = {r['cve']: r for r in current}
        rows, counts = self.export()
        self.assertCountEqual([(r['cve'], r['line']) for r in rows], notes.keys())
        self.assertEqual(counts[None]['pending'], len(notes))
        for row in rows:
            cve, line = row['cve'], row['line']
            suffix = catalog.LINES[line]
            entry = records[cve]
            modules = entry[f'modules_{suffix}'].split(', ')
            self.assertEqual(row['coordinates'].split(', '),
                             [f"{m}:{entry[f'version_{suffix}']}" for m in modules])
            self.assertEqual(row['check'], notes[cve, line]['check'])
            self.assertEqual(row['bom_source'], entry[f'source_{suffix}'])
            self.assertEqual((row['source_relation'], row['decision_source']), ('absent', ''))

    def test_line_specific_fixes_and_roles_do_not_count_as_independent_review(self):
        rows, _ = self.export()
        units = {r['line']: r for r in rows if r['cve'] == 'CVE-2026-59331'}
        for line, series, upper, fix in (('4.3.2', '5', '5.8.28', '5.8.29'),
                                         ('5.1.0-Beta-2', '6', '6.5.12', '6.5.13')):
            row = units[line]
            self.assertEqual(row['role'], '인증·인가 설정 담당자')
            self.assertEqual(row['range'].split(' ~ ')[1], upper)
            self.assertEqual(row['fixes'], f'{fix} (enterprise)')
            self.assertEqual(row['oss_fixes'], '7.1.3 / 7.0.9')
            path, index = row['fix_evidence'].split('#L')
            self.assertEqual(path, f'reviews/security-{series}.md')
            text = (self.root / path).read_text(encoding='utf-8').splitlines()[int(index) - 1]
            self.assertIn(row['advisory'], text)
            self.assertIn(fix, text)
            self.assertEqual((row['independent_review'], row['history_problem']), ('pending', ''))

    def test_wrong_or_missing_fix_evidence_does_not_replace_good_queue(self):
        self.export()
        original = self.output.read_bytes()
        path = self.root / 'reviews/security-5.md'
        text = path.read_text(encoding='utf-8')
        row = next(line for line in text.splitlines(keepends=True) if line.startswith('| [CVE-2026-59331]'))
        for replacement, error in (
                ('', '수정판 근거 .*누락'),
                (row + row, '수정판 근거 중복'),
                (row.replace('cve-2026-59331/', 'cve-2026-59329/'), '공식 권고 URL'),
                (row.replace('5.8.28', '5.8.27'), '대상 범위'),
                (row.replace('5.8.29', '6.5.13'), 'Enterprise 수정판'),
                (row.replace('7.1.3 / 7.0.9', '7.0.9'), 'OSS 수정판')):
            with self.subTest(error=error):
                path.write_text(text.replace(row, replacement), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, error):
                    self.export()
                self.assertEqual(self.output.read_bytes(), original)

    def test_runtime_link_to_other_release_is_not_evidence(self):
        text = self.runtime.read_text(encoding='utf-8')
        self.runtime.write_text(text.replace('/v4.3.2-Final/', '/v5.1.0-Beta-2/'), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'runtime.csv'):
            self.export()
        self.assertFalse(self.output.exists())

    def test_owner_review_alone_leaves_independent_gap_without_snapshot(self):
        key = 'CVE-2026-59331', '4.3.2'
        self.write_decisions((*key, 'reviewed', '원문 대조 완료', 'https://spring.io/security/cve-2026-59331/'))
        _, current, _ = catalog.load(self.root)
        notes = reviews.load_reviews(current, self.root)
        revision = reviews.revisions(current, notes, reviews.load_decisions(notes, self.root), self.root)
        reviews.record(self.root, key, 'reviewed', revision[key], 'owner', '1', '원문 대조 완료')
        rows, _ = self.export()
        units = {r['line']: r for r in rows if r['cve'] == key[0]}
        owner = units[key[1]]
        self.assertEqual((owner['state'], owner['independent_review']), ('reviewed', 'pending'))
        self.assertIn('독립 승인 필요', owner['history_problem'])
        self.assertEqual(units['5.1.0-Beta-2']['history_problem'], '')

    def test_hold_never_supplies_other_lines_missing_assessment(self):
        cve = 'CVE-2026-59331'
        source = 'https://spring.io/security/cve-2026-59331/#availability'
        reason = '관리 버전 변경 시 재검토'
        self.write_decisions((cve, '4.3.2', 'deferred', reason, source))
        original = self.decisions.read_bytes()
        rows, counts = self.export()
        units = {r['line']: r for r in rows if r['cve'] == cve}
        held, waiting = units['4.3.2'], units['5.1.0-Beta-2']
        self.assertEqual((held['source_relation'], held['reason'], held['decision_source']),
                         ('advisory', reason, source))
        self.assertIn('재검토 조건', held['remaining'])
        self.assertEqual((waiting['state'], waiting['reason'], waiting['source_relation']),
                         ('pending', '', 'absent'))
        self.assertIn('출처 미기록', waiting['remaining'])
        self.assertNotEqual(held['runtime_source'], waiting['runtime_source'])
        self.assertEqual(counts['4.3.2']['deferred'], 1)
        self.assertEqual(counts[None]['pending'], len(rows) - 1)
        self.assertEqual(self.decisions.read_bytes(), original)

    def test_recorded_source_does_not_close_supplier_question_or_in_progress_review(self):
        rows, _ = self.export()
        first, second, third, fourth = rows[:4]
        self.write_decisions(
            (first['cve'], first['line'], 'needs-confirmation', '적용 계열 확인 필요', first['bom_source']),
            (second['cve'], second['line'], 'reviewing', '태그 대조 시작', second['runtime_source']),
            (third['cve'], third['line'], 'reviewed', '문서 대조 완료', third['advisory']),
            (fourth['cve'], fourth['line'], 'deferred', '새 태그 공개 시 재개', 'https://github.com/eGovFramework'))
        rows, counts = self.export()
        self.assertEqual([r['source_relation'] for r in rows[:4]], ['bom', 'runtime', 'advisory', 'other'])
        self.assertIn('공급자 답변', rows[0]['remaining'])
        self.assertIn('별도 검토자', rows[1]['remaining'])
        self.assertIn('문서 검토 완료', rows[2]['remaining'])
        total = list(review_coverage.summary(counts))[-1]
        self.assertIn(f'미완료 {len(rows) - 1}건', total)
        self.assertIn('deferred=1', total)
        self.assertIn(f'pending={len(rows) - 4}', total)

    def test_disagreement_in_second_modules_bom_keeps_last_good_export(self):
        rows, _ = self.export()
        previous = self.output.read_bytes()
        unit = next(r for r in rows if ', ' in r['coordinates'])
        module = unit['coordinates'].split(', ')[1].rsplit(':', 1)[0]
        with self.bom.open(encoding='utf-8', newline='') as stream:
            entries = list(csv.DictReader(stream))
        for entry in entries:
            if entry['line'] == unit['line'] and entry['artifact'] == module:
                entry['bom'] = entry['bom'].replace('/maven/', '/maven/other/')
        with self.bom.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=entries[0].keys())
            writer.writeheader()
            writer.writerows(entries)
        with self.assertRaisesRegex(ValueError, 'BOM 출처 불일치'):
            self.export()
        self.assertEqual(self.output.read_bytes(), previous)

    def test_missing_source_in_record_is_not_pending(self):
        self.write_decisions(('CVE-2026-59331', '4.3.2', 'reviewing', '원문 대조 중', ''))
        with self.assertRaisesRegex(ValueError, 'source'):
            self.export()
        self.assertFalse(self.output.exists())

    def snapshot(self, name, fix='5.8.29'):
        path = self.root / name
        row = {
            'cve': 'CVE-2026-59331', 'published': '2026-11-19', 'project': 'Spring Security',
            'severity': 'HIGH', 'advisory': 'https://spring.io/security/cve-2026-59331/',
            'artifacts': ['org.springframework.security:spring-security-rsocket'],
            'versions': [
                {'introduced': start, 'last-affected': end,
                 'fixes': [{'version': version, 'availability': availability}] if version else []}
                for start, end, version, availability in (
                    ('5.8.0', '5.8.28', fix, 'enterprise'),
                    ('6.5.0', '6.5.12', '6.5.13', 'enterprise'),
                    ('7.0.0', '7.0.8', '7.0.9', 'oss'),
                    ('7.1.0', '7.1.2', '7.1.3', 'oss'))
            ],
        }
        path.write_text(json.dumps([row, {'cve': 'CVE-2026-59411'}]), encoding='utf-8')
        return path

    def test_refresh_limits_changes_to_selected_line_and_keeps_missing_units(self):
        before = self.snapshot('before.json')
        after = self.snapshot('after.json', '5.8.30')
        rows, _ = self.export(source=after, previous=before)
        units = {r['line']: r for r in rows if r['cve'] == 'CVE-2026-59331'}
        changed, same = units['4.3.2'], units['5.1.0-Beta-2']
        self.assertEqual((changed['comparison'], changed['revisions']), ('changed', 'fixes_43'))
        self.assertEqual(json.loads(changed['differences']), {
            'fixes_43': {'ledger': ['5.8.29 (enterprise)'], 'spring': ['5.8.30 (enterprise)']}})
        self.assertEqual((same['comparison'], same['recheck']), ('same', ''))
        missing = [r for r in rows if r['cve'] == 'CVE-2026-59394']
        self.assertEqual([(r['line'], r['comparison']) for r in missing], [('5.1.0-Beta-2', 'missing')])
        self.assertNotIn('CVE-2026-59411', {r['cve'] for r in rows})

        restored, _ = self.export(source=before, previous=after)
        old = next(r for r in restored if r['cve'] == changed['cve'] and r['line'] == changed['line'])
        self.assertEqual(old['comparison'], 'same')
        self.assertIn('fixes_43', old['recheck'])

    def test_incomplete_vendor_record_not_reported_as_fix_removal(self):
        source = self.snapshot('latest.json', None)
        rows, _ = self.export(source=source)
        row = next(r for r in rows if r['cve'] == 'CVE-2026-59331' and r['line'] == '4.3.2')
        self.assertEqual((row['comparison'], row['differences'], row['previous_sha256']), ('limited', '', ''))
        self.assertIn('fixes_43', row['limited'])

    def test_stale_local_review_is_flagged_even_when_spring_matches(self):
        source = self.snapshot('latest.json')
        key = 'CVE-2026-59331', '4.3.2'
        url = 'https://spring.io/security/cve-2026-59331/'
        self.write_decisions((*key, 'deferred', '근거 확인 시 재검토', url))
        _, current, _ = catalog.load(self.root)
        notes = reviews.load_reviews(current, self.root)
        revision = reviews.revisions(current, notes, reviews.load_decisions(notes, self.root), self.root)
        reviews.record(self.root, key, 'deferred', revision[key], 'reviewer', '1', '근거 확인 시 재검토')
        self.write_decisions((*key, 'deferred', '공급자 답변 시 재검토', url))
        history = self.root / reviews.HISTORY
        original = history.read_bytes(), self.decisions.read_bytes()
        rows, _ = self.export(source=source)
        row = next(r for r in rows if (r['cve'], r['line']) == key)
        self.assertEqual((row['comparison'], row['state']), ('same', 'deferred'))
        self.assertIn('근거 변경', row['recheck'])
        self.assertEqual((history.read_bytes(), self.decisions.read_bytes()), original)

    def test_snapshot_collision_or_invalid_previous_keeps_existing_output(self):
        self.export()
        original = self.output.read_bytes()
        with self.assertRaisesRegex(ValueError, '입력과 출력'):
            self.export(source=self.output)
        with self.assertRaisesRegex(ValueError, '--input'):
            self.export(previous=self.root / 'previous.json')
        self.assertEqual(self.output.read_bytes(), original)

    def test_build_link_cannot_overwrite_decisions(self):
        (self.root / 'build').mkdir()
        link = self.root / 'build/reviews'
        link.symlink_to(self.decisions.parent, target_is_directory=True)
        original = self.decisions.read_bytes()
        with self.assertRaisesRegex(ValueError, 'build/'):
            review_coverage.export(link / 'decisions.csv', self.root)
        self.assertEqual(self.decisions.read_bytes(), original)
