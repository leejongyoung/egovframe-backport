"""한 실행과 현재 검토 근거에서 비공개 릴리스 후보 현황판을 만든다."""

import argparse
import csv
import re
from collections import Counter
from html import escape
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from verification.transition.portal import rollback, run as portal_run
from verification.transition.portal.persistent import freeze, live
from verification.transition.starters import run as starter_run

from . import (candidate, catalog, compatibility_matrix, native_compare, phase2, phase9_report, quality_panel,
               reactor43, recovery_view, report, reproduction_view, review_packet, runtime43_tests)


STYLE = '''
* {box-sizing:border-box}
body {margin:0; background:#f2f5f8; color:#152d42; font:1rem/1.55 system-ui,sans-serif;
      font-variant-numeric:tabular-nums; word-break:keep-all; overflow-wrap:anywhere}
.wrap {width:min(1136px,92%); margin:auto}
header {background:linear-gradient(108deg,#10223b,#114750); color:white; padding:26px 0}
header .wrap,.row,.bar,nav {display:flex; align-items:center; justify-content:space-between; gap:12px}
header b {color:#91efdc; font-size:.9rem; letter-spacing:.03em}
h1,h2,h3,h4,p,dl,dd,ul {margin:0}
h1 {font-size:clamp(1.7rem,4vw,2.4rem); letter-spacing:-.04em}
header .bar {justify-content:start; margin:3px 0}
header p {color:#d7e6ef}
header dl {padding:12px 18px; background:#ffffff0e; border:1px solid #ffffff36; border-radius:12px}
header .row {gap:36px}
header a {color:#91efdc}
a {color:#006457; text-underline-offset:4px; font-weight:650}
nav {justify-content:start; gap:8px 24px; padding:12px 0; font-size:.93rem; border-bottom:1px solid #ccd8e1}
nav a {padding:8px 0}
nav,.bar {flex-wrap:wrap}
main.wrap {margin-bottom:34px}
section {scroll-margin-top:14px; margin-top:24px}
section>.bar {margin-bottom:10px}
.bar>a {font-size:.92rem}
.grid {display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:16px; margin-top:14px}
#tests .grid,#starters .grid,#persistence .grid {grid-template-columns:repeat(3,minmax(0,1fr)); align-items:start}
article,form,li {background:white; border:1px solid #d4dee7; border-radius:12px}
article {padding:18px 22px}
h2 {font-size:1.35rem; letter-spacing:-.03em}
h3 {font-size:1.15rem; letter-spacing:-.02em}
h4 {font-size:.92rem; color:#415870; margin:14px 0 4px}
.badge {display:inline-block; border-radius:6px; padding:3px 10px; font-size:.87rem; font-weight:700}
.hold {color:#823800; background:#ffead0}
.ok {color:#00665b; background:#ddf7ef}
.neutral {color:#43596e; background:#edf2f7}
article dl,details {font-size:.93rem}
article dl .row {padding:5px 0; border-bottom:1px solid #edf2f7}
dd {font-weight:650; text-align:right}
details,.guide,label,footer {color:#455e73}
.guide,footer {font-size:.92rem; margin-top:10px}
summary {cursor:pointer; font-weight:600; padding:12px 0}
details p {margin-bottom:8px}
code {font-size:.94em}
article a {display:block; padding-top:8px; border-top:1px solid #d4dee7; font-size:.94rem}
#tests article {border-top:4px solid #29618a}
#tests article+article {border-top-color:#7660a3}
#tests .guide,#starters article .guide {margin:6px 0}
#starters article {padding-bottom:8px}
#starters details code,#portal details code,#persistence details code {display:block}
#persistence article .guide {margin:4px 0 8px}
#persistence details {margin-top:8px}
#tests dl .row:first-child {font-weight:700; font-size:1.06rem; padding:10px 0}
#native .grid {align-items:start}
#native article {padding-bottom:4px}
#native table {width:100%; border-collapse:collapse; margin-top:8px; table-layout:fixed;
               font-size:clamp(.8rem,3.8vw,.94rem); text-align:right}
#native th,#native td {padding:5px 0; border-bottom:1px solid #e1e9f0}
#native th:first-child {text-align:left; width:36%; color:#455e73}
#native thead th {color:#006457}
#native tbody th {font-weight:500}
#native tbody+tbody tr:first-child {background:#edf5fa; font-weight:700}
#native details p {border-top:1px solid #e1e9f0; padding-top:8px}
#native details strong {color:#152d42}
#count {color:#006457; font-size:1rem; margin-left:8px}
form:not([hidden]) {display:grid; grid-template-columns:2fr 1.2fr 1fr 1fr auto; gap:12px; align-items:end; padding:14px 18px}
label {display:grid; gap:3px; min-width:0; font-size:.92rem; font-weight:600}
input,select,button {font:inherit; font-weight:400; font-size:1rem; color:#152d42; width:100%; min-width:0; min-height:44px;
                    border:1px solid #8397a9; border-radius:8px; background:white; padding:0 8px}
button {background:#006457; color:white; border:none; padding:0 18px; cursor:pointer}
#toggle {width:auto; padding:0 12px; font-size:.92rem}
:focus-visible {outline:3px solid #2376c9; outline-offset:3px}
header :focus-visible {outline-color:#91efdc}
ul {padding:0; list-style:none; margin:12px 0}
li:not([hidden]) {display:grid; grid-template-columns:100px minmax(0,1fr); align-items:baseline; gap:14px; padding:12px 18px; margin:8px 0}
li .badge {background:#e2eefb; color:#244c77; text-align:center}
li[data-kind=manual] .badge {background:#f0ebfb; color:#674088}
li small {display:block; color:#455e73; margin-bottom:3px; font-weight:650}
li code {background:#edf2f7; border-radius:3px; padding:0 3px}
#empty {padding:16px 0; font-weight:600}
footer {padding-top:14px; margin-top:24px; border-top:1px solid #d4dee7}
@media(max-width:960px) {
  #tests .grid,#starters .grid,#persistence .grid {grid-template-columns:minmax(0,1fr)}
  form:not([hidden]) {grid-template-columns:repeat(3,minmax(0,1fr)) auto}
  form label:first-child {grid-column:1/-1}
}
@media(max-width:760px) {
  header {padding:18px 0}
  header .wrap {display:block}
  header dl {padding:10px 12px; margin-top:14px}
  header .row {gap:8px}
  nav {display:grid; grid-template-columns:auto auto; justify-content:start; gap:0 18px; padding:6px 0}
  section {margin-top:18px}
  .grid {grid-template-columns:1fr}
  article,form:not([hidden]),li:not([hidden]) {padding:14px}
  form:not([hidden]) {grid-template-columns:repeat(2,minmax(0,1fr))}
  li:not([hidden]) {grid-template-columns:minmax(0,1fr); gap:6px; justify-items:start}
}
'''

