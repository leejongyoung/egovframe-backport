"""검증된 공개 권고 CSV를 오프라인 HTML과 작업 요약으로 변환한다."""

import argparse
import base64
import csv
import hashlib
from collections import Counter
from html import escape
from pathlib import Path

from tools import catalog, review_queue, reviews


SCOPES = {"all": "전체", "core": "핵심 후보", "other": "그 외 신규", "prior": "이전 재검토"}
STATUSES = {
    "pending": "대기", "reviewing": "검토 중", "needs-confirmation": "확인 필요",
    "reviewed": "검토 완료", "deferred": "보류",
}
NOTICE_URL = ("https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue="
              "&menuNo=74&bbsId=6&nttId=1972")
SOURCE_PREFIXES = tuple(f"https://{host}/" for host in (
    "spring.io", "github.com", "maven.egovframe.go.kr", "repo.maven.apache.org",
    "egovframe.go.kr", "www.egovframe.go.kr",
))


def classify(current, previous, line=None):
    core = {r["cve"] for r in catalog.select(current, "core", line)}
    groups = {r["cve"]: "core" if r["cve"] in core else "other"
              for r in catalog.select(current, "current", line)}
    groups.update((r["cve"], "prior") for r in catalog.select(previous, "prior", line))
    return groups


def review_counts(current, notes, decisions):
    counts = {line: Counter() for line in catalog.LINES}
    products = {name: Counter() for name in reviews.PRODUCTS}
    for row in catalog.select(current, "core"):
        product = products[row["project"]]
        product["unique"] += 1
        for line, suffix in catalog.LINES.items():
            if row[f"decision_{suffix}"] != catalog.CANDIDATE:
                continue
            key = row["cve"], line
            state = decisions[key]["state"] if key in decisions else "pending"
            product[line] += 1
            for totals in (counts[line], product):
                totals["total"] += 1
                totals[state] += 1
            counts[line]["evidence"] += key in notes
    counts[None] = sum(counts.values(), Counter())
    counts[None]["unique"] = sum(product["unique"] for product in products.values())
    return counts, {name: product for name, product in products.items() if product}


def markdown(current, previous, notes, decisions):
    yield "## Spring 공개 권고 검토 · egov.3 (비공식)"
    yield ""
    yield f"신규 권고 **{len(current)}건** · 이전 권고 별도 표본 **{len(previous)}건**"
    yield ""
    yield "| 실행환경 | 핵심 후보 | 그 외 신규 | 이전 재검토 |"
    yield "| --- | ---: | ---: | ---: |"
    for line in (None, *catalog.LINES):
        counts = Counter(classify(current, previous, line).values())
        yield f"| {line or '전체 (고유 CVE)'} | {counts['core']} | {counts['other']} | {counts['prior']} |"
    yield ""
    yield "전체는 두 계열 모두 범위 밖이거나 기준 버전을 모르는 신규 권고도 포함합니다. 계열별 수는 합산하지 않습니다."
    yield "실행환경별 검토 건수이며 실제 노출이나 패치 효과를 판정하지 않습니다."
    yield ""
    yield "### 핵심 후보 검토 현황 · CVE와 실행환경별로 1건"
    yield ""
    yield "| 실행환경 | 대상 | 조건·확인 사항 정리 | " + " | ".join(STATUSES.values()) + " |"
    yield "| --- | ---: | ---: |" + " ---: |" * len(STATUSES)
    by_line, products = review_counts(current, notes, decisions)
    for line, counts in by_line.items():
        values = " | ".join(str(counts[key]) for key in ("total", "evidence", *STATUSES))
        yield f"| {line or '합계'} | {values} |"
    yield ""
    total = by_line[None]
    yield f"**고유 CVE {total['unique']}개 · 계열별 검토 {total['total']}건** 중 대기 {total['pending']}건입니다."
    yield ""
    yield "| 제품 | 고유 CVE | " + " | ".join((*catalog.LINES, "계열 합계", *STATUSES.values())) + " |"
    yield "| --- |" + " ---: |" * (2 + len(catalog.LINES) + len(STATUSES))
    for name, product in products.items():
        values = " | ".join(str(product[key]) for key in ("unique", *catalog.LINES, "total", *STATUSES))
        yield f"| {name} | {values} |"
    yield ""
    yield "상태는 계열별로 셉니다. 기록이 없으면 대기입니다. 조건 정리와 담당자의 문서 검토 완료는 별개입니다."


