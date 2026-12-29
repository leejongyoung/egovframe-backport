"""잠금 원장과 한 실행의 검증 자료로 계열별 내부 후보 검토서를 만든다. 배포 승인 기능은 없다."""

import argparse
import csv
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from verification.maven.run import BASELINES, check_versions
from verification.transition.portal import run as portal_run
from verification.transition.portal.persistent import freeze, live, run as persistent_run
from verification.transition.starters import run as starter_run

from . import (blocker_priority, cache, candidate_digest, catalog, classpath_parity, matrix, phase2,
               platform_results, provenance, reactor43,
               reactor51, rebuild_report, review_packet, reviews, rights_gate, sbom_diff,
               upgrade_compatibility as upgrade, verification_summary)

# 이 검토서의 입력으로 증명할 수 없는 진입 조건이다. 채택·외부 전달·배포는 판정 범위 밖이다.
SUPPLIER_HOLDS = {
    '4.3.2': '공급자: 수정 커밋·빌드 명령과 validation 조립 입력을 MVC 빌드 및 배포 해시에 연결한다.',
    '5.1.0-Beta-2': '공급자: 동일 Maven 버전의 게시 시점별 수정 커밋·빌드 명령과 배포 해시를 연결한다.',
}
COMMON_HOLDS = (
    '실제 후보: 파일별 SHA-256·배포 SBOM과 서명된 빌드 출처의 연결 미확인. 시험용 SBOM·미서명 관측서는 제외한다.',
    '계열별 회귀: 선택한 유지안 또는 전환안의 해결 의존성·기동·JDBC·인증·메시지·롤백과 '
    'OS별 전체 시험을 변경 전후로 대조한다. 대조군으로 실패·생략을 채우지 않는다.',
    '패치: 이식 패치와 독립 검토 승인 없음. 원본·수정 커밋, 이식 차이와 회귀 결과를 독립 검토한다.',
)
MANUAL_HOLDS = (*SUPPLIER_HOLDS.values(), *COMMON_HOLDS)


def review_counts(current, decisions, line):
    counts = {name: Counter() for name in reviews.PRODUCTS}
    for row in catalog.select(current, 'core', line):
        decision = decisions.get((row['cve'], line))
        counts[row['project']][decision['state'] if decision else 'pending'] += 1
    return counts


def permission_counts(pins, repository, reviews_file):
    if repository is None:
        if reviews_file is not None:
            raise ValueError('검토 기록 대조에는 --repository가 필요합니다.')
        return {}
    counts = {tag: Counter() for tag in phase2.CURRENT.values()}
    remaining = {key for key in pins if not key[1].endswith('-bom')}
    for row in rights_gate.assessments(repository, reviews_file):
        key = tuple(row[k] for k in phase2.GAV)
        if key not in remaining:
            raise ValueError('중복 또는 잠금 범위 밖의 권리 검토 좌표')
        remaining.remove(key)
        for tag in pins[key]:
            if tag in counts:
                counts[tag]['match'] += row['pair'] == 'match'
                counts[tag]['approved'] += row['status'] == 'approved'
    if remaining:
        raise ValueError('권리 대조 좌표 누락')
    return counts


MISSING_TARGET = 'target 누락'
MISSING_REFERENCE = '센터 JAR 미대조'
DIFFERENT_JAR = '전체 SHA-256 불일치'


def check_jar(row, pin):
    # 요약의 일치 수나 클래스 일치 여부가 아닌 파일 단위의 두 SHA-256을 대조한다.
    official = row.official
    if (official['status'] not in ('verified', 'cache-missing')
            or official['url'] != phase2.MAVEN + pin.relative.as_posix()
            or official['bytes'] != pin.size or official['sha256'] != pin.sha256):
        raise ValueError(f'{row.gav}: 센터 JAR 근거 불일치')
    target = row.target
    if target is not None:
        if (target['path'] != 'target/' + pin.relative.name
                or type(target['bytes']) is not int or target['bytes'] <= 0
                or not re.fullmatch('[0-9a-f]{64}', target['sha256'])):
            raise ValueError(f'{row.gav}: 재빌드 JAR 근거 오류')
    pair = row.binary
    if target is None or official['status'] != 'verified':
        if pair is not None:
            raise ValueError(f'{row.gav}: 대조 입력 누락')
        return MISSING_TARGET if target is None else MISSING_REFERENCE
    same = pin.sha256 == target['sha256']
    if (pair is None or pair['identical'] is not same or (same and pin.size != target['bytes'])
            or any(pair[side][key] != evidence[key] for key in ('bytes', 'sha256')
                   for side, evidence in (('official', official), ('rebuilt', target)))):
        raise ValueError(f'{row.gav}: 재빌드 대조 결과 불일치')
    return None if same else DIFFERENT_JAR


