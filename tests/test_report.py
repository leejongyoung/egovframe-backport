import unittest
from html.parser import HTMLParser

from tools import catalog, report


class ReviewHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.text = []
        self.groups = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == 'details':
            self.group = attrs['data-scope'], attrs['data-lines'].split()

    def handle_data(self, data):
        self.text.append(data)
        if data.startswith('CVE-'):
            self.groups[data] = self.group


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.current, cls.previous = catalog.load()

    def test_filters_keep_a_single_comparison_and_the_correct_line(self):
        page = ReviewHTML()
        page.feed('\n'.join(report.dashboard(self.current, self.previous)))
        self.assertEqual(page.text.count('CVE-2026-123897'), 1)
        self.assertEqual(page.groups['CVE-2026-59497'], ('core', ['5.1.0-Beta-2']))
        self.assertEqual(page.groups['CVE-2026-59270'], ('prior', ['4.3.2']))
        self.assertEqual(page.groups['CVE-2026-59484'][0], 'other')
        excluded = next(r for r in self.current if all(r[f'decision_{s}'] in catalog.EXCLUDED
                                                       for s in catalog.LINES.values()))
        self.assertEqual(page.groups[excluded['cve']], ('other', []))

    def test_catalog_text_and_link_quotes_cannot_create_elements_or_handlers(self):
        title = '</summary><img src=x onerror=alert(1)><script>alert(1)</script>'
        url = 'https://github.com/project/" onclick="alert(1)'
        row = dict(self.current[0], title=title, source_43=url)
        fragment = ReviewHTML()
        fragment.feed(report.record(row, 'other', []))
        self.assertIn(title, ''.join(fragment.text))
        self.assertIn(url, [attrs.get('href') for tag, attrs in fragment.tags if tag == 'a'])
        for tag, attrs in fragment.tags:
            self.assertNotIn(tag, ('script', 'img'))
            self.assertNotIn('onclick', attrs)

    def test_source_host_must_not_be_userinfo(self):
        row = dict(self.current[0], source_51='https://github.com@untrusted.example/path')
        with self.assertRaises(ValueError):
            report.record(row, 'other', [])


if __name__ == '__main__':
    unittest.main()