STYLE = """
* {box-sizing:border-box}
:root {--ink:#182e42; --muted:#54677a; --rule:#dce4eb; --accent:#006c65;
  font:15px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI','Apple SD Gothic Neo','Malgun Gothic',sans-serif;
  background:#f3f6f9; color:var(--ink); font-variant-numeric:tabular-nums; word-break:keep-all; overflow-wrap:anywhere}
body,h1,h2,h3,p,dl,dd {margin:0}
[hidden] {display:none!important}
a {color:var(--accent); text-underline-offset:4px}
a:hover {text-decoration-thickness:2px}
:focus-visible {outline:3px solid #2885dd; outline-offset:2px}
button,input,select {font:inherit; color:inherit; background:white; min-width:0}
button,select,summary {cursor:pointer}
.wrap {width:min(1160px,92%); margin:auto}
header {background:linear-gradient(110deg,#101f37,#12374a); color:#fff; padding:22px 0 64px}
nav,.hero,.stats,.legend,.tabs,.results,.brand,footer {display:flex; align-items:center; gap:20px}
nav {font-size:.9rem; color:#d0e1ea}
nav a {color:inherit; text-decoration:none}
nav a:hover {text-decoration:underline}
.brand {margin-right:auto; gap:10px; font-size:1.07rem; color:white; font-weight:650}
.brand svg {color:#62e3cc}
.hero,.stats,.legend,.results,footer {justify-content:space-between}
.hero {margin-top:34px; gap:36px}
h1 {font-size:clamp(1.67rem,3vw,2.48rem); letter-spacing:-.045em; line-height:1.3}
.edition {display:inline-block; vertical-align:middle; font-size:.85rem; color:#82efdd; letter-spacing:0;
  border:1px solid #39746f; border-radius:6px; padding:4px 9px; margin-left:4px}
.hero p {margin-top:10px; color:#ccdae7; font-size:.94rem}
.chart {width:43%; max-width:460px; font-size:.83rem; color:#d2e0e9}
.stats strong {color:white; font-size:1.08rem}
.bar {display:flex; height:9px; gap:3px; border-radius:5px; overflow:hidden; margin:13px 0 10px}
.CRITICAL {--color:#a81f39; --bg:#ffebef; --key:#ff8394}
.HIGH {--color:#9c4000; --bg:#ffefdf; --key:#ffbf74}
.MEDIUM {--color:#1e539f; --bg:#e9f1ff; --key:#71b1ff}
.LOW {--color:#456071; --bg:#eaf0f3; --key:#9eafc2}
.bar span,.legend span:before {background:var(--key)}
.legend {gap:8px; font-size:.77rem}
.legend span:before {content:''; display:inline-block; width:8px; height:8px; border-radius:2px; margin-right:6px}
.legend b {color:white; font-size:.93rem; margin-left:4px}
main.wrap {margin-top:-32px}
.panel,.list {background:white; border:1px solid var(--rule); border-radius:14px; box-shadow:0 4px 15px #16314508}
#progress {padding:20px 24px; margin-bottom:16px}
.overview {display:grid; grid-template-columns:.8fr 1fr 1fr; gap:32px; align-items:center}
#progress p {font-size:.86rem; color:var(--muted); margin-top:4px}
.products {display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-top:16px}
.products article {padding:12px 14px; background:#f6f9fb; border:1px solid var(--rule); border-radius:9px}
.products h3 {font-size:1rem; line-height:1.3}
.product-head,.products p {display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:4px 8px}
.products b {color:var(--ink)}
#progress .states {border-top:1px solid var(--rule); margin-top:8px; padding-top:8px; font-size:.82rem}
[data-pending] {padding:5px 9px; border-radius:6px; color:var(--accent); background:#def3ef; font-size:.85rem}
[data-pending]:enabled:after {content:' →'}
[data-pending]:enabled:hover {color:white; background:var(--accent)}
[data-pending]:disabled {cursor:default; color:var(--muted); background:transparent; padding:0}
#pending {margin-left:6px}
.metric {--fill:var(--accent); min-width:0}
.metric:last-child {--fill:#3464a7}
.metric div,.metric p {display:flex; justify-content:space-between; align-items:baseline; gap:4px; flex-wrap:wrap}
.metric strong {color:var(--fill); font-size:1.15rem}
progress {display:block; width:100%; height:9px; appearance:none; border:none; border-radius:6px;
  background:#e5ebf1; overflow:hidden; margin:8px 0}
progress::-webkit-progress-bar {background:#e5ebf1}
progress::-webkit-progress-value {background:var(--fill)}
progress::-moz-progress-bar {background:var(--fill)}
.tabs {padding:0 24px; gap:28px; border-bottom:1px solid var(--rule)}
button {border:none; font-weight:600}
.tabs button {padding:18px 2px 15px; color:var(--muted); border-bottom:3px solid transparent}
.tabs span {display:inline-block; padding:1px 8px; font-size:.85rem; margin-left:6px; border-radius:12px; background:#edf1f5}
.tabs [aria-pressed=true] {color:var(--accent); border-color:var(--accent)}
.tabs [aria-pressed=true] span {color:white; background:var(--accent)}
.toolbar {padding:18px 24px 21px; align-items:end; gap:12px; display:grid;
  grid-template-columns:1.55fr 1.5fr 1fr .95fr 1.05fr auto}
label {display:grid; gap:5px; color:var(--muted); font-size:.85rem; font-weight:600; min-width:0}
input,select,#reset {height:43px; padding:0 12px; border-radius:8px; border:1px solid #c8d3dd; width:100%;
  color:var(--ink); font-size:.96rem; font-weight:400}
input::placeholder {color:#607285}
#reset {width:auto; background:#f7f9fb; font-weight:600}
#reset:hover,summary:hover,.tabs button:hover {background:#edf8f7}
.results {margin:26px 2px 12px; color:var(--muted); font-size:.87rem}
.results h2 {display:inline-block; margin-right:16px}
.results p {margin-top:4px}
.print-note {display:none}
#distribution {display:inline-flex; flex-wrap:wrap; gap:4px 14px}
#distribution b {color:var(--ink); margin-left:4px}
#criteria {display:none}
#exports {display:flex; gap:8px; flex-shrink:0}
#exports button {padding:9px 14px; font-size:.93rem; border-radius:8px; border:1px solid var(--accent); color:var(--accent)}
#exports #print {background:var(--accent); color:white}
#exports button:hover {box-shadow:0 0 0 3px #006c6522}
h2 {font-size:1.18rem; color:var(--ink)}
#count {color:var(--accent); margin-left:6px}
.columns,summary {display:grid; grid-template-columns:88px 157px minmax(0,1fr) repeat(2,160px) 12px; align-items:center;
  padding:17px 22px; gap:16px; font-size:.91rem}
.columns {border-radius:14px 14px 0 0; padding-block:12px; background:#f7f9fb; color:var(--muted); font-size:.82rem; font-weight:600}
.record {border-top:1px solid var(--rule)}
summary::-webkit-details-marker {display:none}
summary:after {content:''; border:solid #5a7082; border-width:0 2px 2px 0; width:7px; height:7px; transform:rotate(45deg)}
[open] summary:after {transform:rotate(225deg)}
[open] summary {background:#ecf8f6}
.grade {display:inline-block; color:var(--color); background:var(--bg); font-size:.74rem; padding:3px 8px;
  border-radius:5px; letter-spacing:.03em; font-weight:750}
small,.title {display:block; margin-top:4px; font-size:.84rem; color:var(--muted)}
.cve {font-size:.95rem; color:#105d65}
.title {font-size:.91rem; word-break:normal}
.decision {font-size:.85rem}
.decision b {display:block; font-weight:600}
.decision strong {position:absolute; clip-path:inset(50%)}
.badge {display:inline-block; margin-top:6px; padding:1px 7px; font-size:.78rem; font-weight:600;
  border-radius:5px; background:#edf1f5; color:#496076}
[data-status=reviewed] .badge {color:#00665b; background:#d9f7ef}
[data-status=reviewing] .badge {color:#205499; background:#e5efff}
[data-status=needs-confirmation] .badge {color:#904200; background:#ffefdf}
[data-status=deferred] .badge {color:#6e4493; background:#f2e9ff}
.evidence {padding:20px 24px; font-size:.92rem; background:#f8fbfc}
.evidence p {margin:6px 0}
.compare {display:grid; grid-template-columns:1fr 1fr; margin-top:12px; gap:14px}
.compare section {padding:16px; background:white; border:1px solid var(--rule); border-radius:9px}
.compare section > a {float:right}
.review {border-top:1px solid var(--rule); padding-top:12px}
.review dt {color:var(--accent); font-weight:600}
.review a {display:block; margin-top:4px}
.handoff {color:var(--muted); font-size:.87rem}
.pair-label {display:block; color:var(--accent); font-weight:600; font-size:.85rem}
dl {display:grid; grid-template-columns:5.3em 1fr; gap:6px; margin-top:10px; font-size:.88rem}
dt,footer {color:var(--muted)}
#empty {text-align:center; padding:40px 12px}
footer {padding:24px 0 40px; align-items:start; font-size:.86rem}
footer a {flex-shrink:0}
@media screen and (max-width:1050px) {
  .columns,summary {grid-template-columns:78px 145px 1fr repeat(2,128px) 12px; gap:12px; padding-inline:16px}
  .toolbar {grid-template-columns:repeat(3,minmax(0,1fr)) auto; gap:10px}
  label:nth-child(-n+2) {grid-column:span 2}
  .products {grid-template-columns:1fr; gap:8px}
  .products article {display:grid; grid-template-columns:1fr 1fr; gap:0 24px; padding:10px 12px}
  .product-head {grid-row:span 2}
  #progress .states {margin-top:4px; padding-top:4px}
  .chart {width:46%}
}
@media screen and (max-width:900px) {
  .hero {display:block; margin-top:24px}
  .chart {width:auto; margin-top:22px}
  .tabs {justify-content:space-around; gap:4px; padding:0 8px}
  #progress,.toolbar {padding:16px}
  .overview {grid-template-columns:1fr 1fr; gap:16px}
  .overview > div:first-child {grid-column:1/-1}
  .columns {display:none}
  .list {overflow:clip}
  .record {border-top:none; border-bottom:1px solid var(--rule)}
  summary {grid-template-columns:1fr 1fr 14px; grid-template-areas:'id grade arrow' 'title title title' 'a b b'; gap:12px 6px}
  summary:focus-visible {outline-offset:-3px}
  summary:after {grid-area:arrow}
  .id {grid-area:id}
  .category {grid-area:grade; text-align:right; margin-right:8px}
  .subject {grid-area:title}
  .decision {grid-area:a; align-self:start; padding-top:10px; border-top:1px solid var(--rule)}
  .decision + .decision {grid-area:b}
  .decision strong {position:static; clip-path:none; color:var(--muted); font-size:.8rem}
  .compare {grid-template-columns:1fr}
  .evidence {padding:16px}
}
@media screen and (max-width:620px) {
  :root {font-size:14px}
  nav {flex-wrap:wrap; gap:10px 18px}
  .brand {width:100%}
  .legend {flex-wrap:wrap; gap:4px; font-size:.71rem}
  .legend b {margin-left:1px}
  .stats {flex-wrap:wrap; gap:2px 8px}
  .tabs {display:grid; grid-template-columns:1fr 1fr; gap:0 10px}
  .tabs button {padding:10px 0 8px}
  .toolbar {grid-template-columns:1fr 1fr; padding:12px}
  input,select {padding-inline:6px; font-size:16px}
  .overview {grid-template-columns:1fr; gap:12px}
  .products article {display:block}
  footer,.results {display:grid; gap:6px}
  .compare section {padding:10px}
}
@page {
  size:A4 portrait;
  margin:14mm 13mm 17mm;
  @bottom-left {content:'egovframe-backport  /  egov.3'; font:9pt sans-serif; color:#445568}
  @bottom-right {content:counter(page) ' / ' counter(pages); font:9pt sans-serif; color:#445568}
}
@media print {
  :root {font-size:10pt; line-height:1.4; background:white; --ink:#132638; --muted:#394d5e; --rule:#aab7c1}
  .wrap {width:100%}
  nav,.chart,#progress,#filters,#exports,.columns,summary:after,footer,noscript {display:none}
  header,main.wrap,.hero {display:block; color:inherit; background:none; margin:0; padding:0}
  h1 {font-size:17pt}
  .edition {color:inherit; border:none; padding:0; font-size:13pt}
  .hero p {margin:1mm 0; color:inherit}
  .results {display:block; margin:3mm 0; font-size:1rem; break-after:avoid}
  #criteria {display:block; font-weight:600; color:var(--ink)}
  .list {border:none; box-shadow:none}
  .record {break-inside:avoid; border-top:1.5pt solid #325868; padding:3mm 0 5mm}
  .record::details-content {content-visibility:visible; display:block}
  summary,[open] summary {display:grid; grid-template-columns:24mm 36mm 1fr; background:none;
    gap:2mm; padding:0; font-size:1rem}
  .id {grid-column:2}
  .decision {grid-column:1/-1; display:flex; align-items:baseline; flex-wrap:wrap; gap:2mm}
  .decision strong {position:static; clip-path:none; width:26mm}
  .decision,.grade,.badge,.title,small,dl,.print-note {font-size:.95rem}
  .grade,.badge {color:var(--ink)!important; background:none!important; padding:0; margin:0}
  .cve {font-size:1rem}
  small,.title {margin:0}
  .evidence {padding:2mm 0 0; font-size:.95rem; background:none}
  .evidence p {margin:1mm 0}
  .compare {gap:2mm; margin-top:2mm}
  .compare section {min-width:0; padding:2mm; border-radius:0}
  dl {grid-template-columns:5.2em minmax(0,1fr); gap:1mm; margin-top:1.5mm}
  .review {padding-top:1.5mm}
  a {text-underline-offset:1px}
  .print-note {display:block}
}
"""