def rebuild_summary(record, release, pins):
    tag = record['tag']
    modules = [rebuild_report.Row(**item) for item in record['modules']]
    if (record['reference_commit'] != release['commit'] or record['root_pom_sha256'] != release['sha256']
            or not modules or modules[0].path != '.' or modules[0].packaging != 'pom'
            or modules[0].pom_sha256 != release['sha256']):
        raise ValueError(f'{tag}: 재빌드 기준 커밋·루트 POM 불일치')
    if (len({m.path for m in modules}) != len(modules) or len({m.gav for m in modules}) != len(modules)
            or not pins or {m.gav for m in modules if m.packaging == 'jar'} != pins.keys()):
        raise ValueError(f'{tag}: 실행환경 모듈 중복 또는 JAR 대조 범위 불일치')
    blocked = {}
    for row in modules:
        if row.packaging == 'jar':
            reason = check_jar(row, pins[row.gav])
            if reason:
                blocked[row.gav] = reason
        elif row.packaging != 'pom' or any(x is not None for x in (row.official, row.target, row.binary)):
            raise ValueError(f'{tag}: 모듈 POM 누락 또는 종류 불일치')
    totals = rebuild_report.summary(modules)
    if totals != record['summary'] or any(type(n) is not int for n in record['summary'].values()):
        raise ValueError(f'{tag}: 재빌드 요약과 모듈별 대조 결과 불일치')
    return totals, blocked


def reproduction_status(rebuild):
    if rebuild is None:
        return '원본 JAR 재현 미대조로 배포 차단(`--rebuild` 필요)'
    totals, blocked = rebuild
    if not blocked:
        return f'원본 JAR 전체 SHA-256 일치 {totals["identical"]}건'
    reasons = Counter(blocked.values())
    return (f'원본 JAR 배포 차단 {len(blocked)}/{totals["jar_projects"]} · '
            f'{MISSING_TARGET} {reasons[MISSING_TARGET]} · {MISSING_REFERENCE} {reasons[MISSING_REFERENCE]} · '
            f'{DIFFERENT_JAR} {reasons[DIFFERENT_JAR]}')


def rebuilds(path, lock, root):
    if path is None:
        return {}
    data = json.loads(path.read_bytes(), object_pairs_hook=provenance.unique_object)
    if (type(data['schema_version']) is not int or data['schema_version'] != 1
            or data['release_ledger'] != provenance.RELEASES
            or data['center_ledger'] != 'artifacts/build-inputs.json#runtime_comparisons'
            or not isinstance(data['lines'], list) or len(data['lines']) != len(phase2.CURRENT)):
        raise ValueError('두 계열의 tools.rebuild_report JSON이 필요합니다.')
    records = {r['tag']: r for r in data['lines']}
    if records.keys() != set(phase2.CURRENT.values()):
        raise ValueError('재빌드 태그 중복 또는 누락')
    jars = [pin for pin in cache.runtime_pins(root) if pin.suffix == '.jar']
    results = {}
    for line, tag in phase2.CURRENT.items():
        # 4.3.2 reactor에는 별도 버전의 validation도 포함된다. Beta-2의 Maven 버전에는 접미사가 없다.
        pins = {':'.join(p.gav): p for p in jars
                if p.gav[2] == (reactor43.project_version(p.gav[1]) if line == '4.3.2' else line.partition('-')[0])}
        results[tag] = rebuild_summary(records[tag], lock['releases'][tag], pins)
    return results


@dataclass(frozen=True)
class Transition:
    boot: str
    unchanged: bool
    adapted: bool
    tests: int


