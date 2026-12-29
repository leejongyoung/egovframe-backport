"""센터 검토용 종합 기술보고서를 인쇄하고 내부 인계 묶음을 생성·대조한다."""

import argparse
import csv
import io
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from . import briefs, catalog, notice_drift, phase2, provenance, publication, reconcile, report_pdf, submission
from . import reviews
from .document_reviews import PR, regular_file

# 2026-12-29에 대조한 자료만 인용한다. 변경 시 문안과 측정 범위를 다시 확인한다.
SNAPSHOT = 'e689d845dec29b41cb522c2bfdcacbe9f3de6600ac7051a72e06c1983bcb4813'
PR_SHA256 = '7e900e72b8ed01b3ad11f8b2980cac1775f16bb4fbe3c2009ce3bef6bf975a0f'
MAX_PDF = 8 * 1024 * 1024
VALIDATION = f'{phase2.MAVEN}org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9'
SAMPLE = 'https://github.com/eGovFramework/egovframe-web-sample/blob'

STYLE = '''
@page {size:A4 portrait; margin:15mm 17mm}
:root {--ink:#163049; --quiet:#475f73; --green:#00675d; --line:#cedbe2;
  font:11pt/1.58 -apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Malgun Gothic','Noto Sans CJK KR',sans-serif;
  color:var(--ink); word-break:keep-all; print-color-adjust:exact}
body,h1,h2,p {margin:0}
section {min-height:265mm; display:flex; flex-direction:column}
section + section {break-before:page}
header,footer,h2 {display:flex; align-items:center; justify-content:space-between; gap:3mm}
header,footer,small {font-size:9.6pt; color:var(--quiet)}
header {border-top:1.3mm solid var(--ink); padding-top:4mm}
header b {color:var(--green); border:1px solid; padding:.5mm 2mm; border-radius:1mm}
footer {border-top:1px solid var(--line); padding-top:3mm; margin-top:auto}
main {padding-bottom:5mm}
h1 {font-size:23pt; letter-spacing:-.04em; line-height:1.32; margin:6mm 0 3mm}
h2 {font-size:14pt; letter-spacing:-.03em; margin:6mm 0 2mm}
h2 small {color:var(--green); letter-spacing:0}
a {color:var(--green); text-underline-offset:2px}
code {font:9.6pt/1.6 'SFMono-Regular',Consolas,'Liberation Mono',monospace; white-space:nowrap}
p + p,table + p {margin-top:2.5mm}
.lead {font-size:12pt; color:var(--quiet)}
aside {margin-top:4mm; background:#eef6f6; padding:3mm 4mm; border-left:1mm solid var(--green)}
aside b {color:var(--green); margin-right:2mm}
table {width:100%; border-collapse:collapse; font-size:10.4pt; border-top:1.5px solid var(--ink)}
th,td {padding:2.3mm 1mm; border-bottom:1px solid var(--line); text-align:left}
th {background:#f0f4f7}
.note {font-size:10pt; color:var(--quiet)}
'''


def supplier_lists(root):
    lists = {}
    for name, path in notice_drift.LEDGERS.items():
        rows = {}
        for at, row in catalog.table(root, path, reconcile.FIELDS):
            reconcile.add(rows, at, **row)
        lists[name] = rows
    return lists


def approval_scope(root=catalog.ROOT):
    """현재 계열별 문서 근거에 한정해 집계한다. 배포 서명이나 실제 PR 승인을 판단하지 않는다."""
    lock, _, _ = provenance.check(root)
    _, current, _ = catalog.load(root)
    notes = reviews.load_reviews(current, root)
    decisions = reviews.load_decisions(notes, root)
    revisions = reviews.revisions(current, notes, decisions, root)
    latest = dict(reviews.history(root))
    for key in latest.keys() - notes.keys():
        if latest[key]['state'] != 'retracted':
            raise ValueError('현재 문서 검토 범위 밖에 철회되지 않은 이력이 있습니다.')

    suppliers = supplier_lists(root)
    families = {}
    for line, suffix in catalog.LINES.items():
        products = families[line] = {}
        for row in catalog.select(current, 'core', line):
            key = row['cve'], line
            project = row['project']
            if project not in products:
                products[project] = {
                    'version': row[f'version_{suffix}'], 'units': 0, 'recorded_references': 0,
                    'supplier_listings': dict.fromkeys(suppliers, 0), 'history_problems': 0,
                    'independent_reviews': 0, 'packages': {},
                }
            group = products[project]
            decision = decisions.get(key)
            problem = reviews.history_problem(decision, revisions.get(key), latest.get(key))
            approved = not problem and decision is not None and decision['state'] == 'reviewed'
            group['units'] += 1
            group['recorded_references'] += int(decision is not None)
            group['history_problems'] += int(bool(problem))
            group['independent_reviews'] += int(approved)
            for name, actions in suppliers.items():
                detail = actions.get((line, row['cve']))
                if detail:
                    if detail.project != project:
                        raise ValueError(f'{line} {project}: 공급자 조치 목록의 제품 불일치')
                    group['supplier_listings'][name] += 1
            modules = row[f'modules_{suffix}'].split(', ')
            if len(modules) != len(set(modules)):
                raise ValueError(f'{line} {project}: 같은 검토 단위에 중복된 모듈')
            for module in modules:
                gav = f"{module}:{group['version']}"
                counts = group['packages'].setdefault(gav, {'units': 0, 'independent_reviews': 0})
                counts['units'] += 1
                counts['independent_reviews'] += int(approved)
    return {
        'scope': 'core-document-review', 'snapshot_sha256': lock['snapshot_sha256'],
        'families': families, 'signed_release_decision': 'not-verified', 'release': 'HOLD',
    }


