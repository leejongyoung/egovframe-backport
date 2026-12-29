"""검증 SBOM의 두 시점을 계열별로 비교하는 오프라인 HTML을 생성합니다."""

import argparse
import csv
from collections import Counter
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

from . import sbom_diff, sbom_history


LABELS = {'added': '추가', 'removed': '제거', 'changed': '기록 변경', 'same': '차이 없음'}

STYLE = '''
* {box-sizing:border-box}
body {margin:0; font:1rem/1.6 system-ui,sans-serif; color:#192f45; background:#f2f6fa; overflow-wrap:anywhere}
.wrap {width:min(1120px,92%); margin:auto}
header {background:linear-gradient(110deg,#101f37,#12374a); color:white; padding:32px 0 52px}
header b {color:#82efdd}
h1 {font-size:clamp(1.7rem,4vw,2.4rem); margin:8px 0; letter-spacing:-.04em}
h2,h3,p,dl,dd {margin:0}
h2 {font-size:1.16rem}
header p {color:#d7e6ef}
header dl {font-size:.86rem; margin-top:16px; display:grid; grid-template-columns:auto 1fr; gap:4px 14px}
main.wrap {margin:-24px auto 48px}
.grid {display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:16px}
article,form,details {border:1px solid #d4dee7; background:white; border-radius:12px}
article,form {padding:20px}
article dl {display:grid; grid-template-columns:repeat(4,1fr); margin:12px 0; gap:6px}
article dl div {padding:8px 0; text-align:center; border-radius:8px; font-size:.87rem}
article dd {font-weight:700; font-size:1.4rem}
:is(div,b)[data-state=added] {color:#00665b; background:#d9f7ef}
:is(div,b)[data-state=removed] {color:#982e3d; background:#ffebef}
:is(div,b)[data-state=changed] {color:#904200; background:#ffefdf}
:is(div,b)[data-state=same] {color:#455c70; background:#edf2f7}
article p,.guide,label,.evidence {font-size:.91rem; color:#486074}
.guide {margin:16px 0}
form:not([hidden]) {display:grid; grid-template-columns:2fr 1fr 1fr auto; gap:12px; align-items:end}
label {display:grid; gap:4px; min-width:0}
input,select,button {font:inherit; color:inherit; width:100%; min-width:0; height:44px; border:1px solid #bccbd8; border-radius:8px; background:white; padding:0 10px}
button {background:#00665b; color:white; border:none; padding:0 18px}
button,summary {cursor:pointer}
:focus-visible {outline:3px solid #2376c9; outline-offset:2px}
#results {margin:22px 0 12px}
#count {margin-left:8px; color:#00665b}
details {margin-bottom:8px}
summary {padding:14px; border-radius:12px}
summary:hover,details[open] summary {background:#edf8f7}
summary b {display:inline-block; min-width:7em; text-align:center; border-radius:6px; padding:2px 6px; margin-right:12px; font-size:.86rem}
summary span {display:inline-block; min-width:9em; font-size:.92rem}
summary code {font-weight:600}
.evidence {padding:16px}
.evidence dt {font-weight:600; margin-top:6px}
.evidence dd {white-space:pre-wrap}
@media(max-width:760px) {
  .grid {grid-template-columns:1fr}
  form:not([hidden]) {grid-template-columns:repeat(2,minmax(0,1fr))}
  form label:first-child,button {grid-column:1/-1}
  article,form {padding:12px}
  summary code {display:block; margin-top:6px}
  summary span {min-width:0}
}
'''

SCRIPT = '''
const form = document.querySelector('#filters');
const records = document.querySelectorAll('details.record');
function filter() {
  const query = form.elements.search.value.trim().toLowerCase();
  const line = form.elements.line.value;
  const state = form.elements.state.value;
  let count = 0;
  for (const row of records) {
    row.hidden = (line && row.dataset.line !== line) || (state && row.dataset.state !== state) ||
      !row.querySelector('code').textContent.toLowerCase().includes(query);
    if (!row.hidden) count++;
  }
  document.querySelector('#count').textContent = `${count} / ${records.length}개`;
  document.querySelector('#empty').hidden = count !== 0;
}
form.addEventListener('submit', event => event.preventDefault());
form.addEventListener('input', filter);
// reset 이벤트가 끝나고 브라우저가 기본값을 복원한 뒤에 다시 집계한다.
form.addEventListener('reset', () => requestAnimationFrame(filter));
form.hidden = false;
filter();
'''


def coordinates(before, after):
    # sbom_diff.load normalizes the three fields compared by sbom_diff.report.
    for module in sorted(before.modules.keys() | after.modules.keys()):
        left = before.modules.get(module, {})
        right = after.modules.get(module, {})
        for version in sorted(left.keys() | right.keys()):
            a, b = left.get(version), right.get(version)
            if a is None:
                state = 'added'
            elif b is None:
                state = 'removed'
            else:
                state = 'same' if a == b else 'changed'
            yield state, f'{module}@{version}', a, b


def changes(a, b):
    for alg in sorted(a.hashes.keys() | b.hashes.keys()):
        if a.hashes.get(alg) != b.hashes.get(alg):
            label = '해시 불일치' if alg in a.hashes and alg in b.hashes else '해시 기재 차이'
            yield f'{alg} {label}'
    if a.licenses != b.licenses:
        yield '라이선스 변경'
    if a.scope != b.scope:
        yield 'scope 변경'


