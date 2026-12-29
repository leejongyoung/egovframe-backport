import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from shutil import copyfile

from tools import briefs, catalog, letter_review, maven_changes, provenance, review_packet, supplier_reply
from tools.document_reviews import LETTER


class LetterReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.letter = (catalog.ROOT / LETTER).read_text(encoding='utf-8')
        cls.proposal = (catalog.ROOT / letter_review.PROPOSAL).read_text(encoding='utf-8')
        cls.supplier = (catalog.ROOT / letter_review.SUPPLIER).read_text(encoding='utf-8')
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
                              ('(issue-503.md)', '(center-letter.md)'),
                              ('비공개 보장 채널이라는 뜻이 아닙니다.', '비공개 보장 채널입니다.'),
                              ('다른 문의와 분리합니다.**', '다른 문의와 분리합니다.** support@example.org'),
                              ('[FAQ 0944]', '[추가 접수](https://example.org) [FAQ 0944]')):
            with self.subTest(before=before), self.assertRaisesRegex(ValueError, '문의 경로'):
                letter_review.check_channels(self.proposal.replace(before, after))

    def test_swapped_source_and_binary_hashes_fail_in_either_evidence_table(self):
        source, binary = (line.split('`')[1] for line in self.proposal.splitlines()
                          if line.startswith(('| [소스 JAR]', '| [바이너리 JAR]')))

        def swap(text):
            return text.replace(source, 'TEMP').replace(binary, source).replace('TEMP', binary)

        for proposal, supplier in ((swap(self.proposal), self.supplier), (self.proposal, swap(self.supplier))):
            with self.subTest(proposal_changed=proposal != self.proposal), self.assertRaisesRegex(ValueError, 'SHA-256'):
                letter_review.check_evidence(catalog.ROOT, proposal, supplier)

    def test_technical_tables_bind_each_role_link_and_hash_to_its_group(self):
        source, binary = (line for line in self.supplier.splitlines()
                          if line.startswith(('| M43 | [소스 JAR]', '| M43 | [기본 JAR]')))
        source_hash, binary_hash = source.split('`')[1], binary.split('`')[1]
        for before, after in (('| V43 |', '| M43 |'), ('| M51 | [MVC POM]', '| M51 | [루트 POM]'),
                              (source, source.replace('-sources.jar)', '.jar)')),
                              (source, source.replace('https://', 'http://')),
                              (source, source + '\n' + source), (binary + '\n', ''),
                              (source + '\n' + binary, source.replace(source_hash, binary_hash) + '\n'
                               + binary.replace(binary_hash, source_hash))):
            with self.subTest(before=before, after=after), self.assertRaisesRegex(ValueError, '기술 문의'):
                letter_review.check_supplier_tables(catalog.ROOT, self.supplier.replace(before, after, 1))

    def test_root_poms_cannot_trade_tables_even_with_correct_links_and_hashes(self):
        first, second = (line for line in self.supplier.splitlines() if line.startswith('| 실행환경 | [루트 POM]'))
        changed = self.supplier.replace(first, 'TEMP').replace(second, first).replace('TEMP', second)
        with self.assertRaisesRegex(ValueError, '기술 문의'):
            letter_review.check_evidence(catalog.ROOT, self.proposal, changed)

    def test_wrong_bom_or_stale_letter_cannot_back_the_checklist(self):
        for before, after in ((letter_review.BOM, letter_review.POM), (letter_review.LETTER_SHA256, '0' * 64),
                              (briefs.GAV, 'org.egovframe.rte:egovframe-rte-ptl-mvc:5.1.0')):
            with self.subTest(before=before), self.assertRaisesRegex(ValueError, '문의 근거'):
                letter_review.check_evidence(catalog.ROOT, self.proposal, self.supplier.replace(before, after))

    def test_checklist_cannot_redirect_support_or_mark_pending_decisions_done(self):
        for before, after in (('menuNo=69', 'menuNo=68'), ('[최종 승인](approval.md)', '[최종 승인](proposal.md)'),
                              ('한 곳만 검토합니다.', '동시 전달합니다.'), ('--require-approved', ''),
                              ('- [ ] **결정:', '- [x] **결정:')):
            with self.subTest(before=before), self.assertRaisesRegex(ValueError, '점검표'):
                letter_review.check_checklist(self.supplier.replace(before, after))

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


class DispatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.history = self.root / 'history'
        self.history.mkdir()
        self.target = self.root / 'build/packet'
        for name in (letter_review.SUPPLIER, 'artifacts/build-inputs.json'):
            (self.root / name).parent.mkdir()
            copyfile(catalog.ROOT / name, self.root / name)
        self.lock, pins = maven_changes.supplier_scope(self.root)
        self.rows = {url: {'sha256': pin.sha256, 'bytes': pin.size} for url, pin in pins.items()}
        self.cached = self.store('cache')
        self.online = self.store('online')

    def store(self, source):
        raw = provenance.encode({'version': 1, 'source': source, 'lock': self.lock, 'receipts': self.rows})
        digest = provenance.fingerprint(raw)['sha256']
        (self.history / f'{digest}.json').write_bytes(raw)
        return digest

    def test_reply_slots_use_observed_file_roles_without_treating_a_root_as_a_reply(self):
        letter_review.dispatch(self.root, self.target, self.history, self.cached, self.online)
        inventory = json.loads((self.target / 'inventory.json').read_bytes())
        letter = inventory['letter']
        raw = (self.target / letter['path']).read_bytes()
        self.assertEqual(provenance.fingerprint(raw)['sha256'], letter['sha256'])
        self.assertNotIn('내부용'.encode(), raw)
        questions = inventory['questions']
        self.assertEqual([[r['id'] for r in item['requests']] for item in questions], [['V43', 'M43'], ['M51']])
        slots = {}
        references = []
        for question in questions:
            root, = question['reference']['files']
            self.assertNotIn('reply_slots', root)
            references.append(root['url'])
            for request in question['requests']:
                self.assertIn(request['gav'].encode(), raw)
                for item in request['files']:
                    slots[item['url']] = (item['bytes'], item['sha256'], item['reply_slots'])
        self.assertEqual(slots, {url: (pin.size, pin.sha256, list(supplier_reply.ROUNDS[pin.gav[1:]]))
                                 for url, pin in supplier_reply.scope().items()})
        self.assertEqual(set(references), self.rows.keys() - slots.keys())

    def test_mutually_stale_observations_and_wrong_sources_cannot_publish_drafts(self):
        source = next(url for url in self.rows if url.endswith('-sources.jar'))
        binary = source.removesuffix('-sources.jar') + '.jar'
        self.rows[source], self.rows[binary] = self.rows[binary], self.rows[source]
        for cached, online in ((self.online, self.cached), (self.store('cache'), self.store('online'))):
            with self.subTest(cached=cached), self.assertRaisesRegex(ValueError, '관측'):
                letter_review.dispatch(self.root, self.target, self.history, cached, online)
            self.assertFalse(self.target.exists())

    def test_unchanged_tables_cannot_back_questions_with_exchanged_coordinates(self):
        supplier = self.root / letter_review.SUPPLIER
        text = supplier.read_text(encoding='utf-8')
        first, second = 'org.egovframe.rte.ptl.mvc:4.3.2', 'egovframe-rte-ptl-mvc:5.1.0'
        supplier.write_text(text.replace(first, 'TEMP', 1).replace(second, first, 1).replace('TEMP', second, 1),
                            encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '질문과 요청 파일'):
            letter_review.dispatch(self.root, self.target, self.history, self.cached, self.online)

    def test_recheck_detects_changed_prose_even_if_old_letter_and_inventory_still_agree(self):
        args = self.root, self.target, self.history, self.cached, self.online
        letter_review.dispatch(*args)
        letter_review.dispatch(*args, verify=True)
        letter = self.target / 'inquiry.md'
        old = letter.read_bytes()
        supplier = self.root / letter_review.SUPPLIER
        supplier.write_bytes(supplier.read_bytes().replace(old, old + '추가 질문입니다.\n'.encode(), 1))
        with self.assertRaisesRegex(ValueError, 'inquiry.md'):
            letter_review.dispatch(*args, verify=True)
        self.assertEqual(letter.read_bytes(), old)
