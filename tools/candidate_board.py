"""한 실행과 현재 검토 근거에서 비공개 릴리스 후보 현황판을 만든다."""

import argparse
import csv
import re
from collections import Counter
from html import escape
from pathlib import Path
from xml.etree.ElementTree import ParseError

from . import candidate, catalog, phase2, report, review_packet


STYLE = '''
* {box-sizing:border-box}
body {margin:0; background:#f2f6fa; color:#192f45; font:1rem/1.6 system-ui,sans-serif;
      font-variant-numeric:tabular-nums; word-break:keep-all; overflow-wrap:anywhere}
.wrap {width:min(1080px,92%); margin:auto}
header {background:linear-gradient(110deg,#101f37,#12374a); color:white; padding:28px 0 48px}
header .wrap,.row,.bar {display:flex; align-items:center; justify-content:space-between; gap:12px}
header b {color:#82efdd; font-size:.9rem}
h1,h2,h3,p,dl,dd,ul {margin:0}
h1 {font-size:clamp(1.8rem,4vw,2.4rem); letter-spacing:-.04em; margin:2px 0}
header p {color:#d7e6ef}
header .checks {margin-top:6px; font-size:.9rem}
header dl {padding:12px 18px; background:#ffffff0e; border:1px solid #ffffff36; border-radius:12px}
header .row {gap:36px}
header a {color:#82efdd}
main.wrap {margin:-22px auto 34px}
.grid {display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:16px}
article,form,li {background:white; border:1px solid #d4dee7; border-radius:12px}
article {padding:18px 22px}
h2 {font-size:1.26rem; letter-spacing:-.02em}
h3 {font-size:.92rem; color:#415870; margin:14px 0 4px}
.badge {display:inline-block; border-radius:6px; padding:3px 10px; font-size:.87rem; font-weight:700}
.hold {color:#8c4100; background:#fff0dc}
.ok {color:#00665b; background:#ddf7ef}
article dl,details {font-size:.93rem}
article dl .row {padding:3px 0; border-bottom:1px solid #edf2f7}
dd {font-weight:650; text-align:right}
details,.guide,label,footer {color:#496177}
.guide,footer {font-size:.9rem; margin-top:12px}
summary {cursor:pointer; font-weight:600; padding:10px 0}
details[open] {margin-bottom:12px}
details p {margin-bottom:6px}
code {font-size:.94em}
a {color:#00665b; text-underline-offset:4px; font-weight:650}
article a {display:block; padding-top:8px; border-top:1px solid #d4dee7; font-size:.94rem}
#holds {scroll-margin-top:14px; margin:24px 0 10px}
#count {color:#00665b; font-size:1rem; margin-left:8px}
form:not([hidden]) {display:grid; grid-template-columns:2fr 1fr 1fr auto; gap:12px; align-items:end; padding:14px 18px}
label {display:grid; gap:3px; min-width:0; font-size:.92rem}
input,select,button {font:inherit; font-size:1rem; color:inherit; width:100%; min-width:0; height:44px;
                    border:1px solid #bccbd8; border-radius:8px; background:white; padding:0 10px}
button {background:#00665b; color:white; border:none; padding:0 18px; cursor:pointer}
:focus-visible {outline:3px solid #2376c9; outline-offset:3px}
ul {padding:0; list-style:none; margin:12px 0}
li:not([hidden]) {display:grid; grid-template-columns:100px 1fr; align-items:baseline; gap:14px; padding:14px 18px; margin:8px 0}
li .badge {background:#e2eefb; color:#244c77; text-align:center}
li[data-kind=manual] .badge {background:#f0ebfb; color:#674088}
li small {display:block; color:#496177; margin-bottom:3px; font-weight:650}
li code {background:#edf2f7; border-radius:3px; padding:0 3px}
footer {padding-top:14px; border-top:1px solid #d4dee7}
@media(max-width:760px) {
  header .wrap {display:block}
  header dl {padding:10px 12px; margin-top:14px}
  header .row {gap:8px}
  .grid {grid-template-columns:1fr}
  article,form:not([hidden]),li:not([hidden]) {padding:14px}
  form:not([hidden]) {grid-template-columns:repeat(2,minmax(0,1fr))}
  form label:first-child,button {grid-column:1/-1}
  li:not([hidden]) {grid-template-columns:1fr; gap:6px; justify-items:start}
  .bar {flex-wrap:wrap}
}
'''