def transition_trial(folder, record, versions, expected):
    """공개판의 원본 컴파일과 API 변경 후 시험을 합산하지 않는다."""
    boot = folder.name
    pom = ET.parse(folder / 'pom.xml')
    imports = pom.findall('dependencyManagement/dependencies/dependency', phase2.NS)
    if (len(imports) != 1 or any(imports[0].findtext(key, '', phase2.NS) != value for key, value in (
            ('groupId', upgrade.BOOT), ('artifactId', 'spring-boot-dependencies'), ('version', boot),
            ('type', 'pom'), ('scope', 'import')))
            or record['versions'] != versions):
        raise ValueError(f'Boot {boot}: 전환 POM·BOM 기록 불일치')

    java = str(BASELINES['line51'])
    for key, value in {'egov.line': boot, 'maven.compiler.release': java, **versions}.items():
        if pom.findtext('properties/' + key, '', phase2.NS) != value:
            raise ValueError(f'Boot {boot}: 전환 POM {key} 불일치')
    for label in ('unchanged', 'adapted'):
        text = (folder / (label + '.log')).read_text(encoding='utf-8', errors='replace')
        check_versions(text[:2048], 'line51')
        code = record[label]
        if (type(code) is not int or code not in (0, 1)
                or ':clean (default-clean) @ verification ---' not in text
                or ':testCompile (default-testCompile) @ verification ---' not in text
                or re.findall(r'^\[INFO] BUILD (\w+)$', text, re.M) != ['FAILURE' if code else 'SUCCESS']
                or (label == 'unchanged' and (bool(code) != ('COMPILATION ERROR' in text)
                                              or 'Tests run:' in text))):
            raise ValueError(f'Boot {boot}: {label} 빌드 기록 불일치')
        if label == 'adapted':
            totals = [match.groups() for line in text.splitlines() if (match := reactor51.TOTAL.fullmatch(line))]

    run = matrix.Run(boot, 'public', java, java, pom.findtext('properties/servlet.version', '', phase2.NS), 'baseline')
    for path in (folder / 'target/surefire-reports').glob('TEST-*.xml'):
        suite = ET.parse(path).getroot()
        for key, value in versions.items():
            properties = suite.findall(f"properties/property[@name='{key}']")
            if len(properties) != 1 or properties[0].get('value') != value:
                raise ValueError(f'Boot {boot}: 시험 JVM의 {key} 불일치')
        run.read_suite(suite)
    _, passed = verification_summary.test_row(run, expected)
    counts = {key: run.counts[key] for key in reactor51.FIELDS}
    adapted = record['adapted'] == 0 and passed
    if (totals != [tuple(map(str, counts.values()))] or record['counts'] != counts
            or any(type(n) is not int for n in record['counts'].values())
            or (adapted and record['same_methods'] is not True) or record['adapted_passed'] is not adapted):
        raise ValueError(f'Boot {boot}: 전환 요약과 Maven·XML 재집계 불일치')
    return Transition(boot, record['unchanged'] == 0, adapted, counts['tests'])


def transition_trials(path):
    if path is None:
        return ()
    records = json.loads((path / 'results.json').read_bytes(), object_pairs_hook=provenance.unique_object)
    if (not isinstance(records, list) or len(records) != len(upgrade.TARGETS)
            or {row['boot'] for row in records} != set(upgrade.TARGETS)):
        raise ValueError('한 실행의 공개 Boot 전환 조합 전체가 필요합니다.')
    read = upgrade.reader([path.parent / 'public/repository'], online=False)
    expected = verification_summary.inventory(verification_summary.PROJECT)
    trials = []
    for record in records:
        boot = record['boot']
        gav = upgrade.BOOT, 'spring-boot-dependencies', boot
        managed = upgrade.managed(read(gav, '.pom'), gav)
        versions = {}
        for project, key in upgrade.BOMS.items():
            read((*key, managed[key]), '.pom')
            versions['egov.' + project.split()[-1].lower()] = managed[key]
        trials.append(transition_trial(path / boot, record, versions, expected))
    return tuple(trials)


@dataclass(frozen=True)
class StarterPhase:
    label: str
    failed: tuple[str, ...]
    counts: Counter | None


def starter_phases(evidence):
    """verify가 대조한 한 실행을 단계별로만 집계한다. 컴파일에는 행동 시험이 없다."""
    labels = {'baseline': '기준 패키징·시험', 'unchanged': '무수정 컴파일', 'migrated': '이행 후 패키징·시험'}
    for phase, boot in starter_run.PHASES.items():
        remaining = dict.fromkeys(starter_run.SOURCES)
        counts = None if phase == 'unchanged' else Counter()
        for row in evidence['runs']:
            if row['phase'] != phase:
                continue
            if row['passed']:
                del remaining[row['module']]
            if counts is not None:
                counts.update(row['counts'])
        yield StarterPhase(f'Boot {boot} {labels[phase]}', tuple(remaining), counts)


PORTAL_LABELS = {'baseline': '기준', 'migrated': '이행 후'}
DB_LABELS = {'postgres': 'PostgreSQL', 'mysql': 'MySQL', 'mariadb': 'MariaDB'}