SCRIPT = '''
const form = document.querySelector('form');
const toggle = document.querySelector('#toggle');
const compact = matchMedia('(max-width:760px)');
function showFilters(open) {
  toggle.hidden = !compact.matches;
  form.hidden = !open && compact.matches;
  toggle.setAttribute('aria-expanded', String(!form.hidden));
}
toggle.addEventListener('click', () => showFilters(form.hidden));
compact.addEventListener('change', () => showFilters(false));
const {line, kind, scope, query} = form.elements;
const rows = [...document.querySelectorAll('#items li')];
function filter() {
  const text = query.value.trim().toLowerCase();
  let count = 0;
  for (const row of rows) {
    row.hidden = (line.value && !row.dataset.lines.split(' ').includes(line.value)) ||
                 (kind.value && row.dataset.kind !== kind.value) ||
                 (scope.value && row.dataset.scope !== scope.value) ||
                 !row.textContent.toLowerCase().includes(text);
    if (!row.hidden) count++;
  }
  document.querySelector('#count').textContent = `${count} / ${rows.length}건`;
  document.querySelector('#empty').hidden = count !== 0;
  toggle.textContent = line.value || kind.value || scope.value || text ? '필터 적용 중' : '필터';
}
showFilters(false);
form.addEventListener('input', filter);
form.addEventListener('submit', event => event.preventDefault());
form.addEventListener('reset', () => requestAnimationFrame(filter));
for (const link of document.querySelectorAll('a[href="#holds"]')) {
  link.addEventListener('click', () => {
    form.reset();
    line.value = link.dataset.line || '';
    kind.value = link.dataset.kind || '';
    showFilters(Boolean(line.value || kind.value));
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
    blockers = ''
    if row['rebuild'] is not None:
        runtime, blocked = row['rebuild']
        if blocked:
            entries = ''.join(f'<p><code>{escape(gav)}</code> · {escape(reason)}</p>'
                              for gav, reason in blocked.items())
            blockers = (f'<details><summary>{escape(line)} 원본 JAR 배포 차단 {len(blocked)}건</summary>'
                        f'{entries}</details>')
        targets = f'{runtime["targets"]}/{runtime["jar_projects"]}'
        compared = f'{runtime["compared"]}/{runtime["jar_projects"]}'
        if runtime['compared']:
            identical = f'{runtime["identical"]}/{runtime["compared"]}'
    counts = row['counts']
    total = sum(counts.values(), Counter())
    products = []
    for name, group in counts.items():
        states = ' · '.join(f'{label} {group[state]}건' for state, label in report.STATUSES.items() if group[state])
        products.append(f'<p><strong>{escape(name)}</strong> · {states or "대상 없음"}</p>')
    manual = sum(hold in candidate.MANUAL_HOLDS for hold in holds)
    return f'''<article>
