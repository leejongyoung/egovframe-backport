import csv
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import support_calendar as calendar


class SupportCalendarTests(unittest.TestCase):
    def test_month_precision_does_not_invent_a_day(self):
        for day in (1, 29):
            self.assertEqual(calendar.status(date(2028, 2, day), '2028-02'), '종료 월')
        self.assertEqual(calendar.status(date(2028, 3, 1), '2028-02'), '종료')

    def test_publication_month_is_not_an_active_contract(self):
        self.assertEqual(calendar.status(date(2026, 10, 31), '2028-12', '2026-11'), '공개 전')
        self.assertEqual(calendar.status(date(2026, 11, 1), '2028-12', '2026-11'), '최초 공개 월')

    def test_explicit_termination_takes_precedence_over_earlier_table_month(self):
        for day, state in ((22, '종료 전'), (23, '종료일'), (24, '종료')):
            report = calendar.render(date(2023, 11, day))
            row = next(line for line in report.splitlines() if '| 2.7.x | 2022-05 |' in line)
            self.assertIn('| 2023-06 | [2023-11-23]', row)
            self.assertIn(f'| {state} | 2029-06 | 종료 전 |', row)

    def test_project_specific_schedules_are_not_inherited_from_boot(self):
        report = calendar.render(date(2027, 1, 1))
        rows = [line for line in report.splitlines() if '| 7.0.x | 2025-11 |' in line]
        framework = next(line for line in rows if '[Spring Framework]' in line)
        self.assertIn('| 2027-07 | 미확인 | 종료 전 |', framework)
        for project in ('Security', 'Integration'):
            row = next(line for line in rows if f'[Spring {project}]' in line)
            self.assertIn('| 2026-12 | 미확인 | 종료 |', row)

    def test_non_release_versions_are_not_mapped_to_supported_lines(self):
        for version in ('7.1.0-SNAPSHOT', '7.1.0-RC1', '7.1.0-egov.x', '7.1.0-egov.2-SNAPSHOT'):
            with self.subTest(version=version), self.assertRaises(ValueError):
                calendar.generation(version)
        self.assertEqual(calendar.generation('7.10.1-egov.12'), '7.10.x')

    def test_invalid_or_ambiguous_calendar_data_is_rejected(self):
        row = ['Spring Boot', '3.5.x', '2025-05', '2026-06', '2032-06', '-', '-', '3.5.19']
        with TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / 'compatibility/support.csv'
            target.parent.mkdir()
            for scenario, rows in {
                'duplicate': [row, row],
                'reversed': [[*row[:4], '2026-05', *row[5:]]],
                'bad month': [[*row[:3], '2026-13', *row[4:]]],
                'unsourced day': [[*row[:5], '2026-06-25', *row[6:]]],
                'wrong subscription line': [[*row[:-1], '3.50.1']],
            }.items():
                with target.open('w', encoding='utf-8', newline='') as stream:
                    csv.writer(stream).writerows([calendar.FIELDS, *rows])
                with self.subTest(scenario=scenario), self.assertRaises(ValueError):
                    calendar.schedules(root)

    def test_report_cannot_overwrite_reviewed_inputs(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                calendar.export(root / 'build/../compatibility/support.md', date(2026, 12, 29), root)
