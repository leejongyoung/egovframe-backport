#!/usr/bin/env -S uv run --no-project --with playwright
"""로컬 Tomcat의 샘플 게시판을 설치된 Google Chrome으로 검증한다."""

import argparse
from pathlib import Path
from secrets import token_hex

from playwright.sync_api import Page, expect, sync_playwright

from journeys import SEED_PREFIX, discard_edit, dismiss, expect_seed_page


ROOT = "http://127.0.0.1:18085/sample/"


def filter_list(page: Page, keyword: str, *, by_id: bool) -> None:
    condition = "0" if by_id else "1"
    page.locator("#searchCondition").select_option(condition)
    page.locator("#searchKeyword").fill(keyword)
    page.locator('button[onclick="sampleSearch()"]').click()
    expect(page).to_have_url(ROOT + "egovSampleList.do")
    expect(page.locator("#searchCondition")).to_have_value(condition)
    expect(page.locator("#searchKeyword")).to_have_value(keyword)


def search(page: Page, keyword: str, *, by_id: bool = False, count: int) -> None:
    # 직전 저장 결과나 Flash Attribute가 아닌 새 목록에서 다시 조회한다.
    page.goto(ROOT)
    filter_list(page, keyword, by_id=by_id)
    expect(page.locator(".search-result-count strong")).to_have_text(str(count))
    expect(page.locator(".sample-list-table tbody tr")).to_have_count(count)
    if count == 0:
        expect(page.locator(".sample-list-empty")).to_be_visible()


def pagination(page: Page) -> None:
    rows = page.locator(".sample-list-table tbody tr")
    unit = page.locator("#listForm #pageUnit")

    def check(index: int, size: int) -> None:
        expect_seed_page(rows, index, size)
        expect(unit).to_have_value(str(size))
        expect(page.locator(".search-result-count strong")).to_have_text("15")

    filter_list(page, SEED_PREFIX, by_id=True)
    check(1, 10)
    page.locator("#paging a.next").click()
    check(2, 10)
    # 표시 건수 변경은 검색 조건을 유지하되 첫 쪽부터 다시 보여야 한다.
    unit.select_option("5")
    check(1, 5)
    page.locator("#paging").get_by_role("link", name="3", exact=True).click()
    check(3, 5)
    rows.first.get_by_role("link").click()
    expect(page.locator("#detailForm #id")).to_have_value("SAMPLE-00104")
    page.locator('button[onclick="sampleList()"]').click()
    check(3, 5)
    expect(page.locator("#paging .next.disabled")).to_be_visible()


def submit(page: Page, action: str) -> None:
    page.once("dialog", lambda dialog: dialog.accept() if dialog.type == "confirm" else dialog.dismiss())
    with page.expect_response(ROOT + action.lower() + "Sample.do") as saved:
        page.locator(f'button[onclick="sample{action}()"]').click()
    response = saved.value
    if response.request.method != "POST" or response.status not in (302, 303):
        raise AssertionError(f"{response.url}: {response.request.method} {response.status}")
    expect(page).to_have_url(ROOT)
    expect(page.locator("#listForm")).to_be_visible()


def detail(page: Page, user: str, title: str, body: str, use: str, record_id: str | None = None,
           *, by_title: bool = False) -> str:
    search(page, title if by_title else user, count=1)
    row = page.locator(".sample-list-table tbody tr")
    cells = row.locator("td")
    if record_id is None:
        record_id = cells.nth(1).inner_text().strip()
        if not record_id:
            raise AssertionError("등록한 게시글의 ID가 없습니다.")
    expect(cells.nth(1)).to_have_text(record_id)
    expect(cells.nth(3)).to_have_text(body)
    expect(cells.nth(5)).to_have_text(user)
    row.get_by_role("link", name=title, exact=True).click()
    expect(page).to_have_url(ROOT + "updateSampleView.do")
    expect(page.locator("#detailForm #id")).to_have_value(record_id)
    expect(page.locator("#regUser")).to_have_value(user)
    expect(page.locator("#name")).to_have_value(title)
    expect(page.locator("#description")).to_have_value(body)
    expect(page.locator("#useYn")).to_have_value(use)
    return record_id


def board(page: Page, screenshots: Path, *, crud_only: bool = False) -> None:
    def capture(stage: str) -> None:
        page.screenshot(path=screenshots / f"{stage}.png", full_page=True, animations="disabled")

    user = token_hex(5)
    title = f"검증용 게시글 {user}" if crud_only else f"검증용 서울+東京 {user}"
    revised = f"수정한 검증 게시글 {user}"
    body = "등록한 게시글의 내용을 다시 조회합니다."
    edited = "수정한 제목과 본문, 사용 여부를 다시 조회합니다."

    page.goto(ROOT)
    expect(page.locator(".sample-list-table")).to_be_visible()
    capture("list")
    if not crud_only:
        pagination(page)
    search(page, user, count=0)
    page.locator('button[onclick="sampleCreate()"]').click()
    expect(page).to_have_url(ROOT + "addSampleView.do")
    page.locator("#name").fill(title)
    page.locator("#useYn").select_option("Y")
    page.locator("#description").fill(body)
    page.locator("#regUser").fill(user)
    capture("create")
    submit(page, "Add")

    record_id = detail(page, user, title, body, "Y")
    capture("detail")
    if not crud_only:
        discard_edit(page.locator('button[onclick="sampleUpdate()"]'),
                     page.locator('button[onclick="sampleReset()"]'), title, body,
                     confirmation="수정하시겠습니까?")
        expect(page.locator("#textCount")).to_have_text(str(len(body)))
        # 취소한 수정이 저장되지 않았는지 새 목록에서 한글 이름으로 다시 연다.
        detail(page, user, title, body, "Y", record_id, by_title=True)
    page.locator("#name").fill(revised)
    page.locator("#description").fill(edited)
    page.locator("#useYn").select_option("N")
    submit(page, "Update")
    if not crud_only:
        search(page, title, count=0)

    # 같은 ID와 작성자, 수정한 내용까지 확인한 상세 화면에서만 삭제한다.
    detail(page, user, revised, edited, "N", record_id)
    if not crud_only:
        dismiss(page.locator('button[onclick="sampleDelete()"]'), 'confirm', '삭제하시겠습니까?')
        expect(page.locator("#detailForm #id")).to_have_value(record_id)
        # 취소 직후의 폼이 아니라 새 목록과 상세에서 저장된 값을 다시 확인한다.
        detail(page, user, revised, edited, "N", record_id, by_title=True)
    capture("updated")
    submit(page, "Delete")
    search(page, user, count=0)
    search(page, record_id, by_id=True, count=0)
    capture("deleted")
    if not crud_only:
        print("카테고리명 필수 입력·수정 취소·재설정·한글 이름 검색(수정 전 1건 → 수정 후 0건) 통과")
        print("ID 15건 쪽 이동·표시 건수 변경·목록 복귀·공백 설명 경고·삭제 취소 후 재조회 통과")
    print(f"게시글 {record_id}: 등록·조회·수정·재조회·삭제 및 삭제 후 검색 통과 ({screenshots})")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", type=Path, required=True, help="화면 PNG 5개를 저장할 폴더")
    parser.add_argument("--crud-only", action="store_true", help="서버 DB 검증용: 기존 등록·조회·수정·삭제만 실행")
    args = parser.parse_args()
    args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        try:
            page = browser.new_page(locale="ko-KR", viewport={"width": 1440, "height": 1000}, service_workers="block")
            page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(ROOT) else route.abort())
            board(page, args.screenshots, crud_only=args.crud_only)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