<div class="bar"><h3>{escape(line)}</h3>{status}</div>
<h4>지정 실행과 별도 공통 시험</h4><dl>
{metric('기준 Maven ↔ 검증 SBOM', binding)}
{metric('교차 OS 공통 시험', platform)}
</dl><h4>원본 재빌드 · 센터 파일 대조</h4><dl>
{metric('재빌드 target / 대상 JAR', targets)}
{metric('센터 대조 / 대상 JAR', compared)}
{metric('전체 SHA-256 일치 / 대조', identical)}
</dl>{blockers}<h4>관리 모듈과 독립 검토</h4><dl>
{metric('기본·소스 JAR 원장 쌍', f'{row["pairs"]}/{modules}')}
{metric('관리 모듈 캐시 일치', cache)}
{metric('권리 세 항목 모두 충족', rights)}
{metric('핵심 공개 권고 독립 승인', f'{total["reviewed"]}/{total.total()}')}
</dl><details><summary>제품별 검토 상태와 기준 커밋</summary>
{''.join(products)}<p>{escape(phase2.CURRENT[line])} · <code>{escape(row['release']['commit'])}</code></p>
</details><a href="#holds" data-line="{escape(line)}">{escape(line)} 보류 내역 · 근거 확인 {len(holds) - manual}건 · 별도 결정 {manual}건</a>
</article>'''


def item(reason, lines):
    manual = reason in candidate.MANUAL_HOLDS
    scope = 'single' if len(lines) == 1 else 'shared'
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', escape(reason))
    return f'''<li data-lines="{escape(' '.join(lines))}" data-kind="{'manual' if manual else 'evidence'}" data-scope="{scope}">
<span class="badge">{'별도 결정' if manual else '근거 확인'}</span>
<div><small>{escape(' · '.join(lines))}</small>{text}</div></li>'''


TRIALS = {
    'original': ('원본', '태그의 validation 그대로'),
    'derived': ('파생본', 'validation 클래스 보충'),
    'services': ('서비스 대조군 · 파생본', 'validation 보충과 시험 수정안 적용'),
}


def trial_panel(kind, run):
    title, description = TRIALS[kind]
    if run is None:
        return f'''<article><div class="bar"><h3>{title}</h3><span class="badge neutral">미대조</span></div>
<p class="guide">{description}</p><p><code>--{kind}</code> 입력 없음</p></article>'''
    status = ('<span class="badge ok">시험 통과</span>' if run['complete'] else
              '<span class="badge hold">시험 미통과</span>')
    totals = run['totals']
    projects = run['projects']

    def ratio(counts):
        return f'{counts["passed"]:,}/{counts["tests"]:,}' if counts['tests'] else '미실행'

    issues = []
    for name, project in projects.items():
        absent = sum(map(len, project['missing'].values()))
        if project['classification'] not in ('passed', 'pom', 'no-test-source'):
            issues.append(f'''<p><code>{escape(name)}</code><br>Maven {escape(project['reactor'])} ·
실패 {project['failures']} · 오류 {project['errors']} · 건너뜀 {project['skipped']} · 미실행 {absent}메서드</p>''')
    details = f'<details><summary>확인할 모듈 {len(issues)}개</summary>{"".join(issues)}</details>' if issues else ''
    return f'''<article><div class="bar"><h3>{title}</h3>{status}</div><p class="guide">{description}</p><dl>
{metric('통과 / 사례', ratio(totals))}
{metric('Maven 종료 코드', run['exit_code'])}
{metric('실패 / 오류', f'{totals["failures"]} / {totals["errors"]}')}
{metric('건너뜀', totals['skipped'])}
{metric('미실행 메서드', totals['missing_methods'])}
{metric('그중 MVC 통과 / 사례', ratio(projects[reactor43.MVC]))}
{metric('그중 Excel 통과 / 사례', ratio(projects[runtime43_tests.EXCEL]))}
</dl>{details}</article>'''


NATIVE_LINES = {f'line{code}': label for label, code in catalog.LINES.items()}
REACTOR_STATES = {'SUCCESS': '성공', 'FAILURE': '실패', 'SKIPPED': '생략'}


def recorded(counts):
    return f'{counts["passed"]:,}/{counts["tests"]:,}' if counts['tests'] else '기록 없음'


def project_changes(pair):
    before, after = pair['original']['projects'], pair['control']['projects']
    changes = pair['changes']
    relevant = (name for name, project in after.items()
                if name in changes or project['reactor'] != 'SUCCESS' or project['skipped'])
    rows = []
    for name in sorted(relevant, key=lambda name: (name not in changes, name)):
        old, new = before[name], after[name]
        states = f'{REACTOR_STATES[old["reactor"]]} → {REACTOR_STATES[new["reactor"]]}'
        rows.append(f'''<p><code>{escape(name)}</code><br><strong>{states}</strong> · 통과/기록: {recorded(old)} → {recorded(new)}
<br>실패 {old["failures"]} → {new["failures"]} · 오류 {old["errors"]} → {new["errors"]} · 건너뜀 {old["skipped"]} → {new["skipped"]}</p>''')
    if not rows:
        return '<p class="guide">프로젝트 상태 변경 없음</p>'
    return f'''<details><summary>프로젝트 상세 · 상태 변경 {len(changes)}개</summary>
