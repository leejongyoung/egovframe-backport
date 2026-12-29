"""호스팅 원본·시험 전용 대조군·별도 진단의 OS·계열별 Maven 결과와 시험 범위를 대조한다."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
from zipfile import BadZipFile

from verification.runtime.native import cases, run
from . import phase2, provenance, reactor43, reactor51


REPOSITORY = 'leejongyoung/egovframe-backport'
RUNS = {
    'original': dict(id='52468091367', attempt='1', sha='7b41f0c5ccadb4356bd694e6c215be93cbef88a7'),
    'control': dict(id='52474598740', attempt='1', sha='5c039e6f5f0d9a9e0f9d8dd20c14854052443c33'),
}
DIAGNOSTIC = dict(id='52477356831', attempt='1', sha='b15792aaca3c8da279a65e5e06dbb3803711e7f1')
SYSTEMS = {'linux': 'Linux', 'macos': 'macOS', 'windows': 'Windows'}
VARIANTS = {'original': '원본', 'control': '대조군', 'diagnostic': '별도 진단'}
SOURCES = {
    'line43': dict(tag=phase2.CURRENT['4.3.2'], files=1416, tree='f4528e474eed4f6e5bfb59fb193a992fd4d49252',
                   archive_sha256='5eed2fd9a6c44029bedead50ab143f3cf7e0c1b22313ae30c24192ffb7ac9e98'),
    'line51': dict(tag=phase2.CURRENT['5.1.0-Beta-2'], files=1655, tree='e243504ce9e6cde056ee5866a3275cf84ab685c1',
                   archive_sha256='e69d37df6323695b80e81b46003abf12534ed0fa0a6ad623b883796eaffb8701'),
}
# 루트 POM 기준 프로젝트명이다. Beta-2의 배포 artifactId와 다르다.
# 4.3.2의 result.json은 POM 선언 순서이므로 JSON 키 순서로 선후를 추정하지 않는다.
_COMMON_TAIL = (
    'fdl.crypto', 'fdl.string', 'fdl.filehandling', 'fdl.excel', 'fdl.reactive', 'fdl.security', 'fdl.xml',
    'itl.integration', 'itl.webservice', 'psl.data.jpa', 'psl.data.mongodb', 'psl.reactive.cassandra',
    'psl.reactive.mongodb', 'psl.reactive.r2dbc', 'psl.reactive.redis', 'ptl.mvc', 'ptl.reactive',
)
REACTOR_ORDER = {
    'line43': (
        reactor43.ROOT, 'org.egovframe.rte.fdl.logging', 'org.egovframe.rte.fdl.cmmn',
        'org.egovframe.rte.psl.dataaccess', 'org.egovframe.rte.fdl.idgnr', reactor43.VALIDATION,
        *('org.egovframe.rte.' + name for name in ('bat.core', 'fdl.property', 'fdl.access', *_COMMON_TAIL)),
        'org.egovframe.access.spring.boot.starter', 'org.egovframe.crypto.spring.boot.starter',
        'org.egovframe.security.spring.boot.starter', 'org.egovframe.boot.starter.parent',
        'org.egovframe.web.config.parent',
    ),
    'line51': (
        reactor43.ROOT, *('org.egovframe.rte.' + name for name in (
            'ai.core', 'ai.langchain4j', 'ai.springai', 'fdl.logging', 'fdl.cmmn', 'fdl.idgnr',
            'psl.dataaccess', 'bat.core', 'fdl.access', 'fdl.property', *_COMMON_TAIL)),
        'org.egovframe.boot.starter.access', 'org.egovframe.boot.starter.crypto',
        'org.egovframe.boot.starter.logging', 'org.egovframe.boot.starter.security',
        'egovframe-boot-starter-parent', 'egovframe-web-config-parent',
    ),
}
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
PROJECTS = {line: set(order) for line, order in REACTOR_ORDER.items()}
STATES = ('SUCCESS', 'FAILURE', 'SKIPPED')


def sources():
    rows = phase2.rows(phase2.ROOT / 'artifacts/releases.csv', ('tag', 'commit', 'sha256'))
    releases = {row['tag']: row for row in rows}
    return {line: dict(pin, commit=releases[pin['tag']]['commit'], root_pom_sha256=releases[pin['tag']]['sha256'])
            for line, pin in SOURCES.items()}


def patches(line, *, diagnostic=None):
    directory = phase2.ROOT / 'verification/runtime/controls'
    names = run.PATCHES[line]
    if diagnostic is not None:
        platform = {'macos': 'darwin', 'windows': 'win32'}[diagnostic]
        names += run.DIAGNOSTICS[line, platform]
    files = (directory / f'{name}.patch' for name in names)
    return {path.name: sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() for path in files}


def read_bytes(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'{path.name}: 일반 파일 필요')
    return path.read_bytes()


def parse_object(raw, name):
    data = json.loads(raw, object_pairs_hook=provenance.unique_object)
    if not isinstance(data, dict):
        raise ValueError(f'{name}: JSON 객체 필요')
    return data


def read_object(path):
    return parse_object(read_bytes(path), path.name)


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
    if result.get('status') in ('runner-failure', 'cancelled'):
        raise ValueError(f"{result['status']} ({result.get('stage')}): Maven 결과로 비교할 수 없습니다.")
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


def read_reports(read, variant, expected, extracted):
    if extracted is not None:
        work = extracted / 'work'
        if (extracted.is_symlink() or work.is_symlink() or
                {p.name for p in extracted.iterdir()} != {'revision.json', 'work'}):
            raise ValueError('산출물 구조 불일치')
    revision = read('revision.json')
    if revision != expected or type(revision['files']) is not int:
        raise ValueError('revision.json: 원본·러너·실행 정보 불일치')
    summary = summarize(read('work/result.json'), expected['LINE'])
    if extracted is not None:
        files = {'result.json'} if variant == 'original' else {'result.json', 'cases.json'}
        if {p.name for p in work.iterdir()} != files:
            raise ValueError('시험 산출물 목록 불일치')
    return summary, None if variant == 'original' else read('work/cases.json')


def artifact(root, variant, system, line, source, expected):
    pin = RUNS[variant]
    directory = root / f"{variant}-{system}-{line}-{pin['attempt']}"
    revision = dict(source, LINE=line, RUNNER_OS=SYSTEMS[system], RUNNER_ARCH='X64',
                    GITHUB_REPOSITORY=REPOSITORY, GITHUB_SHA=pin['sha'], GITHUB_RUN_ID=pin['id'],
                    GITHUB_RUN_ATTEMPT=pin['attempt'])
    summary, evidence = read_reports(lambda name: read_object(directory / name), variant, revision, directory)
    if evidence is not None:
        check_cases(evidence, summary['projects'], system, line, expected)
    return summary


def check_inventory(root, record, ids):
    jobs = record['jobs']
    if (root.is_symlink() or {p.name for p in root.iterdir() if p.is_dir()} != jobs.keys() or
            {p.name for p in root.iterdir() if p.suffix.lower() == '.zip'} != {f'{name}.zip' for name in jobs}):
        raise ValueError('원장과 ZIP·추출 폴더 목록 불일치')
    # ZIP 안에는 GitHub 산출물 ID가 없어 내려받을 당시의 목록을 함께 대조한다.
    saved = read_object(root / 'artifacts.json')
    entries = saved['artifacts']
    if (not isinstance(entries, list) or saved['total_count'] != len(jobs) or len(entries) != len(jobs)
            or {entry['name'] for entry in entries} != jobs.keys()):
        raise ValueError('artifacts.json: 산출물 목록 불일치')
    for entry in entries:
        name = entry['name']
        job = jobs[name]
        workflow = entry['workflow_run']
        if (entry['id'] != int(job['id']) or job['id'] in ids or
                entry['digest'] != 'sha256:' + job['zip_sha256'] or
                entry['size_in_bytes'] != (root / f'{name}.zip').stat().st_size or
                workflow['id'] != int(record['run']) or workflow['head_sha'] != record['commit']):
            raise ValueError(f'{name}: artifacts.json과 원장·ZIP 불일치')
        ids.add(job['id'])


def coverage(projects):
    """XML이 없는 프로젝트와 성공했지만 XML에 건너뜀이 남은 프로젝트를 구별한다."""
    gaps = {'without_xml': {}, 'partial': {}, 'all-skipped': {}}
    for name, row in projects.items():
        kind = row['classification']
        if not row['xml']:
            gaps['without_xml'][name] = kind
        elif kind in ('partial', 'all-skipped'):
            gaps[kind][name] = {key: row[key] for key in ('passed', 'tests', 'skipped')}
    return gaps


def first_divergence(line, before, after):
    """기준 리액터 순서의 첫 차이. 사례 ID나 실제 실패 시각을 뜻하지 않는다."""
    for index, name in enumerate(REACTOR_ORDER[line], 1):
        left, right = before['projects'][name], after['projects'][name]
        if left != right:
            return dict(position=index, project=name,
                        fields={key: [left[key], right[key]] for key in ('reactor', 'classification', *run.COUNTS)
                                if left[key] != right[key]})
    return None


def hosted_conclusions(root, variant, record):
    """복원본에는 없을 수 있는 Actions 기록을 Maven 결과와 분리한다."""
    diagnostic = variant == 'diagnostic'
    path = root / ('execution.json' if diagnostic else 'actions.json')
    if not path.exists() and not path.is_symlink():
        return {}
    data = read_object(path)
    number = record['run']
    if diagnostic:
        if data['url'] != f'https://github.com/{REPOSITORY}/actions/runs/{number}' or data['headSha'] != record['commit']:
            raise ValueError('execution.json: 진단 실행·커밋 불일치')
        rows = data['jobs']
    else:
        payload = data['jobs'][number]
        rows = payload['jobs']
        if (len(rows) != payload['total_count'] or
                any(row['run_id'] != int(number) or row['run_attempt'] != int(record['attempt'])
                    or row['head_sha'] != record['commit'] for row in rows)):
            raise ValueError('actions.json: 실행·시도·커밋 불일치')
    names = {f"{variant.title()} / {job['os']} / {job['line']}": key for key, job in record['jobs'].items()}
    if len(rows) != len(names) or {row['name'] for row in rows} != names.keys():
        raise ValueError(f'{path.name}: 작업 목록 불일치')
    conclusions = {}
    for row in rows:
        if row['status'] != 'completed' or row['conclusion'] not in ('success', 'failure', 'cancelled', 'skipped'):
            raise ValueError(f'{path.name}: 작업 종료 상태 불일치')
        conclusions[names[row['name']]] = row['conclusion']
    return conclusions


def verify_archives(roots, pins, digests):
    from . import receipt_archive

    archives, results, ids = {}, {}, set()
    for variant, pin in {**RUNS, 'diagnostic': DIAGNOSTIC}.items():
        root = roots[variant]
        record = receipt_archive.approved(pin['id'], pin['attempt'], pins)
        if record['variant'] != variant or record['commit'] != pin['sha']:
            raise ValueError(f'{variant}: 원장 실행 구분·커밋 불일치')
        check_inventory(root, record, ids)
        conclusions = hosted_conclusions(root, variant, record)
        for name, job in record['jobs'].items():
            system, line = job['os'], job['line']
            summary, evidence = receipt_archive.read_job(root / f'{name}.zip', record, job, pins[line],
                                                         extracted=root / name)
            expected = digests[line]
            if variant == 'diagnostic':
                expected = patches(line, diagnostic=system)
                probes = evidence.pop('diagnostic')
                failed = {row['name'] for row in evidence['issues'] if row['status'] in ('failure', 'error')}
                if (not isinstance(probes, dict) or not probes.keys() <= failed or
                        any(not isinstance(tags, list) or not all(isinstance(t, str) for t in tags)
                            for tags in probes.values())):
                    raise ValueError(f'{name}: 진단 분류와 미통과 사례 불일치')
            if evidence is not None:
                check_cases(evidence, summary['projects'], system, line, expected)
            projects = summary['projects']
            order = REACTOR_ORDER[line]
            failures = [key for key in order if projects[key]['reactor'] == 'FAILURE']
            unexecuted = [key for key in order if projects[key]['reactor'] == 'SKIPPED']
            job.update(origin='retained', status=summary['status'], reactor=summary['reactor'],
                       hosted_conclusion=conclusions.get(name), coverage=coverage(projects),
                       first_failure=failures[0] if failures else None,
                       failure_reasons={key: projects[key]['classification'] for key in failures},
                       unexecuted=unexecuted,
                       xml_skips={key: row['skipped'] for key, row in projects.items() if row['skipped']},
                       failed_projects=sorted(failures), skipped_projects=sorted(unexecuted))
            results[variant, system, line] = (name, summary)
        archives[variant] = {key: record[key] for key in ('run', 'attempt', 'commit', 'jobs')}
    return archives, results


def compare(original: Path, control: Path, *, diagnostic: Path | None = None) -> dict:
    roots = {'original': original, 'control': control}
    pins = sources()
    digests = {line: patches(line) for line in pins}
    if diagnostic is not None:
        archives, verified = verify_archives(dict(roots, diagnostic=diagnostic), pins, digests)
    else:
        for variant, root in roots.items():
            expected = {f"{variant}-{system}-{line}-{RUNS[variant]['attempt']}" for system in SYSTEMS for line in pins}
            # gh 다운로드 폴더 옆에 보관한 ZIP·실행 메타데이터는 비교 대상이 아니다.
            if {p.name for p in root.iterdir() if p.is_dir()} != expected:
                raise ValueError(f'{variant}: 3 OS × 2 계열의 산출물 폴더 필요')
    pairs, matrix = [], []
    for system in SYSTEMS:
        for line, source in pins.items():
            pair = dict(os=system, line=line)
            if diagnostic is not None:
                # 진단 행렬 밖의 세 칸은 0건 실행이나 대조군 재사용이 아니다.
                jobs = {variant: verified[variant, system, line][0] if (variant, system, line) in verified else None
                        for variant in archives}
                cell = dict(os=system, line=line, jobs=jobs)
                if jobs['diagnostic'] is not None:
                    cell['diagnostic_vs_control'] = first_divergence(
                        line, verified['control', system, line][1], verified['diagnostic', system, line][1])
                matrix.append(cell)
            for variant, root in roots.items():
                try:
                    pair[variant] = (verified[variant, system, line][1] if diagnostic is not None else
                                     artifact(root, variant, system, line, source, digests[line]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise ValueError(f'{variant}-{system}-{line}: {exc}') from exc
            before, after = pair['original'], pair['control']
            pair['first_divergence'] = first_divergence(line, before, after)
            pair['delta'] = {group: {key: after[group][key] - n for key, n in before[group].items()}
                             for group in ('reactor', 'totals')}
            pair['changes'] = {name: dict(original=row['reactor'], control=after['projects'][name]['reactor'])
                               for name, row in before['projects'].items()
                               if row['reactor'] != after['projects'][name]['reactor']}
            pairs.append(pair)
    report = dict(decision='HOLD', repository=REPOSITORY, runs=RUNS, sources=pins, patches=digests, pairs=pairs)
    if diagnostic is not None:
        report['archives'] = archives
        report['matrix'] = matrix
    return report


def archive_summary(report):
    archives = report['archives']
    count = sum(len(record['jobs']) for record in archives.values())
    print(f'# x64 호스팅 보관본 {count}건 · 신규 실행 없음 · {report["decision"]}\n')
    for variant, label in VARIANTS.items():
        record = archives[variant]
        jobs = record['jobs']
        passed = sum(job['maven_exit'] == 0 for job in jobs.values())
        print(f"- {label} {record['run']} 시도 {record['attempt']} · ZIP·추출본 {len(jobs)}개 일치"
              f" · Maven 성공 {passed}/{len(jobs)}")
    print('\n| OS · 계열 | 구분 | Maven | 프로젝트 성공/실패/생략 | XML 있는 프로젝트/전체 | '
          '사례 통과/전체 | 실패/오류/건너뜀 | 성공 중 일부·전부 건너뜀 (통과/전체) |')
    print('| --- | --- | --- | --- | --- | --- | --- | --- |')
    for row in report['matrix']:
        title = f"{SYSTEMS[row['os']]} · {report['sources'][row['line']]['tag']}"
        for variant, label in VARIANTS.items():
            name = row['jobs'][variant]
            if name is None:
                print(f'| {title} | {label} | 대상 아님 | — | — | — | — | — |')
                continue
            job = archives[variant]['jobs'][name]
            states, totals, gaps = job['reactor'], job['totals'], job['coverage']
            projects = sum(states.values())
            reported = projects - len(gaps['without_xml'])
            skipped = ', '.join(f"{module} {kind} {counts['passed']}/{counts['tests']}"
                                for kind in ('partial', 'all-skipped')
                                for module, counts in sorted(gaps[kind].items()))
            status = '실패' if job['maven_exit'] else '성공'
            print(f"| {title} | {label} | {status} | {states['SUCCESS']}/{states['FAILURE']}/{states['SKIPPED']} "
                  f"| {reported}/{projects} | {totals['passed']:,}/{totals['tests']:,} "
                  f"| {totals['failures']}/{totals['errors']}/{totals['skipped']} | {skipped or '—'} |")
    print('\n| OS · 계열 | 구분 | Actions | 첫 실패 | 리액터 미실행 | XML 건너뜀(실패 프로젝트 포함) | 직전 구분과 첫 차이 |')
    print('| --- | --- | --- | --- | --- | --- | --- |')
    for row, pair in zip(report['matrix'], report['pairs'], strict=True):
        title = f"{SYSTEMS[row['os']]} · {report['sources'][row['line']]['tag']}"
        for variant, label in VARIANTS.items():
            name = row['jobs'][variant]
            if name is None:
                continue
            job = archives[variant]['jobs'][name]
            gap = ', '.join(job['unexecuted']) or '없음'
            skips = ', '.join(f'{key} {n}' for key, n in sorted(job['xml_skips'].items())) or '없음'
            diff = pair['first_divergence'] if variant == 'control' else row.get('diagnostic_vs_control')
            change = '—' if variant == 'original' else '동일'
            if variant != 'original' and diff:
                fields = ', '.join(f'{key} {a}→{b}' for key, (a, b) in diff['fields'].items())
                change = f"#{diff['position']} {diff['project']} ({fields})"
            print(f"| {title} | {label} | {job['hosted_conclusion'] or '기록 없음'} | "
                  f"{job['first_failure'] or '없음'} | {gap} | {skips} | {change} |")
    print('\n첫 실패·차이는 계열별 기준 리액터 순서다. 실행 시각이나 최초 실패 사례를 뜻하지 않는다.')
    print('\n사례 분모는 각 작업의 XML 기록만 센다. 프로젝트 생략·시험 비활성화·컴파일 실패 등으로 '
          'XML이 없으면 다른 실행에서 채우지 않는다. Maven 성공도 모든 사례 통과를 뜻하지 않는다.')
    print('\n원본에는 사례별 기록이 없어 실행 간 동일 사례 통과 여부는 알 수 없다. '
          '별도 진단은 대조군 − 원본 차이에 포함하지 않는다.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for option in ('original', 'control', 'output'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--diagnostic', type=Path, help='별도 진단 폴더 지정 시 세 실행의 ZIP·추출본·원장을 함께 검증')
    args = parser.parse_args(argv)
    try:
        output = args.output.resolve()
        inputs = (args.original, args.control, args.diagnostic)
        if output.suffix != '.json' or any(output.is_relative_to(p.resolve()) for p in inputs if p is not None):
            raise ValueError('입력 폴더 밖의 JSON 출력 경로 필요')
        report = compare(args.original, args.control, diagnostic=args.diagnostic)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('xb' if args.diagnostic is not None else 'wb') as stream:
            stream.write(provenance.encode(report))
    except (OSError, ValueError, KeyError, TypeError, csv.Error, BadZipFile, RecursionError) as exc:
        parser.error(str(exc))
    if args.diagnostic is not None:
        archive_summary(report)
        print('\n```text')
    for pair in report['pairs']:
        delta = pair['delta']
        changes = ' '.join(f'{key}={n:+d}' for group in delta.values() for key, n in group.items())
        print(f"{pair['os']} {pair['line']} {pair['original']['status']} -> {pair['control']['status']} | {changes}")
    if args.diagnostic is not None:
        print('```\n')
    print('HOLD · 대조군 − 원본. 비교 완료는 시험 통과나 배포 승인이 아닙니다.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
