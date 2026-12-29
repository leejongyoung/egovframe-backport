"""한·영 제안서의 기술 표기와 공개 링크를 README 패치와 대조한다 (기본 오프라인)."""

import argparse
import re
from contextlib import closing
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlsplit, urldefrag

from tools.catalog import ROOT
from tools.reconcile import REVIEWED
from tools.report import NOTICE_URL

RUNTIME = 'https://github.com/eGovFramework/egovframe-runtime'
POM = f'{RUNTIME}/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml'
MAVEN = 'https://maven.egovframe.go.kr/maven/org/springframework'
VERSION = '6.2.19-egov.2'
MODULE = 'spring-webmvc'
GAV = f'org.springframework:{MODULE}:{VERSION}'
ARTIFACT = f'{MAVEN}/{MODULE}/{VERSION}/{MODULE}-{VERSION}'
EXAMPLE = (
    f'{POM}#L508-L514', f'{POM}#L73',
    f'{MAVEN}/spring-framework-bom/{VERSION}/spring-framework-bom-{VERSION}.pom',
    f'{ARTIFACT}.pom', f'{ARTIFACT}-sources.jar',
)
QUESTIONS = (
    f'{RUNTIME}/issues/503',
    'https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944',
    NOTICE_URL, f'{RUNTIME}/issues/505',
)
LINK = re.compile(r'(?<!!)\[([^\[\]\n]+)\]\(([^\s()]+)\)')
CODE = re.compile(r'`([^`\n]+)`')
STEPS = (f'v{REVIEWED[0]}', MODULE, VERSION, GAV, 'sources')
# 번역 자체를 판정하지 않고, 제안의 범위와 결론을 한정하는 표현만 확인한다.
QUALIFIERS = {
    'ko': (('미제출·미게시 초안', '코드나 의존성은 변경하지 않습니다', '실제 포함된 버전과 다를 수',
            '소스 JAR만으로는', '확정할 수 없습니다'),
           ('README 변경과 별개로', '에만 보이고', '에는 보이지 않습니다', '이번 예시에서는 다루지 않겠습니다')),
    'en': (('Unsubmitted, unpublished draft', 'No code or dependencies would change',
            'may package a different version', 'source JAR alone cannot establish'),
           ('Separately from the README change', 'but not in the', 'outside this example')),
}


def check_section(name, text, links, codes, phrases=()):
    matches = LINK.findall(text)
    if tuple(url for _, url in matches) != links:
        raise ValueError(f'{name}: 공개 링크 또는 순서 불일치')
    prose = LINK.sub(r'\1', text)
    if re.search(r'://|\]\(|\]\s*:', prose):
        raise ValueError(f'{name}: 지정된 인라인 링크 이외의 주소 또는 링크 형식')
    if tuple(CODE.findall(prose)) != codes or prose.count('`') != 2 * len(codes):
        raise ValueError(f'{name}: 버전·좌표·분류자 또는 인라인 코드 불일치')
    if re.search(r'CVE-|\d+\.\d+\.\d+|org\.springframework:', CODE.sub('', prose), re.I):
        raise ValueError(f'{name}: 인라인 코드 밖의 추가 기술 표기')
    if re.findall(r'^([0-9]+)\. ', prose, re.M) != ['1', '2']:
        raise ValueError(f'{name}: 번호 목록은 두 항목이어야 합니다.')
    for phrase in phrases:
        if phrase not in prose:
            raise ValueError(f'{name}: 검토 문구 누락: {phrase}')


def check(folder=ROOT / 'contribution'):
    patch = (folder / 'runtime-readme.patch').read_text(encoding='utf-8')
    added = '\n'.join(line[1:] for line in patch.splitlines() if line.startswith('+') and not line.startswith('+++ '))
    check_section('README 패치', added, EXAMPLE, (MODULE, *STEPS))
    for lang, (scope, limits) in QUALIFIERS.items():
        path = folder / f'brief.{lang}.md'
        example, _, questions = path.read_text(encoding='utf-8').partition('\n## ')
        check_section(path.name, example, EXAMPLE, (MODULE, *STEPS), scope)
        check_section(path.name, questions, QUESTIONS, REVIEWED, limits)
        labels = [label for label, _ in LINK.findall(questions)]
        if (labels[0], labels[-1]) != ('#503', '#505') or 'Spring Boot' not in questions:
            raise ValueError(f'{path.name}: #503과 별도 Spring Boot 논의 #505를 확인하세요.')


def verify_links():
    # 문서에서 추출한 임의 URL은 요청하지 않는다. fragment는 전송하지 않고 리디렉션도 따르지 않는다.
    failed = False
    for url in dict.fromkeys(urldefrag(link).url for link in EXAMPLE + QUESTIONS):
        target = urlsplit(url)
        try:
            with closing(HTTPSConnection(target.hostname, timeout=8)) as conn:
                conn.request('GET', target.path + ('?' + target.query if target.query else ''))
                with conn.getresponse() as response:
                    print(f'HTTP {response.status} {url}')
                    if response.status != 200:
                        failed = True
        except (OSError, HTTPException) as exc:
            failed = True
            print(f'조회 실패 {url}: {exc}')
    if failed:
        raise ValueError('일부 공개 링크의 HTTP 200 응답을 확인하지 못했습니다.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--check-links', action='store_true', help='고정 공개 주소의 HTTP 응답만 추가 확인 (본문 검증 아님)')
    args = parser.parse_args()
    try:
        check()
        print(f'한·영 제안서 오프라인 대조 완료: README 예시 {len(EXAMPLE)}개 링크 · 별도 질의·논의 {len(QUESTIONS)}개 링크')
        if args.check_links:
            verify_links()
    except (OSError, ValueError) as exc:
        parser.exit(1, f'제안서 확인 실패: {exc}\n')


if __name__ == '__main__':
    main()
