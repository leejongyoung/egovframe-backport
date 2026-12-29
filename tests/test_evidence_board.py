import csv
import unittest
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import attribution, evidence_board, origins, phase2


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.modules = []
        self.text = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        if tag == 'details':
            self.modules.append(dict(attrs))

    def handle_data(self, data):
        self.text.append(data)


class EvidenceBoardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        empty = TemporaryDirectory()
        cls.addClassCleanup(empty.cleanup)
        cls.root = Path(empty.name)
        cls.notices = [dict(zip(attribution.HEADER, row, strict=True)) for row in attribution.records(cls.root)]
        cls.sources = list(phase2.rows(origins.LEDGER, origins.FIELDS))

    def save(self, name, fields, rows):
        path = self.root / name
        with path.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def load(self, notices, sources=None):
        source = origins.LEDGER if sources is None else self.save('source.csv', origins.FIELDS, sources)
        return evidence_board.load(source, self.save('notice.csv', attribution.HEADER, notices))

    def test_shared_coordinate_is_not_counted_per_tag_or_joined_by_position(self):
        rows = self.load(reversed(self.notices))
        shared = next(r for r in self.sources if ';' in r['tags'])
        key = tuple(shared[k] for k in phase2.GAV)
        matching = [r for r in rows if tuple(r[k] for k in phase2.GAV) == key]
        page = Page(''.join(evidence_board.dashboard(matching)))
        self.assertEqual([r['data-tags'] for r in page.modules], [shared['tags']])
        self.assertIn('전체 고유 좌표 1개', page.text)
        self.assertIn('미확인', page.text)
        self.assertNotIn('missing', page.modules[0]['data-scopes'].split())
        self.assertIn('unknown', page.modules[0]['data-scopes'].split())

    def test_unreadable_notice_is_not_missing_even_with_three_absent_files(self):
        row = dict(self.notices[0], pom_evidence='direct', pom_license='Apache-2.0',
                   binary_license='absent', binary_notice='absent', sources_license='absent',
                   sources_notice='unknown', evidence_gaps='sources-notice:unknown:unreadable')
        self.assertEqual(set(evidence_board.scopes(row)), {'all', 'gaps', 'unknown'})
        row.update(sources_notice='absent', evidence_gaps='sources-notice:absent')
        self.assertEqual(set(evidence_board.scopes(row)), {'all', 'gaps', 'missing'})
        row['sources_notice'] = ''
        with self.assertRaisesRegex(ValueError, '상태'):
            list(evidence_board.scopes(row))

    def test_wrong_ledger_and_ambiguous_coordinates_stop_before_rendering(self):
        first, *remaining = self.notices
        with self.assertRaisesRegex(ValueError, '중복'):
            self.load([*self.notices, first])
        with self.assertRaisesRegex(ValueError, '누락'):
            self.load(remaining)
        with self.assertRaisesRegex(ValueError, '누락'):
            self.load(remaining, self.sources[1:])
        with self.assertRaisesRegex(ValueError, 'sources_sha256'):
            self.load([dict(first, sources_sha256=''), *remaining])
        with self.assertRaisesRegex(ValueError, '리비전'):
            self.load(self.notices, [dict(self.sources[0], pom_revision='a' * 40, jar_revision='b' * 40,
                                          revision_check='match'), *self.sources[1:]])

    def test_untrusted_license_and_component_names_remain_readable_inert_text(self):
        name = 'A&B </code><script>alert(1)</script>'
        url = 'javascript:alert(1)"><img src=x>'
        first, *remaining = self.notices
        rows = self.load([dict(first, pom_evidence='direct', pom_license=name, pom_license_url=url,
                               component_hints=f'one;{name}'), *remaining])
        page = Page(''.join(evidence_board.dashboard(rows[:1])))
        self.assertEqual(page.tags.count('script'), 1)
        self.assertNotIn('img', page.tags)
        self.assertEqual(page.text.count(name), 2)
        self.assertIn(url, page.text)
        self.assertIn('third', page.modules[0]['data-scopes'].split())


if __name__ == '__main__':
    unittest.main()
