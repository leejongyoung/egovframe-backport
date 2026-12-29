"""두 예제의 초기 자료 검색과 저장하지 않은 변경을 확인한다."""

from playwright.sync_api import Locator, expect


SEED_PREFIX = 'SAMPLE-001'


def expect_seed_page(rows: Locator, index: int, unit: int = 10) -> None:
    # 내장 HSQLDB에서 이 접두어에 해당하는 15건은 ID 내림차순으로 114부터 100까지다.
    form = rows.page.locator('#listForm')
    expect(form.locator('#searchCondition')).to_have_value('0')
    expect(form.locator('#searchKeyword')).to_have_value(SEED_PREFIX)
    expect(form.locator('#pageIndex')).to_have_value(str(index))
    first = 114 - (index - 1) * unit
    ids = [f'SAMPLE-{number:05d}' for number in range(first, max(first - unit, 99), -1)]
    expect(rows.locator('td:nth-child(2)')).to_have_text(ids)


def dismiss(control: Locator, kind: str, *words: str) -> None:
    page = control.page
    page.once('dialog', lambda dialog: dialog.dismiss())
    with page.expect_event('dialog') as opened:
        control.click()
    dialog = opened.value
    if dialog.type != kind or not all(word in dialog.message for word in words):
        raise AssertionError(f'예상과 다른 대화상자: {dialog.type} {dialog.message}')


def discard_edit(save: Locator, reset: Locator, title: str, body: str, *, confirmation: str | None = None) -> None:
    form = save.page.locator('#detailForm')
    name = form.locator('#name')
    description = form.locator('#description')
    use = form.locator('#useYn')
    name.clear()
    dismiss(save, 'alert', '카테고리명', '필수')
    expect(name).to_be_focused()

    draft = f'임시 {title}'
    name.fill(draft)
    description.fill('   ')
    dismiss(save, 'alert', '설명', '필수')
    expect(description).to_be_focused()
    expect(name).to_have_value(draft)

    description.fill('저장하지 않을 설명입니다.')
    use.select_option('N')
    if confirmation is not None:
        dismiss(save, 'confirm', confirmation)
        expect(name).to_have_value(draft)
    reset.click()
    expect(name).to_have_value(title)
    expect(description).to_have_value(body)
    expect(use).to_have_value('Y')