def portal_evidence(path, starters, revision):
    if path is None:
        return None
    evidence = portal_run.verify(path)
    if evidence['revision'] != revision:
        raise ValueError('Beta-2 포털과 릴리스 원장의 기준 커밋 불일치')
    if starters is not None and starters.resolve() != starter_run.BASE / evidence['starters']:
        raise ValueError('포털을 빌드한 스타터 실행과 --starters 불일치')
    rows = evidence['runs']
    if (len(rows) != len(PORTAL_LABELS) or {r['phase']: r['boot'] for r in rows}
            != {phase: starter_run.PHASES[phase] for phase in PORTAL_LABELS}):
        raise ValueError('한 실행의 Beta-2 포털 기준·이행 후 Boot 조합이 필요합니다.')
    return evidence


def portal_proof(path, portal, evidence, option, verify):
    if path is None:
        return None
    if portal is None:
        raise ValueError(f'{option}에는 같은 두 WAR를 빌드한 --portal이 필요합니다.')
    proof = verify(path, portal)
    if (proof['run'] != portal.resolve().name
            or proof['war_sha256'] != {row['phase']: row['war_sha256'] for row in evidence['runs']}):
        raise ValueError(f'{option}과 포털 실행 또는 WAR 해시 불일치')
    return proof


def freeze_rows(proof):
    trials = proof['trials']
    size = len(freeze.MATRIX)
    rows = ['', '### Beta-2 포털 · 쓰기 중지 후 복귀', '',
            f'같은 두 WAR의 조합 대조: {len(trials)}/{size} · {"전체" if proof["complete"] else "부분 · 보류"}. '
            '복구·쓰기 중지 시간은 관측값이며 운영 보장이 아니다.', '']
    for field, labels in (
        ('jdk', {jdk: f'JDK {jdk}' for jdk in freeze.JDKS}),
        ('engine', DB_LABELS),
        ('cut', {'backup': '백업 직후', 'switch': '조회 전용 전환 후'}),
    ):
        counts = Counter(row[field] for row in trials)
        rows.append('- ' + ' · '.join(f'{label} {counts[key]}/{size // len(labels)}' for key, label in labels.items()))
    rows.extend(['', '| JDK | DB | 장애 시점 | 복구(ns) | 쓰기 중지(ns) | 손실 | 중복 |',
                 '| ---: | --- | --- | ---: | ---: | ---: | ---: |'])
    for row in trials:
        rows.append(f'| {row["jdk"]} | {DB_LABELS[row["engine"]]} | {row["cut"]} | {row["recovery_ns"]} | '
                    f'{row["window_ns"]} | {row["lost"]} | {row["duplicates"]} |')
    return rows


def live_rows(proof):
    trials = proof['trials']
    rows = ['### Beta-2 포털 · 공유 DB 전환과 장애 복귀', '',
            f'기준판과 이행판 동시 기동 {len(trials)}/{len(live.MATRIX)}조합. '
            '이행판 강제 종료부터 기준판 재로그인·조회까지 실측했다. DB 자체를 복원한 시간이 아니다.', '',
            '| JDK | DB | 예열한 조회판 첫 읽기(ms) | 기준판 복귀(ms) | 손실 | 중복 | 변경 |',
            '| ---: | --- | ---: | ---: | ---: | ---: | ---: |']
    for row in trials:
        rows.append(f'| {row["jdk"]} | {DB_LABELS[row["engine"]]} | {row["read_ns"] / 1e6:.3f} | '
                    f'{row["recovery_ns"] / 1e6:.3f} | {row["lost"]} | {row["duplicates"]} | {row["changed"]} |')
    rows.extend(['', '같은 DB의 확정 업무만 대조한다. 응답을 받지 못한 쓰기는 자동 재전송하지 않는다. '
                 '운영 환경의 무중단·복구 시간 보장이나 배포 허가가 아니다.', ''])
    return rows


