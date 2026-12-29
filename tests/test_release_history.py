import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from tools import release_history as history


CARD = '''<div class="board-list-box"><ul><li>
<a href="/home/ntt/nttRead.do?pagerOffset=0&amp;searchKey=&amp;searchValue=&amp;menuNo=74&amp;bbsId=6&amp;nttId=1972">
<div class="cate"><strong>공지</strong></div>
<div class="subject"><p> 배포 <b>안내</b> &amp; 일정 </p></div>
<ul><li><b>작성자</b><p>비공개</p></li><li><b>작성일</b><p>2026-11-17</p></li>
<li><b>조회수</b><p>123</p></li></ul></a></li></ul></div>'''


class ReleaseHistoryTest(unittest.TestCase):
    def setUp(self):
        history.BUILD.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=history.BUILD)
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.before = root / 'before.json'
        self.after = root / 'after.json'
        self.data = {repo: [{'title': 'v5.0.0', 'date': '2026-05-18',
                            'url': f'https://github.com/eGovFramework/{repo}/releases/tag/v5.0.0'}]
                     for repo in history.REPOS}
        self.data['notices'] = history.notices(CARD)

    def test_only_public_fields_survive_and_pinned_repeats_do_not_change_snapshot(self):
        release = {'name': 'Beta 2', 'published_at': '2026-11-17T23:59:59Z', 'prerelease': True,
                   'html_url': 'https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2',
                   'body': '배포 본문', 'author': {'login': '비공개'}}
        items = self.data['egovframe-runtime']
        items.extend(history.releases(json.dumps([release])))
        history.snapshot(self.before, self.data)
        items.reverse()
        self.data['notices'] *= 2
        history.snapshot(self.after, self.data)
        self.assertEqual(self.before.read_bytes(), self.after.read_bytes())
        records = history.load(self.before)
        self.assertEqual(records['egovframe-runtime'][release['html_url']],
                         {'title': 'Beta 2', 'date': '2026-11-17', 'url': release['html_url']})
        notice = 'https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972'
        self.assertEqual(records['notices'], {notice: {'title': '배포 안내 & 일정', 'date': '2026-11-17', 'url': notice}})

    def test_date_title_and_url_changes_are_distinct_from_list_order(self):
        history.snapshot(self.before, self.data)
        self.data['egovframe-runtime'][0]['date'] = '2026-05-19'
        self.data['egovframe-web-sample'][0]['title'] = '정식 배포'
        notice = self.data['notices'][0]
        moved = dict(notice, url=notice['url'].replace('1972', '1973'))
        self.data['notices'] = [moved]
        history.snapshot(self.after, self.data)
        output = StringIO()
        with redirect_stdout(output):
            status = history.main(['compare', str(self.before), str(self.after), '--strict'])
        diff = json.loads(output.getvalue())
        self.assertEqual(status, 1)
        self.assertEqual(diff['notices'], {'missing': [notice], 'added': [moved], 'changed': []})
        self.assertEqual(diff['egovframe-runtime']['changed'][0]['before']['date'], '2026-05-18')
        self.assertEqual(diff['egovframe-web-sample']['changed'][0]['after']['title'], '정식 배포')

    def test_no_overwrite_or_comparison_with_damaged_snapshot(self):
        history.snapshot(self.before, self.data)
        original = self.before.read_bytes()
        self.data['notices'][0]['date'] = '2026-11-18'
        with self.assertRaises(FileExistsError):
            history.snapshot(self.before, self.data)
        self.assertEqual(self.before.read_bytes(), original)
        self.after.write_bytes(original.replace(b'2026-11-17', b'2026-11-18'))
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            history.compare(self.before, self.after)

    def test_invalid_notice_pages_never_publish_partial_history(self):
        for page in ('<html>점검 중</html>', CARD[:-6], CARD.replace('작성일', '수정일'),
                     CARD.replace('2026-11-17', '2026-02-30'), CARD.replace('/home/', '//example.org/home/'),
                     CARD + CARD.replace('배포', '수정')):
            with self.subTest(page=page), self.assertRaises(ValueError):
                self.data['notices'] = history.notices(page)
                history.snapshot(self.before, self.data)
            self.assertFalse(self.before.exists())
