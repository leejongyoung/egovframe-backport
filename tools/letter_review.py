"""센터 문의문과 종합 기술보고서의 근거·질문·문의 경로를 오프라인으로 대조한다."""

import argparse
import csv
import hashlib
import re
from collections import Counter
from html import unescape
from pathlib import Path

from . import briefs, catalog, phase2, publication, review_packet, submission
from .document_reviews import LETTER, regular_file

# 2026-12-29 사람이 교차 검토한 두 원문. 아래 항목 외의 문장·수치가 바뀌어도 재검토한다.
LETTER_SHA256 = 'ee09d71d4aa3c33be8f4f6f82c2a80e80c465c3da114055247e5ca9fc518569b'
REPORT_SHA256 = '3f8f595b1b614bc5719bd43f0ffb028b369148556f609171c9e9704db8dfab46'
PROPOSAL = 'contribution/proposal.md'
ISSUE = briefs.QUESTIONS[0]
IMPORT, PROPERTY, BOM, POM, SOURCE = briefs.EXAMPLE
# 같은 URL 집합이라도 소스와 바이너리의 제목, 속성과 가져오기 선언을 바꾸면 안 된다.
SHARED = (
    ('실행환경 #503', '실행환경 #503', ISSUE),
    ('루트 POM', '가져오기 선언', IMPORT),
    ('Spring Framework BOM', 'Spring Framework BOM', BOM),
    ('모듈 POM', '모듈 POM', POM),
    ('소스 JAR', f'{briefs.MODULE}-{briefs.VERSION}-sources.jar', SOURCE),
    ('바이너리 JAR', '바이너리', f'{briefs.ARTIFACT}.jar'),
    ('Maven 저장소 설정', '저장소 설정', publication.SETUP),
)
PORTAL = 'https://www.egovframe.go.kr/home'


def draft(root, name):
    with regular_file(root, name).open('rb') as stream:
        data = stream.read(submission.MAX_DRAFT + 1)
    if not 0 < len(data) <= submission.MAX_DRAFT:
        raise ValueError(f'{name}: 문서 크기 오류')
    return data


def check_letter(raw):
    text = raw.decode('utf-8')
    publication.check_text(LETTER, text)
    if briefs.LINK.findall(text) != [(label, url) for label, _, url in SHARED]:
        raise ValueError('문의문: 링크의 제목·주소·순서가 보고서의 조회 절차와 다릅니다.')
    prose = briefs.LINK.sub(r'\1', text)
    if (tuple(briefs.CODE.findall(prose)) != briefs.STEPS[:4]
            or not prose.startswith(f'# 실행환경 5.1 자체 빌드 문의: {briefs.MODULE} {briefs.VERSION}의 ')
            or f'`{briefs.MODULE}`의 관리 버전은 `{briefs.VERSION}`' not in prose):
        raise ValueError('문의문: 제목·대상 태그·관리 버전·좌표를 확인하세요.')
    questions = re.findall(r'^\d+\. .+$', prose, re.M)
    if (len(questions) != 2 or not questions[0].startswith('1. **소스와 배포본의 관계**')
            or '기준 태그와 반영한 수정 커밋 또는 패치 목록' not in questions[0]
            or not questions[1].startswith('2. **README 안내 범위**')
            or '관리 버전과 소스 JAR을 찾는 방법만' not in questions[1]
            or '파일 이름이나 버전만으로 특정 수정의 반영 여부를 판단하지 않겠습니다.' not in prose):
        raise ValueError('문의문: 미해결 질문 두 건과 수정 여부 판단의 한계를 확인하세요.')
    if hashlib.sha256(raw).hexdigest() != LETTER_SHA256:
        raise ValueError('문의문: 교차 검토한 문안이 아닙니다. 추가 주장·수치·전달 범위를 다시 확인하세요.')


def check_channels(proposal):
    _, _, routes = proposal.partition('## 참고문헌 Reference — 문의 경로와 처리 기준')
    routes = routes.partition('- **다른 문의와 분리합니다.**')[0]
    expected = [
        ('실행환경 README의 문의 안내', f'{publication.MAIN}/README.md#문의'),
        ('기여 절차', f'{publication.MAIN}/README.md#기여하기'),
        ('발전 방안 제안 양식', f'{briefs.RUNTIME}/blob/main/.github/ISSUE_TEMPLATE/improvement_plan.yml'),
        ('적용지원 서비스 안내', f'{PORTAL}/content/contentRead.do?menuNo=67&contentId=25'),
        ('자주 묻는 질문', f'{PORTAL}/sub.do?menuNo=68'),
        ('묻고 답하기', f'{PORTAL}/sub.do?menuNo=69'),
        ('#503 의견', 'issue-503.md'), ('문의문', 'center-letter.md'), ('최종 승인', 'approval.md'),
    ]
    if (briefs.LINK.findall(routes) != expected or routes.count('@') != 1
            or '`egovframesupport@gmail.com`' not in routes or '://' in briefs.LINK.sub('', routes)):
        raise ValueError('문의 경로: 공식 안내·FAQ·게시판·대표메일과 별도 문안의 연결을 확인하세요.')
    for phrase in ('경로는 하나만 선택합니다.', '해결됐으면 중단합니다.', '미해결 질문을 추려',
                   '동시 전달하지 않습니다.', '전에는 발송·게시하지 않으며 내부 자료나 JAR을 첨부하지 않습니다.'):
        if phrase not in routes:
            raise ValueError(f'문의 경로: 중단·중복 방지 조건 누락: {phrase}')