<p>상태가 바뀐 프로젝트부터 표시합니다. 상태가 같아도 대조군에 실패·생략 또는 건너뜀이 남으면 함께 표시합니다.</p>
{''.join(rows)}</details>'''


def native_panel(pair):
    title = f'{native_compare.SYSTEMS[pair["os"]]} · {NATIVE_LINES[pair["line"]]}'
    delta = pair['delta']['totals']['tests']
    columns = []
    for key in ('original', 'control'):
        run = pair[key]
        projects, tests = run['reactor'], run['totals']
        status = {'success': '성공', 'maven-failure': '실패'}[run['status']]
        columns.append((
            f'{status} ({run["exit_code"]})',
            f'{projects["SUCCESS"]}/{sum(projects.values())}',
            f'{projects["FAILURE"]}/{projects["SKIPPED"]}',
            recorded(tests),
            f'{tests["failures"]}/{tests["errors"]}',
            tests['skipped'],
        ))
    labels = ('Maven (종료)', '프로젝트 성공/전체', '실패/생략', '시험 통과/기록', '실패/오류', '건너뜀')
    rows = [f'<tr><th scope="row">{label}</th><td>{old}</td><td>{new}</td></tr>'
            for label, old, new in zip(labels, *columns, strict=True)]
    return f'''<article><div class="bar"><h3>{title}</h3>
<span class="badge neutral">기록 증감 {delta:+,}건</span></div>
<table aria-label="{title} 원본과 시험 대조군"><thead><tr><th scope="col">구분</th>
<th scope="col">원본</th><th scope="col">대조군</th></tr></thead>
<tbody>{''.join(rows[:3])}</tbody><tbody>{''.join(rows[3:])}</tbody></table>
{project_changes(pair)}</article>'''


def native_comparison(native):
    if native is None:
        return '''<p class="guide"><span class="badge neutral">미대조</span>
<code>--native-original</code>과 <code>--native-control</code> 입력 없음</p>'''
    old, new = native['runs']['original'], native['runs']['control']
    cards = ''.join(native_panel(pair) for pair in native['pairs'])
    return f'''<p><span class="badge hold">시험 전용 · 보류 유지</span>
원본 #{escape(old['id'])} (시도 {escape(old['attempt'])}) → 대조군 #{escape(new['id'])} (시도 {escape(new['attempt'])})</p>
<p class="guide">같은 OS와 계열의 원본에 시험 수정안만 적용한 결과입니다. Maven 성공은 전체 시험 통과나 후보 승인이 아닙니다.</p>
<p class="guide">프로젝트 생략과 시험 건너뜀은 다릅니다. XML 기록에는 건너뜀을 포함합니다. 기록 증감은 대조군에서 원본을 뺀 사례 수입니다.</p>
<div class="grid">{cards}</div>'''


def passed_tests(counts):
    return counts['tests'] - counts['failures'] - counts['errors'] - counts['skipped']


def starter_panel(title, runs):
    compile_only = runs[0]['phase'] == 'unchanged'
    successes = sum(run['passed'] for run in runs)
    tone = 'hold' if successes < len(runs) else 'neutral' if compile_only else 'ok'
    state = '컴파일 성공' if compile_only else '시험 통과'
    rows, details = [], []
    passed = tests = 0
    for run in runs:
        module = escape(run['module'])
        if compile_only:
            result = f'{"성공" if run["passed"] else "실패"} (종료 {run["exit"]:d})'
        else:
            counts = run['counts']
            done = passed_tests(counts)
            passed += done
            tests += counts['tests']
            ratio = f'{done:,}/{counts["tests"]:,}' if counts['tests'] else '기록 없음'
            result = f'{"통과" if run["passed"] else "미통과"} · {ratio}'
            digest = escape(run['jar_sha256']) if run['jar_sha256'] else '미확인'
            details.append(f'''<p><strong>{module}</strong> · Maven 종료 {run["exit"]:d}<br>
실패 {counts["failures"]:,} · 오류 {counts["errors"]:,} · 건너뜀 {counts["skipped"]:,}
<code>{digest}</code></p>''')
        rows.append(metric(module, result))
    summary = '시험 미실행 · 동작 미확인' if compile_only else (
        f'통과/기록 {passed:,}/{tests:,}' if tests else '시험 기록 없음')
    more = (f'<details><summary>{title} 상세 · 시험 JAR SHA-256</summary>{"".join(details)}</details>'
            if details else '')
    return f'''<article><div class="bar"><h3>{title}</h3>
<span class="badge {tone}">{successes}/{len(runs)} 모듈 {state}</span></div>
<p class="guide">Boot {escape(runs[0]["boot"])} · {summary}</p>
<dl>{''.join(rows)}</dl>{more}</article>'''


def starter_comparison(starters):
    if starters is None:
        return '''<p class="guide"><span class="badge neutral">미대조</span>
<code>--starters</code> 입력 없음</p>'''
    phases = (('baseline', '기준 시험'), ('unchanged', '무수정 컴파일'), ('migrated', '이행 후 시험'))
    cards = ''.join(starter_panel(title, [run for run in starters['runs'] if run['phase'] == phase])
                    for phase, title in phases)
    return f'''<p><span class="badge hold">시험 전용 · 보류 유지</span>
