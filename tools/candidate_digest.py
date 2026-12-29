"""검토서 끝에 계열별 재현·보류 요약을 붙인다. 같은 수치로 세지 않고 미대조를 채우지 않는다."""

from collections import Counter

from . import catalog

ORDER = ('4.3.2', '5.1.0-Beta-2')


def binding(bound):
    return '미대조' if bound is None else '일치' if bound else '불일치'


def ordered(lines):
    named = {row['line'] for row in lines}
    known = sorted(named & set(ORDER), key=ORDER.index)
    return known + sorted(named - set(ORDER))


def markdown(data):
    lines = ['## 검토 요약', '',
             f'- 핵심 공개 권고 독립 승인: {data.approved}/{data.total_reviews} (CVE별 재검토 포함, 패치 승인 아님) · '
             f'JUnit·검증 SBOM·영수증 {"통과" if data.junit_ok else "미통과"} · '
             f'Maven·Gradle 시험 JAR {"일치" if data.parity_ok else "미통과"}']
    return lines


def holds_markdown(data, manual_holds):
    lines = ['## 보류 사유 · 처리 우선', '',
             '계열별로 같은 사유는 한 번만 적습니다. 별도 결정은 검토서 입력으로 입증할 수 없어 후보 진입을 막습니다.', '']
    for row in ordered(data.lines):
        manual = [hold for hold in row['holds'] if hold in manual_holds]
        lines += [f'### {row["line"]} · 별도 결정 {len(manual)}건', '']
        lines += [f'- {hold}' for hold in manual]
        lines.append('')
    return lines