def line_review(line, lock, pins, jars, sources, counts, bound, permissions, rebuild, transitions=(), starters=None,
                portal=None, persistence=None, freeze=None, live_proof=None):
    tag = phase2.CURRENT[line]
    release = lock['releases'][tag]
    keys = [key for key, tags in pins.items() if tag in tags and not key[1].endswith('-bom')]
    pairs = sum(jars[k]['status'] == sources[k]['status'] == 'found' for k in keys)
    total = sum(counts.values(), Counter())
    holds = []
    if bound is None:
        holds.append('공통 필수 검사 미통과: 아래 조합별 결과를 확인하고 같은 실행 자료로 다시 대조한다.')
    elif not bound:
        holds.append('기준 Maven과 검증 SBOM의 JAR 좌표·SHA-256 불일치. 다른 실행 자료가 섞였는지 확인한다.')
    if not keys or pairs != len(keys):
        holds.append('배포 근거: 해당 태그의 기본 JAR·소스 JAR 누락을 확인한다.')
    if not total or total['reviewed'] != total.total():
        holds.append('공개 권고: `reviews/decisions.csv`에서 같은 CVE와 계열의 근거를 검토한다. '
                     '대기·검토 중·확인 필요·보류는 완료가 아니다.')
    platform = platform_results.platform_hold('line' + catalog.LINES[line])
    if platform is not None:
        holds.append('교차 OS: ' + platform)
    if permissions is None or not keys or permissions['approved'] != len(keys):
        holds.append('권리: 원장과 같은 POM·기본 JAR·소스 JAR에 대한 소스 대응, 라이선스, 재배포 '
                     '검토 근거를 모두 확인한다(`upstream/permissions.md`).')
    if rebuild is None or rebuild[1]:
        holds.append('실행환경: ' + reproduction_status(rebuild) + '. 클래스·정규화 ZIP 일치로 대신하지 않는다.')
    if not transitions:
        holds.append('공개 전환: 기존 소비자의 원본 컴파일·API 변경 후 회귀 미대조(`--transition`).')
    for trial in transitions:
        if not trial.unchanged:
            holds.append(f'Boot {trial.boot}: 버전만 바꾼 기존 소비자 컴파일 미통과. API 변경안을 따로 검토한다.')
        if not trial.adapted:
            holds.append(f'Boot {trial.boot}: API 변경 후 기존 소비자 시험 미통과. 같은 조합에서 다시 검증한다.')
    phases = ()
    if line == '5.1.0-Beta-2':
        if starters is None:
            holds.append('Beta-2 스타터: 기준 실행·무수정 컴파일·이행 후 실행 미대조(`--starters`).')
        else:
            if starters['revision'] != release['commit']:
                raise ValueError('Beta-2 스타터와 릴리스 원장의 기준 커밋 불일치')
            phases = tuple(starter_phases(starters))
            for trial in phases:
                if trial.failed:
                    holds.append(f'Beta-2 스타터: {trial.label} 미통과 — {", ".join(trial.failed)}.')
        if portal is None:
            holds.append('Beta-2 포털: 기준·이행 후 WAR와 업무 시험 미대조(`--portal`).')
        else:
            for row in portal['runs']:
                if not row['passed'] or not row['counts']['tests']:
                    holds.append(f'Beta-2 포털: Boot {row["boot"]} {PORTAL_LABELS[row["phase"]]} 업무 시험 미통과.')
        if persistence is None:
            holds.append('Beta-2 포털: 영속 DB 전환·복원 미대조(`--persistence`).')
        elif not persistence['complete']:
            tested = {row['engine'] for row in persistence['engines']}
            missing = ', '.join(label for name, label in DB_LABELS.items() if name not in tested)
            holds.append(f'Beta-2 포털: 영속 DB 전환·복원 미대조 — {missing}.')
        if freeze is None:
            holds.append('Beta-2 포털: 쓰기 중지 후 복귀 미대조(`--freeze-run`).')
        elif not freeze['complete']:
            holds.append('Beta-2 포털: 쓰기 중지 후 복귀 부분 대조. 한 실행에서 JDK·DB·장애 시점 전체를 확인한다.')
        if live_proof is None:
            holds.append('Beta-2 포털: 공유 DB 전환·장애 복귀 미대조(`--live-run`).')
        elif not live_proof['complete']:
            holds.append('Beta-2 포털: 공유 DB 전환·장애 복귀 부분 대조. 두 JDK와 세 DB를 모두 확인한다.')
    holds.append(SUPPLIER_HOLDS[line])
    holds.extend(COMMON_HOLDS)
    return dict(line=line, release=release, pairs=pairs, modules=len(keys), counts=counts,
                bound=bound, platform=platform, permissions=permissions, rebuild=rebuild, phases=phases, holds=holds)