Beta-2 기준 커밋 <code>{escape(starters["revision"])}</code></p>
<p class="guide">무수정 단계는 공개 Boot BOM만 바꿔 컴파일합니다. 이행한 사본의 시험 통과는 무수정 호환이나 배포 승인이 아닙니다.</p>
<div class="grid">{cards}</div>'''


def portal_panel(title, run):
    counts = run['counts']
    passed = passed_tests(counts)
    ratio = f'{passed:,}/{counts["tests"]:,}' if counts['tests'] else '기록 없음'
    status = ('<span class="badge ok">시험 통과</span>' if run['passed'] and counts['tests'] else
              '<span class="badge hold">시험 미통과</span>')
    boot = escape(run['boot'])
    return f'''<article><div class="bar"><h3>{title} · Boot {boot}</h3>{status}</div>
<dl>{metric('포털 시험 통과 / 기록', ratio)}
{metric('실패 / 오류', f'{counts["failures"]:,} / {counts["errors"]:,}')}
{metric('건너뜀', f'{counts["skipped"]:,}')}</dl>
<details><summary>Boot {boot} · 포털 WAR SHA-256</summary>
<code>{escape(run["war_sha256"])}</code></details></article>'''


def portal_comparison(portal):
    if portal is None:
        return '''<p class="guide"><span class="badge neutral">미대조</span>
<code>--portal</code> 입력 없음</p>'''
    runs = {run['phase']: run for run in portal['runs']}
    return f'''<p><span class="badge hold">로컬 시험 · 보류 유지</span>
스타터 기준 커밋 <code>{escape(portal["revision"])}</code></p>
<p class="guide">같은 포털 소스에 각 Boot 버전용 스타터 네 개를 함께 적용했습니다.
건너뜀은 기록에 포함합니다. 스타터별 시험과 합산하지 않으며 배포 승인이 아닙니다.</p>
<div class="grid">{portal_panel('기준', runs['baseline'])}{portal_panel('이행 후', runs['migrated'])}</div>'''


DB_STAGES = {'before': '신청·첨부 후 백업', 'switch': '전환 후 승인·집계', 'restore': '복원 후 재승인·신청'}


def persistence_comparison(proof):
    if proof is None:
        return '''<p class="guide"><span class="badge neutral">미대조</span>
<code>--persistence</code> 입력 없음 · 포털 시험만으로는 Beta-2의 영속 DB 전환·복원을 확인할 수 없습니다.</p>'''
    engines = {row['engine']: row for row in proof['engines']}
    cards = []
    for name, label in candidate.DB_LABELS.items():
        if name not in engines:
            cards.append(f'''<article><div class="bar"><h3>{label}</h3><span class="badge hold">미대조</span></div>
<p class="guide">이 실행에 전환·복원 기록이 없습니다.</p></article>''')
            continue
        engine = engines[name]
        stages = ''.join(metric(DB_STAGES[stage], f'Boot {portal_run.PHASES[phase]}')
                         for stage, phase in rollback.STAGES)
        cards.append(f'''<article><div class="bar"><h3>{label}</h3><span class="badge ok">전환·복원 통과</span></div>
<p class="guide">서버 버전 {escape(engine['version'])}</p><dl>{stages}</dl></article>''')
    hashes = ''.join(f'<p>{label} · Boot {portal_run.PHASES[phase]}<code>{escape(proof["war_sha256"][phase])}</code></p>'
                     for phase, label in candidate.PORTAL_LABELS.items())
    status = ('<span class="badge ok">기존 DB 조건 충족</span>' if proof['complete'] else
              '<span class="badge hold">일부만 대조 · DB 조건 미충족</span>')
    return f'''<p>{status} Beta-2 · 전환·복원 통과 {len(engines)}/{len(candidate.DB_LABELS)}종</p>
<p class="guide"><a href="#portal">업무 포털 비교</a>의 두 WAR를 사용했습니다. 같은 DB에서 이행한 뒤,
전환 전 백업을 별도 DB에 복원하고 기준 WAR로 대기 신청·첨부·감사 기록을 확인했습니다.</p>
<div class="grid">{''.join(cards)}</div>
<details><summary>DB 시험에 사용한 두 WAR SHA-256</summary>{hashes}</details>
<p class="guide">세 DB를 한 실행에서 모두 확인해야 합니다. 포털 시험 건수와 합산하지 않으며,
이 조건을 충족해도 두 계열과 egov.3의 후보 진입은 보류입니다.</p>'''


def seconds(ns):
    whole, fraction = divmod(ns, 1_000_000_000)
    return f'{whole}.{fraction:09d}'.rstrip('0').rstrip('.') + '초'


def freeze_comparison(assessment):
    proof = assessment.freeze
    if proof is None:
        return '''<p class="guide"><span class="badge neutral">미대조</span>
<code>--freeze-run</code> 입력 없음 · 기존 DB 전환·복원만으로는 쓰기 중지 중의 복귀를 확인할 수 없습니다.</p>'''
    trials = proof['trials']

    def span(field):
        times = [row[field] for row in trials]
        return f'{seconds(min(times))} ~ {seconds(max(times))}'

    lost = sum(row['lost'] for row in trials)
    duplicates = sum(row['duplicates'] for row in trials)
    missing = len(freeze.MATRIX) - len(trials)
    state = '전체 대조' if proof['complete'] else f'일부만 대조 · 미대조 {missing}개'
    return f'''<p><span class="badge hold">후보 보류 · HOLD</span>
