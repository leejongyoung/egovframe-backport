"""호스팅 원본과 시험 전용 대조군의 OS·계열별 reactor 및 Surefire 결과를 대조한다."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from verification.runtime.native import cases, run
from . import phase2, provenance, reactor43, reactor51


REPOSITORY = 'leejongyoung/egovframe-backport'
RUNS = {
    'original': dict(id='52468091367', attempt='1', sha='7b41f0c5ccadb4356bd694e6c215be93cbef88a7'),
    'control': dict(id='52474598740', attempt='1', sha='5c039e6f5f0d9a9e0f9d8dd20c14854052443c33'),
}
SYSTEMS = {'linux': 'Linux', 'macos': 'macOS', 'windows': 'Windows'}
SOURCES = {
    'line43': dict(tag=phase2.CURRENT['4.3.2'], files=1416, tree='f4528e474eed4f6e5bfb59fb193a992fd4d49252',
                   archive_sha256='5eed2fd9a6c44029bedead50ab143f3cf7e0c1b22313ae30c24192ffb7ac9e98'),
    'line51': dict(tag=phase2.CURRENT['5.1.0-Beta-2'], files=1655, tree='e243504ce9e6cde056ee5866a3275cf84ab685c1',
                   archive_sha256='e69d37df6323695b80e81b46003abf12534ed0fa0a6ad623b883796eaffb8701'),
}
# 루트 POM 기준 프로젝트명이다. Beta-2의 배포 artifactId와 다르다.
COMMON = {'org.egovframe.rte.' + name for name in (
    'bat.core', 'fdl.access', 'fdl.cmmn', 'fdl.crypto', 'fdl.excel', 'fdl.filehandling', 'fdl.idgnr',
    'fdl.logging', 'fdl.property', 'fdl.reactive', 'fdl.security', 'fdl.string', 'fdl.xml', 'itl.integration',
    'itl.webservice', 'psl.data.jpa', 'psl.dataaccess', 'psl.reactive.r2dbc', 'ptl.mvc', 'ptl.reactive',
)} | run.BETA_SKIPS
WITHOUT_XML = {
    'line43': {
        **dict.fromkeys((reactor43.ROOT, 'org.egovframe.boot.starter.parent', 'org.egovframe.web.config.parent'), 'pom'),
        **dict.fromkeys((reactor43.VALIDATION, 'org.egovframe.access.spring.boot.starter',
                         'org.egovframe.crypto.spring.boot.starter', 'org.egovframe.security.spring.boot.starter'),
                        'no-test-source'),
    },
    'line51': {
        **dict.fromkeys((reactor43.ROOT, 'egovframe-boot-starter-parent', 'egovframe-web-config-parent'), 'pom'),
        **dict.fromkeys(run.BETA_EMPTY, 'no-tests'),
        **dict.fromkeys(run.BETA_SKIPS, 'tests-skipped'),
    },
}
PROJECTS = {
    'line43': COMMON | WITHOUT_XML['line43'].keys(),
    'line51': COMMON | WITHOUT_XML['line51'].keys() | {'org.egovframe.boot.starter.logging',
              'org.egovframe.rte.ai.core', 'org.egovframe.rte.ai.langchain4j', 'org.egovframe.rte.ai.springai'},
}
STATES = ('SUCCESS', 'FAILURE', 'SKIPPED')


def sources():
    rows = phase2.rows(phase2.ROOT / 'artifacts/releases.csv', ('tag', 'commit', 'sha256'))
    releases = {row['tag']: row for row in rows}
    return {line: dict(pin, commit=releases[pin['tag']]['commit'], root_pom_sha256=releases[pin['tag']]['sha256'])
            for line, pin in SOURCES.items()}


def patches(line):
    directory = phase2.ROOT / 'verification/runtime/controls'
    files = (directory / f'{name}.patch' for name in run.PATCHES[line])
    return {path.name: sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() for path in files}


def read_object(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'{path.name}: 일반 파일 필요')
    data = json.loads(path.read_bytes(), object_pairs_hook=provenance.unique_object)
    if not isinstance(data, dict):
        raise ValueError(f'{path.name}: JSON 객체 필요')
    return data


def check_counts(name, row):
    if any(type(row[key]) is not int or row[key] < 0 for key in run.COUNTS):
        raise ValueError(f'{name}: 음이 아닌 정수 집계 필요')
    if (row['tests'] != row['passed'] + row['failures'] + row['errors'] + row['skipped'] or
            bool(row['tests']) != bool(row['xml']) or row['xml'] > row['tests']):
        raise ValueError(f'{name}: 시험 수·XML 수 불일치')


def check_project(line, name, row):
    if not isinstance(row, dict) or row.keys() != {'reactor', 'classification', *run.COUNTS}:
        raise ValueError(f'{name}: 프로젝트 필드 불일치')
    check_counts(name, row)
    state, kind = row['reactor'], row['classification']
    empty = WITHOUT_XML[line].get(name)
    if state == 'SKIPPED':
        valid = kind == 'reactor-skipped' and not row['xml'] and name != reactor43.ROOT
    elif empty:
        valid = state == 'SUCCESS' and kind == empty and not row['xml']
    elif line == 'line43' and name == reactor43.MVC:
        valid = state == 'FAILURE' and kind == 'fieldchecks-compile' and not row['xml']
    elif row['tests']:
        failed = bool(row['errors'] or row['failures'])
        valid = (state == ('FAILURE' if failed else 'SUCCESS') and
                 kind == reactor51.classify({'status': state, 'packaging': 'jar'}, row))
    else:
        valid = line == 'line51' and state == 'FAILURE' and kind in ('compile', 'testCompile')
    if not valid:
        raise ValueError(f'{name}: reactor·시험 분류 불일치')


def summarize(result, line):
    if result.get('status') == 'runner-failure':
        raise ValueError(f"runner-failure ({result.get('stage')}): Maven 결과로 비교할 수 없습니다.")
    if (result.keys() != {'line', 'stage', 'status', 'package_exit', 'provider_exit', 'exit_code', 'build',
                         'totals', 'projects', 'diagnostics'} or result['line'] != line or result['stage'] != 'report'):
        raise ValueError('시험 결과 필드·계열·단계 불일치')
    projects, totals = result['projects'], result['totals']
    if not isinstance(projects, dict) or projects.keys() != PROJECTS[line]:
        raise ValueError('전체 reactor 프로젝트 목록 불일치')
    counts, states = Counter(), Counter()
    for name, row in projects.items():
        check_project(line, name, row)
        states[row['reactor']] += 1
        for key in run.COUNTS:
            counts[key] += row[key]
    if not isinstance(totals, dict) or totals.keys() != counts.keys():
        raise ValueError('전체 시험 집계 필드 불일치')
    check_counts('totals', totals)
    if counts != totals or totals['tests'] <= totals['skipped']:
        raise ValueError('프로젝트 합계 불일치 또는 실제 실행 없음')
    failed = bool(states['FAILURE'])
    if (states['SKIPPED'] and not failed or result['build'] != ('FAILURE' if failed else 'SUCCESS') or
            result['status'] != ('maven-failure' if failed else 'success')):
        raise ValueError('Maven 결과와 reactor 상태 불일치')
    for key, code in (('package_exit', int(line == 'line43')), ('provider_exit', 0), ('exit_code', int(failed))):
        if type(result[key]) is not int or result[key] != code:
            raise ValueError(f'{key}: 종료 코드 불일치')
    mvc = projects[reactor43.MVC]['classification']
    if result['diagnostics'] != ([mvc] if mvc == 'fieldchecks-compile' else []):
        raise ValueError('진단 코드 불일치')
    return dict(result, reactor={state: states[state] for state in STATES})


def check_cases(data, projects, system, line, expected):
    if (data.keys() != {'patches', 'issues', 'windows43'} or data['patches'] != expected or
            not isinstance(data['issues'], list) or not isinstance(data['windows43'], list)):
        raise ValueError('대조군 cases.json 필드 또는 수정안 SHA-256 불일치')
    observed = Counter()
    for row in data['issues']:
        observed[row['module'], cases.OUTCOMES[row['status']]] += 1
    required = {(name, key): row[key] for name, row in projects.items()
                for key in cases.OUTCOMES.values() if row[key]}
    if observed != required:
        raise ValueError('프로젝트별 실패·오류·건너뜀과 사례 기록 불일치')
    windows = data['windows43']
    names = cases.WINDOWS_METHODS if line == 'line43' else set()
    if len(windows) != len(names) or {row['name'] for row in windows} != names:
        raise ValueError('Windows 조건부 시험 목록 불일치')
    for row in windows:
        issues = [item for item in data['issues'] if item['classname'] == cases.WINDOWS_CLASS
                  and item['name'] == row['name']]
        if (row['module'] != cases.MODULE.name or row['classname'] != cases.WINDOWS_CLASS or
                (row['status'] == 'passed' and system != 'windows') or
                issues != ([] if row['status'] == 'passed' else [row])):
            raise ValueError('Windows 조건부 시험과 미통과 기록 불일치')


def artifact(root, variant, system, line, source, expected):
    pin = RUNS[variant]
    directory = root / f"{variant}-{system}-{line}-{pin['attempt']}"
    work = directory / 'work'
    if (directory.is_symlink() or work.is_symlink() or
            {p.name for p in directory.iterdir()} != {'revision.json', 'work'}):
        raise ValueError('산출물 구조 불일치')
    revision = read_object(directory / 'revision.json')
    if (revision != dict(source, LINE=line, RUNNER_OS=SYSTEMS[system], RUNNER_ARCH='X64',
                         GITHUB_REPOSITORY=REPOSITORY, GITHUB_SHA=pin['sha'], GITHUB_RUN_ID=pin['id'],
                         GITHUB_RUN_ATTEMPT=pin['attempt']) or type(revision['files']) is not int):
        raise ValueError('revision.json: 원본·러너·실행 정보 불일치')
    summary = summarize(read_object(work / 'result.json'), line)
    files = {'result.json'}
    if variant == 'control':
        files.add('cases.json')
        check_cases(read_object(work / 'cases.json'), summary['projects'], system, line, expected)
    if {p.name for p in work.iterdir()} != files:
        raise ValueError('시험 산출물 목록 불일치')
    return summary


def compare(original: Path, control: Path) -> dict:
    roots = {'original': original, 'control': control}
    for variant, root in roots.items():
        expected = {f"{variant}-{system}-{line}-{RUNS[variant]['attempt']}" for system in SYSTEMS for line in SOURCES}
        # gh 다운로드 폴더 옆에 보관한 ZIP·실행 메타데이터는 비교 대상이 아니다.
        if {p.name for p in root.iterdir() if p.is_dir()} != expected:
            raise ValueError(f'{variant}: 3 OS × 2 계열의 산출물 폴더 필요')
    pins = sources()
    digests = {line: patches(line) for line in pins}
    pairs = []
    for system in SYSTEMS:
        for line, source in pins.items():
            pair = dict(os=system, line=line)
            for variant, root in roots.items():
                try:
                    pair[variant] = artifact(root, variant, system, line, source, digests[line])
                except (KeyError, TypeError, ValueError) as exc:
                    raise ValueError(f'{variant}-{system}-{line}: {exc}') from exc
            before, after = pair['original'], pair['control']
            pair['delta'] = {group: {key: after[group][key] - n for key, n in before[group].items()}
                             for group in ('reactor', 'totals')}
            pair['changes'] = {name: dict(original=row['reactor'], control=after['projects'][name]['reactor'])
                               for name, row in before['projects'].items()
                               if row['reactor'] != after['projects'][name]['reactor']}
            pairs.append(pair)
    return dict(decision='HOLD', repository=REPOSITORY, runs=RUNS, sources=pins, patches=digests, pairs=pairs)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for option in ('original', 'control', 'output'):
        parser.add_argument('--' + option, type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        output = args.output.resolve()
        if output.suffix != '.json' or any(output.is_relative_to(p.resolve()) for p in (args.original, args.control)):
            raise ValueError('두 입력 폴더 밖의 JSON 출력 경로 필요')
        report = compare(args.original, args.control)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(provenance.encode(report))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    for pair in report['pairs']:
        delta = pair['delta']
        changes = ' '.join(f'{key}={n:+d}' for group in delta.values() for key, n in group.items())
        print(f"{pair['os']} {pair['line']} {pair['original']['status']} -> {pair['control']['status']} | {changes}")
    print('HOLD · 대조군 − 원본. 비교 완료는 시험 통과나 배포 승인이 아닙니다.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
