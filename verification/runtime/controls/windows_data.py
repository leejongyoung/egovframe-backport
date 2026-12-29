"""4.3.2 실행 폴더에서 Data Access의 시험 순서·파일과 두 후속 모듈만 대조한다."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

from tools import runtime43_tests
from verification.runtime.native.run import read_log


DATA = 'org.egovframe.rte.psl.dataaccess'
PROJECTS = DATA, 'org.egovframe.rte.psl.data.jpa', 'org.egovframe.rte.bat.core'
HANDLERS = DATA + '.ibatis.RowHandlerTest', DATA + '.mybatis.ResultHandlerMapperTest'
# 34c80d0f: Maven이 시험 전에 복사한 입력과 실행 뒤의 파일을 구분한다.
OUTPUT = Path(runtime43_tests.ROW_OUTPUT).name
INPUTS = {
    OUTPUT: '910bb5be015985db11d9ee19b8d8a7377630b567feb3dc23967f3aca2291c9d3',
    'iBATIS-SqlMaps-2_en.pdf': 'ff9a896dc7f75f44961595e6b3b8e47f852848aeb498803bbf7034d6469aea18',
    'index-all.html': '49fa920be7cf9734d071b59defdb857ac83e94b71835170306bace1cf334cd7e',
}


def fixture(path, *, count_lines=False):
    if not path.is_file():
        return {'present': False}
    result = {'present': True, 'bytes': path.stat().st_size}
    with path.open('rb') as stream:
        if count_lines:
            digest = hashlib.sha256()
            lines = 0
            for chunk in iter(lambda: stream.read(65536), b''):
                digest.update(chunk)
                lines += chunk.count(b'\n')
            result['lf'] = lines
        else:
            digest = hashlib.file_digest(stream, 'sha256')
    result['tag_bytes'] = digest.hexdigest() == INPUTS[path.name]
    return result


def diagnose(source, kind, text, exit_code):
    paths, modules = runtime43_tests.inventory(source, kind, after=True)
    build, rows = runtime43_tests.reactor(text, modules, exit_code, require_clean=True)
    projects = {}
    for name in PROJECTS:
        row = runtime43_tests.project(paths[name], modules[name], rows[name], strict=True)
        # 원문 예외·경로·출력 내용은 내보내지 않는다. 예외 형식과 행은 cases.json에서 확인한다.
        suites = modules[name]['suites']
        issues = []
        for issue in row.pop('exceptions'):
            owner, _, method = issue['case'].partition('#')
            case = issue['case'] if method in suites.get(owner, ()) else None
            issues.append({'case': case, 'status': issue['outcome']})
        projects[name] = {**row, 'issues': issues}

    order = [m[1] for m in re.finditer(r'^\[INFO] Running (\S+)$', text, re.M) if m[1] in HANDLERS]
    output = source / runtime43_tests.ROW_OUTPUT
    copies = paths[DATA] / 'target/test-classes/META-INF/testdata'
    inputs = {name: fixture(copies / name) for name in INPUTS}
    final = fixture(output, count_lines=True)
    return {'kind': kind, 'build': build, 'projects': projects, 'handler_order': order,
            'test_classes': inputs, 'source_after': final}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--kind', required=True, choices=('original', 'native'))
    parser.add_argument('--log', required=True, type=Path)
    parser.add_argument('--exit-code', required=True, type=int, choices=(0, 1))
    args = parser.parse_args()
    try:
        result = diagnose(args.source, args.kind, read_log(args.log), args.exit_code)
    except (OSError, ValueError, ET.ParseError) as error:
        print(f'실행 입력·로그·XML 대조 불가: {type(error).__name__}', file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    # 진단 종료 코드는 전체 Maven 실패를 상쇄하지 않는다.
    return int(result['build'] != 'SUCCESS' or
               any(row['classification'] != 'passed' for row in result['projects'].values()) or
               sorted(result['handler_order']) != sorted(HANDLERS) or
               not all(item.get('tag_bytes') for item in result['test_classes'].values()) or
               result['source_after'].get('bytes', 0) <= 1_000_000 or result['source_after']['tag_bytes'])


if __name__ == '__main__':
    sys.exit(main())
