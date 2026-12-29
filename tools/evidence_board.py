"""모듈별 출처와 귀속 고지 CSV를 오프라인 HTML 현황판으로 묶는다."""

import argparse
import base64
import csv
import hashlib
from collections import Counter
from html import escape
from pathlib import Path

from tools import attribution, origins, phase2, report, reproducibility, rights

POM = {'direct': '직접 선언', 'parent': '부모 선언', 'absent': '선언 미발견', 'unknown': '미확인'}
REVISION = {'match': '세 선언 일치', 'insufficient': '근거 부족'}
ORIGIN = {'match': '원장과 일치', 'declared': '선언 있음', 'not-declared': '선언 없음',
          'no-manifest': '매니페스트 없음', 'present': '파일 발견', 'absent': '파일 미발견',
          'insufficient-evidence': '재현 근거 부족'}
FILES = {'present': '본문 확인', 'absent': '미발견', 'unknown': '미확인'}
FILE_KEYS = ('binary_license', 'binary_notice', 'sources_license', 'sources_notice')
SCOPES = {'all': '전체', 'gaps': '고지 재확인', 'missing': '양쪽 모두 미발견',
          'unknown': '조사 불가', 'third': '제3자 단서'}
REVIEW = {'license-copy': '라이선스 사본', 'mark-changes': '변경 파일 표시',
          'retain-source-notices': '소스 고지 유지', 'notice-attribution': 'NOTICE 귀속 표시',
          'third-party': '제3자 조건', 'manual-review': '담당자 검토'}


def indexed(path, fields):
    result = {}
    for row in phase2.rows(path, fields):
        key = tuple(row[k] for k in phase2.GAV)
        if key in result:
            raise ValueError(f'{path}: 중복 좌표 {key}')
        result[key] = row
    return result


def scopes(row):
    states = {row[k] for k in FILE_KEYS}
    if not states <= FILES.keys() or row['pom_evidence'] not in POM:
        raise ValueError(f"{row['artifact']}: 잘못된 라이선스·고지 상태")
    yield 'all'
    if row['evidence_gaps']:
        yield 'gaps'
    if states == {'absent'}:
        yield 'missing'
    if 'unknown' in states or row['pom_evidence'] == 'unknown':
        yield 'unknown'
    if row['component_hints'] or row['third_party_terms']:
        yield 'third'


def load(origin_path, attribution_path):
    root = phase2.ROOT
    pins = phase2.coordinates(root / 'artifacts/coordinates.csv', phase2.releases(root / 'artifacts/releases.csv'))
    modules = {key for key in pins if not key[1].endswith('-bom')}
    rows = indexed(origin_path, origins.FIELDS)
    notices = indexed(attribution_path, attribution.HEADER)
    for path, table in ((origin_path, rows), (attribution_path, notices)):
        if table.keys() != modules:
            raise ValueError(f'{path}: 모듈 좌표 누락 또는 미등록 {min(modules ^ table.keys())}')
    for suffix, field in (('.pom', 'pom_sha256'), ('.jar', 'binary_sha256'), ('-sources.jar', 'sources_sha256')):
        ledger = phase2.evidence(root, suffix, pins)
        for key, notice in notices.items():
            if notice[field] != ledger[key]['sha256']:
                raise ValueError(f'{key}: {field} 원장 불일치')
    for key, row in rows.items():
        if row['tags'] != ';'.join(sorted(pins[key])):
            raise ValueError(f'{key}: 실행환경 태그 불일치')
        revisions = [row[k] for k in ('pom_revision', 'jar_revision', 'source_revision')]
        check = 'match' if all(revisions) else 'insufficient'
        if (any(reproducibility.revision(r) != r for r in revisions) or len(set(filter(None, revisions))) > 1
                or row['revision_check'] != check):
            raise ValueError(f'{key}: 리비전 대조 결과 불일치')
        row.update(notices[key])
        row['scopes'] = ' '.join(scopes(row))
    return [rows[key] for key in sorted(rows)]


