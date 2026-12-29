"""두 예제의 수정 폼에서 필수 입력 검사와 저장하지 않은 변경의 재설정을 확인한다."""

from playwright.sync_api import Locator, expect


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
    description.fill('저장하지 않을 설명입니다.')
    use.select_option('N')
    if confirmation is not None:
        dismiss(save, 'confirm', confirmation)
        expect(name).to_have_value(draft)
    reset.click()
    expect(name).to_have_value(title)
    expect(description).to_have_value(body)
    expect(use).to_have_value('Y')
