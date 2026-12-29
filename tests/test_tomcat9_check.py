import unittest
from http.client import HTTPMessage

from tools import tomcat9_check, web_response


def listing(numbers=(4, 3, 2, 1), title='Default BBS List', name='Category Name'):
    rows = ''.join(f'<tr><td class="listtd">{n}</td><td align="center"><a href="detail">SAMPLE-{n:05d}</a></td>'
                   + '<td class="listtd">data</td>' * 4 + '</tr>' for n in numbers)
    return (f'<title>{title}</title><table><tr><th align="center">{name}</th></tr>'
            f'{rows}</table><div id="paging"><strong>12</strong></div>')


class Tomcat9CheckTest(unittest.TestCase):
    def test_same_language_in_title_and_column(self):
        korean = listing(title='기본 게시판 목록', name='카테고리명')
        tomcat9_check.check_list(korean, 'ko')
        tomcat9_check.check_list(listing(), 'en')
        for page in (korean, listing(name='카테고리명'), listing(title='기본 게시판 목록')):
            with self.subTest(page=page), self.assertRaisesRegex(ValueError, '언어'):
                tomcat9_check.check_list(page, 'en')
        with self.assertRaisesRegex(ValueError, '언어'):
            tomcat9_check.check_list(listing(), 'ko')

    def test_last_page_number_and_id_order_must_agree(self):
        for page in (listing((4, 2, 3, 1)), listing((4, 3, 2, 2)), listing((5, 4, 3, 2, 1)),
                     listing().replace('<strong>12</strong>', '<strong>11</strong>')):
            with self.subTest(page=page), self.assertRaisesRegex(ValueError, '마지막 쪽'):
                tomcat9_check.check_list(page, 'en')

    def test_only_session_id_goes_into_cookie_header(self):
        headers = HTTPMessage()
        headers['Set-Cookie'] = 'lang=en; Path=/sample'
        headers['Set-Cookie'] = 'JSESSIONID=ABC123; Path=/sample; HttpOnly'
        self.assertEqual(web_response.session_cookie(headers), 'JSESSIONID=ABC123')

    def test_cannot_reuse_empty_or_out_of_context_session(self):
        for value in ('JSESSIONID=; Path=/sample', 'JSESSIONID=ABC123; Path=/other', 'lang=en; Path=/sample'):
            headers = HTTPMessage()
            headers['Set-Cookie'] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'JSESSIONID'):
                web_response.session_cookie(headers)