STYLE = """
.direct {--key:#62e3cc} .parent {--key:#ffbf74} .absent {--key:#97b6d4} .unknown {--key:#ff99ab}
.legend {flex-wrap:wrap}
.legend span {white-space:nowrap}
.hero p {max-width:38em}
#filters {margin-bottom:16px}
.tabs {justify-content:space-between; gap:6px}
.tabs button {min-height:44px}
.toolbar label:first-child {flex:2}
#reading {font-size:.9rem; color:var(--muted); padding:0 4px}
#reading strong {color:var(--ink)}
.results {margin-top:20px; flex-wrap:wrap; gap:6px}
.columns,summary {grid-template-columns:minmax(0,2fr) 8.1rem 6.75rem 5.85rem repeat(2,9rem) 12px;
  grid-template-areas:none; gap:12px; font-size:.9rem}
.columns {font-size:.83rem}
summary {min-height:72px; list-style:none}
summary:focus-visible {outline-offset:-3px}
summary strong {color:#105d65; font-size:.97rem}
summary small {margin:0; font-size:.83rem}
.caption {position:absolute; clip-path:inset(50%); width:1px; height:1px; overflow:hidden}
.state {font-size:.82rem; white-space:nowrap}
.match,.present {color:#00665b}
.state.absent,.insufficient {color:#52657a}
.state.unknown,.flag {color:#924100}
.flag {background:#ffefdf; margin:0 0 0 5px}
.match {background:#d9f7ef}
.revision {margin:0}
.evidence h3 {font-size:1rem; margin:0}
.evidence h3 + p {color:var(--muted); font-size:.83rem}
.compare section {min-width:0}
dl {grid-template-columns:6em minmax(0,1fr)}
dd {overflow-wrap:anywhere; min-width:0}
code {font-size:.84rem; font-family:ui-monospace,monospace; word-break:break-all}
.review {margin-top:16px}
@media screen and (max-width:1050px) {
  .columns {display:none}
  summary {grid-template-columns:minmax(0,1.5fr) minmax(0,1fr) minmax(0,1fr) 14px; gap:10px}
  summary:after {grid-column:4; grid-row:1}
  .coordinate {grid-column:1/3}
  .tags {grid-column:3}
  .caption {position:static; clip-path:none; display:block; width:auto; height:auto; font-size:.78rem; color:var(--muted)}
  .jar {grid-row:2}
  .jar:last-child {grid-column:3/5}
  .origin {grid-column:1; grid-row:2}
  .declaration {grid-column:1/-1; grid-row:3}
  .declaration .caption {display:inline; margin-right:8px}
  .tabs {flex-wrap:wrap; padding:0 14px}
}
@media screen and (max-width:620px) {
  .toolbar label:first-child {grid-column:1/-1}
  .tabs {gap:0 8px; padding:0 10px}
  .tabs button {font-size:.9rem}
  .tabs button:first-child {grid-column:1/-1}
  .tabs span {margin-left:3px; padding-inline:5px}
  .results {display:block}
  summary {grid-template-columns:1fr 1fr 12px; padding:15px 12px; gap:10px 4px}
  summary:after {grid-column:3}
  .tags {grid-row:2; grid-column:1/-1; display:flex; flex-wrap:wrap; gap:6px}
  .origin,.declaration {grid-row:3}
  .declaration {grid-column:2/4}
  .declaration .caption {display:block}
  .jar {grid-row:4}
  .jar:last-child {grid-column:2/4}
  .state {white-space:normal}
  dl {grid-template-columns:1fr; gap:2px}
  dd {margin-bottom:6px}
}
@page {@bottom-left {content:'egovframe-backport  /  모듈별 근거'}}
@media print {
  summary,[open] summary {grid-template-columns:2fr 1fr 1fr; gap:2mm}
  .caption {position:static; width:auto; height:auto; clip-path:none; display:block}
  .record {break-inside:auto}
  .compare section,summary {break-inside:avoid}
}
"""

SCRIPT = """
const byId = id => document.getElementById(id);
const filters = byId('filters');
const buttons = [...filters.querySelectorAll('button[data-scope]')];
const controls = ['search','tag','revision','pom'].map(byId);
const records = [...document.querySelectorAll('.record')].map(el => ({
  el, tags: el.dataset.tags.split(';'), scopes: el.dataset.scopes.split(' ')
}));
let scope = 'all';
function update() {
  const [query, tag, revision, pom] = controls.map(control => control.value);
  const terms = query.toLowerCase().trim().split(/\\s+/).filter(Boolean);
  const counts = Object.fromEntries(buttons.map(b => [b.dataset.scope, 0]));
  for (const row of records) {
    const {el, tags, scopes} = row;
    const matches = (!tag || tags.includes(tag)) && (!revision || revision === el.dataset.revision)
      && (!pom || pom === el.dataset.pom)
      && terms.every(term => (row.text ??= el.textContent.toLowerCase()).includes(term));
    if (matches) for (const name of scopes) counts[name]++;
    el.hidden = !matches || !scopes.includes(scope);
  }
  for (const button of buttons) {
    button.setAttribute('aria-pressed', String(button.dataset.scope === scope));
    button.querySelector('span').textContent = counts[button.dataset.scope];
  }
  byId('count').textContent = counts[scope];
  byId('empty').hidden = counts[scope] !== 0;
}
for (const button of buttons) button.addEventListener('click', () => {
  scope = button.dataset.scope;
  update();
});
for (const control of controls) control.addEventListener('input', update);
byId('reset').addEventListener('click', () => {
  for (const control of controls) control.value = '';
  scope = 'all';
  update();
  byId('search').focus();
});
update();
filters.hidden = false;
"""


