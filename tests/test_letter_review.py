import unittest
from collections import Counter

from tools import briefs, catalog, letter_review, review_packet
from tools.document_reviews import LETTER


class LetterReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.letter = (catalog.ROOT / LETTER).read_text(encoding='utf-8')
        cls.proposal = (catalog.ROOT / letter_review.PROPOSAL).read_text(encoding='utf-8')
        cls.report = review_packet.report()

    def test_letter_links_are_a_subset_of_distinct_report_destinations(self):
        destinations = {url for _, url in briefs.LINK.findall(self.letter)}
        report = letter_review.check_report(self.report, catalog.ROOT)
        self.assertLess(destinations, {url.decode() for url in report})
        self.assertEqual(letter_review.check(), len(report))

    def test_allowed_urls_cannot_be_swapped_or_used_for_another_role(self):
        for altered in (self.letter.replace('[소스 JAR]', '[바이너리 JAR]'),
                        self.letter.replace('-sources.jar)', '.jar)'),
                        self.letter.replace('#L508-L514', '#L73')):
            with self.subTest(letter=altered), self.assertRaisesRegex(ValueError, '링크'):
                letter_review.check_letter(altered.encode())

    def test_titles_and_claims_cannot_contradict_valid_links(self):
        for before, after in (('실행환경 5.1', '실행환경 4.3'), ('`v5.1.0-Beta-2`', '`v5.1.0`'),
                              ('관리 버전은', '설치 버전은'), ('판단하지 않겠습니다.', '확인했습니다.'),
                              ('감사합니다.', '211개 모듈 전체의 공식 지원을 확인했습니다.')):
            with self.subTest(before=before), self.assertRaisesRegex(ValueError, '문의문'):
                letter_review.check_letter(self.letter.replace(before, after).encode())

    def test_routes_distinguish_reading_faq_from_posting_and_stop_on_resolution(self):
        for before, after in (('menuNo=69', 'menuNo=68'), ('egovframesupport@', 'support@'),
                              ('해결됐으면 중단합니다.', ''), ('동시 전달하지 않습니다.', '동시 전달합니다.'),
                              ('(issue-503.md)', '(center-letter.md)')):
            with self.subTest(before=before), self.assertRaisesRegex(ValueError, '문의 경로'):
                letter_review.check_channels(self.proposal.replace(before, after))

    def test_changed_report_numbers_or_mislabelled_jar_need_review_even_with_new_receipt(self):
        for before, after in (('211건', '212건'), ('>바이너리</a>', '>소스</a>'),
                              ('실제 컴파일 입력과 어디까지 같은가요?', '실제 컴파일 입력입니다.')):
            with self.subTest(before=before), self.assertRaisesRegex(ValueError, '종합 기술보고서'):
                letter_review.check_report(self.report.replace(before.encode(), after.encode()), catalog.ROOT)

    def test_wrapped_link_cannot_hide_lost_or_extra_pdf_destination(self):
        source = f'{briefs.ARTIFACT}-sources.jar'.encode()
        binary = f'{briefs.ARTIFACT}.jar'.encode()
        expected = Counter((source, binary))

        def annotation(url):
            return b'<</Subtype /Link /A <</S /URI\n/URI (' + url + b')>>>>\n'

        wrapped = annotation(source) * 2 + annotation(binary)
        letter_review.check_uris(wrapped, expected)
        for changed in (wrapped.replace(binary, source), wrapped + annotation(binary + b'?extra'),
                        wrapped.replace(b'/S /URI', b'/S /GoTo')):
            with self.subTest(pdf=changed), self.assertRaisesRegex(ValueError, 'PDF 링크'):
                letter_review.check_uris(changed, expected)
