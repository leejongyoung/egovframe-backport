"""계열별 후보 근거와 공개 전환 호환 상태를 한 표로 보여준다. 시험 통과를 호환성 입증이 아닌 것으로 읽지 않는다."""

from html import escape

from . import phase2

CSS = ('#evidence table {width:100%; border-collapse:collapse; margin:14px 0 8px; font-size:.93rem; text-align:right}\n'
       '#evidence th, #evidence td {padding:5px 8px; border-bottom:1px solid #e1e9f0}\n'
       '#evidence thead th {color:#006457}\n'
       '#evidence tbody th {font-weight:650}\n'
       '#evidence caption {caption-side:bottom; text-align:left; color:#455e73; font-size:.92rem}')


def render(assessment):
    cells = []
    for trial in assessment.transitions:
        cells.append(f'<tr><th scope="row">Boot {escape(trial.boot)}</th>'
                     f'<td>{"통과" if trial.unchanged else "미통과"}</td>'
                     f'<td>{"통과" if trial.adapted else "미통과"}</td><td>{trial.tests}</td></tr>')
    transition = (''.join(cells) if cells else
                  '<tr><td colspan="4">미대조</td></tr>')
    rows = []
    for line in assessment.lines:
        rebuild = line['rebuild']
        totals, blocked = rebuild if rebuild is not None else (None, None)
        identical = f'{totals["identical"]}/{totals["compared"]}' if totals and totals['compared'] else '미대조'
        rows.append(f'<tr><th scope="row">{escape(line["line"])}</th>'
                    f'<td><code>{escape(phase2.CURRENT[line["line"]])}</code> · {escape(line["release"]["commit"])}</td>'
                    f'<td>{line["pairs"]}/{line["modules"]}</td>'
                    f'<td>{"미대조" if line["bound"] is None else "일치" if line["bound"] else "불일치"}</td>'
                    f'<td>{"미대조" if line["permissions"] is None else line["permissions"]["approved"]}/{line["modules"]}</td>'
                    f'<td>{identical}</td><td>{len(blocked) if blocked else 0}</td>'
                    f'<td>{"보류" if line["holds"] else "내부 근거 충족"}</td></tr>')
    return f'''<h3>계열별 근거와 공개 전환</h3>
<table><thead><tr><th scope="col">계열</th><th scope="col">기준</th><th scope="col">원장 쌍</th>
<th scope="col">SBOM 대조</th><th scope="col">권리 충족</th><th scope="col">JAR SHA-256 일치 / 대조</th>
<th scope="col">배포 차단</th><th scope="col">상태</th></tr></thead><tbody>{''.join(rows)}</tbody>
<caption>POM 전용 BOM은 원장 쌍에서 제외합니다. 캐시 일치만으로 소스 대응·라이선스·재배포 권리를 인정하지 않습니다.</caption></table>
<h4>공개 전환 · 기존 소비자 재컴파일</h4>
<table><thead><tr><th scope="col">Boot</th><th scope="col">원본 컴파일</th><th scope="col">API 변경 후 시험</th>
<th scope="col">XML 기록</th></tr></thead><tbody>{transition}</tbody>
<caption>공개판 대조는 기존 계열 유지와 별도입니다. API 변경 후 성공으로 버전만 바꾼 결과를 대체하지 않습니다.</caption></table>
<p class="guide">계열별 카드는 아래에 그대로 두고, 이 표는 근거의 요약입니다. 합산·평균을 내지 않습니다.</p>'''