Beta-2 · 복귀 확인 {len(trials)}/{len(freeze.MATRIX)}조합 · {state}</p>
<p class="guide">백업 전에 쓰기를 중지하고 장애 시점별로 별도 DB에 복원한 뒤 기준 WAR에서 쓰기를 재개했습니다.
조회 전용 전환은 이행 후 WAR에서만 시험했습니다. 기존 <a href="#persistence">영속 DB 전환·복원</a>과 합산하지 않습니다.</p>
<p class="guide">확인한 조합의 복구 시간 {span('recovery_ns')} · 쓰기 중지 시간 {span('window_ns')}<br>
복원 직후 손실 {lost}건 · 중복 {duplicates}건 (신청·첨부·감사 기록)</p>
<p class="guide">아래 시간은 복원 시작부터 기준 WAR 준비까지입니다. 쓰기 중지 시간은 백업 전 중지부터 같은 시점까지입니다.</p>
{recovery_view.render(assessment)}
<p class="guide">미대조는 성공도 실패도 아닙니다. 다른 시험의 실패·건너뜀이나 승인 보류는 해소되지 않습니다.
<a href="#holds">남은 사유</a> · <a href="#native">OS별 실패</a> · <a href="#tests">4.3.2 별도 시험</a></p>'''


def live_comparison(proof):
    if proof is None:
        return '''<p class="guide"><span class="badge neutral">미대조</span>
<code>--live-run</code> 입력 없음 · 백업 복원 시험으로 이행판에서 승인한 업무의 보존을 판단하지 않습니다.</p>'''
    trials = proof['trials']
    cards = []
    for row in trials:
        items = []
        for name, label in (('blue', '기준판'), ('green', '이행판')):
            stats = row['resources'][name]
            items.append(f'<h4>{label}</h4><dl>'
                         + metric('누적 CPU 증가', seconds(stats['cpu_ns']))
                         + metric('표본 중 최대 RSS', f'{stats["rss_bytes"] / 2**20:.1f} MiB')
                         + metric('응답 중앙값', f'{stats["median_ns"] / 1e6:.3f} ms') + '</dl>')
        cards.append(f'''<article><h3>JDK {row['jdk']} · {candidate.DB_LABELS[row['engine']]}</h3>
<dl>{metric('예열한 조회판 첫 읽기', seconds(row['read_ns']))}
{metric('이행판 중단 → 기준판 조회', seconds(row['recovery_ns']))}
{metric('손실 / 중복 / 변경', f"{row['lost']} / {row['duplicates']} / {row['changed']}")}</dl>
<details><summary>두 JVM의 요청 표본 비교</summary>{''.join(items)}</details></article>''')
    return f'''<p><span class="badge hold">배포 보류</span> 공유 DB 복귀 {len(trials)}/{len(live.MATRIX)}조합</p>
