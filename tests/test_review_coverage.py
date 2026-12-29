import csv
import tempfile
import unittest
from pathlib import Path

from tools import catalog, review_coverage, reviews


class ReviewCoverageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for folder in ('advisories', 'history'):
            (self.root / folder).symlink_to(catalog.ROOT / folder, target_is_directory=True)
        for folder in ('compatibility', 'reviews'):
            (self.root / folder).mkdir()
        for product in reviews.PRODUCTS.values():
            path = f'reviews/{product}.csv'
            (self.root / path).symlink_to(catalog.ROOT / path)
        runtime = 'compatibility/runtime.csv'
        (self.root / runtime).symlink_to(catalog.ROOT / runtime)
        self.bom = self.root / 'compatibility/bom.csv'
        self.bom.write_bytes((catalog.ROOT / 'compatibility/bom.csv').read_bytes())
        self.decisions = self.root / 'reviews/decisions.csv'
        self.output = self.root / 'build/phase7/coverage.csv'
        self.write_decisions()

    def write_decisions(self, *rows):
        with self.decisions.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(reviews.DECISION_FIELDS)
            writer.writerows(rows)

    def export(self):
        counts = review_coverage.export(self.output, self.root)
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

    def test_build_link_cannot_overwrite_decisions(self):
        (self.root / 'build').mkdir()
        link = self.root / 'build/reviews'
        link.symlink_to(self.decisions.parent, target_is_directory=True)
        original = self.decisions.read_bytes()
        with self.assertRaisesRegex(ValueError, 'build/'):
            review_coverage.export(link / 'decisions.csv', self.root)
        self.assertEqual(self.decisions.read_bytes(), original)
