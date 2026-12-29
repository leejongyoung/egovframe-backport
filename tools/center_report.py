"""표준프레임워크센터와 소스 확인 절차를 논의하기 위한 미제출 초안을 A4 PDF로 저장한다."""

import argparse
from pathlib import Path

from tools import report_pdf


# 검토 기록이나 제출 문안을 가져오지 않고 이 예시에 필요한 공개 자료만 인용한다.
RUNTIME = 'https://github.com/eGovFramework/egovframe-runtime/blob'
README = f'{RUNTIME}/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md'
ROOT_POM = f'{RUNTIME}/617153f5854ed707b93a3783f2b95743035460b1/pom.xml'
MAVEN = 'https://maven.egovframe.go.kr/maven/org/springframework'
VERSION = '6.2.19-egov.2'
BOM = f'{MAVEN}/spring-framework-bom/{VERSION}/spring-framework-bom-{VERSION}.pom'
MODULE = f'{MAVEN}/spring-webmvc/{VERSION}/spring-webmvc-{VERSION}'


STYLE = '''
@page {size:A4 portrait; margin:16mm}
:root {--ink:#182e42; --muted:#506579; --rule:#d2dfe6; --accent:#006c65;
  font:11pt/1.55 -apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Malgun Gothic','Noto Sans CJK KR',sans-serif;
  color:var(--ink); word-break:keep-all; print-color-adjust:exact}
body,h1,h2,h3,p,dl,dd {margin:0}
body {display:flex; flex-direction:column; min-height:263mm}
a {color:var(--accent); text-underline-offset:2.5px}
code {font:0.91em/1.5 'SFMono-Regular',Consolas,'Liberation Mono',monospace; white-space:nowrap}
header {border-top:1.3mm solid var(--ink); padding-top:4mm}
.meta,h2,footer {display:flex; justify-content:space-between; align-items:center; gap:3mm}
.meta {font-size:10pt; color:var(--muted)}
.meta strong {color:var(--accent); border:1px solid var(--accent); border-radius:1mm; padding:0.6mm 2.5mm}
h1 {font-size:25pt; line-height:1.3; letter-spacing:-.045em; margin:5mm 0 3mm}
h2 {font-size:15pt; letter-spacing:-.03em; margin:7mm 0 0; padding-bottom:2.5mm; border-bottom:1.5px solid var(--ink)}
h2 span {font-size:10pt; color:var(--accent); letter-spacing:0}
article {display:grid; grid-template-columns:10mm 1fr; padding:3.5mm 0; break-inside:avoid}
article + article,dt:not(:first-child),dd:not(:first-of-type) {border-top:1px solid var(--rule)}
.step {font-size:13pt; color:var(--accent); font-weight:700}
h3 {font-size:12pt; margin-bottom:1mm}
.example {display:grid; grid-template-columns:22mm 1fr; gap:1mm; margin-top:2.5mm;
  font-size:10.5pt; color:var(--muted)}
aside {background:#eef6f6; border-left:1mm solid var(--accent); padding:3.5mm 4mm}
aside strong {color:var(--accent); margin-right:2mm}
dl {display:grid; grid-template-columns:34mm 1fr}
dt,dd {padding:2.8mm 0}
dt {font-weight:700}
footer {margin-top:auto; padding-top:3mm; border-top:1px solid var(--rule); color:var(--muted); font-size:9.5pt}
'''


def write_page(page):
    page.write_text(f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<title>eGov 자체 빌드의 소스 JAR 찾기 · 기술 보고서 초안</title>
<style>{STYLE}</style></head><body>
<header>
  <div class="meta"><span>표준프레임워크센터 검토 요청 · 기술 보고서</span><strong>미제출 초안</strong></div>
  <h1>eGov 자체 빌드의 소스 JAR 찾기</h1>
  <p>실행환경 README의 <a href="{README}#L128-L135">주요 라이브러리 버전</a> 아래에
  <code>spring-webmvc</code> 예시 한 건을 추가할 것을 제안합니다.
  <a href="{README}#L202-L215">Maven 저장소 설정</a>을 반복하지 않고, 버전표에서 해당 소스 파일까지
  찾아가는 방법만 안내합니다. 코드와 의존성은 바꾸지 않습니다.</p>
</header>
<main>
  <h2>소스 확인 절차 <span>예시 기준 · 실행환경 v5.1.0-Beta-2</span></h2>
  <article><span class="step">01</span><div>
    <h3>관리 버전 확인</h3>
    <p>루트 POM의 <a href="{ROOT_POM}#L508-L514">BOM 선언</a>과
    <a href="{ROOT_POM}#L73">버전 속성</a>을 따라 <a href="{BOM}">Spring Framework BOM</a>을 엽니다.
    <code>dependencyManagement</code>에서 <code>spring-webmvc</code>의 관리 버전은 <code>{VERSION}</code>입니다.</p>
  </div></article>
  <article><span class="step">02</span><div>
    <h3>모듈 좌표와 소스 파일 대조</h3>
    <p><a href="{MODULE}.pom">모듈 POM</a>의 좌표를 확인한 뒤 같은 좌표에서 분류자(classifier)가
    <code>sources</code>인 JAR을 받습니다. 이 파일에는 <code>DispatcherServlet.java</code>가 들어 있습니다.</p>
    <div class="example">
      <span>모듈 좌표</span><code>org.springframework:spring-webmvc:{VERSION}</code>
      <span>소스 JAR</span><a href="{MODULE}-sources.jar"><code>spring-webmvc-{VERSION}-sources.jar</code></a>
    </div>
  </div></article>
  <aside><strong>확인 범위</strong>관리 버전은 애플리케이션에 실제 포함된 버전과 다를 수 있으므로
  의존성 트리와 최종 배포 파일을 별도로 확인해야 합니다. 소스 JAR만으로는 배포 바이너리의 빌드에 사용한
  커밋이나 반영된 변경 목록을 확정할 수 없습니다.</aside>
  <h2>센터에 드리는 질문</h2>
  <dl>
    <dt>문서 유지보수</dt><dd>이 두 단계를 README에 추가해도 될까요? 다음 버전에서는 기존 예시를 유지할지,
    새 버전에 맞춰 좌표와 링크를 갱신할지 의견을 부탁드립니다.</dd>
    <dt>빌드 근거</dt><dd>이 모듈의 빌드 기준 태그나 커밋, 반영한 Spring 변경 목록과 배포 바이너리의
    대응 관계를 확인할 수 있는 공개 자료가 있을까요?</dd>
    <dt>변경·재배포</dt><dd>소스나 바이너리를 수정해 재배포할 때 적용할 라이선스와 저작권 고지,
    변경 표시 요건은 어느 문서에서 확인할 수 있을까요?</dd>
  </dl>
</main>
<footer><span>공개 자료 확인일 · 2026. 12. 29.</span><span>밑줄은 실행환경 원문과 센터 Maven 배포 파일로 연결됩니다.</span></footer>
</body></html>''', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--output', type=Path, required=True, help='검토용 PDF 파일 경로')
    parser.add_argument('--chrome', help='Chrome 또는 Chromium 실행 파일 경로')
    args = parser.parse_args()
    try:
        report_pdf.render_pdf(args.output, write_page, args.chrome)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'기술 보고서 PDF 생성 실패: {exc}\n')
    print(f'기술 보고서 초안 저장: {args.output} · 미제출 · 외부 전달 전 담당자 검토와 승인 필요')


if __name__ == '__main__':
    main()