SCRIPT = """
const byId = id => document.getElementById(id);
const search = byId('search'), product = byId('product'), line = byId('line');
const severity = byId('severity'), statusFilter = byId('status');
const tabs = document.querySelectorAll('.tabs button');
const rows = Array.from(document.querySelectorAll('.record'), row => ({
  row, scope: row.dataset.scope, lines: row.dataset.lines.split(' '), text: row.textContent.toLowerCase(),
  reviews: Array.from(row.querySelectorAll('.decision[data-status]'), item => item.dataset),
  labels: row.querySelectorAll('.pair-label')
}));
const grades = document.querySelectorAll('#distribution b');
const states = Array.from(statusFilter.options).slice(1);
let scope = document.querySelector('.tabs [aria-pressed=true]').dataset.scope;
function filter(all = false) {
  const selected = all ? 'all' : scope;
  const runtime = all ? '' : line.value, state = all ? '' : statusFilter.value;
  const project = all ? '' : product.value;
  const level = all ? '' : severity.value, term = all ? '' : search.value.trim();
  const query = term.toLowerCase();
  const counts = {all: 0, core: 0, other: 0, prior: 0};
  const distribution = {}, reviews = {};
  let pairs = 0;
  const matchesReview = review => (!runtime || review.line === runtime) && (!state || review.status === state);
  for (const item of rows) {
    const grade = item.row.dataset.severity;
    const match = (!project || item.row.dataset.product === project) &&
      (!runtime || item.lines.includes(runtime)) && (!level || grade === level) &&
      (!state || item.reviews.some(matchesReview)) && item.text.includes(query);
    if (match) {
      counts.all++;
      counts[item.scope]++;
    }
    item.row.hidden = !match || (selected !== 'all' && selected !== item.scope);
    if (item.row.hidden) continue;
    distribution[grade] = (distribution[grade] || 0) + 1;
    for (const label of item.labels) {
      const target = item.reviews.some(r => r.line === label.parentElement.dataset.line && matchesReview(r));
      const text = target ? '검토 대상' : '비교용';
      if (label.textContent !== text) label.textContent = text;
    }
    for (const review of item.reviews) {
      if (!matchesReview(review)) continue;
      pairs++;
      reviews[review.status] = (reviews[review.status] || 0) + 1;
    }
  }
  for (const tab of tabs) {
    tab.setAttribute('aria-pressed', String(selected === tab.dataset.scope));
    tab.querySelector('span').textContent = counts[tab.dataset.scope];
  }
  for (const grade of grades) grade.textContent = distribution[grade.dataset.grade] || 0;
  const breakdown = states.filter(s => reviews[s.value]).map(s => s.label + ' ' + reviews[s.value] + '건');
  byId('matched').textContent = '핵심 후보 · 계열별 ' + pairs + '건' +
    (pairs ? ' (' + breakdown.join(' · ') + ')' : '');
  const category = document.querySelector('.tabs [aria-pressed=true]').dataset.label;
  byId('criteria').textContent = '구분 ' + category + ' · 제품 ' + (project || '전체') +
    ' · 실행환경 ' + (runtime || '전체') +
    ' · 등급 ' + (level || '전체') + ' · 검토 상태 ' + (state ? statusFilter.selectedOptions[0].label : '전체') +
    (term ? ' · 검색 “' + term + '”' : '');
  byId('count').textContent = counts[selected] + '건';
  byId('empty').hidden = counts[selected] !== 0;
  byId('print-all').hidden = selected === 'all' && !project && !runtime && !state && !level && !term;
}
for (const tab of tabs) tab.addEventListener('click', () => { scope = tab.dataset.scope; filter(); });
function reset(pendingProduct) {
  const pending = pendingProduct !== undefined;
  scope = pending ? 'core' : 'all';
  product.value = pendingProduct || '';
  statusFilter.value = pending ? 'pending' : '';
  search.value = line.value = severity.value = '';
  filter();
}
byId('reset').addEventListener('click', () => reset());
for (const button of document.querySelectorAll('[data-pending]')) {
  button.disabled = false;
  button.addEventListener('click', () => {
    reset(button.dataset.pending);
    product.focus();
  });
}
byId('filters').addEventListener('input', () => filter());
let printAll = false;
const expanded = [];
byId('print').addEventListener('click', () => window.print());
byId('print-all').addEventListener('click', () => { printAll = true; window.print(); });
window.addEventListener('beforeprint', () => {
  if (printAll) filter(true);
  for (const {row} of rows) {
    if (row.hidden || row.open) continue;
    expanded.push(row);
    row.open = true;
  }
});
window.addEventListener('afterprint', () => {
  for (const row of expanded) row.open = false;
  expanded.length = 0;
  if (printAll) filter();
  printAll = false;
});
filter();
byId('filters').hidden = byId('exports').hidden = byId('distribution').hidden = false;
"""


