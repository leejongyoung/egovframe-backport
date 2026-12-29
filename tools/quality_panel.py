"""현황판 상단에서 후보 검토·패치 품질 근거를 한눈에 요약한다. 시험 통과를 승인이나 배포로 읽지 않는다."""

from collections import Counter
from html import escape
from itertools import zip_longest

from . import catalog, phase2

CSS = '/* 패치 품질 요약은 현황판의 공통 배지 색을 그대로 씁니다. */'


def review_totals(counts):
    return sum(counts.values(), Counter())


def state(bound):
    return '미대조' if bound is None else '일치' if bound else '불일치'


def render(assessment):
    blockers = approved = total = 0
    for row in assessment.lines:
        counts = review_totals(row['counts'])
        approved += counts['reviewed']
        total += counts.total()
        if row['rebuild'] is None:
            blockers += row['modules']
        else:
            blockers += len(row['rebuild'][1])
    patches = ', '.join(f'{tag} 패치' for tag in phase2.CURRENT.values())
    return f'''<section id="quality" tabindex="-1" aria-labelledby="quality-title"><div class="bar">
<h2 id="quality-title">검토 요약</h2><a href="#top">맨 위로</a></div>
<div class="grid"><article><div class="bar"><h3>후보 검토</h3>
{'<span class="badge ok">내부 근거 충족</span>' if assessment.complete else '<span class="badge hold">후보 보류</span>'}</div>
<dl><div class="row"><dt>지정 실행</dt><dd>{'통과' if assessment.verified else '미통과'}</dd></div>
<div class="row"><dt>핵심 권고 독립 승인</dt><dd>{assessment.approved}/{assessment.total_reviews} · CVE별 재검토 {approved}/{total} (패치 승인 아님)</dd></div>
<div class="row"><dt>보류 사유</dt><dd><a href="#holds">전체 보기</a></dd></div></dl>
<p class="guide">검토서 작성은 승인 기록이 아닙니다. 후보 채택·외부 전달·배포는 각각 별도 결정입니다.</p>
</article><article><div class="bar"><h3>패치 품질</h3>
<span class="badge hold">독립 검토 승인 없음</span></div>
<dl><div class="row"><dt>JUnit·검증 SBOM·영수증</dt><dd>{'통과' if assessment.junit_ok else '미통과'}</dd></div>
<div class="row"><dt>Maven·Gradle 시험 JAR</dt><dd>{'일치' if assessment.parity_ok else '미통과'}</dd></div>
<div class="row"><dt>기준 Maven ↔ 검증 SBOM</dt><dd>{escape(' · '.join(f'{line} {state(row["bound"])}' for line, row in zip_longest(catalog.LINES, assessment.lines, fillvalue={'line': '미대조', 'bound': None, 'counts': {}, 'rebuild': None, 'modules': 0})))}</dd></div>
<div class="row"><dt>계열별 배포 차단</dt><dd>{blockers}건</dd></div></dl>
<p class="guide">{escape(patches)}에 이식 패치와 독립 검토 승인, 실제 후보 해시·배포 SBOM·서명된 출처의 연결 확인이 남았습니다.</p>
</article></div></section>'''