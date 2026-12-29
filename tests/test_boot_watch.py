import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools import boot_watch


def generation(name, start, oss, enterprise):
    return {'generation': name, 'initialRelease': start, 'ossSupportEnd': oss, 'enterpriseSupportEnd': enterprise}


def page(rows, slug='spring-boot'):
    fields = {'slug': slug, 'support': {'generations': rows}, 'documentation': [{'version': '4.3.0-SNAPSHOT'}]}
    return json.dumps({'result': {'data': {'page': {'fields': fields}}}})


class BootWatchTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'page-data.json'
        self.rows = [generation('4.2.x', '2026-11', '2027-12', '2028-12'),
                     generation('4.1.x', '2026-06', '2027-07', '2028-07'),
                     generation('4.0.x', '2025-11', '2026-12', '2027-12'),
                     generation('3.5.x', '2025-05', '2026-06', '2032-06')]

    def replay(self, raw, strict=True):
        self.path.write_text(raw, encoding='utf-8')
        output = io.StringIO()
        with redirect_stdout(output):
            code = boot_watch.main(['--json', str(self.path)] + (['--strict'] if strict else []))
        return code, json.loads(output.getvalue())

    def test_reordering_older_lines_and_documentation_do_not_change_support(self):
        self.rows.append(generation('3.4.x', '2024-11', '2025-12', '2026-12'))
        code, result = self.replay(page(self.rows))
        self.assertEqual((code, result['status'], result['drift']), (0, 'unchanged', {}))
        self.assertNotIn('3.4.x', result['observed'])

    def test_support_extension_does_not_change_oss_or_replace_reviewed_dates(self):
        self.rows[-1]['enterpriseSupportEnd'] = '2032-12'
        raw = page(self.rows)
        code, result = self.replay(raw)
        self.assertEqual((code, result['status']), (1, 'changed'))
        change = result['drift']['3.5.x']
        self.assertEqual(change['baseline']['enterpriseSupportEnd'], '2032-06')
        self.assertEqual(change['observed']['enterpriseSupportEnd'], '2032-12')
        self.assertEqual(change['observed']['ossSupportEnd'], '2026-06')
        code, report = self.replay(raw, strict=False)
        self.assertEqual((code, report['drift']), (0, result['drift']))

    def test_equal_count_replacement_records_added_and_missing_generations(self):
        self.rows[-1] = generation('3.10.x', '2027-05', '2028-06', '2029-06')
        code, result = self.replay(page(self.rows))
        self.assertEqual((code, set(result['drift'])), (1, {'3.5.x', '3.10.x'}))
        self.assertIsNone(result['drift']['3.5.x']['observed'])
        self.assertIsNone(result['drift']['3.10.x']['baseline'])

    def test_duplicate_keys_and_duplicate_generations_cannot_mask_edits(self):
        duplicate = page(self.rows).replace('"ossSupportEnd":', '"ossSupportEnd": "2027-01", "ossSupportEnd":', 1)
        for raw in (duplicate, page(self.rows + [self.rows[-1]])):
            with self.subTest(raw=raw):
                code, result = self.replay(raw)
                self.assertEqual((code, result['status']), (1, 'unknown'))
                self.assertNotIn('drift', result)

    def test_unusable_table_never_reports_mass_removal(self):
        old = generation('2.7.x', '2022-05', '2023-06', '2029-06')
        for raw in ('<html>maintenance</html>', '{}', page([]), page([old]), page(self.rows, 'spring-cloud'),
                    page(self.rows[:-1] + [None]), page(self.rows + [{'generation': '4.3.x'}])):
            with self.subTest(raw=raw):
                code, result = self.replay(raw)
                self.assertEqual((code, result['status']), (1, 'unknown'))
                self.assertNotIn('drift', result)

    def test_invalid_or_inverted_month_is_not_a_policy_change(self):
        for month in (None, '2026-00', '2026-13', '2026-6', '2025-04', '2032-07'):
            with self.subTest(month=month):
                self.rows[-1]['ossSupportEnd'] = month
                code, result = self.replay(page(self.rows))
                self.assertEqual((code, result['status']), (1, 'unknown'))

    def test_network_requires_explicit_exclusive_mode(self):
        for argv in ([], ['--on'], ['--online', '--json', str(self.path)]):
            with self.subTest(argv=argv), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                boot_watch.main(argv)
            self.assertEqual(caught.exception.code, 2)


if __name__ == '__main__':
    unittest.main()