def link(url, label):
    if not url.startswith(SOURCE_PREFIXES):
        raise ValueError("허용된 공개 근거 주소가 아닙니다")
    return f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(label)} ↗</a>'


def pending_button(count, product=""):
    if not count:
        return '<span>대기 0건</span>'
    attrs = 'id="pending" ' if not product else ''
    label = f"{product or '전체 핵심 후보'} 대기 {count}건 보기 · 다른 조건 초기화"
    return (f'<button {attrs}data-pending="{escape(product)}" disabled aria-controls="filters" '
            f'aria-label="{escape(label)}" title="{escape(label)}">대기 {count}건</button>')


def product_card(product, counts):
    lines = ''.join(f'<span>{line} <b>{counts[line]}건</b></span>' for line in catalog.LINES)
    states = ''.join(f'<span>{label} <b>{counts[key]}</b></span>'
                     for key, label in STATUSES.items() if key != "pending")
    return f'''<article data-product="{escape(product)}">
        <div class="product-head">
          <div><h3>{escape(product)}</h3><p>고유 CVE {counts["unique"]}개 · 계열별 {counts["total"]}건</p></div>
          {pending_button(counts["pending"], product)}
        </div>
        <p>{lines}</p>
        <p class="states">{states}</p>
      </article>'''


def progress_panel(counts, products):
    totals = counts[None]
    total = totals["total"]
    if not total:
        return ""
    metrics = []
    for key, label in (("evidence", "조건·확인 사항 정리"), ("reviewed", "담당자 검토 완료")):
        split = ''.join(f'<span>{line} · {counts[line][key]}/{counts[line]["total"]}</span>'
                        for line in catalog.LINES)
        metrics.append(f'''<div class="metric">
      <div><b>{label}</b><strong>{totals[key]} / {total}</strong></div>
      <progress id="{key}-progress" aria-label="{label}" value="{totals[key]}" max="{total}"></progress>
      <p>{split}</p>
    </div>''')
    return f'''<section class="panel" id="progress" aria-labelledby="progress-title">
    <div class="overview">
      <div><h2 id="progress-title">핵심 후보 검토 현황</h2>
        <p>전체 {totals["unique"]}개 CVE · 계열별 합계 {total}건</p>
        <p>상태 기록 {total - totals["pending"]}건 {pending_button(totals["pending"])}</p></div>
      {''.join(metrics)}
    </div>
    <div class="products">{''.join(product_card(name, product) for name, product in products.items())}</div>
  </section>'''


