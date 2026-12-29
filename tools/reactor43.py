"""4.3.2 원본과 validation 제외 대조군의 Maven 3.9 배치 로그를 구분해 검사한다."""

import argparse
import json
import re
from pathlib import Path

from . import phase2
from .validation_inputs import CONSUMER, MVC, NAME as VALIDATION

ROOT = 'org.egovframe.rte.root'
BUILD = re.compile(r'^\[INFO] Building (\S+) (\S+) +\[(\d+)/(\d+)]$', re.M)
ROW = re.compile(r'\[INFO] (\S+)(?: (\S+))? +\.+ (SUCCESS|FAILURE|SKIPPED)(?: +\[.+])?')
FAILURE = re.compile(
    r'\[ERROR] Failed to execute goal org.apache.maven.plugins:maven-compiler-plugin:[^:]+:compile '
    rf'\(default-compile\) on project {re.escape(MVC)}: Compilation failure:.*\n'
    rf'\[ERROR] (?P<file>.*{re.escape(CONSUMER.as_posix())}):\[21,44] '
    r'package org\.springmodules\.validation\.commons does not exist\n'
    r'\[ERROR] (?P=file):\[43,37] cannot find symbol\n'
    r'\[ERROR] +symbol: class FieldChecks\n\[ERROR] -> \[Help 1]')


def projects(pom):
    tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
    root = phase2.checked_xml(pom, tags[phase2.CURRENT['4.3.2']])
    # 이 태그에서는 각 디렉터리명이 artifactId이고 Parent 아래 두 모듈은 POM이다.
    modules = {ROOT: 'pom'}
    for node in root.findall('modules/module', phase2.NS):
        path = Path(node.text.strip())
        modules[path.name] = 'pom' if path.parent.name == 'Parent' else 'jar'
    return modules


def project_version(name):
    return '0.9' if name == VALIDATION else '4.3.2'


def summary_rows(summary, expected, control):
    rows = {}
    for line in summary.splitlines():
        if line.strip() == '[INFO]':
            continue
        if line.startswith('[INFO] ---'):
            break
        if not (match := ROW.fullmatch(line)):
            raise ValueError('Reactor Summary 행 형식 오류')
        name, version, status = match.groups()
        if name in rows:
            raise ValueError(f'{name}: 중복 요약')
        if version != (None if control else project_version(name)):
            raise ValueError(f'{name}: 요약 버전 불일치')
        rows[name] = status
    if expected != rows.keys():
        raise ValueError(f'요약 누락 {sorted(expected - rows.keys())}, 추가 {sorted(rows.keys() - expected)}')
    if next(iter(rows)) != ROOT:
        raise ValueError('루트에서 시작하지 않은 빌드')

    return rows


def verify(text, modules, *, control=False, recovered=False):
    if control and recovered:
        raise ValueError('validation 제외와 클래스 보충은 별도 실행입니다.')
    original = not control and not recovered
    expected = modules.keys() - ({VALIDATION} if control else set())
    title = '[INFO] Reactor Summary' + (f' for {ROOT} 4.3.2:' if control else ':')
    if text.count('[INFO] Reactor Summary') != 1 or title + '\n' not in text:
        raise ValueError(f'단일 요약 필요: {title}')
    body, summary = text.split(title + '\n')
    rows = summary_rows(summary, expected, control)
    order = list(rows)
    plan = re.findall(r'^\[INFO] (\S+) +\[(pom|jar)]$', body, re.M)
    builds = list(BUILD.finditer(body))
    if plan != [(name, modules[name]) for name in order] or [m[1] for m in builds] != order:
        raise ValueError('빌드 계획·실행과 요약 순서 불일치')
    if re.search(r'^\[INFO] --- (install|deploy):', body, re.M):
        raise ValueError('package 이후 단계 실행')
    for i, match in enumerate(builds, 1):
        name, version, index, total = match.groups()
        if (version, index, total) != (project_version(name), str(i), str(len(rows))):
            raise ValueError(f'{name}: 빌드 버전 또는 순번 불일치')
        block = body[match.end():builds[i].start() if i < len(builds) else len(body)]
        if f':clean (default-clean) @ {name} ---' not in block:
            raise ValueError(f'{name}: clean 누락')
        if original and name == MVC:
            if rows[name] != 'FAILURE' or f':compile (default-compile) @ {MVC} ---' not in block:
                raise ValueError(f'{MVC}: 컴파일 실패 필요')
            continue
        if rows[name] != 'SUCCESS':
            raise ValueError(f'{name}: {rows[name]}')
        if modules[name] == 'jar' and not all(marker in block for marker in (
                '[INFO] Not compiling test sources\n', '[INFO] Tests are skipped.\n',
                f':jar (default-jar) @ {name} ---')):
            raise ValueError(f'{name}: 시험 생략 또는 JAR 패키징 기록 누락')

    result = 'FAILURE' if original else 'SUCCESS'
    if re.findall(r'^\[INFO] BUILD (\w+)$', text, re.M) != [result] or f'[INFO] BUILD {result}\n' not in summary:
        raise ValueError(f'전체 BUILD {result} 불일치')
    if not control and order.index(VALIDATION) >= order.index(MVC):
        raise ValueError('validation 선행 기록 누락')
    if original:
        if order[-1] == MVC:
            raise ValueError('MVC 실패 후 계속 빌드 기록 누락')
        if summary.count('[ERROR] Failed to execute goal') != 1 or not FAILURE.search(summary):
            raise ValueError('MVC RteFieldChecks.java:21,43의 FieldChecks 컴파일 오류 불일치')
    elif '[ERROR]' in text:
        raise ValueError('대조군 오류 기록')
    return {'build': result, 'success': sum(s == 'SUCCESS' for s in rows.values()), 'projects': rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--pom', type=Path, required=True, help='v4.3.2-Final 루트 pom.xml')
    parser.add_argument('--source', type=Path, required=True, help='원본 전체 로그')
    parser.add_argument('--control', type=Path, help='validation 제외 대조군 로그')
    args = parser.parse_args(argv)
    try:
        modules = projects(args.pom)
        report = {'source': verify(args.source.read_text(encoding='utf-8'), modules)}
        if args.control:
            report['control'] = verify(args.control.read_text(encoding='utf-8'), modules, control=True)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'4.3.2 빌드 로그 불일치: {exc}\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
