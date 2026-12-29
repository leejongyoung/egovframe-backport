"""tools.board_ci가 기동한 Tomcat 9에서 v4.3.0 파생 예제의 카테고리를 검증한다."""

import argparse
import re
from pathlib import Path
from secrets import token_hex

from playwright.sync_api import Locator, Page, Response, expect, sync_playwright

from journeys import SEED_PREFIX, discard_edit, expect_seed_page


ROOT = 'http://127.0.0.1:18085/sample/'
LIST = ROOT + 'egovSampleList.do'


class Board:
    def __init__(self, page: Page, server_id: str, screenshots: Path):
        self.page = page
        self.server_id = server_id
        self.screenshots = screenshots
        self.marker = token_hex(5)
        self.table = page.locator('#listForm #table table')
        self.rows = self.table.locator('tr:has(td)')

    def capture(self, stage: str) -> None:
        self.page.screenshot(path=self.screenshots / f'{stage}.png', full_page=True, animations='disabled')

    def check(self, response: Response | None, *, post: bool = False) -> None:
        if not response or response.headers.get('server') != self.server_id:
            raise AssertionError('이번 시험에서 기동한 Tomcat의 응답이 아닙니다.')
        method = 'POST' if post else 'GET'
        if response.request.method != method or response.status not in ((302, 303) if post else (200,)):
            raise AssertionError(f'{response.url}: {response.request.method} {response.status}')

    def open_list(self) -> None:
        self.check(self.page.goto(ROOT))
        expect(self.table).to_be_visible()

    def follow(self, link: Locator, url: str) -> None:
        # 이 예제는 링크의 자바스크립트가 GET 폼을 제출한다. 쿼리만 제외하고 주소를 대조한다.
        with self.page.expect_response(lambda r: r.url.partition('?')[0] == url) as result:
            link.click()
        self.check(result.value)

    def search(self, keyword: str, *, count: int, by_id: bool = False) -> None:
        self.open_list()
        condition = '0' if by_id else '1'
        self.page.locator('#searchCondition').select_option(condition)
        self.page.locator('#searchKeyword').fill(keyword)
        self.follow(self.page.locator('a[href="javascript:fn_egov_selectList();"]'), LIST)
        expect(self.page.locator('#searchCondition')).to_have_value(condition)
        expect(self.page.locator('#searchKeyword')).to_have_value(keyword)
        expect(self.page.locator('#listForm #pageIndex')).to_have_value('1')
        expect(self.page.locator('#listForm #table th')).to_have_count(6)
        expect(self.rows).to_have_count(count)

    def pagination(self) -> None:
        self.search(SEED_PREFIX, count=10, by_id=True)
        expect_seed_page(self.rows, 1)
        paging = self.page.locator('#paging')
        self.follow(paging.get_by_role('link', name='2', exact=True), LIST)
        expect_seed_page(self.rows, 2)
        self.follow(self.rows.first.get_by_role('link'), ROOT + 'updateSampleView.do')
        form = self.page.locator('#detailForm')
        expect(form.locator('#id')).to_have_value('SAMPLE-00104')
        self.follow(form.locator('a[href="javascript:fn_egov_selectList();"]'), LIST)
        expect_seed_page(self.rows, 2)
        expect(paging.locator('strong')).to_have_text('2')

    def submit(self, action: str) -> None:
        function = 'delete' if action == 'delete' else 'save'
        with self.page.expect_response(lambda r: r.url.partition('?')[0] == LIST) as listing:
            with self.page.expect_response(ROOT + action + 'Sample.do') as saved:
                self.page.locator(f'#detailForm a[href="javascript:fn_egov_{function}();"]').click()
        self.check(saved.value, post=True)
        self.check(listing.value)
        expect(self.table).to_be_visible()

    def detail(self, title: str, body: str, use: str, record_id: str | None = None, *, by_title: bool = False) -> str:
        self.search(title if by_title else self.marker, count=1)
        cells = self.rows.locator('td')
        if record_id is None:
            record_id = cells.nth(1).inner_text().strip()
            if not re.fullmatch(r'SAMPLE-[0-9]{5}', record_id):
                raise AssertionError(f'등록한 카테고리 ID 형식 불일치: {record_id}')
        # 첫 열은 페이지 첫 행에서 총 건수다. ID 검색도 삭제 전에 같은 행을 찾아야 한다.
        expected = ['1', record_id, title, use, body, self.marker]
        expect(cells).to_have_text(expected)
        self.search(record_id, by_id=True, count=1)
        expect(cells).to_have_text(expected)
        self.follow(self.rows.get_by_role('link', name=record_id, exact=True), ROOT + 'updateSampleView.do')
        form = self.page.locator('#detailForm')
        expect(form.locator('#id')).to_have_value(record_id)
        expect(form.locator('#regUser')).to_have_value(self.marker)
        expect(form.locator('#name')).to_have_value(title)
        expect(form.locator('#description')).to_have_value(body)
        expect(form.locator('#useYn')).to_have_value(use)
        return record_id

    def exercise(self) -> None:
        title = f'등록한 분류 서울+東京 {self.marker}'
        revised = f'수정한 분류 {self.marker}'
        body = '등록한 카테고리 설명입니다.'
        edited = '설명을 바꾸고 사용하지 않도록 설정했습니다.'

        self.open_list()
        expect(self.rows.first).to_be_visible()
        self.capture('list')
        self.pagination()
        self.search(self.marker, count=0)
        self.follow(self.page.locator('a[href="javascript:fn_egov_addView();"]'), ROOT + 'addSample.do')
        self.page.locator('#name').fill(title)
        self.page.locator('#useYn').select_option('Y')
        self.page.locator('#description').fill(body)
        self.page.locator('#regUser').fill(self.marker)
        self.capture('create')
        self.submit('add')

        record_id = self.detail(title, body, 'Y')
        self.capture('detail')
        form = self.page.locator('#detailForm')
        discard_edit(form.locator('a[href="javascript:fn_egov_save();"]'),
                     form.locator('a[href="javascript:document.detailForm.reset();"]'), title, body)
        # 4.3에는 수정 확인창이 없다. 이름을 바꾸고 저장하지 않은 채 목록으로 나간다.
        form.locator('#name').fill(revised)
        self.follow(form.locator('a[href="javascript:fn_egov_selectList();"]'), LIST)
        expect(self.page.locator('#listForm #searchCondition')).to_have_value('0')
        expect(self.page.locator('#listForm #searchKeyword')).to_have_value(record_id)
        expect(self.rows.locator('td').nth(2)).to_have_text(title)
        self.detail(title, body, 'Y', record_id, by_title=True)
        self.page.locator('#name').fill(revised)
        self.page.locator('#description').fill(edited)
        self.page.locator('#useYn').select_option('N')
        self.submit('update')
        self.search(title, count=0)

        self.detail(revised, edited, 'N', record_id)
        self.capture('updated')
        self.submit('delete')
        self.search(self.marker, count=0)
        self.search(record_id, by_id=True, count=0)
        self.capture('deleted')
        print('카테고리명 필수 입력·재설정·저장 없이 목록 복귀·한글 이름 검색(수정 전 1건 → 수정 후 0건) 통과')
        print('ID 15건 쪽 이동·상세에서 두 번째 쪽 복귀·공백 설명 경고 통과')
        print(f'카테고리 {record_id}: 등록·조회·수정·재조회·삭제 통과, 삭제 후 Name 0건 / ID 0건')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--server-id', required=True, help='이번 임시 Tomcat Connector의 식별자')
    parser.add_argument('--screenshots', type=Path, required=True, help='화면 PNG 5개를 저장할 새 폴더')
    args = parser.parse_args()
    args.screenshots.mkdir()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome')
        try:
            page = browser.new_page(locale='ko-KR', viewport={'width': 1440, 'height': 1000}, service_workers='block')
            page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(ROOT) else route.abort())
            Board(page, args.server_id, args.screenshots).exercise()
        finally:
            browser.close()


if __name__ == '__main__':
    main()