def review_detail(note, decision):
    reason = '<dt>검토 상태</dt><dd>대기 · 담당자 상태 기록 없음</dd>'
    if decision:
        reason = f'''<dt>검토 상태</dt><dd>{STATUSES[decision["state"]]}</dd>
            <dt>상태 사유</dt><dd>{escape(decision["reason"])}
            {link(decision["source"], "검토 근거")}</dd>'''
    return f'''<dl class="review">
            <dt>사용 조건</dt><dd>{escape(note["condition"])}</dd>
            <dt>담당자 확인</dt><dd>{escape(note["check"])}</dd>
            {reason}</dl>'''


def record(row, scope, lines, notes, decisions):
    summaries, evidence = [], []
    product = row["project"]
    handoff = pair_label = ""
    if scope == "core":
        handoff = (f'<p class="handoff">추천 역할 · {escape(review_queue.ROLES[product])} · '
                   f'조건표 reviews/{reviews.PRODUCTS[product]}.csv · 상태 reviews/decisions.csv</p>')
        pair_label = '<span class="pair-label"></span>'
    for line, suffix in catalog.LINES.items():
        decision, version, modules, interval, fixes, source = (row[f"{key}_{suffix}"] for key in catalog.LINE_FIELDS)
        status_attr = badge = detail = ""
        if decision == catalog.CANDIDATE:
            key = row["cve"], line
            manual = decisions.get(key)
            status = manual["state"] if manual else "pending"
            status_attr = f' data-status="{escape(status)}"'
            badge = f'<span class="badge">{STATUSES[status]}</span>'
            detail = review_detail(notes[key], manual)
        summaries.append(f'''<span class="decision" data-line="{line}"{status_attr}>
          <strong>{line}</strong> <b>{escape(decision)}</b>
          <small>{escape(version) or '기준 버전 미기록'}</small>{badge}</span>''')
        fields = (("대조 모듈", modules), ("권고 범위", interval), ("계열 수정판", fixes))
        evidence.append(f'''<section data-line="{line}">{link(source, '버전 근거')}{pair_label}<b>{line} · {escape(version) or '기준 버전 미기록'}</b>
          <dl>{''.join(f'<dt>{name}</dt><dd>{escape(value) or "미기록"}</dd>' for name, value in fields)}</dl>
          {detail}</section>''')
    severity = escape(row["severity"])
    context = f'<p>확인 조건 · {escape(row["notes"])}</p>' if row["notes"] else ''
    return f'''<details class="record" data-scope="{scope}" data-product="{escape(product)}" data-severity="{severity}" data-lines="{escape(' '.join(lines))}">
      <summary>
        <span class="category"><span class="grade {severity}">{severity}</span> <small>{SCOPES[scope]}</small></span>
        <span class="id"><b class="cve">{escape(row['cve'])}</b> <small>{escape(row['published'])}</small></span>
        <span class="subject"><b>{escape(product)}</b> <span class="title" lang="en">{escape(row['title'])}</span></span>
        {''.join(summaries)}
      </summary>
      <div class="evidence">
        {link(row['advisory'], 'Spring 권고 원문')}
        {context}
        <p>대표 좌표 · {escape(row['artifacts'])}</p>
        <p>공개 수정판 참고 (다른 계열 포함) · {escape(row['oss_fixes']) or '미기록'}</p>
        {handoff}
        <div class="compare">{''.join(evidence)}</div>
      </div>
    </details>'''