def render_line(*, line, release, pairs, modules, counts, bound, platform, permissions, rebuild, phases, holds,
                portal, persistence, freeze=None):
    tag = phase2.CURRENT[line]
    total = sum(counts.values(), Counter())
    rights = '미대조'
    if permissions is not None:
        rights = (f'캐시 일치 {permissions["match"]}/{modules} · '
                  f'세 항목 모두 충족 {permissions["approved"]}/{modules}')
    runtime = '미대조'
    if rebuild is not None:
        totals, _ = rebuild
        size = totals['jar_projects']
        identical = f'{totals["identical"]}/{totals["compared"]}' if totals['compared'] else '미대조'
        runtime = (f'target {totals["targets"]}/{size} · 대조 {totals["compared"]}/{size} · '
                   f'JAR 전체 SHA-256 일치 {identical}')
    rows = [f'## {line} · {"보류" if holds else "내부 근거 충족"}', '',
            f'- 기준: [{tag}]({release["url"]}) · 실행환경 커밋 `{release["commit"]}`',
            f'- 관리 모듈 중 바이너리·소스 JAR 원장 쌍: {pairs}/{modules} (POM 전용 BOM 제외)',
            f'- 기준 Maven ↔ 검증 SBOM: {"미대조" if bound is None else "일치" if bound else "불일치"}',
            f'- 교차 OS 공통 시험: {"통과" if platform is None else "보류"}',
            f'- 실행환경 재빌드: {runtime}',
            f'- 소스 대응·라이선스·재배포: {rights}',
            f'- 핵심 공개 권고 검토 완료: {total["reviewed"]}/{total.total()} (Boot 별도)', '',
            '| 제품 | pending | reviewing | needs-confirmation | deferred | reviewed |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for product, group in counts.items():
        rows.append(f'| {product} | {group["pending"]} | {group["reviewing"]} | '
                    f'{group["needs-confirmation"]} | {group["deferred"]} | {group["reviewed"]} |')
    if rebuild is not None and rebuild[1]:
        rows.extend(['', '### 원본 JAR 배포 차단 내역', '',
                     '| 실행환경 좌표 | 차단 사유 |', '| --- | --- |'])
        rows.extend(f'| `{gav}` | {reason} |' for gav, reason in rebuild[1].items())
    if phases:
        rows.extend(['', '### Beta-2 스타터 · 공개판 전환', '',
                     f'대상: {", ".join(starter_run.SOURCES)}. 무수정 컴파일은 시험을 실행하지 않는다. '
                     '이행 사본의 결과로 다른 단계의 미통과를 지우지 않는다.', '',
                     '| 단계 | 모듈 통과 | 미통과 모듈 | XML 기록 | 실패 / 오류 / 건너뜀 |',
                     '| --- | ---: | --- | ---: | ---: |'])
        size = len(starter_run.SOURCES)
        for trial in phases:
            c = trial.counts
            tests = '— | —' if c is None else f'{c["tests"]} | {c["failures"]} / {c["errors"]} / {c["skipped"]}'
            rows.append(f'| {trial.label} | {size - len(trial.failed)}/{size} | '
                        f'{", ".join(trial.failed) or "없음"} | {tests} |')
    if portal is not None:
        rows.extend(['', '### Beta-2 포털 · 업무 시험', '',
                     '| 단계 | XML 기록 | 실패 / 오류 / 건너뜀 | WAR SHA-256 |',
                     '| --- | ---: | ---: | --- |'])
        for row in portal['runs']:
            c = row['counts']
            rows.append(f'| Boot {row["boot"]} {PORTAL_LABELS[row["phase"]]} | {c["tests"]} | '
                        f'{c["failures"]} / {c["errors"]} / {c["skipped"]} | `{row["war_sha256"]}` |')
        if persistence is not None:
            engines = persistence['engines']
            names = ', '.join(DB_LABELS[row['engine']] for row in engines)
            rows.extend(['', f'같은 두 WAR의 영속 DB 전환·복원 통과: {len(engines)}/{len(DB_LABELS)} ({names}).'])
        if freeze is not None:
            rows.extend(freeze_rows(freeze))
    if holds:
        rows.extend(['', '### 후보 진입 보류 사유와 재검토 조건', ''])
        for hold in holds:
            kind = '별도 확인' if hold in MANUAL_HOLDS else '근거 대조'
            rows.append(f'- **{kind}** · {hold}')
    rows.append('')
    return rows


@dataclass
class Assessment:
    lines: list[dict]
    approved: int
    total_reviews: int
    locked_files: int
    snapshot: str
    junit_ok: bool
    parity_ok: bool
    verification: str
    parity: str
    transitions: tuple[Transition, ...] = ()
    starters: dict | None = None
    portal: dict | None = None
    persistence: dict | None = None
    freeze: dict | None = None
    live: dict | None = None

    @property
    def verified(self):
        return (len(self.lines) == len(catalog.LINES)
                and {row['line'] for row in self.lines if row['bound'] is True} == catalog.LINES.keys())

    @property
    def complete(self):
        return self.verified and all(not row['holds'] for row in self.lines)


def assess(source, *, repository=None, reviews_file=None, rebuild=None, transition=None, starters=None, portal=None,
           persistence=None, freeze_run=None, live_run=None):
    """계열별 검토 수치와 보류 근거를 한 번만 계산해 문서와 화면에서 공유한다."""
    root = catalog.ROOT
    if not source.is_dir():
        raise ValueError('한 실행의 검증 결과 디렉터리가 필요합니다.')
    lock, pins, tables = provenance.checked_tables(root)
    if lock['snapshot_sha256'] != review_packet.SNAPSHOT:
        raise ValueError('잠금 기준이 변경됐습니다. 후보 검토 범위를 다시 확인하세요.')
    _, current, previous = catalog.load(root)
    notes = reviews.load_reviews(current, root)
    decisions = reviews.load_decisions(notes, root)
    approved = reviews.check_history(current, notes, decisions, root)
    reviews.check_boot(current, previous, root)
    runtime = rebuilds(rebuild, lock, root)
    transitions = transition_trials(transition)
    starter_data = starter_run.verify(starters) if starters is not None else None
    portal_data = portal_evidence(portal, starters, lock['releases'][phase2.CURRENT['5.1.0-Beta-2']]['commit'])
    persistence_data = portal_proof(persistence, portal, portal_data, '--persistence', persistent_run.verify)
    freeze_data = portal_proof(freeze_run, portal, portal_data, '--freeze-run', freeze.verify)
    live_data = portal_proof(live_run, portal, portal_data, '--live-run', live.verify)
    permissions = permission_counts(pins, repository, reviews_file)
    # 저장된 summary.md나 다른 실행의 통과 표시를 신뢰하지 않는다.
    verification, verified = verification_summary.report(source)
    runs = classpath_parity.plan()
    parity, matched, inventories = classpath_parity.report(source, runs)
    bindings = {}
    if verified and matched:
        for run in runs:
            if run.scope == 'baseline':
                bom = sbom_diff.load(source / 'sbom' / f'verification-resolved-{run.line}.cdx.json')
                bindings[run.line] = classpath_parity.baseline_matches(inventories[run.directory], run.line, bom)
    results = []
    for line in catalog.LINES:
        tag = phase2.CURRENT[line]
        results.append(line_review(line, lock, pins, tables['.jar'], tables['-sources.jar'],
                                   review_counts(current, decisions, line), bindings.get(line),
                                   permissions.get(tag), runtime.get(tag), transitions, starter_data, portal_data,
                                   persistence_data, freeze_data, live_data))
    return Assessment(results, approved, len(notes), len(lock['files']), lock['snapshot_sha256'],
                      verified, matched, verification, parity, transitions, starter_data, portal_data,
                      persistence_data, freeze_data, live_data)


def render(data):
    lines = ['# 내부 릴리스 후보 검토 · 비공식 · 배포 금지', '',
             f'**Phase 16 · egov.3 후보 진입: {"내부 근거 충족" if data.complete else "보류(HOLD)"}**', '',
             '검토서 작성은 승인 기록이 아니다. 후보 채택·외부 전달·배포는 각각 별도 결정이며 이 검사로 허가하지 않는다.', '',
             f'원장 {data.locked_files}개 잠금 대조 · 스냅샷 `{data.snapshot}`', '',
             f'핵심 공개 권고 독립 승인: {data.approved}/{data.total_reviews} (CVE·계열별, 패치 승인 아님)', '',
             '## 지정 실행의 공통 필수 조건', '',
             f'- JUnit·검증 SBOM·빌드 영수증: {"통과" if data.junit_ok else "미통과 — 아래 실패 조합과 영수증 확인"}',
             f'- Maven·Gradle 시험 JAR: {"일치" if data.parity_ok else "미통과 — 아래 누락·버전·해시 차이 확인"}', '',
             '세부 결과는 아래 계열별 표를 따른다. 두 검사 모두 필요하며 성공해도 보안 조치나 배포를 승인하지 않는다. '
             '교차 OS 보관본, 권리 검토와 실행환경 재빌드 대조는 지정 실행과 별도다.', '']
    lines.extend(['## 공개 전환 · 기존 소비자 재컴파일', '',
                  '기존 계열 유지와 별도인 공개판 대조다. API 변경 후 성공으로 버전만 바꾼 결과를 대체하지 않는다.', ''])
    for trial in data.transitions:
        lines.append(f'- Boot {trial.boot} · 원본 컴파일 {"통과" if trial.unchanged else "미통과"} · '
                     f'API 변경 후 시험 {"통과" if trial.adapted else "미통과"} (XML {trial.tests}건)')
    if not data.transitions:
        lines.append('- 미대조')
    lines.append('')
    for result in data.lines:
        beta = result['line'] == '5.1.0-Beta-2'
        lines.extend(render_line(**result, portal=data.portal if beta else None,
                                 persistence=data.persistence if beta else None, freeze=data.freeze if beta else None))
        if beta and data.live is not None:
            lines.extend(live_rows(data.live))
    lines.extend(candidate_digest.markdown(data))
    lines.extend(blocker_priority.markdown(data, MANUAL_HOLDS))
    lines.extend(['## 지정 실행 재집계', '', data.verification.removeprefix('# '), data.parity])
    return '\n'.join(lines)


def evaluate(source, *, repository=None, reviews_file=None, rebuild=None, transition=None, starters=None, portal=None,
             persistence=None, freeze_run=None, live_run=None):
    """검토서, 내부 근거 충족 여부, 지정 실행의 통합 검증·의존성·SBOM 대조 통과 여부를 반환한다."""
    data = assess(source, repository=repository, reviews_file=reviews_file, rebuild=rebuild, transition=transition,
                  starters=starters, portal=portal, persistence=persistence, freeze_run=freeze_run, live_run=live_run)
    return render(data), data.complete, data.verified


def report(source, *, repository=None, reviews_file=None, rebuild=None, transition=None, starters=None, portal=None,
           persistence=None, freeze_run=None, live_run=None):
    return evaluate(source, repository=repository, reviews_file=reviews_file, rebuild=rebuild, transition=transition,
                    starters=starters, portal=portal, persistence=persistence, freeze_run=freeze_run,
                    live_run=live_run)[:2]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--input', type=Path, required=True, help='한 실행의 검증 결과 디렉터리')
    parser.add_argument('--repository', type=Path, help='소스 대응·권리 대조용 Maven 캐시')
    parser.add_argument('--reviews', type=Path, help='권리 담당자의 비공개 최신 검토 CSV')
    parser.add_argument('--rebuild', type=Path, help='tools.rebuild_report로 생성한 두 계열의 재빌드 JSON')
    parser.add_argument('--transition', type=Path, help='verification.transition.recompile 한 실행의 결과 디렉터리')
    parser.add_argument('--starters', type=Path, help='Beta-2 네 스타터를 모두 대조한 run-* 디렉터리')
    parser.add_argument('--portal', type=Path, help='Beta-2 포털 기준·이행 후 WAR와 업무 시험 한 실행의 run-* 디렉터리')
    parser.add_argument('--persistence', type=Path, help='같은 --portal의 영속 DB 전환·복원 실행 디렉터리')
    parser.add_argument('--freeze-run', type=Path, help='같은 --portal의 쓰기 중지 후 복귀 실행 디렉터리')
    parser.add_argument('--live-run', type=Path, help='같은 두 WAR의 공유 DB·장애 복귀 실행 디렉터리')
    parser.add_argument('--output', type=Path, required=True, help='입력 밖의 저장소 build/ 아래 .md')
    parser.add_argument('--strict', action='store_true', help='검토 미완료 시 보고서를 남기고 1로 종료')
    args = parser.parse_args(argv)
    try:
        target = review_packet.local_file(catalog.ROOT, args.output, '.md')
        inputs = (args.input, args.repository, args.reviews, args.rebuild, args.transition, args.persistence,
                  args.freeze_run, args.live_run)
        if args.transition:
            inputs += (args.transition.parent / 'public/repository',)
        if args.starters:
            inputs += (args.starters, starter_run.BASE / 'public/repository')
        if args.portal:
            inputs += (args.portal, starter_run.BASE, *(portal_run.BASE / phase / 'repository' for phase in PORTAL_LABELS))
        if any(target.is_relative_to(p.resolve()) for p in inputs if p is not None):
            raise ValueError('검증 입력 밖에 검토서를 저장하세요.')
        data = assess(args.input, repository=args.repository, reviews_file=args.reviews, rebuild=args.rebuild,
                      transition=args.transition, starters=args.starters, portal=args.portal, persistence=args.persistence,
                      freeze_run=args.freeze_run, live_run=args.live_run)
        review_packet.save(target, render(data).encode('utf-8'))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, csv.Error, ET.ParseError, BadZipFile) as exc:
        parser.exit(2, f'후보 검토서 생성 실패: {exc}\n')
    for row in data.lines:
        print(f'{row["line"]} · {reproduction_status(row["rebuild"])}')
    print(f'내부 검토 {"근거 충족" if data.complete else "보류"} · 배포 승인 아님')
    return int(args.strict and not data.complete)


if __name__ == '__main__':
    raise SystemExit(main())
