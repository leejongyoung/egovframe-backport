"""센터 문의문과 종합 기술보고서의 근거·질문·문의 경로를 오프라인으로 대조한다."""

import argparse
import csv
import hashlib
import re
from collections import Counter
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory

from . import briefs, catalog, maven_changes, phase2, provenance, publication, review_packet, submission, supplier_reply
from .document_reviews import LETTER, regular_file

# 2026-12-29 사람이 교차 검토한 두 원문. 아래 항목 외의 문장·수치가 바뀌어도 재검토한다.
LETTER_SHA256 = 'ee09d71d4aa3c33be8f4f6f82c2a80e80c465c3da114055247e5ca9fc518569b'
REPORT_SHA256 = '3f8f595b1b614bc5719bd43f0ffb028b369148556f609171c9e9704db8dfab46'
PROPOSAL = 'contribution/proposal.md'
SUPPLIER = 'contribution/supplier.md'
INQUIRIES = (('4.3.2', ('V43', 'M43')), ('5.1.0', ('M51',)))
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
SUPPORT = f'{PORTAL}/content/contentRead.do?menuNo=67&contentId=25'
FAQ = f'{PORTAL}/sub.do?menuNo=68'
BOARD = f'{PORTAL}/sub.do?menuNo=69'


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
    _, _, section = proposal.partition('## 참고문헌 Reference — 문의 경로와 처리 기준')
    routes, _, separate = section.partition('- **다른 문의와 분리합니다.**')
    expected = [
        ('실행환경 README의 문의 안내', f'{publication.MAIN}/README.md#문의'),
        ('기여 절차', f'{publication.MAIN}/README.md#기여하기'),
        ('발전 방안 제안 양식', f'{briefs.RUNTIME}/blob/main/.github/ISSUE_TEMPLATE/improvement_plan.yml'),
        ('적용지원 서비스 안내', SUPPORT), ('자주 묻는 질문', FAQ), ('묻고 답하기', BOARD),
        ('#503 의견', 'issue-503.md'), ('문의문', 'center-letter.md'), ('최종 승인', 'approval.md'),
    ]
    if (briefs.LINK.findall(routes) != expected or proposal.count('@') != 1
            or '`egovframesupport@gmail.com`' not in routes or '://' in briefs.LINK.sub('', section)
            or briefs.LINK.findall(separate) != [('FAQ 0944', briefs.QUESTIONS[1]), ('배포 공지', briefs.QUESTIONS[2]),
                                                  ('이력 대조', '../history/reconciliation.md')]):
        raise ValueError('문의 경로: 공식 안내·FAQ·게시판·대표메일과 별도 문안의 연결을 확인하세요.')
    for phrase in ('비공개 보장 채널이라는 뜻이 아닙니다.', '경로는 하나만 선택합니다.',
                   '해결됐으면 중단합니다.', '미해결 질문을 추려',
                   '동시 전달하지 않습니다.', '전에는 발송·게시하지 않으며 내부 자료나 JAR을 첨부하지 않습니다.'):
        if phrase not in routes:
            raise ValueError(f'문의 경로: 중단·중복 방지 조건 누락: {phrase}')


def check_checklist(supplier):
    _, _, checklist = supplier.partition('## 센터 문의문 사전 점검')
    checklist = checklist.partition('\n## ')[0]
    if (f'`{LETTER_SHA256}`' not in checklist or f'`{briefs.GAV}`' not in checklist
            or f'`{briefs.STEPS[0]}`' not in checklist):
        raise ValueError('문의 근거: 점검표의 문의문 판본·태그·좌표를 확인하세요.')
    links = dict(briefs.LINK.findall(checklist))
    if not links.items() >= {
        ('문의문', 'center-letter.md'), ('#503 의견', 'issue-503.md'), ('실행환경 #503', ISSUE),
        ('루트 POM의 BOM 가져오기', IMPORT), ('버전 속성', PROPERTY), ('저장소 설정', publication.SETUP),
        ('FAQ', FAQ), ('묻고 답하기', BOARD), ('적용지원 안내', SUPPORT), ('최종 승인', 'approval.md'),
    }:
        raise ValueError('문의 근거: 점검표의 공식 조회·문의 경로와 결정 링크를 확인하세요.')
    steps = re.findall(r'^- \[ \] \*\*(.+?):\*\* (.+)$', checklist, re.M)
    required = [('중복', '이미 답변을 기다리는 질문을 제외합니다.'),
                ('경로', '한 곳만 검토합니다.'),
                ('증빙', '링크 오류·해시 변경·답변 범위 불명확 시 중단합니다.'),
                ('결정', f'python3 -m tools.document_reviews check {LETTER} --require-approved')]
    if len(steps) != len(required) or any(label != title or phrase not in text
                                          for (label, text), (title, phrase) in zip(steps, required)):
        raise ValueError('문의 근거: 수동 점검표의 중복·경로·증빙·결정 중단 조건을 확인하세요.')
    return checklist


