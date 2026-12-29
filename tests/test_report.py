import unittest
from html.parser import HTMLParser

from tools import catalog, report, reviews


class ReviewHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.text = []
        self.groups = {}
        self.meters = {}
        self.statuses = {}
        self.sections = {}
        self.section = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == 'details':
            self.group = attrs['data-scope'], attrs['data-lines'].split()
        elif tag == 'progress':
            self.meters[attrs['id']] = int(attrs['value']), int(attrs['max'])
        elif attrs.get('class') == 'decision' and 'data-status' in attrs:
            self.statuses[self.cve, attrs['data-line']] = attrs['data-status']
        elif tag == 'section' and 'data-line' in attrs:
            self.section = self.cve, attrs['data-line']
            self.sections[self.section] = []

    def handle_endtag(self, tag):
        if tag == 'section':
            self.section = None

    def handle_data(self, data):
        self.text.append(data)
        if self.section:
            self.sections[self.section].append(data)
        elif data.startswith('CVE-'):
            self.cve = data
            self.groups[data] = self.group


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.current, cls.previous = catalog.load()
        cls.notes = reviews.load_reviews(cls.current)

    def test_filters_keep_a_single_comparison_and_the_correct_line(self):
        page = ReviewHTML()
        page.feed('\n'.join(report.dashboard(self.current, self.previous, self.notes, {})))
        self.assertEqual(page.text.count('CVE-2026-123897'), 1)
        self.assertEqual(page.groups['CVE-2026-59497'], ('core', ['5.1.0-Beta-2']))
        self.assertEqual(page.groups['CVE-2026-59270'], ('prior', ['4.3.2']))
        self.assertEqual(page.groups['CVE-2026-59484'][0], 'other')
        excluded = next(r for r in self.current if all(r[f'decision_{s}'] in catalog.EXCLUDED
                                                       for s in catalog.LINES.values()))
        self.assertEqual(page.groups[excluded['cve']], ('other', []))
        self.assertEqual(page.statuses, dict.fromkeys(self.notes, 'pending'))
        self.assertEqual(page.meters['evidence-progress'], (len(self.notes), len(self.notes)))
        self.assertEqual(page.meters['reviewed-progress'], (0, len(self.notes)))

    def test_manual_review_is_specific_to_one_line_and_requires_completion(self):
        row = next(r for r in self.current if all(r[f'decision_{s}'] == catalog.CANDIDATE
                                                 for s in catalog.LINES.values()))
        first, second = ((row['cve'], line) for line in catalog.LINES)
        notes = {first: dict(self.notes[first], condition='A < B', check='A & B'),
                 second: self.notes[second]}
        decisions = {
            first: {'state': 'reviewed', 'reason': '문서 <b>확인</b>',
                    'source': 'https://egovframe.go.kr/home/'},
            second: {'state': 'needs-confirmation', 'reason': '지원 범위 문의',
                     'source': 'https://www.egovframe.go.kr/home/'},
        }
        page = ReviewHTML()
        page.feed('\n'.join(report.dashboard([row], [], notes, decisions)))
        self.assertEqual(page.statuses, {first: 'reviewed', second: 'needs-confirmation'})
        self.assertEqual(page.meters['reviewed-progress'], (1, 2))
        self.assertEqual(page.meters['evidence-progress'], (2, 2))
        for key, other in ((first, second), (second, first)):
            reason = decisions[key]['reason']
            self.assertIn(reason, ''.join(page.sections[key]))
            self.assertNotIn(reason, ''.join(page.sections[other]))
            for field in ('condition', 'check'):
                self.assertIn(notes[key][field], ''.join(page.sections[key]))
        links = [attrs['href'] for tag, attrs in page.tags if tag == 'a']
        for entry in decisions.values():
            self.assertIn(entry['source'], links)

    def test_decision_links_use_the_same_public_source_policy(self):
        key = next(iter(self.notes))
        row = next(r for r in self.current if r['cve'] == key[0])
        decision = {'state': 'deferred', 'reason': '지원 문서 대기',
                    'source': 'https://egovframe.go.kr.untrusted.example/path'}
        with self.assertRaises(ValueError):
            report.record(row, 'core', [key[1]], self.notes, {key: decision})

    def test_catalog_text_and_link_quotes_cannot_create_elements_or_handlers(self):
        title = '</summary><img src=x onerror=alert(1)><script>alert(1)</script>'
        url = 'https://github.com/project/" onclick="alert(1)'
        row = dict(self.current[0], title=title, source_43=url)
        fragment = ReviewHTML()
        fragment.feed(report.record(row, 'other', [], self.notes, {}))
        self.assertIn(title, ''.join(fragment.text))
        self.assertIn(url, [attrs.get('href') for tag, attrs in fragment.tags if tag == 'a'])
        for tag, attrs in fragment.tags:
            self.assertNotIn(tag, ('script', 'img'))
            self.assertNotIn('onclick', attrs)

    def test_source_host_must_not_be_userinfo(self):
        row = dict(self.current[0], source_51='https://github.com@untrusted.example/path')
        with self.assertRaises(ValueError):
            report.record(row, 'other', [], self.notes, {})


if __name__ == '__main__':
    unittest.main()
