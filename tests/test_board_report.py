import base64
import hashlib
import json
import shutil
import unittest
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import board_ci, board_report, web_sample
from tools.phase2 import ROOT


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.images = []
        self.links = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == 'img':
            self.images.append(dict(attrs))
        elif tag == 'a':
            self.links.append(dict(attrs)['href'])


class BoardReportTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.screens = Path(work.name) / 'private-board-test'
        self.output = Path(work.name) / 'report.html'
        self.screens.mkdir()
        for name in board_ci.SCREENS:
            shutil.copyfile(ROOT / 'verification/web-sample/screens' / name, self.screens / name)
        self.record = self.screens / 'result.json'
        self.war = hashlib.sha256(b'board-report-unit-test').hexdigest()
        board_ci.write_result(self.screens, self.war)
        self.result = json.loads(self.record.read_text(encoding='utf-8'))

    def save(self, result):
        self.record.write_text(json.dumps(result), encoding='utf-8')

    def test_offline_report_keeps_original_bytes_in_crud_order_without_paths(self):
        self.save(dict(self.result, screens=dict(reversed(self.result['screens'].items()))))
        board_report.write_report(self.screens, self.output)
        html = self.output.read_text(encoding='utf-8')
        page = Page(html)
        self.assertNotIn(str(self.screens.parent), html)
        self.assertNotRegex(html, r'private-board-test|file:|https?://|<script\b|/Users/|/home/')
        self.assertTrue(all(url.startswith('#') for url in page.links))
        self.assertIn(self.war, html)
        self.assertIn(web_sample.DEV.commit, html)
        self.assertIn('0건 / 0건', html)
        for name, image in zip(('list.png', 'create.png', 'detail.png', 'updated.png', 'deleted.png'),
                               page.images, strict=True):
            self.assertTrue(image['alt'])
            prefix, data = image['src'].split(',', 1)
            self.assertEqual(prefix, 'data:image/png;base64')
            self.assertEqual(base64.b64decode(data, validate=True), (self.screens / name).read_bytes())
            self.assertIn(self.result['screens'][name], html)

    def test_legacy_report_distinguishes_sample_tag_from_runtime_and_rejects_other_line(self):
        with self.assertRaises(ValueError):
            board_report.write_report(self.screens, self.output, 'line43')
        legacy = dict(self.result, sample=web_sample.SAMPLES[0].commit)
        self.save(dict(legacy, servlet_api_removed=False))
        board_report.write_report(self.screens, self.output, 'line43')
        html = self.output.read_text(encoding='utf-8')
        self.assertIn('v4.3.0', html)
        self.assertIn('4.3.2 파생본', html)
        self.assertIn('Tomcat 9', html)
        self.assertNotIn('개발본 5.1.0', html)
        self.assertIn('기준 WAR', html)
        self.save(dict(legacy, servlet_api_removed=True))
        board_report.write_report(self.screens, self.output, 'line43')
        trial = self.output.read_text(encoding='utf-8')
        self.assertIn('Servlet API 2종 제외', trial)
        self.assertNotIn('기준 WAR', trial)
        for ambiguous in (legacy, dict(legacy, servlet_api_removed='false')):
            self.save(ambiguous)
            with self.assertRaises(ValueError):
                board_report.write_report(self.screens, self.output, 'line43')

    def test_database_label_is_bound_to_the_correct_jdbc_driver(self):
        self.record.unlink()
        board_ci.write_result(self.screens, self.war, database='postgresql')
        result = json.loads(self.record.read_text(encoding='utf-8'))
        board_report.write_report(self.screens, self.output)
        html = self.output.read_text(encoding='utf-8')
        self.assertIn('임시 PostgreSQL', html)
        self.assertNotIn('내장 HSQLDB', html)
        for change in ({'database': 'mariadb'}, {'driver_sha256': '0' * 64}, {'schema': 1}):
            self.save(dict(result, **change))
            with self.assertRaises(ValueError):
                board_report.write_report(self.screens, self.output)

    def test_wrong_run_or_missing_evidence_never_publishes_partial_page(self):
        last = self.screens / 'deleted.png'
        shutil.copyfile(self.screens / 'updated.png', last)
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            board_report.write_report(self.screens, self.output)
        self.assertFalse(self.output.exists())
        last.unlink()
        with self.assertRaises(ValueError):
            board_report.write_report(self.screens, self.output)
        last.symlink_to(self.screens / 'updated.png')
        with self.assertRaises(ValueError):
            board_report.write_report(self.screens, self.output)
        last.unlink()
        shutil.copyfile(ROOT / 'verification/web-sample/screens/deleted.png', last)
        self.record.unlink()
        with self.assertRaises(ValueError):
            board_report.write_report(self.screens, self.output)

    def test_bad_schema_and_ambiguous_evidence_are_rejected(self):
        screens = self.result['screens']
        for field in self.result:
            with self.subTest(missing=field), self.assertRaises(ValueError):
                self.save({k: v for k, v in self.result.items() if k != field})
                board_report.write_report(self.screens, self.output)
        for change in ({'schema': True}, {'schema': 1.0}, {'sample': web_sample.SAMPLES[0].commit},
                       {'extra': 'local path'}, {'war_sha256': self.war.upper()}, {'war_sha256': self.war[1:]},
                       {'screens': list(screens)}, {'screens': dict(screens, extra=self.war)},
                       {'screens': {k: v for k, v in screens.items() if k != 'detail.png'}},
                       {'screens': {**screens, 'list.png': screens['deleted.png']}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.save({**self.result, **change})
                board_report.write_report(self.screens, self.output)
        self.record.write_text('{"schema":1,' + json.dumps(self.result)[1:], encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '중복'):
            board_report.write_report(self.screens, self.output)

    def test_rehashed_broken_png_is_not_an_image_even_with_valid_signature_and_end(self):
        path = self.screens / 'list.png'
        data = bytearray(path.read_bytes())
        data[data.index(b'IDAT') + 4] ^= 1
        path.write_bytes(data)
        self.result['screens'][path.name] = hashlib.sha256(data).hexdigest()
        self.save(self.result)
        with self.assertRaisesRegex(ValueError, 'PNG'):
            board_report.write_report(self.screens, self.output)
        self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