def check_report(page, root):
    # review_packet이 생성한 세 section만 읽는다. PDF에서 일반 본문을 복원하지 않는다.
    sections = re.findall(r'<section>(.*?)</section>', page.decode('utf-8'), re.S)
    if len(sections) != 3:
        raise ValueError('종합 기술보고서: 세 쪽의 구성부터 다시 확인하세요.')
    links = []
    for section in sections:
        links.append([(unescape(re.sub(r'<[^>]+>', '', label)), unescape(url))
                      for url, label in re.findall(r'<a href="([^"]+)">(.*?)</a>', section, re.S)])
    first, _, last = sections
    if (any((label, url) not in links[0] for _, label, url in SHARED)
            or ('버전 속성', PROPERTY) not in links[0]
            or ('실행환경 #503', ISSUE) not in links[2]
            or (f'{briefs.MODULE} {briefs.VERSION} 소스 JAR', SOURCE) not in links[2]):
        raise ValueError('종합 기술보고서: 1쪽의 조회 경로와 3쪽의 #503·소스 JAR 링크를 확인하세요.')
    if (briefs.STEPS[0] not in first or briefs.GAV not in first
            or '실제 컴파일 입력과 어디까지 같은가요?' not in last
            or 'README의 소스 조회 예시 외에는 별도 기술 질의입니다.' not in last):
        raise ValueError('종합 기술보고서: 대상 좌표·컴파일 입력·문서 제안 범위가 다릅니다.')
    # 1쪽의 매니페스트 관측과 달리 문의문의 SCM 설명은 잠금 대상 POM 기록에서 대조한다.
    name, extra = phase2.EVIDENCE['.pom']
    poms = phase2.rows(root / name, (*phase2.GAV, 'status', 'url', 'sha256', *extra))
    if not any(row['url'] == POM and row['scm'] == 'https://github.com/spring-projects/spring-framework'
               for row in poms):
        raise ValueError('문의문: 모듈 POM의 Spring 원본 저장소 주소를 확인하세요.')
    if hashlib.sha256(page).hexdigest() != REPORT_SHA256:
        raise ValueError('종합 기술보고서: 교차 검토한 판본과 다릅니다. 수치·질문·링크를 다시 대조하세요.')
    return Counter(url.encode('ascii') for group in links for _, url in group)


def check_uris(pdf, expected):
    # 이 인쇄 도구의 Chromium이 직접 기록한 ASCII URI만 지원한다. 줄바꿈으로 링크가 나뉠 수 있다.
    actual = Counter(re.findall(rb'/S /URI\s*/URI \((https://[^()\\\s]+)\)', pdf))
    if (actual.keys() != expected.keys() or not actual >= expected
            or actual.total() != pdf.count(b'/Subtype /Link')):
        raise ValueError('PDF 링크가 보고서와 다르거나 지원하지 않는 인쇄 형식입니다. 목적지를 직접 확인하세요.')


def check(root=catalog.ROOT, pdf=None):
    check_letter(draft(root, LETTER))
    check_channels(draft(root, PROPOSAL).decode('utf-8'))
    page = review_packet.report(root)
    links = check_report(page, root)
    if pdf is not None:
        path = review_packet.local_file(root, pdf, '.pdf')
        data = review_packet.read_pdf(path)
        review_packet.compare(path.with_suffix('.pdf.json'), review_packet.receipt(page, data),
                              '종합 기술보고서와 인쇄 기록이 다릅니다.')
        check_uris(data, links)
    return len(links)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--pdf', type=Path, help='인쇄 기록과 함께 보관한 build/ 아래의 종합 기술보고서')
    args = parser.parse_args()
    try:
        count = check(pdf=args.pdf)
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        parser.exit(1, f'문의문 교차 검토 실패: {exc}\n')
    status = 'PDF 인쇄 기록·URI 대조' if args.pdf else 'PDF 미대조'
    print(f'문의문 링크 {len(SHARED)}개 · 보고서 목적지 {count}개 · {status} · 문의 경로 한 곳만 검토 · 승인·발송 아님')


if __name__ == '__main__':
    main()
