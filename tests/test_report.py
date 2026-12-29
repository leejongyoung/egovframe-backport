import unittest
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import catalog, report, report_pdf, reviews


class ReviewHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.text = []
        self.groups = {}
        self.meters = {}
        self.products = {}
        self.product = None
        self.statuses = {}
        self.sections = {}
        self.section = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == 'details':
            self.group = attrs['data-scope'], attrs['data-lines'].split()
        elif tag == 'article':
            self.product = attrs['data-product']
            self.products[self.product] = []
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
        elif tag == 'article':
            self.product = None

    def handle_data(self, data):
        self.text.append(data)
        if self.section:
            self.sections[self.section].append(data)
        elif self.product:
            self.products[self.product].append(data)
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

    def test_product_handoff_counts_candidates_only_and_keeps_unrecorded_units_pending(self):
        common = next(row for row in self.current if row['project'] == 'Spring Framework'
                      and all(row[f'decision_{s}'] == catalog.CANDIDATE for s in catalog.LINES.values()))
        single = next(row for row in self.current if row['project'] == common['project']
                      and row['decision_43'] in catalog.EXCLUDED and row['decision_51'] == catalog.CANDIDATE)
        prior = next(row for row in self.previous if row['project'] == common['project'])
        decisions = {
            (common['cve'], '4.3.2'): {'state': 'reviewing', 'reason': '설정 대조 중', 'source': common['advisory']},
            (common['cve'], '5.1.0-Beta-2'): {'state': 'deferred', 'reason': '회신 대기', 'source': common['source_51']},
        }
        data = [common, single], [prior], self.notes, decisions
        page = ReviewHTML()
        page.feed('\n'.join(report.dashboard(*data)))
        self.assertEqual(list(page.products), [common['project']])
        card = ' '.join(''.join(page.products[common['project']]).split())
        for metric in ('고유 CVE 2개', '계열별 3건', '4.3.2 1건', '5.1.0-Beta-2 2건', '대기 1건',
                       '검토 중 1', '보류 1', '검토 완료 0'):
            self.assertIn(metric, card)
        self.assertIn('담당자 상태 기록 없음', ''.join(page.sections[single['cve'], '5.1.0-Beta-2']))
        self.assertNotIn('담당자 상태 기록 없음', ''.join(page.sections[single['cve'], '4.3.2']))
        self.assertIn('조건표 reviews/framework.csv', ''.join(page.text))
        summary = list(report.markdown(*data))
        self.assertIn('| Spring Framework | 2 | 1 | 2 | 3 | 1 | 1 | 0 | 0 | 1 |', summary)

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
        product = ''.join(page.products[row['project']])
        self.assertIn('확인 필요 1', product)
        self.assertIn('검토 완료 1', product)
        self.assertIn('대기 0건', product)
        self.assertFalse(any('data-pending' in attrs for _, attrs in page.tags))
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

    def test_product_choice_handles_literal_catalog_names_across_both_lists(self):
        name = 'A & B"><img src=x>'
        row = dict(next(r for r in self.current if r['project'] == 'Spring Boot'), project=name)
        prior = [dict(self.previous[0], project=name), self.previous[1]]
        page = ReviewHTML()
        page.feed('\n'.join(report.dashboard([row], prior, {}, {}, product=name)))
        choices = [attrs['value'] for tag, attrs in page.tags if tag == 'option']
        self.assertEqual(choices.count(name), 1)
        self.assertIn(prior[1]['project'], choices)
        self.assertNotIn('img', [tag for tag, _ in page.tags])
        self.assertEqual([attrs['value'] for tag, attrs in page.tags if tag == 'option' and 'selected' in attrs],
                         [name])
        self.assertEqual([attrs['data-product'] for tag, attrs in page.tags if tag == 'details'],
                         [name, name, prior[1]['project']])

    def test_filtered_print_preserves_comparison_and_literal_search_input(self):
        row = next(r for r in self.current if r['cve'] == 'CVE-2026-59497')
        term = '조건" autofocus onfocus="alert(1)"><script>추가</script>&'
        page = ReviewHTML()
        page.feed('\n'.join(report.dashboard(
            [row], [], self.notes, {}, scope='core', product=row['project'], line='5.1.0-Beta-2',
            severity='HIGH', status='pending', search=term,
        )))
        search, = [attrs for tag, attrs in page.tags if tag == 'input']
        self.assertEqual(search['value'], term)
        self.assertNotIn('onfocus', search)
        self.assertNotIn('추가', page.text)
        self.assertEqual([a['data-scope'] for t, a in page.tags if a.get('aria-pressed') == 'true'], ['core'])
        self.assertEqual([a['value'] for t, a in page.tags if t == 'option' and 'selected' in a],
                         [row['project'], '5.1.0-Beta-2', 'HIGH', 'pending'])
        self.assertEqual(set(page.sections), {(row['cve'], line) for line in catalog.LINES})

    def test_truncated_browser_output_does_not_replace_previous_report(self):
        with TemporaryDirectory() as folder:
            output = Path(folder) / 'existing.pdf'
            source = Path(folder) / 'incomplete.pdf'
            output.write_bytes(b'previous report')
            for invalid in (b'%PDF-1.7\ntruncated', b'error\n%%EOF'):
                with self.subTest(invalid=invalid):
                    source.write_bytes(invalid)
                    with self.assertRaises(ValueError):
                        report_pdf.publish_pdf(source, output)
                    self.assertEqual(output.read_bytes(), b'previous report')

    def test_source_host_must_not_be_userinfo(self):
        row = dict(self.current[0], source_51='https://github.com@untrusted.example/path')
        with self.assertRaises(ValueError):
            report.record(row, 'other', [], self.notes, {})


if __name__ == '__main__':
    unittest.main()
