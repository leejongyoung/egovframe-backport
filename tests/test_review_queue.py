import csv
import tempfile
import unittest
from pathlib import Path

from tools import catalog, review_queue, reviews


class ReviewQueueTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for folder in ('advisories', 'compatibility', 'history'):
            (self.root / folder).symlink_to(catalog.ROOT / folder, target_is_directory=True)
        directory = self.root / 'reviews'
        directory.mkdir()
        for product in reviews.PRODUCTS.values():
            name = f'{product}.csv'
            (directory / name).symlink_to(catalog.ROOT / 'reviews' / name)
        self.decisions = directory / 'decisions.csv'
        self.output = self.root / 'build/phase4/review-queue.csv'
        self.scope = self.root / 'build/phase6/review-scope.csv'
        self.write_decisions()

    def write_decisions(self, *rows):
        with self.decisions.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(reviews.DECISION_FIELDS)
            writer.writerows(rows)

    def read_csv(self, path):
        with path.open(encoding='utf-8', newline='') as stream:
            return list(csv.DictReader(stream))

    def export(self, scope_output=None):
        review_queue.export(self.output, self.root, scope_output=scope_output)
        return self.read_csv(self.output)

    def test_every_core_unit_once_in_stable_order_without_creating_decisions(self):
        _, current, _ = catalog.load()
        notes = reviews.load_reviews(current)
        original = self.decisions.read_bytes()
        rows = self.export()
        self.assertCountEqual([(r['cve'], r['line']) for r in rows], notes.keys())
        for row in rows:
            note = notes[row['cve'], row['line']]
            self.assertEqual((row['state'], row['reason'], row['source']), ('pending', '', ''))
            for field in ('condition', 'check', 'advisory'):
                self.assertEqual(row[field], note[field])
        before = self.output.read_bytes()
        self.export()
        self.assertEqual(self.output.read_bytes(), before)
        self.assertEqual(self.decisions.read_bytes(), original)

    def test_scope_groups_every_core_unit_once_and_omits_non_candidate_lines(self):
        _, current, _ = catalog.load()
        notes = reviews.load_reviews(current)
        original = self.decisions.read_bytes()
        queue = self.export()
        self.assertEqual(self.export(self.scope), queue)
        groups = self.read_csv(self.scope)
        self.assertCountEqual([r['cve'] for r in groups], {cve for cve, _ in notes})
        units = []
        for group in groups:
            cve = group['cve']
            lines = group['lines'].split(', ')
            self.assertEqual(int(group['units']), len(lines))
            units.extend((cve, line) for line in lines)
            for line, suffix in catalog.LINES.items():
                if (cve, line) not in notes:
                    for field in ('state', 'version', 'modules', 'version_source', 'check'):
                        self.assertEqual(group[f'{field}_{suffix}'], '')
                    continue
                note = notes[cve, line]
                self.assertEqual(group['advisory'], note['advisory'])
                self.assertEqual(group[f'check_{suffix}'], note['check'])
        self.assertCountEqual(units, notes.keys())
        self.assertEqual(self.decisions.read_bytes(), original)

    def test_scope_keeps_product_roles_and_evidence_together(self):
        self.export(self.scope)
        groups = self.read_csv(self.scope)
        _, current, _ = catalog.load()
        projects = {r['cve']: r['project'] for r in current}
        for group in groups:
            project = projects[group['cve']]
            self.assertEqual(group['project'], project)
            self.assertEqual(group['evidence'], f'reviews/{reviews.PRODUCTS[project]}.csv')
        self.assertEqual({(g['project'], g['role']) for g in groups}, {
            ('Spring Framework', '애플리케이션 구성 담당자'),
            ('Spring Security', '인증·인가 설정 담당자'),
            ('Spring Integration', '메시지 연계 담당자'),
        })

    def test_one_line_cannot_supply_another_lines_version_or_human_evidence(self):
        _, current, _ = catalog.load()
        entry = next(row for row in catalog.select(current, 'core', '4.3.2')
                     if row['decision_51'] == catalog.CANDIDATE)
        cve = entry['cve']
        reason = '원문 대조, 공급자 확인 필요'
        self.write_decisions((cve, '4.3.2', 'needs-confirmation', reason, entry['advisory']))
        rows = {r['line']: r for r in self.export(self.scope) if r['cve'] == cve}
        group = next(r for r in self.read_csv(self.scope) if r['cve'] == cve)
        for line, suffix in catalog.LINES.items():
            row = rows[line]
            for field in ('state', 'version', 'modules', 'version_source'):
                self.assertEqual(group[f'{field}_{suffix}'], row[field])
            self.assertEqual(row['version_source'], entry[f'source_{suffix}'])
            for field in ('version', 'modules', 'range', 'fixes'):
                self.assertEqual(row[field], entry[f'{field}_{suffix}'])
        first, second = rows['4.3.2'], rows['5.1.0-Beta-2']
        self.assertEqual((first['state'], first['reason'], first['source']),
                         ('needs-confirmation', reason, entry['advisory']))
        self.assertEqual((second['state'], second['reason'], second['source']), ('pending', '', ''))

    def test_invalid_decision_preserves_last_export(self):
        entry = self.export(self.scope)[0]
        previous = self.output.read_bytes(), self.scope.read_bytes()
        self.write_decisions((entry['cve'], entry['line'], 'pending', '대기', entry['advisory']))
        with self.assertRaisesRegex(ValueError, '알 수 없는 상태'):
            self.export(self.scope)
        self.assertEqual((self.output.read_bytes(), self.scope.read_bytes()), previous)

    def test_scope_cannot_overwrite_queue(self):
        with self.assertRaisesRegex(ValueError, '서로 다른 파일'):
            self.export(self.output)
        self.assertFalse(self.output.exists())

    def test_output_cannot_replace_ledger_even_through_a_directory_link(self):
        (self.root / 'build').mkdir()
        link = self.root / 'build/reviews'
        link.symlink_to(self.decisions.parent, target_is_directory=True)
        original = self.decisions.read_bytes()
        for target in (self.decisions, link / 'decisions.csv'):
            with self.assertRaisesRegex(ValueError, 'build/'):
                review_queue.export(target, self.root)
            with self.assertRaisesRegex(ValueError, 'build/'):
                self.export(target)
        self.assertFalse(self.output.exists())
        self.assertEqual(self.decisions.read_bytes(), original)