def check_supplier_tables(root, supplier):
    # 같은 ‘실행환경’ 표기를 쓰는 루트 POM은 각 계열의 표 안에서만 대조한다.
    roles = {
        'org.egovframe.rte.root': ('4.3.2', '실행환경', '루트 POM'),
        'spring-modules-validation': ('4.3.2', 'V43', 'validation POM'),
        'org.egovframe.rte.ptl.mvc': ('4.3.2', 'M43', 'MVC POM'),
        'egovframe-rte-root': ('Beta-2', '실행환경', '루트 POM'),
        'egovframe-rte-ptl-mvc': ('Beta-2', 'M51', 'MVC POM'),
    }
    expected = {'4.3.2': Counter(), 'Beta-2': Counter()}
    lock, targets = maven_changes.supplier_scope(root)
    for url, pin in targets.items():
        series, group, pom = roles[pin.gav[1]]
        label = {'.pom': pom, '-sources.jar': '소스 JAR', '.jar': '기본 JAR'}[pin.suffix]
        expected[series][f'| {group} | [{label}]({url}) | `{pin.sha256}` |'] += 1

    header = '| 대상 | 원본 파일 | SHA-256 |\n| --- | --- | --- |\n'
    for series, rows in expected.items():
        heading = f'\n#### {series} · 실행환경 '
        section = supplier.partition(heading)[2].partition('\n#')[0]
        table = section.partition(header)[2].partition('\n\n')[0]
        if supplier.count(heading) != 1 or section.count(header) != 1 or Counter(table.splitlines()) != rows:
            raise ValueError(f'기술 문의: {series} 표의 대상·파일별 링크·SHA-256을 확인하세요.')
    return lock, targets


def inquiry_body(supplier):
    start = '\n## 실행환경 기술 문의 본문\n'
    end = '\n## 기술 회신에서 확인할 것 · 내부용\n'
    section, stop, _ = supplier.partition(start)[2].partition(end)
    questions = re.findall(r'^\d+\. .+(?:\n(?!\d+\. ).+)*', section, re.M)
    if (supplier.count(start) != 1 or supplier.count(end) != 1 or not stop
            or re.search(r'^#+ ', section, re.M) or len(questions) != len(INQUIRIES)):
        raise ValueError('기술 문의: 두 질문과 내부용 자료의 경계를 확인하세요.')
    return (section.strip('\n') + '\n').encode('utf-8'), questions


def dispatch_files(root, history, cached, online):
    supplier = draft(root, SUPPLIER).decode('utf-8')
    lock, targets = check_supplier_tables(root, supplier)
    observations = {'cache': cached, 'online': online}
    for source, digest in observations.items():
        doc = maven_changes.load(history, digest, lock, targets)
        if doc['source'] != source:
            raise ValueError('기술 문의: 캐시와 공식 저장소 관측 ID 순서를 확인하세요.')
        for url, pin in targets.items():
            if doc['receipts'][url] != {'sha256': pin.sha256, 'bytes': pin.size}:
                raise ValueError(f'기술 문의: {source} 관측 불일치 또는 확인 불가: {url}')

    groups = {}
    for url, pin in targets.items():
        role, _ = maven_changes.SUPPLIER_FILES[pin.gav[1:]]
        group = groups.setdefault(role, {'id': role, 'gav': ':'.join(pin.gav), 'files': []})
        item = {'url': url, 'suffix': pin.suffix, 'sha256': pin.sha256, 'bytes': pin.size}
        # 관측값은 최종 게시본 대조 기준이다. 첫 Beta 게시 여부·해시로 복사하지 않는다.
        if pin.gav[1:] in supplier_reply.ROUNDS:
            item['reply_slots'] = supplier_reply.ROUNDS[pin.gav[1:]]
        group['files'].append(item)

    body, questions = inquiry_body(supplier)
    entries = []
    for number, ((series, roles), question) in enumerate(zip(INQUIRIES, questions, strict=True), 1):
        requests = [groups[role] for role in roles]
        gavs = [token for token in briefs.CODE.findall(question) if token.startswith('org.egovframe.rte:')]
        allowed = {item['url'] for group in requests for item in group['files']}
        links = [url for _, url in briefs.LINK.findall(question) if url.startswith(phase2.MAVEN)]
        if (not question.startswith(f'{number}. **{series}**') or gavs != [group['gav'] for group in requests]
                or not allowed.issuperset(links)):
            raise ValueError(f'기술 문의: {series} 질문과 요청 파일의 좌표·링크가 다릅니다.')
        entries.append({'number': number, 'series': series, 'reference': groups[f'{series} 루트'],
                        'requests': requests})
    inventory = provenance.encode({
        'status': 'HOLD', 'source': SUPPLIER, 'attachments': [], 'lock': lock, 'observations': observations,
        'letter': {'path': 'inquiry.md', **provenance.fingerprint(body)}, 'questions': entries,
    })
    return {'inquiry.md': body, 'inventory.json': inventory}


