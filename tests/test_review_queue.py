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
        self.write_decisions()

    def write_decisions(self, *rows):
        with self.decisions.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(reviews.DECISION_FIELDS)
            writer.writerows(rows)

    def export(self):
        review_queue.export(self.output, self.root)
        with self.output.open(encoding='utf-8', newline='') as stream:
            return list(csv.DictReader(stream))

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

    def test_one_line_cannot_supply_another_lines_version_or_human_evidence(self):
        _, current, _ = catalog.load()
        entry = next(row for row in catalog.select(current, 'core', '4.3.2')
                     if row['decision_51'] == catalog.CANDIDATE)
        cve = entry['cve']
        reason = '원문 대조, 공급자 확인 필요'
        self.write_decisions((cve, '4.3.2', 'needs-confirmation', reason, entry['advisory']))
        rows = {r['line']: r for r in self.export() if r['cve'] == cve}
        for line, suffix in catalog.LINES.items():
            row = rows[line]
            self.assertEqual(row['version_source'], entry[f'source_{suffix}'])
            for field in ('version', 'modules', 'range', 'fixes'):
                self.assertEqual(row[field], entry[f'{field}_{suffix}'])
        first, second = rows['4.3.2'], rows['5.1.0-Beta-2']
        self.assertEqual((first['state'], first['reason'], first['source']),
                         ('needs-confirmation', reason, entry['advisory']))
        self.assertEqual((second['state'], second['reason'], second['source']), ('pending', '', ''))

    def test_invalid_decision_preserves_last_export(self):
        entry = self.export()[0]
        previous = self.output.read_bytes()
        self.write_decisions((entry['cve'], entry['line'], 'pending', '대기', entry['advisory']))
        with self.assertRaisesRegex(ValueError, '알 수 없는 상태'):
            self.export()
        self.assertEqual(self.output.read_bytes(), previous)

    def test_output_cannot_replace_ledger_even_through_a_directory_link(self):
        (self.root / 'build').mkdir()
        link = self.root / 'build/reviews'
        link.symlink_to(self.decisions.parent, target_is_directory=True)
        original = self.decisions.read_bytes()
        for target in (self.decisions, link / 'decisions.csv'):
            with self.assertRaisesRegex(ValueError, 'build/'):
                review_queue.export(target, self.root)
        self.assertEqual(self.decisions.read_bytes(), original)