SCRIPT = '''
const form = document.querySelector('form');
const {line, kind, query} = form.elements;
const rows = [...document.querySelectorAll('#items li')];
function filter() {
  const text = query.value.trim().toLowerCase();
  let count = 0;
  for (const row of rows) {
    row.hidden = (line.value && !row.dataset.lines.split(' ').includes(line.value)) ||
                 (kind.value && row.dataset.kind !== kind.value) ||
                 !row.textContent.toLowerCase().includes(text);
    if (!row.hidden) count++;
  }
  document.querySelector('#count').textContent = `${count} / ${rows.length}건`;
  document.querySelector('#empty').hidden = count !== 0;
}
form.hidden = false;
form.addEventListener('input', filter);
form.addEventListener('submit', event => event.preventDefault());
form.addEventListener('reset', () => requestAnimationFrame(filter));
for (const link of document.querySelectorAll('a[href="#holds"]')) {
  link.addEventListener('click', () => {
    form.reset();
    line.value = link.dataset.line || '';
    filter();
  });
}
filter();
'''


def metric(label, value):
    return f'<div class="row"><dt>{label}</dt><dd>{value}</dd></div>'


def panel(row):
    line = row['line']
    holds = row['holds']
    status = '<span class="badge hold">보류</span>' if holds else '<span class="badge ok">내부 근거 충족</span>'
    bound = row['bound']
    binding = '미대조' if bound is None else '일치' if bound else '불일치'
    platform = '통과' if row['platform'] is None else '보류'
    modules = row['modules']
    permissions = row['permissions']
    cache = rights = targets = compared = identical = '미대조'
    if permissions is not None:
        cache = f'{permissions["match"]}/{modules}'
        rights = f'{permissions["approved"]}/{modules}'
    if row['rebuild'] is not None:
        runtime, _ = row['rebuild']
        targets = f'{runtime["targets"]}/{runtime["jar_projects"]}'
        compared = f'{runtime["compared"]}/{runtime["jar_projects"]}'
        identical = f'{runtime["identical"]}/{runtime["compared"]}'
    counts = row['counts']
    total = sum(counts.values(), Counter())
    products = []
    for name, group in counts.items():
        states = ' · '.join(f'{label} {group[state]}건' for state, label in report.STATUSES.items() if group[state])
        products.append(f'<p><strong>{escape(name)}</strong> · {states or "대상 없음"}</p>')
    manual = sum(hold in candidate.MANUAL_HOLDS for hold in holds)
    return f'''<article>
<div class="row"><h2>{escape(line)}</h2>{status}</div>
<h3>시험과 파일 대조</h3><dl>
{metric('기준 Maven ↔ 검증 SBOM', binding)}
{metric('교차 OS 공통 시험', platform)}
{metric('기본·소스 JAR 원장 쌍', f'{row["pairs"]}/{modules}')}
{metric('관리 모듈 캐시 일치', cache)}
{metric('재빌드 target / 대상 JAR', targets)}
{metric('센터 대조 / 대상 JAR', compared)}
{metric('전체 SHA-256 일치 / 대조', identical)}
</dl><h3>독립 검토와 권리 확인</h3><dl>
{metric('핵심 공개 권고 독립 승인', f'{total["reviewed"]}/{total.total()}')}
{metric('권리 세 항목 모두 충족', rights)}
</dl><details><summary>제품별 검토 상태와 기준 커밋</summary>
{''.join(products)}<p>{escape(phase2.CURRENT[line])} · <code>{escape(row['release']['commit'])}</code></p>
</details><a href="#holds" data-line="{escape(line)}">보류 내역 보기 · 근거 확인 {len(holds) - manual}건 · 별도 결정 {manual}건</a>
</article>'''


def item(reason, lines):
    manual = reason in candidate.MANUAL_HOLDS
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', escape(reason))
    return f'''<li data-lines="{escape(' '.join(lines))}" data-kind="{'manual' if manual else 'evidence'}">
<span class="badge">{'별도 결정' if manual else '근거 확인'}</span>
<div><small>{escape(' · '.join(lines))}</small>{text}</div></li>'''