<p class="guide">같은 DB에 연결한 두 WAR에서 동시 신청과 승인을 대조합니다. 이행판이 승인한 뒤 해당 JVM을
강제 종료하고 기준판에서 다시 로그인해 조회합니다. 이미 확정된 업무만 비교하며 쓰기를 자동 재전송하지 않습니다.</p>
<div class="grid">{''.join(cards)}</div>
<p class="guide">DB가 살아 있는 로컬 시험입니다. DB 복원 시간, 실서비스 장애 대응 시간이나 용량 보장이 아닙니다.</p>'''


def dashboard(assessment, *, original=None, derived=None, services=None, native=None):
    # 검토서 전문, 로컬 경로, 로그와 비공개 검토표의 자유 서술은 HTML에 싣지 않는다.
    reasons = {}
    panels, options = [], []
    for row in assessment.lines:
        panels.append(panel(row))
        options.append(f'<option>{escape(row["line"])}</option>')
        for reason in row['holds']:
            reasons.setdefault(reason, []).append(row['line'])
    ordered = sorted(reasons, key=lambda reason: (reason in candidate.MANUAL_HOLDS, len(reasons[reason])))
    manual = sum(reason in candidate.MANUAL_HOLDS for reason in ordered)
    items = ''.join(item(reason, reasons[reason]) for reason in ordered)
    status = ('<span class="badge ok">내부 근거 충족</span>' if assessment.complete else
              '<span class="badge hold">후보 보류</span>')
    verified = '통과' if assessment.verified else '미통과'
    junit = '통과' if assessment.junit_ok else '미통과'
    parity = '일치' if assessment.parity_ok else '미통과'
    return f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>릴리스 후보 현황 · 비공개</title><style>{STYLE}
{quality_panel.CSS}
{compatibility_matrix.CSS}
{reproduction_view.CSS}
{recovery_view.CSS}</style></head>
<body id="top"><header><div class="wrap"><div><b>egov.3 · 비공개 검토용 · 배포 금지</b>
<div class="bar"><h1>릴리스 후보 현황</h1>{status}</div>
<p>시험 통과가 패치·후보 채택이나 배포 승인을 뜻하지 않습니다.</p></div>
<dl>{metric('지정 실행', verified)}{metric('핵심 권고 독립 승인', f'{assessment.approved}/{assessment.total_reviews}')}
{metric('보류 사유', f'<a href="#holds">{len(reasons)}건 전체 보기</a>')}</dl></div></header>
<main class="wrap"><nav aria-label="현황판 바로가기">
<a href="#holds" data-kind="evidence">근거 확인 {len(reasons) - manual}건</a>
<a href="#holds" data-kind="manual">별도 결정 {manual}건</a>
<a href="#starters">Beta-2 스타터 전환</a>
<a href="#portal">업무 포털 비교</a>
<a href="#persistence">영속 DB 전환·복원</a>
<a href="#freeze">쓰기 중지·복귀</a>
<a href="#live">공유 DB 장애 복귀</a>
<a href="#native">OS별 원본·대조군</a>
<a href="#tests">4.3.2 원본·파생 시험</a><a href="#evidence">계열별 후보 근거</a></nav>
{quality_panel.render(assessment)}
<section id="holds" tabindex="-1" aria-labelledby="actions"><div class="bar">
<h2 id="actions">먼저 할 일 <span id="count" role="status" aria-atomic="true">{len(reasons)}건</span></h2>
<button hidden id="toggle" aria-controls="filters" aria-expanded="false">필터</button></div>
<form hidden id="filters" role="search" aria-label="보류 내역 필터">
<label>사유 또는 모듈<input type="search" name="query" placeholder="예: MVC, 라이선스"></label>
<label>계열<select name="line"><option value="">전체</option>{''.join(options)}</select></label>
<label>구분<select name="kind"><option value="">전체</option><option value="evidence">근거 확인</option>
<option value="manual">별도 결정</option></select></label>
<label>적용 범위<select name="scope"><option value="">전체</option><option value="single">한 계열만</option>
<option value="shared">계열 공통</option></select></label><button type="reset">초기화</button></form>
<p class="guide">한 계열에만 해당하는 근거부터 확인하세요. 공통 사유는 한 번만 표시합니다. 필터는 아래 집계를 바꾸지 않습니다.</p>
<p id="empty" hidden>조건에 맞는 보류 사유가 없습니다. 필터를 초기화하세요.</p><ul id="items">{items}</ul></section>
<section id="starters" tabindex="-1" aria-labelledby="migration"><div class="bar"><h2 id="migration">Beta-2 스타터 전환</h2>
<a href="#top">맨 위로</a></div>{starter_comparison(assessment.starters)}</section>
<section id="portal" tabindex="-1" aria-labelledby="portal-title"><div class="bar"><h2 id="portal-title">업무 포털 비교</h2>
<a href="#top">맨 위로</a></div>{portal_comparison(assessment.portal)}</section>
<section id="persistence" tabindex="-1" aria-labelledby="persistence-title"><div class="bar"><h2 id="persistence-title">영속 DB 전환·복원</h2>
<a href="#top">맨 위로</a></div>{persistence_comparison(assessment.persistence)}</section>
<section id="freeze" tabindex="-1" aria-labelledby="freeze-title"><div class="bar"><h2 id="freeze-title">쓰기 중지·복귀</h2>
<a href="#top">맨 위로</a></div>{freeze_comparison(assessment)}</section>
<section id="live" tabindex="-1" aria-labelledby="live-title"><div class="bar"><h2 id="live-title">공유 DB에서 이행판 중단 후 복귀</h2>
<a href="#top">맨 위로</a></div>{live_comparison(assessment.live)}</section>
<section id="native" tabindex="-1" aria-labelledby="comparison"><div class="bar"><h2 id="comparison">OS별 원본·대조군</h2>
<a href="#top">맨 위로</a></div>{native_comparison(native)}</section>
<section id="tests" tabindex="-1" aria-labelledby="runtime"><div class="bar"><h2 id="runtime">4.3.2 원본·파생 시험</h2>
<a href="#top">맨 위로</a></div>
<p class="guide">각각 다른 실행입니다. 파생본의 성공으로 원본 누락을 채우거나 후보 보류를 해제하지 않습니다.</p>
<div class="grid">{trial_panel('original', original)}{trial_panel('derived', derived)}{trial_panel('services', services)}</div>
<p class="guide">건너뜀은 사례에 포함하고 미실행 메서드는 별도로 셉니다. Maven 종료 코드가 0이어도 건너뜀이나 누락이 있으면 시험 미통과입니다.</p></section>
<section id="evidence" tabindex="-1" aria-labelledby="lines"><div class="bar"><h2 id="lines">계열별 후보 근거</h2>
<a href="#top">맨 위로</a></div><p>지정 실행 · JUnit·검증 SBOM·영수증 {junit} / Maven·Gradle 시험 JAR {parity}</p>
{compatibility_matrix.render(assessment)}
{reproduction_view.render(assessment)}
<div class="grid">{''.join(panels)}</div>
<p class="guide">Linux·Windows·macOS 공통 시험 보관본은 지정 실행과 별도입니다. Windows 전용 원본 시험과 서버 시험은 공통 시험에 더하지 않습니다.</p>
<p class="guide">관리 모듈은 POM 전용 BOM을 제외합니다. 캐시 일치만으로 소스 대응·라이선스·재배포 권리를 인정하지 않습니다.
권고는 CVE와 계열별로 세며 Boot는 별도입니다.</p></section>
<footer>생성 시점의 내부 검토 결과입니다. 문안 동의·외부 제출은 별도입니다.<br>원장 {assessment.locked_files}개 잠금 대조 · 스냅샷 SHA-256
<code>{escape(assessment.snapshot)}</code></footer></main><script>{SCRIPT}</script></body></html>
'''