def options(labels):
    return ''.join(f'<option value="{escape(value)}">{escape(label)}</option>' for value, label in labels.items())


def code(value):
    return '<br>'.join(f'<code>{escape(item)}</code>' for item in value.split(';')) if value else '—'


def origin_value(value):
    return escape(ORIGIN.get(value, value))


def jar(row, key, name, revision, version):
    return f'''<section><h3>{name} JAR</h3>
      <p>본문 단서: 종류 · 경로 · SHA-256 · 문구 식별자</p>
      <dl><dt>기준 SHA-256</dt><dd>{code(row[key + '_sha256'])}</dd>
      <dt>표기 버전</dt><dd>{origin_value(row[version])}</dd>
      <dt>리비전</dt><dd>{code(row[revision])}</dd>
      <dt>본문 단서</dt><dd>{code(row[key + '_texts'])}</dd></dl></section>'''


def record(row):
    def state(key):
        value = row[key]
        return f'<span class="state {value}">{FILES[value]}</span>'

    def pair(key, name):
        return (f'<span class="jar"><span class="caption">{name} LICENSE · NOTICE</span>'
                f'{state(key + "_license")} · {state(key + "_notice")}</span>')

    rev, pom = row['revision_check'], row['pom_evidence']
    tags = ''.join(f'<small>{escape(tag)}</small>' for tag in row['tags'].split(';'))
    gav = ':'.join(row[k] for k in phase2.GAV)
    review = ' · '.join(escape(REVIEW.get(item, item)) for item in row['review'].split(';'))
    flag = '<span class="badge flag">고지 재확인</span>' if row['evidence_gaps'] else ''
    return f'''<details class="record" data-tags="{escape(row['tags'])}" data-revision="{rev}" data-pom="{pom}" data-scopes="{row['scopes']}">
    <summary>
      <span class="coordinate"><strong>{escape(row['artifact'])}</strong>
        <small>{escape(row['group'])}</small>{escape(row['version'])}{flag}</span>
      <span class="tags"><span class="caption">실행환경</span>{tags}</span>
      <span class="origin"><span class="caption">리비전</span><span class="badge revision {rev}">{REVISION[rev]}</span></span>
      <span class="declaration"><span class="caption">POM</span>{POM[pom]}</span>
      {pair('binary', '바이너리')}{pair('sources', '소스')}
    </summary>
    <div class="evidence">
      <p><b>GAV</b> {code(gav)}</p>
      <div class="compare">
        <section><h3>수정 소스 단서</h3>
          <dl><dt>SCM 주소 대조</dt><dd>{origin_value(row['scm'])}</dd>
          <dt>SCM 태그</dt><dd>{origin_value(row['scm_tag'])}</dd>
          <dt>POM 리비전</dt><dd>{code(row['pom_revision'])}</dd>
          <dt>최상위 빌드</dt><dd>{origin_value(row['source_root_build'])}</dd>
          <dt>소스 내 POM</dt><dd>{origin_value(row['source_embedded_pom'])}</dd>
          <dt>재현 근거</dt><dd>{origin_value(row['assessment'])}</dd></dl></section>
        <section><h3>POM 라이선스</h3>
          <dl><dt>기준 SHA-256</dt><dd>{code(row['pom_sha256'])}</dd>
          <dt>직접 선언</dt><dd>{escape(row['pom_license']) or '—'}</dd>
          <dt>표기 주소</dt><dd>{escape(row['pom_license_url']) or '—'}</dd>
          <dt>부모 선언</dt><dd>{escape(row['parent_license']) or '—'}</dd>
          <dt>부모 경로</dt><dd>{code(row['parent_chain'])}</dd></dl></section>
        {jar(row, 'binary', '바이너리', 'jar_revision', 'binary_version')}
        {jar(row, 'sources', '소스', 'source_revision', 'source_version')}
      </div>
      <dl class="review"><dt>재확인 사유</dt><dd>{code(row['evidence_gaps'])}</dd>
        <dt>구성 요소 단서</dt><dd>{code(row['component_hints'])}</dd>
        <dt>제3자 문구</dt><dd>{code(row['third_party_terms'])}</dd>
        <dt>사람이 확인</dt><dd>{review}</dd></dl>
    </div>
  </details>'''


