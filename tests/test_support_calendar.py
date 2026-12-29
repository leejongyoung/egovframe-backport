import csv
import json
import unittest
from datetime import date
from pathlib import Path
from shutil import copyfile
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

    def test_later_release_announcement_does_not_extend_table_month(self):
        for day, state in ((22, '종료 발표 전'), (23, '종료 발표일'), (24, '종료 발표 후')):
            report = calendar.render(date(2023, 11, day))
            row = next(line for line in report.splitlines() if '| 2.7.x | 2022-05 |' in line)
            self.assertIn('| 2023-06 | 종료 | [2023-11-23]', row)
            self.assertIn(f'| 게시일 | {state} | 2029-06 | 종료 전 |', row)

    def test_explicit_security_extension_is_not_the_blog_publication_date(self):
        for day, state in ((date(2024, 3, 1), '종료 전'), (date(2024, 8, 31), '종료일'), (date(2024, 9, 1), '종료')):
            row = next(line for line in calendar.render(day).splitlines() if '| 5.8.x | 2022-11 |' in line)
            self.assertIn('| 2023-12 | 종료 | [2024-03-01]', row)
            self.assertIn(f'| 2024-08-31 | {state} |', row)

    def test_project_specific_schedules_are_not_inherited_from_boot(self):
        report = calendar.render(date(2027, 1, 1))
        rows = [line for line in report.splitlines() if '| 7.0.x | 2025-11 |' in line]
        framework = next(line for line in rows if '[Spring Framework]' in line)
        self.assertIn('| 2027-07 | 종료 전 | 미확인 | - | - |', framework)
        for project in ('Security', 'Integration'):
            row = next(line for line in rows if f'[Spring {project}]' in line)
            self.assertIn('| 2026-12 | 종료 | 미확인 | - | - |', row)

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
                'bad post date': [[*row[:5], '2026-06-25', 'https://spring.io/blog/2026/02/30/end', row[-1]]],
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


class SupportProposalTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / 'compatibility').mkdir()
        for name in ('runtime.csv', 'bom.csv', 'support.csv'):
            path = Path('compatibility') / name
            copyfile(calendar.catalog.ROOT / path, self.root / path)
        self.baseline = self.root / 'compatibility/support.csv'
        self.output = self.root / 'build/support-proposed.csv'
        self.pages = {}
        for (project, series), row in calendar.schedules(self.root).items():
            slug = project.lower().replace(' ', '-')
            page = self.pages.setdefault(slug, {'slug': slug, 'support': {'generations': []}})
            page['support']['generations'].append({
                'generation': series, 'initialRelease': row['initial'],
                'ossSupportEnd': row['oss_end'], 'enterpriseSupportEnd': row['enterprise_end'],
            })
        self.boot = self.pages['spring-boot']['support']['generations']
        self.old = next(item for item in self.boot if item['generation'] == '2.7.x')

    def read_page(self, url, media):
        slug = url.split('/')[-2]
        self.assertEqual(url, f'https://spring.io/page-data/projects/{slug}/page-data.json')
        return json.dumps({'result': {'data': {'page': {'fields': self.pages[slug]}}}})

    def test_only_tracked_months_change_and_explicit_notice_survives(self):
        before = self.baseline.read_bytes()
        self.old.update(ossSupportEnd='2023-07', enterpriseSupportEnd='2029-07')
        self.boot.insert(0, {**self.old, 'generation': '9.0.x'})
        report = calendar.propose(self.output, self.root, self.read_page)
        self.assertIn('Spring Boot 2.7.x | `oss_end` | 2023-06 | 2023-07 | 2023-11-23', report)
        self.assertIn('`enterprise_end` | 2029-06 | 2029-07', report)
        self.assertEqual(self.baseline.read_bytes(), before)
        expected = calendar.schedules(self.root)
        expected['Spring Boot', '2.7.x'].update(oss_end='2023-07', enterprise_end='2029-07')
        with self.output.open(encoding='utf-8', newline='') as stream:
            self.assertEqual(list(csv.DictReader(stream)), list(expected.values()))

    def test_unchanged_public_table_produces_no_diff(self):
        self.boot.reverse()
        report = calendar.propose(self.output, self.root, self.read_page)
        self.assertIn('변경 제안 0항목', report)
        self.assertEqual(self.output.read_bytes(), self.baseline.read_bytes())

    def test_bad_or_ambiguous_public_table_never_replaces_last_proposal(self):
        self.output.parent.mkdir()
        self.output.write_text('previous', encoding='utf-8')
        other = [item for item in self.boot if item is not self.old]
        for scenario, items in {
            'missing': other,
            'duplicate': [*self.boot, self.old],
            'no enterprise month': [*other, {**self.old, 'enterpriseSupportEnd': None}],
            'calendar day': [*other, {**self.old, 'ossSupportEnd': '2023-06-01'}],
            'reversed': [*other, {**self.old, 'ossSupportEnd': '2030-01'}],
            'notice after enterprise': [*other, {**self.old, 'enterpriseSupportEnd': '2023-10'}],
        }.items():
            self.pages['spring-boot']['support']['generations'] = items
            with self.subTest(scenario=scenario), self.assertRaises(ValueError):
                calendar.propose(self.output, self.root, self.read_page)
            self.assertEqual(self.output.read_text(encoding='utf-8'), 'previous')

    def test_wrong_product_cannot_supply_another_products_months(self):
        self.pages['spring-security'] = self.pages['spring-integration']
        with self.assertRaisesRegex(ValueError, '제품 불일치'):
            calendar.propose(self.output, self.root, self.read_page)
        self.assertFalse(self.output.exists())

    def test_proposal_cannot_target_reviewed_csv_even_through_symlink(self):
        self.output.parent.mkdir()
        self.output.symlink_to(self.baseline)
        for path in (self.baseline, self.output, self.root / 'build/../compatibility/support.csv'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                calendar.propose(path, self.root, self.read_page)