def evidence(label, item):
    title = f'<h3>{label}</h3>'
    if item is None:
        return title + '<p>이 좌표 없음</p>'
    hashes = '\n'.join(f'{key}: {item.hashes[key]}' for key in sorted(item.hashes))
    licenses = '\n'.join(item.licenses)
    return (f'{title}<dl><dt>JAR 해시</dt><dd><code>{escape(hashes) or "미기재"}</code></dd>'
            f'<dt>라이선스 선언</dt><dd>{escape(licenses) or "미기재"}</dd>'
            f'<dt>scope</dt><dd>{escape(item.scope) or "미기재"}</dd></dl>')


def record(line, state, coordinate, a, b):
    reason = f'<p>{escape(" · ".join(changes(a, b)))}</p>' if state == 'changed' else ''
    return f'''<details class="record" data-line="{escape(line)}" data-state="{state}">
<summary><b data-state="{state}">{LABELS[state]}</b><span>{escape(line)}</span><code>{escape(coordinate)}</code></summary>
<div class="evidence">{reason}<div class="grid"><section>{evidence('기준', a)}</section>
<section>{evidence('비교', b)}</section></div></div></details>'''


def summary(line, counts):
    shared = counts['changed'] + counts['same']
    result = '차이 있음' if counts.total() != counts['same'] else '비교 항목 차이 없음'
    metrics = ''.join(f'<div data-state="{key}"><dt>{label}</dt><dd>{counts[key]}</dd></div>'
                      for key, label in LABELS.items())
    return f'''<article><h2>{escape(line)} · {result}</h2><dl>{metrics}</dl>
<p>기준 {shared + counts['removed']}개 · 비교 {shared + counts['added']}개 · 공통 {shared}개</p></article>'''


def verified(history, digest):
    directory = sbom_history.point(history, digest)
    sbom_history.verify(directory)
    return directory


def dashboard(history, before, after):
    left = verified(history, before)
    right = left if before == after else verified(history, after)
    panels, differences, unchanged = [], [], []
    for line, (name, _) in sbom_history.FILES.items():
        baseline = sbom_diff.load(left / name)
        current = baseline if before == after else sbom_diff.load(right / name)
        counts = Counter()
        for state, key, a, b in coordinates(baseline, current):
            counts[state] += 1
            rows = unchanged if state == 'same' else differences
            rows.append(record(line, state, key, a, b))
        panels.append(summary(line, counts))
    lines = ''.join(f'<option>{escape(line)}</option>' for line in sbom_history.FILES)
    states = ''.join(f'<option value="{key}">{label}</option>' for key, label in LABELS.items())
    total = len(differences) + len(unchanged)
    return f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>검증 SBOM 버전 비교</title><style>{STYLE}</style></head>
<body><header><div class="wrap"><b>Maven · CycloneDX 1.6</b><h1>검증 SBOM 버전 비교</h1>
<p>같은 계열의 두 시점에서 검증 프로젝트의 시험용 JAR만 비교합니다. 운영 설치 목록이나 공식 배포 명세가 아닙니다.</p>
<dl><dt>기준</dt><dd><code>{escape(before)}</code></dd><dt>비교</dt><dd><code>{escape(after)}</code></dd></dl>
</div></header><main class="wrap"><div class="grid">{''.join(panels)}</div>
<p class="guide">계열별 좌표(group:artifact[:classifier]@버전) 수입니다. 기준에만 있으면 제거, 비교에만 있으면 추가입니다.
버전이 달라도 임의로 짝짓거나 업그레이드로 판정하지 않습니다. 공통 좌표는 해시·라이선스 선언·scope에 따라 기록 변경과 차이 없음으로 나눕니다.</p>
<form id="filters" role="search" aria-label="좌표 필터" hidden>
<label>모듈 또는 버전<input type="search" id="search" name="search" placeholder="예: spring-core"></label>
<label>계열<select id="line" name="line"><option value="">전체</option>{lines}</select></label>
<label>구분<select id="state" name="state"><option value="">전체</option>{states}</select></label>
<button id="reset" type="reset">초기화</button></form>
<h2 id="results">좌표별 상세 <span id="count" role="status">{total} / {total}개</span></h2>
<p id="empty" hidden>조건에 맞는 좌표가 없습니다.</p>
{''.join(differences)}{''.join(unchanged)}</main><script>{SCRIPT}</script></body></html>
''', bool(differences)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--history', type=Path, required=True, help='SBOM 시점 보관소')
    parser.add_argument('before', help='기준 시점 ID')
    parser.add_argument('after', help='비교 시점 ID')
    parser.add_argument('--output', type=Path, required=True, help='보관소 밖 HTML 파일')
    parser.add_argument('--strict', action='store_true', help='차이가 있으면 HTML 작성 후 1로 종료')
    args = parser.parse_args(argv)
    output = args.output
    try:
        if (output.suffix != '.html' or output.is_symlink()
                or output.resolve().is_relative_to(args.history.resolve())):
            raise ValueError('보관소 밖의 .html 파일을 지정하세요.')
        html, changed = dashboard(args.history, args.before, args.after)
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=output.parent) as temp:
            pending = Path(temp) / output.name
            pending.write_text(html, encoding='utf-8', newline='\n')
            pending.replace(output)
    except OSError as exc:
        parser.error(exc.strerror)
    except (csv.Error, KeyError, IndexError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    print('SBOM 이력: 차이 있음' if changed else 'SBOM 이력: 비교 항목 차이 없음')
    return int(args.strict and changed)


if __name__ == '__main__':
    raise SystemExit(main())