def notice_counts(root):
    lists = supplier_lists(root)
    notice, faq = lists['notice'], lists['faq']
    current = {key: row for key, row in notice.items() if row.stage in reconcile.FAQ_STAGES}
    if (reconcile.REVIEWED in notice or faq != {**current, reconcile.REVIEWED: reconcile.MICROMETER}
            or current.get(('4.3.2', reconcile.REVIEWED[1])) != reconcile.MICROMETER):
        raise ValueError('공지·FAQ 차이가 바뀌었습니다. 보고서의 질문을 다시 검토하세요.')
    return len(current), len(faq)


def sheet(number, topic, title, body):
    return f'''<section>
<header><span>표준프레임워크센터 검토 요청 · 실행환경 종합 기술보고서</span><b>미제출 초안</b></header>
<main><h1>{title}</h1>{body}</main>
<footer><span>비공식 조사 · 2026. 12. 29. 기준</span><span>{topic}　{number} / 3</span></footer>
</section>'''


def report(root=catalog.ROOT):
    lock, pins, jars = provenance.check(root)
    if lock['snapshot_sha256'] != SNAPSHOT:
        raise ValueError('배포 근거가 바뀌었습니다. 보고서의 관측값을 다시 검토하세요.')
    notice, faq = notice_counts(root)
    key = tuple(briefs.GAV.split(':'))
    source = phase2.evidence(root, '-sources.jar', pins)[key]
    binary = jars[key]
    pairs = sum(row['status'] == 'found' for row in jars.values())
    tags = ' · '.join(f'<a href="{row["url"]}">{tag}</a>' for tag, row in lock['releases'].items())
    old = f'{briefs.RUNTIME}/blob/{lock["releases"]["v4.3.2-Final"]["commit"]}'
    issue, faq_url, notice_url, boot = map(escape, briefs.QUESTIONS)
    bom_import, property_url, bom, pom, _ = briefs.EXAMPLE
    first = sheet(1, '배포 근거', '자체 빌드의 소스와 배포본을 잇는 방법', f'''
<p class="lead">배포 좌표로 소스와 바이너리를 찾을 수 있었습니다. 두 파일이 같은 빌드에서 나왔는지 확인하려면 기준 커밋과 수정 내역을 배포 파일에 연결하는 자료가 더 필요합니다.</p>
<h2>조사한 배포 범위 <small>실행환경 태그 4개 · 중복 좌표 제외</small></h2>
<p>{tags}</p>
<p>위 루트 POM과 관련 BOM에서 수집한 자체 빌드 좌표는 그룹·모듈·버전 기준 <b>{len(pins)}개</b>입니다. <a href="{phase2.MAVEN}">센터 Maven 저장소</a>에서 POM 전용 BOM {len(pins) - pairs}개를 제외한 <b>{pairs}개</b>의 모듈 좌표마다 POM과 소스·바이너리 JAR을 확인했습니다. 설치한 모듈 수가 아닙니다.</p>
<h2>한 모듈을 직접 확인하는 순서 <small>v5.1.0-Beta-2</small></h2>
<p><b>1.</b> 루트 POM의 <a href="{property_url}">버전 속성</a>과 <a href="{bom_import}">가져오기 선언</a>을 따라 <a href="{bom}">Spring Framework BOM</a>의 관리 목록에서 <code>spring-webmvc</code>를 찾습니다. <a href="{pom}">모듈 POM</a>의 좌표도 같습니다.</p>
<p><code>{briefs.GAV}</code></p>
<p><b>2.</b> 아래 주소에서 분류자가 <code>sources</code>인 JAR을 받습니다. 분류자를 생략한 기본 JAR과 구분해 각각의 파일 전체에 대해 SHA-256을 계산합니다.</p>
<p><code>{briefs.ARTIFACT.rsplit('/', 1)[0]}/</code><br>
<a href="{source['url']}"><code>{briefs.MODULE}-{briefs.VERSION}-sources.jar</code></a></p>
<table><tr><th>파일</th><th>관측한 SHA-256 · 공급자 서명 아님</th></tr>
<tr><td>소스</td><td><code>{source['sha256']}</code></td></tr>
<tr><td><a href="{binary['url']}">바이너리</a></td><td><code>{binary['sha256']}</code></td></tr></table>
<p><b>3.</b> 소스의 <code>DispatcherServlet.java</code>와 바이너리의 <code>DispatcherServlet.class</code>를 확인했습니다. 두 JAR의 매니페스트에서는 빌드에 사용한 소스 커밋을 확인하지 못했습니다.</p>
<aside><b>문서 제안</b><a href="{issue}">실행환경 #503</a>의 요청 중 소스 위치만 먼저 다루고자 합니다. 기존 <a href="{publication.SETUP}">저장소 설정</a>을 반복하지 않고 <a href="{publication.MAIN}/README.md#L127-L154">버전 표</a> 아래에 조회 예시 한 건을 추가하는 문서 변경입니다.</aside>''')
    second = sheet(2, '검증 범위', '배포본 사용과 소스 재빌드는 다릅니다', f'''
<p class="lead">두 계열의 공개 라이브러리로 정상 기능을 시험했습니다. 배포된 JAR을 사용한 결과와 Git 소스에서 같은 JAR을 다시 만들 수 있는지는 별도로 확인했습니다.</p>
<h2>정상 기능 시험 <small>한 번의 실행 · 13개 조합 모두 통과</small></h2>
<table><tr><th>구분</th><th>대상</th><th>조합 × 시험</th><th>실행 수</th></tr>
<tr><td>공통 회귀</td><td>Framework·MVC·Security·Integration·JDBC</td><td>7 × 27</td><td>189</td></tr>
<tr><td>내장 Tomcat</td><td>두 계열의 기준 JDK</td><td>2 × 3</td><td>6</td></tr>
<tr><td>데이터베이스</td><td>H2·HSQLDB</td><td>2 × 6</td><td>12</td></tr>
<tr><td>예제 일부</td><td>페이지 이동 렌더러 <a href="{SAMPLE}/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/pom.xml">v4.3.0</a> · <a href="{SAMPLE}/158daebd2bfdab951e90ad526c3d2a6b6b42513b/pom.xml">v5.0.0</a></td><td>2 × 2</td><td>4</td></tr></table>
<p>반복 실행을 포함해 <b>211건</b>이며 실패·오류·건너뜀이 없었습니다. 예제에서는 계열별로 렌더러 한 파일만 골라 다른 버전의 MVC와 조합했습니다. 예제 전체를 시험한 수치가 아닙니다.</p>
<h2>공통 시험에서 선택한 JAR <small>같은 계열끼리 비교</small></h2>
<table><tr><th>실행환경</th><th>Servlet</th><th>Maven 기준</th><th>Gradle 탐색</th><th>조합당 JAR</th></tr>
<tr><td><a href="{old}/pom.xml#L81">4.3.2</a></td><td>javax</td><td>JDK 8</td><td>JDK 17·21·25</td><td>23개</td></tr>
<tr><td><a href="{property_url}">5.1.0-Beta-2</a></td><td>jakarta</td><td>JDK 17</td><td>JDK 21·25</td><td>25개</td></tr></table>
<p>Maven 기준과 Gradle 탐색을 비교한 다섯 쌍에서 좌표와 SHA-256이 일치했습니다. 기준 빌드별 구성 목록 중 조사한 배포 JAR과 대조한 것은 각각 17개와 19개이며, 나머지 각 6개는 이 대조 범위 밖입니다.</p>
<h2>별도 관측 · 4.3.2 검증 모듈의 조립 차이</h2>
<p>JDK 8과 Maven 3.9.16으로 <a href="{old}/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L38-L41">MVC 의존성</a>을 포함해 태그의 일부 모듈을 <code>-am</code>으로 빌드했습니다. <a href="{old}/Presentation/spring-modules-validation/pom.xml">spring-modules-validation 0.9</a>의 결과 JAR에는 <code>FieldChecks.class</code>가 없었습니다. 센터 <a href="{VALIDATION}.jar">기본 JAR</a>에는 이 클래스가, <a href="{VALIDATION}-sources.jar">소스 JAR</a>에는 해당 Java 파일이 있습니다.</p>
<aside><b>해석 한계</b>부분 빌드의 차이로 소스 미제공을 단정할 수 없습니다. 위 시험 결과도 공식 지원, 운영 환경의 호환성이나 보안 조치 효과를 입증하지 않습니다.</aside>''')
    third = sheet(3, '확인 요청', '센터에 확인을 부탁드리는 사항', f'''
<p class="lead">우선 한 모듈에서 기준 소스와 결과 파일을 연결하고자 합니다. 공개 자료가 있다면 해당 버전에 적용되는 문서나 변경 이력의 주소를 부탁드립니다.</p>
<h2>01　자체 빌드의 기준 소스와 수정 내역 <small><a href="{issue}">실행환경 #503</a></small></h2>
<p><a href="{source['url']}">spring-webmvc {briefs.VERSION} 소스 JAR</a>은 실제 컴파일 입력과 어디까지 같은가요? 기준 태그나 커밋, 반영한 패치의 순서와 생성 소스, 빌드 도구 및 결과 JAR 해시를 함께 확인할 방법이 있을까요?</p>
<p>이 예시를 README에 추가해도 될까요? 변경한 소스 또는 바이너리를 다시 배포할 때 원 프로젝트의 고지 외에 적용할 센터 수정분의 조건과 변경 표시 방법도 확인하고 싶습니다.</p>
<h2>02　4.3.2의 검증 모듈을 만드는 방법</h2>
<p><a href="{VALIDATION}.pom">spring-modules-validation 0.9 POM</a>과 Git의 모듈 외에 어떤 입력을 사용하셨나요? 원본 소스 버전, 클래스·리소스 배치, 파서 생성 절차와 조립 명령을 알려 주시면 2쪽의 부분 빌드와 구분해 대조할 수 있습니다.</p>
<h2>03　공지와 FAQ의 적용 계열 <small>Micrometer</small></h2>
<p>2026년 11월 추가 조치를 실행환경과 CVE의 쌍으로 세면 <a href="{notice_url}">공지 1972</a>는 {notice}행, <a href="{faq_url}">FAQ 0944</a>는 {faq}행입니다. 이전 조치는 제외했습니다. <b>{reconcile.REVIEWED[1]}</b>는 4.3.2에서 두 문서에 모두 있지만 5.1.0-Beta-2에서는 FAQ에만 있습니다.</p>
<p>5.1.0-Beta-2의 해당 항목이 어느 조치 차수와 모듈에 적용되는지 확인해 주실 수 있을까요? 목록의 차이만으로 미조치 여부를 판단하지 않았습니다.</p>
<h2>04　Spring Boot의 지원 조합 <small><a href="{boot}">실행환경 #505</a></small></h2>
<p><a href="{briefs.POM}#L93">Boot 3.5.16</a> 유지 시 <a href="https://spring.io/security/cve-2026-59411/">CVE-2026-59411</a>과 <a href="https://spring.io/security/cve-2026-59414/">CVE-2026-59414</a> 각각에 대한 센터 스타터의 적용 조건과 대응 안내가 있을까요? 4.x 전환 시에는 실행환경·스타터·외부 WAS의 지원 조합을 어디서 확인할 수 있을까요?</p>
<aside><b>제안 범위</b>README의 소스 조회 예시 외에는 별도 기술 질의입니다. 코드나 의존성 교체, 배포를 요청하는 문서가 아닙니다.</aside>''')
    return f'''<!doctype html><html lang="ko"><head><meta charset="utf-8">
<title>실행환경 자체 빌드의 배포 근거와 검증 범위 · 종합 기술보고서 초안</title>
<style>{STYLE}</style></head><body>{first}{second}{third}</body></html>'''.encode()


