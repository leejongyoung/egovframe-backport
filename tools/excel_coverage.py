"""4.3.2 원본 선별 실행과 전체 파생 실행에서 Excel의 기본 시험 메서드만 대조한다."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from . import phase2, reactor43, review_packet, runtime43_tests, validation_inputs
from .reactor51 import FIELDS
from .recovery43 import COMMIT


EXCEL = 'org.egovframe.rte.fdl.excel'
SELECTED = (reactor43.ROOT, *('org.egovframe.rte.' + name for name in (
    'fdl.logging', 'fdl.cmmn', 'psl.dataaccess', 'fdl.string', 'fdl.filehandling')), EXCEL)
# git archive 34c80d0f: 모듈 기준 상대 경로와 파일별 SHA-256. testdata는 실행 중 바뀐다.
SOURCE = 'c4ea6671f6b66633cd3b8142efd9ddc4b776520fd712c56c4287d1daf22f3342'
WORKBOOKS = 'a6ea01adc5ffd9c46c53189fcc56ecbd52eb94f3db5f8aa8196e8b33c1c2e49e'
OUTCOMES = {'failure': 'failures', 'error': 'errors', 'skipped': 'skipped'}


def tree(module, directory):
    digest = hashlib.sha256()
    for path in sorted((module / directory).rglob('*')):
        if path.is_file():
            with path.open('rb') as stream:
                sha = hashlib.file_digest(stream, 'sha256').hexdigest()
            validation_inputs.update_tree(digest, path.relative_to(module).as_posix(), sha)
    return digest.hexdigest()


def selector(suites):
    return ','.join(sorted(suites))


def environment(suite, module, selection):
    props = {}
    for node in suite.findall('properties/property'):
        key = node.get('name')
        if key in props:
            raise ValueError('XML 환경 속성 중복')
        props[key] = node.get('value', '')
    if props.get('test') != selection or not props.get('java.version', '').startswith('1.8.'):
        raise ValueError('Excel 시험 선택 또는 JDK 8 불일치')
    module = module.resolve()
    if not props.get('basedir') or Path(props['basedir']).resolve() != module:
        raise ValueError('Excel 모듈과 XML 실행 경로 불일치')
    if selection:
        run = module.parents[2]  # 작업 폴더/source43/Foundation/모듈
        for key, folder in (('user.home', 'home'), ('java.io.tmpdir', 'tmp'), ('maven.repo.local', 'repo')):
            if not props.get(key) or Path(props[key]).resolve() != run / folder:
                raise ValueError(f'선별 실행의 전용 경로 불일치: {key}')
    keys = ('java.version', 'os.name', 'os.arch')
    if not all(props.get(key) for key in keys):
        raise ValueError('XML 실행 환경 누락')
    return {key: props[key] for key in keys}


def audit(module, suites, build, selection=None):
    remaining = {f'{owner}#{method}' for owner, methods in suites.items() for method in methods}
    cases, runtime = {}, None
    reports = sorted((module / 'target/surefire-reports').glob('TEST-*.xml'))
    for path in reports:
        suite = ET.parse(path).getroot()
        owner = suite.get('name')
        if suite.tag != 'testsuite' or owner not in suites or path.name != f'TEST-{owner}.xml':
            raise ValueError(f'{path.name}: 기본 대상 밖의 XML 또는 클래스 불일치')
        props = environment(suite, module, selection)
        if runtime is not None and runtime != props:
            raise ValueError('Excel XML 간 실행 환경 불일치')
        runtime = props
        counts = Counter()
        for node in suite.findall('testcase'):
            case = f"{owner}#{node.get('name')}"
            if node.get('classname') != owner or case not in remaining:
                raise ValueError(f'{case}: 메서드·소속 클래스 불일치 또는 중복')
            remaining.remove(case)
            outcomes = [child.tag for child in node if child.tag not in ('system-out', 'system-err')]
            if len(outcomes) > 1 or (outcomes and outcomes[0] not in OUTCOMES):
                raise ValueError(f'{case}: 복수 결과 또는 미확인 결과')
            cases[case] = outcomes[0] if outcomes else 'passed'
            counts['tests'] += 1
            if outcomes:
                counts[OUTCOMES[outcomes[0]]] += 1
        if suite.get('flakes', '0') != '0' or any(suite.get(key) != str(counts[key]) for key in FIELDS):
            raise ValueError(f'{owner}: XML 집계와 메서드 결과 불일치')
    totals = Counter(OUTCOMES.get(status, status) for status in cases.values())
    totals['tests'] = len(cases)
    if reports or 'counts' in build:
        if (build.get('phase') != 'test' or build['reactor'] == 'SKIPPED' or build.get('reason') in
                ('tests-skipped', 'no-tests') or build.get('counts') != tuple(totals[k] for k in FIELDS)):
            raise ValueError('Excel Maven 실행·합계와 XML 불일치')
    complete = bool(cases) and not remaining and totals['passed'] == len(cases) and build['reactor'] == 'SUCCESS'
    return {'reactor': build['reactor'], 'environment': runtime, 'xml': len(reports),
            **{key: totals[key] for key in (*FIELDS, 'passed')}, 'missing': sorted(remaining),
            'cases': dict(sorted(cases.items())), 'excel_complete': complete}


def report(paths, modules, kind, text, exit_code):
    targeted = kind == 'original'
    active = {name: modules[name] for name in SELECTED} if targeted else modules
    # -pl/-am에 들어가는 프로젝트는 모두 4.3.2이므로 요약에 공통 버전만 표시된다.
    result, builds = runtime43_tests.reactor(text, active, exit_code, control=targeted)
    suites = modules[EXCEL]['suites']
    if targeted:
        if tuple(builds) != SELECTED or any('counts' in builds[name] for name in SELECTED[:-1]):
            raise ValueError('선별 빌드 순서 또는 선행 모듈 시험 실행 불일치')
        if any(any((paths[name] / 'target/surefire-reports').glob('TEST-*.xml')) for name in SELECTED[:-1]):
            raise ValueError('선별 범위 밖의 선행 모듈 XML')
        clean = re.findall(r'^\[INFO] --- clean:\S+:clean \(default-clean\) @ (\S+) ---$', text, re.M)
        if clean != [name for name in SELECTED if builds[name]['reactor'] != 'SKIPPED']:
            raise ValueError('선별 빌드 clean 기록 불일치')
    module = paths[EXCEL]
    row = audit(module, suites, builds[EXCEL], selector(suites) if targeted else None)
    return {'revision': COMMIT, 'kind': kind, 'build': result, 'exit_code': exit_code,
            'testdata_sha256': tree(module, 'testdata'), **row}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--source', type=Path, required=True, help='실행 트리 루트')
    parser.add_argument('--kind', choices=('original', 'derived', 'services'), default='original',
                        help='원본 선별 / validation 보충 전체 / 서비스 대조 전체')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--selector', action='store_true', help='새 원본 트리에서 -Dtest 값 출력')
    mode.add_argument('--log', type=Path, help='한 실행의 -B -ntp -fae Maven 로그')
    parser.add_argument('--exit-code', type=int, choices=(0, 1))
    parser.add_argument('--output', type=Path, help='저장소 build/ 아래의 JSON')
    args = parser.parse_args(argv)
    if args.selector and (args.kind != 'original' or args.exit_code is not None or args.output):
        parser.error('--selector는 --source와 함께 원본에서만 사용하세요.')
    if args.log and args.exit_code is None:
        parser.error('--log와 --exit-code를 함께 지정하세요.')
    try:
        paths, modules = runtime43_tests.inventory(args.source, args.kind, after=args.log is not None)
        if tree(paths[EXCEL], 'src') != SOURCE:
            raise ValueError('4.3.2 Excel 소스·시험·리소스 SHA-256 불일치')
        if args.selector:
            if tree(paths[EXCEL], 'testdata') != WORKBOOKS or any((paths[name] / 'target').exists() for name in SELECTED):
                raise ValueError('실행 이력이 없는 새 Git 아카이브가 필요합니다.')
            print(selector(modules[EXCEL]['suites']))
            return
        data = report(paths, modules, args.kind, args.log.read_text(encoding='utf-8'), args.exit_code)
        encoded = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
        if args.output:
            target = review_packet.local_file(phase2.ROOT, args.output, '.json')
            if target.is_relative_to(args.source.resolve()) or target == args.log.resolve():
                raise ValueError('입력과 출력 경로를 분리하세요.')
            review_packet.save(target, encoded.encode())
        else:
            print(encoded, end='')
    except (OSError, ValueError, ET.ParseError) as exc:
        parser.exit(2, f'Excel 시험 근거 오류: {exc}\n')
    if not data['excel_complete']:
        parser.exit(1)


if __name__ == '__main__':
    main()