def service_trial(directory):
    run = directory / 'run'
    status = int((run / 'maven.status').read_text(encoding='ascii'))
    log = (run / 'maven.log').read_text(encoding='utf-8')
    return runtime43_tests.report(directory / 'input/source43', 'services', log, status)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--input', type=Path, required=True, help='한 실행의 검증 결과 디렉터리')
    parser.add_argument('--repository', type=Path, help='관리 모듈의 로컬 Maven 캐시')
    parser.add_argument('--reviews', type=Path, help='권리 담당자의 파일별 검토 CSV')
    parser.add_argument('--rebuild', type=Path, help='두 원본 계열의 재빌드 대조 JSON')
    parser.add_argument('--transition', type=Path, help='공개판 전환 전후 기존 시험 재컴파일 실행 폴더')
    parser.add_argument('--starters', type=Path, help='Beta-2 스타터 네 모듈의 기준·무수정·이행 실행 폴더')
    parser.add_argument('--portal', type=Path, help='업무 포털의 기준·이행 후 WAR 시험 실행 폴더')
    parser.add_argument('--persistence', type=Path, help='같은 --portal의 영속 DB 전환·복원 실행 폴더')
    parser.add_argument('--freeze-run', type=Path, help='같은 --portal의 쓰기 중지·복귀 실행 폴더')
    parser.add_argument('--live-run', type=Path, help='같은 두 WAR의 공유 DB·장애 복귀 실행 폴더')
    for kind, (label, _) in TRIALS.items():
        parser.add_argument('--' + kind, type=Path, help=f'4.3.2 {label} 시험 폴더')
    parser.add_argument('--native-original', type=Path, help='OS별 원본 시험 실행 폴더 (대조군과 함께 지정)')
    parser.add_argument('--native-control', type=Path, help='OS별 시험 대조군 실행 폴더 (원본과 함께 지정)')
    parser.add_argument('--output', type=Path, required=True, help='입력 밖의 저장소 build/ 아래 .html')
    parser.add_argument('--strict', action='store_true', help='후보 보류 시 현황판을 남기고 1로 종료')
    args = parser.parse_args(argv)
    if (args.native_original is None) != (args.native_control is None):
        parser.error('--native-original과 --native-control은 함께 지정하세요.')
    try:
        target = review_packet.local_file(catalog.ROOT, args.output, '.html')
        inputs = (args.input, args.repository, args.reviews, args.rebuild, args.original, args.derived, args.services,
                  args.native_original, args.native_control, args.transition, args.starters, args.portal, args.persistence,
                  args.freeze_run, args.live_run)
        if args.transition is not None:
            inputs += (args.transition.parent / 'public/repository',)
        if args.portal is not None:
            # 포털 영수증이 참조하는 스타터 실행과 전용 캐시도 재검증 대상이다.
            inputs += (starter_run.BASE, *(portal_run.BASE / phase / 'repository' for phase in portal_run.PHASES))
        elif args.starters is not None:
            inputs += (starter_run.BASE / 'public/repository',)
        if any(target.is_relative_to(path.resolve()) for path in inputs if path is not None):
            raise ValueError('현황판은 입력 밖에 저장하세요.')
        native = native_compare.compare(args.native_original, args.native_control) if args.native_original else None
        assessment = candidate.assess(args.input, repository=args.repository, reviews_file=args.reviews,
                                      rebuild=args.rebuild, transition=args.transition, starters=args.starters,
                                      portal=args.portal, persistence=args.persistence, freeze_run=args.freeze_run,
                                      live_run=args.live_run)
        page = dashboard(assessment, native=native,
                         original=phase9_report.replay(args.original, 'original') if args.original else None,
                         derived=phase9_report.replay(args.derived, 'derived') if args.derived else None,
                         services=service_trial(args.services) if args.services else None)
        review_packet.save(target, page.encode('utf-8'))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, csv.Error, ParseError, BadZipFile) as exc:
        parser.exit(2, f'후보 현황판 생성 실패: {exc}\n')
    print(f'내부 후보 {"근거 충족" if assessment.complete else "보류"} · 배포 승인 아님')
    return int(args.strict and not assessment.complete)


if __name__ == '__main__':
    raise SystemExit(main())