def dashboard(rows):
    counts = Counter(r['pom_evidence'] for r in rows)
    bars = ''.join(f'<span class="{k}" style="flex:{counts[k]}"></span>' for k in POM if counts[k])
    legend = ''.join(f'<span class="{k}">{name} <b>{counts[k]}</b></span>' for k, name in POM.items())
    tags = sorted({tag for row in rows for tag in row['tags'].split(';')})
    buttons = ''.join(f'<button data-scope="{k}">{name} <span></span></button>' for k, name in SCOPES.items())
    digest = base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()
    yield f'''<!doctype html>
<html lang="ko"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{digest}'; base-uri 'none'; form-action 'none'">
<title>모듈별 소스·라이선스 근거 · egovframe-backport</title>
<style>{report.STYLE}{STYLE}</style></head>
<body id="top"><header><div class="wrap">
  <nav aria-label="현황판 바로가기"><span class="brand"><svg aria-hidden="true" width="27" height="27" viewBox="0 0 28 28" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M2 8l12-6 12 6-12 6zM2 14l12 6 12-6M2 20l12 6 12-6"/></svg>egovframe-backport</span>
    <a href="#reading">읽는 법</a><a href="#modules">모듈 목록</a></nav>
  <div class="hero"><div><h1>모듈별 소스·라이선스 근거 <span class="edition">비공식</span></h1>
    <p>리비전 일치와 고지 파일 발견만으로 빌드 재현이나 라이선스 준수, 재배포 허가를 판단할 수 없습니다.</p></div>
    <div class="chart"><div class="stats"><strong>전체 고유 좌표 {len(rows)}개</strong><span>POM 라이선스 근거</span></div>
      <div class="bar" aria-hidden="true">{bars}</div><div class="legend">{legend}</div></div>
  </div></div></header>
<main class="wrap">
  <div class="panel" id="filters" hidden>
    <div class="tabs" role="group" aria-label="고지 근거 구분">{buttons}</div>
    <div class="toolbar">
      <label>검색<input id="search" type="search" placeholder="GAV, 라이선스, 파일명, 해시" autocomplete="off"></label>
      <label>실행환경 태그<select id="tag"><option value="">전체</option>{options({t: t for t in tags})}</select></label>
      <label>리비전 대조<select id="revision"><option value="">전체</option>{options(REVISION)}</select></label>
      <label>POM 라이선스<select id="pom"><option value="">전체</option>{options(POM)}</select></label>
      <button id="reset">초기화</button>
    </div>
  </div>
  <noscript><p class="panel evidence">검색과 필터는 JavaScript가 필요합니다. 전체 목록과 상세 근거는 아래에서 열 수 있습니다.</p></noscript>
  <div id="reading">
    <p><strong>리비전</strong>은 POM·바이너리·소스의 선언만 대조합니다. 실행환경 태그는 수정 소스 태그가 아닙니다.</p>
    <p><strong>양쪽 모두 미발견</strong>은 두 JAR에서 LICENSE·NOTICE 파일명을 모두 찾지 못한 경우입니다. 조사 불가(미확인)와 구별하세요.</p>
  </div>
  <section id="modules" aria-labelledby="heading">
    <div class="results"><h2 id="heading" aria-live="polite" aria-atomic="true">모듈 <span id="count">{len(rows)}</span>개</h2>
      <span>고지 구분은 중복될 수 있습니다. 모듈을 열어 상세 근거를 확인하세요.</span></div>
    <div class="list">
      <div class="columns" aria-hidden="true"><span>모듈 · 그룹 · 버전</span><span>실행환경</span><span>리비전</span><span>POM</span>
        <span>바이너리<br>LICENSE · NOTICE</span><span>소스<br>LICENSE · NOTICE</span></div>
'''
    for row in rows:
        yield record(row)
    yield f'''<p id="empty" hidden>조건에 맞는 모듈이 없습니다. 검색어나 필터를 변경하세요.</p></div>
  </section>
</main>
<footer class="wrap"><p>출처 목록과 귀속 고지 표를 BOM 제외 고유 GAV로 연결했습니다. SHA-256은 원장 기준값이며, 빈칸(—)은 기록 없음입니다. 제3자 단서는 실제 포함 여부나 적용 조건의 판정이 아닙니다.</p><a href="#top">맨 위로 ↑</a></footer>
<script>{SCRIPT}</script></body></html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--origins', type=Path, default=origins.LEDGER, help='모듈별 출처 CSV')
    parser.add_argument('--attribution', type=Path, required=True, help='tools.attribution 출력 CSV')
    parser.add_argument('--output', type=Path, required=True, help='오프라인 HTML 경로')
    parser.add_argument('--rights-output', type=Path, help='같은 근거로 생성할 재배포 검토표 CSV')
    args = parser.parse_args()
    try:
        rows = load(args.origins, args.attribution)
        if args.rights_output:
            rights.write_table(rows, args.rights_output)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('w', encoding='utf-8', newline='\n') as stream:
            stream.writelines(dashboard(rows))
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f'모듈 근거 현황판 생성 실패: {exc}\n')
    print(f'고유 모듈 좌표 {len(rows)}개 · {args.output}')


if __name__ == '__main__':
    main()