def options(labels, selected):
    return ''.join(f'<option value="{escape(value)}"{" selected" if value == selected else ""}>{escape(label)}</option>'
                   for value, label in labels.items())


def dashboard(current, previous, notes, decisions, *, scope="all", product="", line="", severity="", status="", search=""):
    groups = classify(current, previous)
    by_line = {line: classify(current, previous, line) for line in catalog.LINES}
    grades = Counter(r["severity"] for r in current)
    dates = escape(' · '.join(sorted({r['published'] for r in current})))
    bars = ''.join(f'<span class="{s}" style="flex:{grades[s]}"></span>' for s in catalog.SEVERITIES if grades[s])
    legend = ''.join(f'<span class="{s}">{s} <b>{grades[s]}</b></span>' for s in catalog.SEVERITIES)
    tabs = ''.join(f'<button data-scope="{key}" data-label="{label}" aria-pressed="{str(key == scope).lower()}">'
                   f'{label} <span></span></button>' for key, label in SCOPES.items())
    projects = sorted({row["project"] for rows in (current, previous) for row in rows})
    products = options({name: name for name in projects}, product)
    lines = options({key: key for key in catalog.LINES}, line)
    levels = options({key: key for key in catalog.SEVERITIES}, severity)
    statuses = options(STATUSES, status)
    distribution = ''.join(f'<span>{grade} <b data-grade="{grade}"></b></span>' for grade in catalog.SEVERITIES)
    columns = ''.join(f'<span>{line}</span>' for line in catalog.LINES)
    digest = base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()
    yield f'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{digest}'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>Spring 공개 권고 검토 · egovframe-backport</title>
