import socket
import unittest
from contextlib import closing
from http.client import HTTPConnection

from tools import tomcat10_check


RESULT = '''<title>기본 게시판 목록</title><form id="listForm"></form>
<p>검색 결과 <strong>1</strong>건</p>
<table><tbody><tr><td>1</td><td>SAMPLE-00001</td>
<td><a href="#">Runtime Environment</a></td><td>Foundation Layer</td>
<td>예</td><td>eGov</td></tr></tbody></table>
<ul><li>SAMPLE-00001 Foundation Layer</li></ul>'''


class Tomcat10CheckTest(unittest.TestCase):
    def test_mobile_card_and_count_cannot_mask_wrong_search_result(self):
        for changed in (RESULT.replace('SAMPLE-00001', 'SAMPLE-00002', 1),
                        RESULT.replace('Foundation Layer', 'Persistence Layer', 1),
                        RESULT.replace('<tr>', '<tr></tr><tr>')):
            with self.subTest(page=changed), self.assertRaisesRegex(ValueError, '목록 .*행'):
                tomcat10_check.check_list(changed, search=True, korean=True)

    def test_session_language_must_reach_both_title_and_usage_cell(self):
        with self.assertRaisesRegex(ValueError, '언어'):
            tomcat10_check.check_list(RESULT, search=True)
        with self.assertRaisesRegex(ValueError, '1행'):
            tomcat10_check.check_list(RESULT.replace('>예<', '>Yes<'), search=True, korean=True)

    def test_incomplete_table_is_a_cli_validation_error(self):
        with self.assertRaisesRegex(ValueError, '표 형식'):
            tomcat10_check.check_list(RESULT.replace('</tr>', ''), search=True, korean=True)

    def test_css_from_another_build_is_rejected_even_with_right_mime_type(self):
        reader, writer = socket.socketpair()
        with reader, writer, closing(HTTPConnection('localhost')) as client:
            reader.settimeout(1)
            client.sock = reader
            writer.sendall(b'HTTP/1.1 200 OK\r\nServer: run\r\nContent-Type: text/css\r\n'
                           b'Content-Length: 6\r\n\r\nbody{}')
            with self.assertRaisesRegex(ValueError, 'SHA-256.*egovframe.css'):
                tomcat10_check.check_assets(client, 'run', '<link href="/sample/css/egovframe.css">')
