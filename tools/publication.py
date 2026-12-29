"""검토용 ZIP 원문, 별도 README PR 문안과 센터 문의문의 공개 범위를 오프라인으로 점검한다."""

import argparse
import re
from pathlib import Path

from . import briefs, catalog, submission
from .document_reviews import LETTER, PR, SEPARATE, regular_file

PATCH = 'contribution/runtime-readme.patch'
MAIN = f'{briefs.RUNTIME}/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31'
SETUP = f'{MAIN}/README.md#L202-L215'
BRIEF_LINKS = {*briefs.EXAMPLE, *briefs.QUESTIONS}
# 호스트만으로 허용하지 않는다. 같은 GitHub의 비공개 저장소나 추가 쿼리도 제외한다.
LINKS = {
    PATCH: set(briefs.EXAMPLE),
    'contribution/brief.ko.md': BRIEF_LINKS,
    'contribution/brief.en.md': BRIEF_LINKS,
    'contribution/issue-503.md': {*briefs.EXAMPLE, SETUP, f'{briefs.ARTIFACT}.jar'},
    'contribution/issue-505.md': {
        f'{briefs.POM}#L73-L93',
        f'{MAIN}/README.md#L152', f'{MAIN}/Parent/org.egovframe.boot.starter.parent/pom.xml#L21-L25',
        'https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now',
        'https://spring.io/support-policy/',
        'https://spring.io/blog/2026/12/17/spring-boot-4-0-11-available-now',
        'https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide',
        *(f'https://spring.io/security/cve-2026-{number}/' for number in (59411, 59414)),
    },
    PR: {f'{briefs.RUNTIME}/issues/503', f'{MAIN}/README.md#L127-L154', SETUP},
    LETTER: {*briefs.EXAMPLE, SETUP, f'{briefs.ARTIFACT}.jar', f'{briefs.RUNTIME}/issues/503'},
}

# 인라인 링크를 걷어낸 본문에서는 경로·다른 링크 표기·저장소 식별자를 허용하지 않는다.
PRIVATE = re.compile(
    r'egovframe-backport|\begov\.3\b|\blocalhost\b|\bwww\.|\.(?:git|env|csv|log|zip|pdf)\b'
    r'|[\\@<]|\]\s*[(:]'  # 참조 링크와 인라인 링크 잔여물
    r'|(?<=\S)/|/(?=\S)|%[\da-f]{2}|&(?:#\w+|\w+);'
    r'|[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]',
    re.IGNORECASE,
)


def patch_body(lines):
    error = '루트 README.md에 한 구간만 추가하는 패치가 필요합니다.'
    if len(lines) < 4 or lines[:2] != ['--- a/README.md', '+++ b/README.md']:
        raise ValueError(error)
    header = re.fullmatch(r'@@ -(\d+),(\d+) \+(\d+),(\d+) @@', lines[2])
    if not header:
        raise ValueError(error)
    start, before, target, after = map(int, header.groups())
    body = lines[3:]
    markers = ''.join(line[:1] or '?' for line in body)
    if (start != target or before != markers.count(' ') or after != len(body)
            or not re.fullmatch(r' *\++ *', markers)):
        raise ValueError(error)
    return body


def check_text(name, text):
    if not text.strip():
        raise ValueError(f'{name}: 빈 문안입니다.')
    lines = text.removesuffix('\n').split('\n')
    first = 1
    if name == PATCH:
        lines = patch_body(lines)
        first = 4

    def label(match):
        if match[2] not in LINKS[name]:
            raise ValueError(f'{name}:{number}: 허용 목록 밖의 링크입니다.')
        return match[1]

    for number, line in enumerate(lines, first):
        prose = briefs.LINK.sub(label, line)
        if name == PATCH and line.startswith(' '):
            # 원본 README의 Boot 모듈 표기이며 새로 추가하는 문안에는 허용하지 않는다.
            prose = prose.replace('`Boot/*`', '')
        if PRIVATE.search(prose):
            raise ValueError(f'{name}:{number}: 비공개 표기·경로 또는 링크 형식을 확인하세요.')


def check(root=catalog.ROOT, archive=None):
    if submission.DRAFTS.keys() != LINKS.keys() - set(SEPARATE):
        raise ValueError('ZIP 원문 목록과 문서별 공개 범위가 다릅니다.')
    for name in (*submission.DRAFTS, *SEPARATE):
        with regular_file(root, name).open('rb') as stream:
            data = stream.read(submission.MAX_DRAFT + 1)
        if len(data) > submission.MAX_DRAFT:
            raise ValueError(f'{name}: 초안 크기 제한을 초과했습니다.')
        check_text(name, data.decode('utf-8'))
    if archive is None:
        submission.package(root)
    else:
        submission.verify(archive, root)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--verify', type=Path, help='원문 외에 전체 바이트도 대조할 검토용 ZIP')
    args = parser.parse_args()
    try:
        check(archive=args.verify)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'공개 범위 점검 실패: {exc}\n')
    status = '전달본 일치' if args.verify else '전달본 미대조'
    print(f'ZIP 원문 {len(submission.DRAFTS)}개({status}) · PR 문안·센터 문의문 별도 점검 · PDF 미검사 · 공개 승인 아님')


if __name__ == '__main__':
    main()