<style>{STYLE}</style>
</head>
<body>
<header><div class="wrap">
  <nav aria-label="공개 자료">
    <span class="brand"><svg aria-hidden="true" width="27" height="27" viewBox="0 0 28 28" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M2 8l12-6 12 6-12 6zM2 14l12 6 12-6M2 20l12 6 12-6"/></svg>egovframe-backport</span>
    {link(NOTICE_URL, '센터 배포 공지')}
    {link('https://spring.io/security/', 'Spring 권고 목록')}
  </nav>
  <div class="hero">
    <div><h1>Spring 공개 권고 검토 <span class="edition">egov.3</span></h1>
      <p>비공식 검토 차수입니다. 실제 노출 여부나 패치 효과를 판정하지 않습니다.</p></div>
    <div class="chart">
      <div class="stats"><strong>신규 권고 전체 {len(current)}건</strong><span>{dates} 공개</span></div>
      <div class="bar" aria-hidden="true">{bars}</div><div class="legend">{legend}</div>
    </div>
  </div>
</div></header>
<main class="wrap" id="top">
  {progress_panel(*review_counts(current, notes, decisions))}
  <div class="panel" id="filters" hidden>
    <div class="tabs" role="group" aria-label="검토 구분">{tabs}</div>
    <div class="toolbar">
      <label>검색<input type="search" id="search" value="{escape(search)}" placeholder="CVE 번호, 제품, 제목, 모듈" autocomplete="off"></label>
      <label>제품<select id="product"><option value="">전체</option>{products}</select></label>
      <label>실행환경<select id="line"><option value="">전체</option>{lines}</select></label>
      <label>Spring 등급<select id="severity"><option value="">전체</option>{levels}</select></label>
      <label>검토 상태 · 핵심 후보<select id="status"><option value="">전체</option>{statuses}</select></label>
      <button id="reset">초기화</button>
    </div>
  </div>
  <noscript>검색과 필터는 자바스크립트를 켜면 사용할 수 있습니다.</noscript>
  <div class="results">
    <div>
      <h2>검토 목록 · 고유 CVE <span id="count" role="status">{len(groups)}건</span></h2>
      <span id="distribution" hidden>{distribution}</span>
      <p id="matched" role="status"></p>
      <p id="criteria"></p>
      <p class="print-note">핵심 후보는 기존 BOM과 대조한 권고입니다. 검토 완료는 문서 검토를 뜻하며 패치 적용을 의미하지 않습니다.
      미기록은 안전 판정이 아닙니다. 이전 재검토는 {catalog.NOTICE} 공지일까지 공개된 권고 중 일부입니다.</p>
    </div>
    <div id="exports" hidden>
      <button id="print-all">전체 인쇄</button>
      <button id="print">결과 인쇄 / PDF 저장</button>
    </div>
  </div>
  <div class="list">
    <div class="columns" aria-hidden="true"><span>등급 / 구분</span><span>CVE / 공개일</span><span>제품 / 권고 제목</span>{columns}</div>
    <p id="empty" hidden>조건에 맞는 권고가 없습니다. 검색어나 필터를 변경해 보세요.</p>'''
    for scope, rows in (("core", current), ("other", current), ("prior", previous)):
        for row in rows:
            cve = row["cve"]
            if groups[cve] == scope:
                yield record(row, scope, (line for line, matches in by_line.items() if cve in matches), notes, decisions)
    yield f'''  </div>
  <footer>
    <p>핵심 후보는 Framework·Security·Integration 기존 BOM 대조 대상입니다. 상태 기록이 없으면 대기입니다.
    검토 완료는 담당자의 문서 검토가 끝났다는 뜻이며 패치 적용을 뜻하지 않습니다. 그 외 신규에는 버전 범위 밖과 기준 버전 미확인도 포함합니다.
    이전 재검토는 {catalog.NOTICE} 공지일까지 공개된 권고의 별도 표본입니다. 실행환경 선택 시 해당 계열의 검토 대상만 남습니다.
    미기록은 안전하거나 수정판이 없다는 뜻이 아닙니다. 외부 근거는 새 탭에서 열립니다.</p>
    <a href="#top">목록 위로 ↑</a>
  </footer>
</main>
<script>{SCRIPT}</script>
</body></html>'''


def load_data():
    _, current, previous = catalog.load()
    notes = reviews.load_reviews(current, root=catalog.ROOT)
    return current, previous, notes, reviews.load_decisions(notes, root=catalog.ROOT)


def write_dashboard(output, data, **filters):
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as stream:
        for section in dashboard(*data, **filters):
            print(section, file=stream)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="단일 HTML 파일 경로")
    parser.add_argument("--summary", action="store_true", help="표준 출력으로 Markdown 요약 표시")
    args = parser.parse_args()
    if not args.output and not args.summary:
        parser.error("--output 또는 --summary를 지정하세요")
    try:
        data = load_data()
        if args.output:
            write_dashboard(args.output, data)
        if args.summary:
            print('\n'.join(markdown(*data)))
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f"검토 보고서 생성 실패: {exc}\n")


if __name__ == "__main__":
    main()