def dashboard(assessment):
    # 검토서 전문, 로컬 경로, 로그와 비공개 검토표의 자유 서술은 HTML에 싣지 않는다.
    reasons = {}
    panels, options = [], []
    for row in assessment.lines:
        panels.append(panel(row))
        options.append(f'<option>{escape(row["line"])}</option>')
        for reason in row['holds']:
            reasons.setdefault(reason, []).append(row['line'])
    ordered = sorted(reasons, key=lambda reason: reason in candidate.MANUAL_HOLDS)
    items = ''.join(item(reason, reasons[reason]) for reason in ordered)
    verified = '통과' if assessment.verified else '미통과'
    junit = '통과' if assessment.junit_ok else '미통과'
    parity = '일치' if assessment.parity_ok else '미통과'
    return f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>릴리스 후보 현황 · 비공개</title><style>{STYLE}</style></head>
<body id="top"><header><div class="wrap"><div><b>egov.3 · 비공개 검토용 · 배포 금지</b>
<h1>릴리스 후보 현황</h1><p>시험 통과와 권고 검토는 패치·후보 채택이나 배포 승인이 아닙니다.</p>
<p class="checks">JUnit·검증 SBOM·영수증 {junit} / Maven·Gradle 시험 JAR {parity}</p></div>
<dl>{metric('지정 실행', verified)}{metric('핵심 권고 독립 승인', f'{assessment.approved}/{assessment.total_reviews}')}
{metric('보류 사유', f'<a href="#holds">{len(reasons)}건 보기</a>')}</dl></div></header>
<main class="wrap"><div class="grid">{''.join(panels)}</div>
<p class="guide">Linux·Windows·macOS 공통 시험 보관본은 지정 실행과 별도입니다. Windows 전용 원본 시험과 서버 시험은 공통 시험에 더하지 않습니다.</p>
<p class="guide">관리 모듈은 POM 전용 BOM을 제외합니다. 캐시 일치만으로 소스 대응·라이선스·재배포 권리를 인정하지 않습니다.
권고는 CVE와 계열별로 세며 Boot는 별도입니다.</p>
<div id="holds" class="bar" tabindex="-1"><h2>보류 내역 <span id="count" role="status">{len(reasons)}건</span></h2>
<a href="#top">맨 위로</a></div>
<form hidden role="search" aria-label="보류 내역 필터">
<label>사유 또는 모듈<input type="search" name="query" placeholder="예: MVC, 라이선스"></label>
<label>계열<select name="line"><option value="">전체</option>{''.join(options)}</select></label>
<label>구분<select name="kind"><option value="">전체</option><option value="evidence">근거 확인</option>
<option value="manual">별도 결정</option></select></label><button type="reset">초기화</button></form>
<p class="guide">같은 사유는 한 번만 표시하고 해당 계열을 모두 적었습니다. 필터는 위의 계열별 집계를 바꾸지 않습니다.</p>
<p id="empty" hidden>조건에 맞는 보류 사유가 없습니다.</p><ul id="items">{items}</ul>
<footer>생성 시점의 내부 검토 결과입니다. 문안 동의·외부 제출은 별도입니다.<br>원장 {assessment.locked_files}개 잠금 대조 · 스냅샷 SHA-256
<code>{escape(assessment.snapshot)}</code></footer></main><script>{SCRIPT}</script></body></html>
'''


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--input', type=Path, required=True, help='한 실행의 검증 결과 디렉터리')
    parser.add_argument('--repository', type=Path, help='관리 모듈의 로컬 Maven 캐시')
    parser.add_argument('--reviews', type=Path, help='권리 담당자의 파일별 검토 CSV')
    parser.add_argument('--rebuild', type=Path, help='두 원본 계열의 재빌드 대조 JSON')
    parser.add_argument('--output', type=Path, required=True, help='입력 밖의 저장소 build/ 아래 .html')
    parser.add_argument('--strict', action='store_true', help='후보 보류 시 현황판을 남기고 1로 종료')
    args = parser.parse_args(argv)
    try:
        target = review_packet.local_file(catalog.ROOT, args.output, '.html')
        inputs = (args.input, args.repository, args.reviews, args.rebuild)
        if any(target.is_relative_to(path.resolve()) for path in inputs if path is not None):
            raise ValueError('현황판은 입력 밖에 저장하세요.')
        assessment = candidate.assess(args.input, repository=args.repository, reviews_file=args.reviews,
                                      rebuild=args.rebuild)
        review_packet.save(target, dashboard(assessment).encode('utf-8'))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, csv.Error, ParseError) as exc:
        parser.exit(2, f'후보 현황판 생성 실패: {exc}\n')
    print(f'내부 후보 {"근거 충족" if assessment.complete else "보류"} · 배포 승인 아님')
    return int(args.strict and not assessment.complete)


if __name__ == '__main__':
    raise SystemExit(main())
