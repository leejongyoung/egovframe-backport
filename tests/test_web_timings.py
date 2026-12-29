import socket
import tempfile
import unittest
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from tools import web_response, web_timings


def listing(numbers=range(114, 104, -1)):
    rows = ''.join(f'<tr><td>{n}</td><td><a href="select">SAMPLE-{n:05d}</a></td>'
                   '<td>Runtime Environment&nbsp;</td><td>Y&nbsp;</td>'
                   '<td>Integration Layer&nbsp;</td><td>eGov&nbsp;</td></tr>' for n in numbers)
    return ('<form id="listForm" action="/sample/;jsessionid=one">'
            '<table border="0"><tr><th>No</th><th>ID</th><th>명칭</th><th>사용</th>'
            f'<th>설명</th><th>등록자</th></tr>{rows}</table>'
            '<script>fn_egov_selectList(); fn_egov_addView()</script></form>').encode()


class WebTimingsTest(unittest.TestCase):
    def exchange(self, page, *, server='this-run', status=200, extra=0, kind='text/html; charset=UTF-8'):
        # 네트워크에 연결하거나 수신 포트를 열지 않고 HTTPConnection의 실제 직렬화와 본문 읽기를 거친다.
        reader, writer = socket.socketpair()
        with reader, writer, closing(HTTPConnection('localhost')) as client:
            reader.settimeout(1)
            writer.settimeout(1)
            client.sock = reader
            writer.sendall((f'HTTP/1.1 {status} Response\r\nServer: {server}\r\nContent-Type: {kind}\r\n'
                            f'Content-Length: {len(page) + extra}\r\n\r\n').encode() + page)
            writer.shutdown(socket.SHUT_WR)
            web_timings.request(client, 'this-run')
            return writer.recv(1024).split(b'\r\n', 1)[0]

    def test_get_only_first_list_despite_session_in_form(self):
        self.assertEqual(self.exchange(listing()), b'GET /sample/egovSampleList.do HTTP/1.1')

    def test_another_tomcat_or_redirect_cannot_supply_a_valid_page(self):
        for options in ({'server': 'previous-run'}, {'status': 302}):
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, 'Tomcat'):
                self.exchange(listing(), **options)

    def test_plain_text_copy_is_not_a_renderable_list(self):
        with self.assertRaisesRegex(ValueError, 'HTML'):
            self.exchange(listing(), kind='text/plain; charset=utf-8')

    def test_complete_table_cannot_mask_truncated_response(self):
        with self.assertRaisesRegex(ValueError, '전송 중단'):
            self.exchange(listing(), extra=1)

    def test_oversized_html_cannot_hide_behind_valid_table(self):
        page = listing()
        with patch.object(web_response, 'LIMIT', len(page) - 1), self.assertRaisesRegex(ValueError, '초과'):
            self.exchange(page)

    def test_markers_without_full_page_do_not_count(self):
        for numbers in ([], range(114, 105, -1), range(114, 103, -1)):
            with self.subTest(numbers=numbers), self.assertRaisesRegex(ValueError, '행 수'):
                web_timings.check_list(listing(numbers))

    def test_matching_count_and_endpoints_do_not_mask_middle_row_changes(self):
        page = listing()
        for changed in (page.replace(b'SAMPLE-00110', b'SAMPLE-00109'),
                        page.replace(b'110</td>', b'111</td>'),
                        page.replace(b'Integration Layer', b'Other Layer'),
                        page.replace(b'<td>Y', b'<td>N')):
            with self.assertRaisesRegex(ValueError, '값 또는 순서'):
                web_timings.check_list(changed)

    def test_launch_time_counts_against_first_response_deadline(self):
        elapsed = (web_timings.STARTUP_SECONDS + 1) * 1_000_000_000
        with patch('time.perf_counter_ns', return_value=elapsed), self.assertRaisesRegex(TimeoutError, '기동'):
            web_timings.warmup(None, 'this-run', None, 0)

    def test_rss_is_one_positive_kib_value_not_a_total_or_placeholder(self):
        for raw in (b'', b'0', b'-1', b'2.5', b'12000\n30000\n', b'RSS\n12000'):
            with self.subTest(raw=raw), patch('subprocess.check_output', return_value=raw):
                with self.assertRaisesRegex(ValueError, 'RSS'):
                    web_timings.process_rss_kib(123)
        with patch('subprocess.check_output', return_value=b'  12456\n'):
            self.assertEqual(web_timings.process_rss_kib(123), 12456)

    def test_report_keeps_observation_order_and_uses_median_not_mean(self):
        report = web_timings.render('1.8.0', '9.0.125', [
            ('기준', 'a' * 64, web_timings.Measurement(3020.25, 100000, [3, 1, 150, 2, 4], 110000)),
            ('제외', 'b' * 64, web_timings.Measurement(4000, 105000, [2, 6, 3, 8, 7], 102000)),
        ])
        self.assertIn('| 기준 | 3020.250 | 100000 | 110000 |', report)
        self.assertIn('| 제외 | 4000.000 | 105000 | 102000 |', report)
        self.assertIn('3.000, 1.000, 150.000, 2.000, 4.000 | 1.000 | 3.000 | 150.000 | `' + 'a' * 64, report)
        self.assertIn('| 2.000 | 6.000 | 8.000 | `' + 'b' * 64, report)

    def test_old_report_and_war_are_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            war = home / 'baseline.war'
            report = home / 'results.md'
            for output in (war, report):
                output.write_bytes(b'keep')
                with self.assertRaisesRegex(ValueError, '새 .md'):
                    web_timings.run(home, war, home / 'trial.war', output)
                self.assertEqual(output.read_bytes(), b'keep')
