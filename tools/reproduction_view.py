"""계열별 원본 JAR 재현과 배포 차단 상태를 카드와 표로 표시한다. 재현 성공도 후보 승인은 아니다."""

from collections import Counter
from html import escape

from . import phase2

CSS = ('#reproduction table {width:100%; border-collapse:collapse; margin-top:8px; font-size:.93rem; text-align:right}\n'
       '#reproduction th, #reproduction td {padding:5px 0; border-bottom:1px solid #e1e9f0}\n'
       '#reproduction th:first-child {text-align:left; color:#455e73}\n'
       '#reproduction thead th {color:#006457}\n'
       '#reproduction caption {caption-side:bottom; text-align:left; color:#455e73; font-size:.92rem; padding-top:8px}')

REASONS = {'target 누락': '미생성', '센터 JAR 미대조': '미대조', '전체 SHA-256 불일치': '불일치'}


def status(totals, blocked):
    if not blocked:
        return '전체 SHA-256 일치', totals['identical'], totals['compared']
    reasons = Counter(reason for reason in blocked.values())
    return ('배포 차단', len(blocked), totals['jar_projects'],
            f'누락 {reasons["target 누락"]} · 미대조 {reasons["센터 JAR 미대조"]} · 불일치 {reasons["전체 SHA-256 불일치"]}')


def panel(row):
    totals, blocked = row['rebuild']
    state, left, right, detail = status(totals, blocked)
    tone = 'ok' if not blocked else 'hold'
    reasons = ''.join(f'<p><code>{escape(gav)}</code> · {escape(REASONS[reason])}</p>'
                      for gav, reason in sorted(blocked.items()))
    details = f'<details><summary>차단 좌표 {len(blocked)}개</summary>{reasons}</details>' if reasons else ''
    return f'''<article><div class="bar"><h3>{escape(row["line"])}</h3><span class="badge {tone}">{state}</span></div>
<dl><div class="row"><dt>JAR 대상 / 프로젝트</dt><dd>{totals["jar_projects"]}</dd></div>
<div class="row"><dt>재빌드 target</dt><dd>{totals["targets"]}/{totals["jar_projects"]}</dd></div>
<div class="row"><dt>센터 대조</dt><dd>{totals["compared"]}/{totals["jar_projects"]}</dd></div>
<div class="row"><dt>전체 SHA-256 일치 / 대조</dt><dd>{totals["identical"]}/{totals["compared"]}</dd></div>
<div class="row"><dt>{state}</dt><dd>{left}/{right} · {detail}</dd></div></dl>{details}
<p class="guide">재빌드 반복이나 클래스 일치로 센터 배포 파일의 일치를 대신하지 않습니다.</p></article>'''


def table(rows):
    headings = ('계열', '기준', '전체 SHA-256 일치', '대조', '배포 차단', '차단 사유')
    body = []
    for row in rows:
        rebuild = row['rebuild']
        totals, blocked = rebuild if rebuild is not None else ({}, {})
        matched = totals.get('identical', 0) if totals else 0
        compared = totals.get('compared', 0) if totals else 0
        reasons = Counter(blocked.values()) if blocked else Counter()
        detail = ' · '.join(f'{label} {count}' for reason, label in REASONS.items()
                            if (count := reasons[reason])) or '미대조'
        body.append(f'<tr><th scope="row">{escape(row["line"])}</th><td><code>{escape(phase2.CURRENT[row["line"]])}</code></td>'
                    f'<td>{matched}</td><td>{compared}</td><td>{len(blocked) if rebuild is not None else "미대조"}</td>'
                    f'<td>{detail}</td></tr>')
    header = ''.join(f'<th scope="col">{name}</th>' for name in headings)
    return (f'<table><thead><tr>{header}</tr></thead><tbody>{"".join(body)}</tbody>'
            '<caption>재빌드 대조표를 생략하면 미대조입니다. 미대조도 차단으로 봅니다.</caption></table>')


def render(assessment):
    rows = [row for row in assessment.lines if row['rebuild'] is not None]
    missing = [row['line'] for row in assessment.lines if row['rebuild'] is None]
    if missing:
        rows.append(dict(rebuild=None, line=' · '.join(missing), release={'tag': '미대조'}, modules=0))
    cards = ''.join(panel(row) for row in rows if row['rebuild'] is not None)
    return (f'<h3>원본 JAR 재현과 배포 차단</h3><div class="grid">{cards}</div>{table(assessment.lines)}'
            '<p class="guide">한 좌표라도 누락·미대조·불일치면 그 계열의 후보 진입을 막습니다. '
            '차단 수가 0이어도 출처·권리·독립 검토는 별도 조건입니다.</p>')