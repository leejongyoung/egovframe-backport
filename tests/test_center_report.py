import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import center_report


class ReportPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.links.append(dict(attrs)['href'])

    def handle_data(self, data):
        self.text.append(data)


class CenterReportTests(unittest.TestCase):
    def setUp(self):
        with TemporaryDirectory() as folder:
            page = Path(folder) / 'private-review-1234.html'
            center_report.write_page(page)
            self.html = page.read_text(encoding='utf-8')
        self.page = ReportPage()
        self.page.feed(self.html)
        self.page.close()
        self.text = ''.join(self.page.text)

    def test_public_copy_excludes_private_context_and_unrelated_records(self):
        self.assertIn('미제출', self.text)
        self.assertNotRegex(self.html, re.compile(
            r'private-review-1234|file:|/Users/|/home/|localhost|127\.0\.0\.1|egovframe-backport|'
            r'egov\.3|CVE-\d|phase\s*\d|(?:reviews|build|contribution)/|\.csv\b', re.I))

    def test_citations_pin_public_sources_to_commits_and_matching_coordinates(self):
        version, = re.findall(r'org\.springframework:spring-webmvc:(\d+\.\d+\.\d+-egov\.\d+)', self.text)
        self.assertIn(f'spring-webmvc-{version}-sources.jar', self.text)
        maven = 'https://maven.egovframe.go.kr/maven/org/springframework'
        module = f'{maven}/spring-webmvc/{version}/spring-webmvc-{version}'
        expected = {f'{module}.pom', f'{module}-sources.jar',
                    f'{maven}/spring-framework-bom/{version}/spring-framework-bom-{version}.pom'}
        references = set()
        for url in self.page.links:
            if url in expected:
                continue
            match = re.fullmatch(r'https://github\.com/eGovFramework/egovframe-runtime/blob/'
                                 r'[0-9a-f]{40}/(README\.md|pom\.xml)#L\d+(?:-L\d+)?', url)
            self.assertIsNotNone(match, url)
            references.add(match[1])
        self.assertEqual(references, {'README.md', 'pom.xml'})
        self.assertTrue(expected.issubset(self.page.links))


if __name__ == '__main__':
    unittest.main()
