import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tools import notice_drift as drift
from tools.reconcile import load_csv


# 원문·설명은 저장하지 않고 원장 행에 게시물의 문단·목록 구조만 입힌다.
def page(source):
    notice = source == 'notice'
    rows = load_csv('history/official.csv' if notice else 'history/faq.csv')
    parts = ['<html><body><p>- 메뉴 CVE-2026-40984(High)</p><div class="view-body"><div>',
             '<p>요약 CVE-2026-110879</p>']
    titles = (('1. 실행환경 v5.1.0 (Beta-2) 배포', '2. 실행환경 v4.3.2 배포') if notice else
              ('■ 실행환경 v5.1.0 (beta 2) 적용 방법', '■ 실행환경 v4.3.2 적용 방법'))
    headings = {
        'egov.1': '(1) 보안 백포팅으로 해소된 취약점 목록(-egov.1 적용, {}건)',
        'egov.2': '(2) 보안 백포팅으로 해소된 취약점 목록(-egov.2 적용, {}건)',
        'dependency': '(3) 의존 라이브러리 버전 변경으로 해소된 취약점 목록({}건)',
    } if notice else {
        'egov.2': '* 보안 백포팅으로 해소된 취약점(-egov.2 적용, {}건)',
        'dependency': '* 의존 라이브러리 버전 변경으로 해소한 취약점({}건)',
    }
    for line, title in zip(('5.1.0-Beta-2', '4.3.2'), titles):
        parts.append(f'<p><strong>{title}</strong><br>')
        for stage, heading in headings.items():
            items = [f'&nbsp;- <b>{row.project}</b> {cve}({row.severity.title()})'
                     for (release, cve), row in rows.items() if line == release and stage == row.stage]
            parts.append(f'<strong>{heading.format(len(items))}</strong><br />')
            for item in items:
                parts.append(item + ('<br>' if notice else ' : 참고 CVE-2024-38820<br>'))
        parts.append('</p>')
    parts.append('</div></div></body></html>')
    return ''.join(parts)


class NoticeDriftTests(unittest.TestCase):
    def setUp(self):
        self.pages = {source: page(source) for source in ('notice', 'faq')}

    def test_same_count_edits_in_both_documents_do_not_cancel(self):
        for source, raw in self.pages.items():
            self.pages[source] = raw.replace('CVE-2026-47834(Medium)', 'CVE-2026-47834(High)')
        result = drift.observe(self.pages.__getitem__)
        for source in self.pages:
            change, = result[source]['changes']
            self.assertEqual((change['line'], change['cve']), ('5.1.0-Beta-2', 'CVE-2026-47834'))
            self.assertEqual((change['ledger']['severity'], change['observed']['severity']), ('MEDIUM', 'HIGH'))
        self.assertEqual(result['reviewed']['status'], 'retained')

    def test_previous_stage_and_replaced_key_are_not_lost(self):
        self.pages['notice'] = self.pages['notice'].replace('CVE-2026-59270', 'CVE-2026-99999')
        result = drift.observe(self.pages.__getitem__)
        old, new = result['notice']['changes']
        self.assertIsNone(old['observed'])
        self.assertEqual(old['ledger']['stage'], 'egov.1')
        self.assertIsNone(new['ledger'])
        self.assertEqual(new['observed']['project'], 'Spring Security')
        self.assertEqual(result['faq']['status'], 'unchanged')

    def test_notice_correction_with_consistent_total_is_a_change(self):
        self.pages['notice'] = self.pages['notice'].replace('31건)</strong>', '32건)</strong><br>'
                                                          '- Micrometer CVE-2026-40984(High)', 1)
        result = drift.observe(self.pages.__getitem__)
        self.assertEqual(result['notice']['status'], 'changed')
        change, = result['notice']['changes']
        self.assertEqual((change['line'], change['cve']), ('5.1.0-Beta-2', 'CVE-2026-40984'))
        self.assertEqual(result['reviewed']['status'], 'changed')

    def test_blocked_truncated_malformed_or_duplicate_is_not_a_deletion(self):
        for source, raw in self.pages.items():
            other = 'faq' if source == 'notice' else 'notice'
            for invalid in ('<html>점검 중</html>', raw.split('2. 실행환경')[0].split('■ 실행환경 v4')[0],
                            raw.removesuffix('</html>'), raw.replace('1건)</strong>', '7건)</strong>'),
                            raw.replace('CVE-2026-47834', 'CVE-2026-47842'), raw.replace('(High)', '(Unknown)'),
                            raw.replace('<div class="view-body">', '<div>')):
                with self.subTest(source=source):
                    result = drift.observe({source: invalid, other: self.pages[other]}.__getitem__)
                    self.assertEqual(result[source]['status'], 'unknown')
                    self.assertNotIn('changes', result[source])
                    self.assertEqual(result[other]['status'], 'unchanged')
                    self.assertEqual(result['reviewed']['status'], 'unknown')

    def test_strict_offline_replay_separates_reviewed_difference_and_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            notice, faq = (Path(directory) / name for name in ('notice.html', 'faq.html'))
            notice.write_text(self.pages['notice'], encoding='utf-8')
            for raw, expected, status in ((self.pages['faq'], 0, 'retained'), ('', 1, 'unknown')):
                faq.write_text(raw, encoding='utf-8')
                output = io.StringIO()
                with redirect_stdout(output):
                    code = drift.main(['--html', str(notice), str(faq), '--strict'])
                self.assertEqual((code, json.loads(output.getvalue())['reviewed']['status']), (expected, status))


if __name__ == '__main__':
    unittest.main()