def local_file(root, path, suffix):
    target = path.resolve()
    if (not target.is_relative_to(root.resolve() / 'build') or target.suffix != suffix
            or path.is_symlink() or (target.exists() and not target.is_file())):
        raise ValueError(f'저장소 build/ 아래의 {suffix} 일반 파일이 필요합니다.')
    return target


def save(target, data):
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as folder:
        pending = Path(folder) / target.name
        pending.write_bytes(data)
        pending.replace(target)


def read_pdf(path):
    if not path.is_file() or path.stat().st_size > MAX_PDF:
        raise ValueError('8 MiB 이내의 종합 기술보고서 PDF가 필요합니다.')
    data = path.read_bytes()
    if not data.startswith(b'%PDF-') or not data[-64:].rstrip().endswith(b'%%EOF'):
        raise ValueError('PDF가 손상되었습니다.')
    return data


def receipt(page, pdf):
    return provenance.encode({'report': provenance.fingerprint(page), 'pdf': provenance.fingerprint(pdf)})


def render(output, chrome=None, root=catalog.ROOT):
    target = local_file(root, output, '.pdf')
    record = local_file(root, target.with_suffix('.pdf.json'), '.json')
    page = report(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as folder:
        pending = Path(folder) / 'report.pdf'
        report_pdf.render_pdf(pending, lambda path: path.write_bytes(page), chrome)
        data = receipt(page, read_pdf(pending))
        pending.replace(target)
    save(record, data)


def compare(path, expected, error):
    if path.is_symlink() or not path.is_file():
        raise ValueError(error)
    with path.open('rb') as stream:
        if stream.read(len(expected) + 1) != expected:
            raise ValueError(error)


def package(archive, pdf, root=catalog.ROOT):
    publication.check(root, archive)
    pr = regular_file(root, PR).read_bytes()
    if provenance.fingerprint(pr)['sha256'] != PR_SHA256:
        raise ValueError('별도 README PR 문안의 SHA-256이 다릅니다. 공개 범위를 다시 검토하세요.')
    target = local_file(root, pdf, '.pdf')
    data = read_pdf(target)
    compare(target.with_suffix('.pdf.json'), receipt(report(root), data), '종합 기술보고서와 인쇄 기록이 다릅니다.')
    # 전달받은 ZIP을 풀거나 파일 목록으로 쓰지 않는다. 방금 대조한 원본 바이트만 담는다.
    files = (
        ('submission.zip', '제안서·이슈 의견·README 패치 검토용 원본', submission.package(root)),
        ('readme-pr.md', '별도 README PR 문안', pr),
        ('center-technical.pdf', '센터 검토용 종합 기술보고서 초안', data),
    )
    manifest = {'scope': '내부 검토 전용 · 묶음 외부 전달 금지', 'files': {}}
    buffer = io.BytesIO()
    with ZipFile(buffer, 'w') as packet:
        for name, role, content in files:
            manifest['files'][name] = {'role': role, **provenance.fingerprint(content)}
            packet.writestr(submission.member(name), content)
        packet.writestr(submission.member('manifest.json'), provenance.encode(manifest))
    return buffer.getvalue()


def pack(archive, pdf, output=None, verify=None, root=catalog.ROOT):
    path = output or verify
    if path.suffix != '.zip' or path.resolve() == archive.resolve() or path.name == 'submission.zip':
        raise ValueError('submission.zip과 구별되는 별도 .zip 파일이 필요합니다.')
    if output:
        target = local_file(root, output, '.zip')
        save(target, package(archive, pdf, root))
    else:
        compare(verify, package(archive, pdf, root), '내부 검토 묶음의 전체 바이트가 일치하지 않습니다.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('scope', help='계열·관리 좌표별 독립 문서 승인 이력 대조', allow_abbrev=False)
    print_report = commands.add_parser('report', help='종합 기술보고서 인쇄', allow_abbrev=False)
    print_report.add_argument('--output', type=Path, required=True, help='build/ 아래의 PDF 경로')
    print_report.add_argument('--chrome', help='Chrome 또는 Chromium 실행 파일')
    bundle = commands.add_parser('pack', help='내부 검토 묶음 생성 또는 검증', allow_abbrev=False)
    bundle.add_argument('--submission', type=Path, required=True, help='원본 검토용 ZIP')
    bundle.add_argument('--pdf', type=Path, required=True, help='인쇄 기록과 함께 보관한 종합 기술보고서')
    mode = bundle.add_mutually_exclusive_group(required=True)
    mode.add_argument('--output', type=Path, help='build/ 아래의 별도 ZIP 경로')
    mode.add_argument('--verify', type=Path, help='대조할 내부 검토 묶음')
    args = parser.parse_args()
    try:
        if args.command == 'scope':
            print(provenance.encode(approval_scope()).decode(), end='')
        elif args.command == 'report':
            render(args.output, args.chrome)
            print('종합 기술보고서 PDF와 인쇄 기록 생성 · 미제출 초안')
        else:
            pack(args.submission, args.pdf, args.output, args.verify)
            print(f'내부 검토 묶음 {"생성" if args.output else "검증"} 완료 · 외부 전달 금지')
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        parser.exit(1, f'종합 기술보고서·내부 검토 묶음 처리 실패: {exc}\n')


if __name__ == '__main__':
    main()