def dispatch(root, directory, history, cached, online, *, verify=False):
    target = directory.resolve()
    if (directory.is_symlink() or root.resolve() / 'build' not in target.parents
            or target.is_relative_to(history.resolve()) or (not verify and target.exists())):
        raise ValueError('관측 기록 밖의 build/ 하위 디렉터리가 필요합니다. 기존 출력은 덮어쓰지 않습니다.')
    files = dispatch_files(root, history, cached, online)
    if verify:
        if not target.is_dir() or {path.name for path in target.iterdir()} != files.keys():
            raise ValueError('기술 문의 본문 inquiry.md와 inventory.json만 필요합니다.')
        for name, data in files.items():
            review_packet.compare(target / name, data, f'{name}: 현재 문안·관측 쌍과 다릅니다.')
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as temp:
            pending = Path(temp) / 'dispatch'
            pending.mkdir()
            for name, data in files.items():
                (pending / name).write_bytes(data)
            pending.rename(target)


def check_evidence(root, proposal, supplier):
    # report()가 잠근 원장의 파일별 관측값을 사용한다. 해시 집합만 비교하면 두 JAR을 바꿔도 통과한다.
    files = {url: label for label, _, url in SHARED if url.startswith(phase2.MAVEN)}
    hashes = {}
    for name, extra in phase2.EVIDENCE.values():
        for row in phase2.rows(root / name, (*phase2.GAV, 'status', 'url', 'sha256', *extra)):
            url = row['url']
            if url not in files:
                continue
            if url in hashes or row['status'] != 'found':
                raise ValueError(f'문의 근거: {files[url]} 중복 또는 미확인')
            if url == POM and row['scm'] != 'https://github.com/spring-projects/spring-framework':
                raise ValueError('문의 근거: 모듈 POM의 Spring 원본 저장소 주소를 확인하세요.')
            hashes[url] = row['sha256']
    if hashes.keys() != files.keys():
        raise ValueError('문의 근거: BOM·모듈 POM과 두 JAR의 기록이 필요합니다.')

    checklist = check_checklist(supplier)
    for name, text, header in ((SUPPLIER, checklist, '| 문의문 링크 |'), (PROPOSAL, proposal, '| 센터 배포 파일 |')):
        # 제안서는 BOM을 표 앞에서 설명하고 모듈 파일 세 건만 표에 담는다.
        rows = text.partition(header)[2].partition('\n\n')[0].splitlines()[2:]
        expected = [f'| [{label}]({url}) | `{hashes[url]}` |' for url, label in files.items()
                    if name == SUPPLIER or url != BOM]
        if (len(rows) != len(expected) or any(not row.startswith(prefix) for row, prefix in zip(rows, expected))
                or (name == PROPOSAL and f'[Spring Framework BOM]({BOM})' not in text)):
            raise ValueError(f'문의 근거: {name}의 파일별 링크·SHA-256을 확인하세요.')
    check_supplier_tables(root, supplier)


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
    proposal = draft(root, PROPOSAL).decode('utf-8')
    check_channels(proposal)
    check_evidence(root, proposal, draft(root, SUPPLIER).decode('utf-8'))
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
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--pdf', type=Path, help='인쇄 기록과 함께 보관한 build/ 아래의 종합 기술보고서')
    action.add_argument('--dispatch', type=Path, help='실행환경 문의 본문과 질문별 내부 목록을 생성할 새 디렉터리')
    action.add_argument('--verify-dispatch', type=Path, help='현재 문안·관측 쌍과 대조할 디렉터리')
    parser.add_argument('--history', type=Path, help='보관한 실행환경 관측 기록 디렉터리')
    parser.add_argument('--paired', nargs=2, metavar=('CACHE_ID', 'ONLINE_ID'), help='캐시·공식 저장소 관측 ID')
    args = parser.parse_args()
    directory = args.dispatch or args.verify_dispatch
    options = (directory, args.history, args.paired)
    if any(options) and not all(options):
        parser.error('--dispatch 또는 --verify-dispatch에는 --history와 --paired를 함께 지정하세요.')
    try:
        if directory:
            dispatch(catalog.ROOT, directory, args.history, *args.paired, verify=bool(args.verify_dispatch))
            print(f'실행환경 기술 문의 V43·M43 / M51 {"생성" if args.dispatch else "일치"}: {directory}')
            print('두 루트 POM은 참조 전용 · 회신·승인 미확인 · 웹 미조회 · 미발송 · HOLD')
            return
        count = check(pdf=args.pdf)
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        parser.exit(1, f'문의문 교차 검토 실패: {exc}\n')
    status = 'PDF 인쇄 기록·URI 대조' if args.pdf else 'PDF 미대조'
    print(f'문의문 링크 {len(SHARED)}개 · Maven 파일별 SHA-256 대조 · 보고서 목적지 {count}개 · {status}')
    print('기술 문의 V43·M43·M51과 두 루트 POM 대조 · 공급자 회신 검증 아님')
    print(f'{SUPPLIER}의 중복·경로·증빙·결정 점검 필요 · 웹 미조회 · 승인·발송 아님')


if __name__ == '__main__':
    main()
