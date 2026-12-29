"""쓰기 중지·복귀와 공유 DB 장애 복귀의 조합별 관측표를 현황판에 표시한다. 미대조는 실패도 성공도 아니다."""

from collections import Counter
from html import escape

from verification.transition.portal.persistent import freeze, live

from . import candidate

CUT_LABELS = {'backup': '백업 직후', 'switch': '조회 전용 전환 후'}

CSS = ('#freeze table, #live table {width:100%; border-collapse:collapse; margin-top:8px; font-size:.93rem}\n'
       '#freeze th, #freeze td, #live th, #live td {padding:5px 8px; border-bottom:1px solid #e1e9f0}\n'
       '#freeze thead th, #live thead th {color:#006457; text-align:right}\n'
       '#freeze caption, #live caption {caption-side:bottom; text-align:left; color:#455e73; font-size:.92rem; padding-top:8px}')


def seconds(ns):
    whole, fraction = divmod(ns, 1_000_000_000)
    return f'{whole}.{fraction:09d}'.rstrip('0').rstrip('.') + '초'


def rows(trials, columns):
    body = []
    for row in trials:
        cells = ''.join(f'<td>{value}</td>' for _, value in columns(row))
        body.append(f'<tr><th scope="row">JDK {row["jdk"]}</th>{cells}</tr>')
    return body


def freeze_table(assessment):
    trials = sorted(assessment.freeze['trials'], key=lambda row: (row['jdk'], row['engine'], row['cut']))
    body = []
    for row in trials:
        body.append(f'<tr><th scope="row">JDK {row["jdk"]}</th><td>{candidate.DB_LABELS[row["engine"]]}</td>'
                    f'<td>{CUT_LABELS[row["cut"]]}</td>'
                    f'<td>{seconds(row["recovery_ns"])}</td><td>{seconds(row["window_ns"])}</td>'
                    f'<td>{row["lost"]}</td><td>{row["duplicates"]}</td></tr>')
    return f'''<table><thead><tr><th scope="col">조합</th><th scope="col">DB</th><th scope="col">장애 시점</th>
<th scope="col">복구 시간</th><th scope="col">쓰기 중지 시간</th><th scope="col">손실</th><th scope="col">중복</th></tr></thead>
<tbody>{''.join(body)}</tbody>
<caption>복구 시간은 복원 시작부터 기준 WAR 준비까지, 쓰기 중지 시간은 백업 전 중지부터 같은 준비 시점까지입니다.
두 시간은 관측값이며 운영 복구 목표 충족을 보장하지 않습니다.</caption></table>'''


def live_table(proof):
    trials = sorted(proof['trials'], key=lambda row: (row['jdk'], row['engine']))
    body = []
    for row in trials:
        body.append(f'<tr><th scope="row">JDK {row["jdk"]}</th><td>{candidate.DB_LABELS[row["engine"]]}</td>'
                    f'<td>{seconds(row["read_ns"])}</td><td>{seconds(row["recovery_ns"])}</td>'
                    f'<td>{row["lost"]} / {row["duplicates"]} / {row["changed"]}</td></tr>')
    return f'''<table><thead><tr><th scope="col">조합</th><th scope="col">DB</th><th scope="col">예열한 조회판 첫 읽기</th>
<th scope="col">이행판 중단 → 기준판 조회</th><th scope="col">손실 / 중복 / 변경</th></tr></thead>
<tbody>{''.join(body)}</tbody>
<caption>같은 DB에 연결한 두 WAR의 로컬 시험입니다. DB 복원 시간이나 실서비스 장애 대응 시간이 아닙니다.</caption></table>'''


def render(assessment):
    sections = []
    if assessment.freeze is not None:
        sections.append(f'<h3>쓰기 중지 후 복귀 · 조합별 관측</h3>{freeze_table(assessment)}')
    if assessment.live is not None:
        sections.append(f'<h3>공유 DB에서 이행판 중단 후 복귀 · 조합별 관측</h3>{live_table(assessment.live)}')
    return ''.join(sections)