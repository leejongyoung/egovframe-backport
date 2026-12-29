"""Beta-2 AI 연동의 원본 메서드·두 Surefire 실행·이전 macOS 집계를 구분한다."""

import argparse
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

from tools import native_compare as native, reactor51


CORE = 'org.egovframe.rte.ai.core'
MODULES = ('org.egovframe.rte.ai.langchain4j', 'org.egovframe.rte.ai.springai')
METHOD = re.compile(r'^\s*@Test\s+@DisplayName\([^\n]+\)\s+void (\w+)\(\)', re.M)


def inventory(git_dir, source, commit):
    paths = [f'AI/{name}' for name in MODULES]
    tree = subprocess.check_output(['git', f'--git-dir={git_dir}', 'ls-tree', '-r', commit, '--', *paths], text=True)
    expected = {line.split('\t')[1]: line.split()[2] for line in tree.splitlines()}
    files = {file.relative_to(source).as_posix(): file for path in paths
             for file in (source / path).rglob('*') if file.is_file() and 'target' not in file.relative_to(source).parts}
    if files.keys() != expected.keys():
        raise ValueError('Beta-2 연동 모듈 파일 목록 불일치')
    result = {name: {} for name in MODULES}
    for path, file in sorted(files.items()):
        data = file.read_bytes()
        if sha1(f'blob {len(data)}\0'.encode() + data).hexdigest() != expected[path]:
            raise ValueError(f'{path}: Beta-2 원본과 불일치')
        if '/src/test/java/' not in path or not path.endswith('.java'):
            continue
        text = data.decode('utf-8')
        names = METHOD.findall(text)
        if len(set(names)) != len(re.findall(r'^\s*@Test\b', text, re.M)):
            raise ValueError(f'{path}: 시험 선언 누락 또는 중복')
        if names:
            classname = path.split('/src/test/java/')[1][:-5].replace('/', '.')
            result[path.split('/')[1]][classname] = sorted(names)
    if not all(result.values()):
        raise ValueError('연동 시험 원본 누락')
    return result


def observed(directory, classes):
    result = {}
    for path in sorted(directory.glob('TEST-*.xml')):
        reactor51.suite_counts(path, [])
        suite = ET.parse(path).getroot()
        classname = suite.attrib['name']
        if classname not in classes:
            raise ValueError(f'{classname}: 원본에 없는 시험 클래스')
        for case in suite.findall('testcase'):
            name = case.attrib['name']
            key = f'{classname}#{name}'
            if case.attrib['classname'] != classname or name not in classes[classname] or key in result:
                raise ValueError(f'{key}: 시험 식별자 불일치 또는 중복')
            if any(node.tag not in ('system-out', 'system-err', 'failure', 'error', 'skipped') for node in case):
                raise ValueError(f'{key}: 지원하지 않는 재시도 또는 결과')
            result[key] = next((node.tag for node in case if node.tag in native.cases.OUTCOMES), 'passed')
    return result


def compare(classes, reference, candidate):
    before, after = (observed(path, classes) for path in (reference, candidate))
    methods = {f'{cls}#{name}' for cls, names in classes.items() for name in names}
    rows = {key: [before.get(key, 'missing'), after.get(key, 'missing')] for key in sorted(methods)}
    return dict(classes=len(classes), methods=rows,
                all_passed=all(pair == ['passed', 'passed'] for pair in rows.values()))


def diagnostic(root, pin):
    directory = root / 'diagnostic-macos-line51-1'
    revision = native.read_object(directory / 'revision.json')
    if revision != dict(pin, LINE='line51', RUNNER_OS='macOS', RUNNER_ARCH='X64',
                        GITHUB_REPOSITORY=native.REPOSITORY, GITHUB_RUN_ID='52477356831',
                        GITHUB_RUN_ATTEMPT='1', GITHUB_SHA='b15792aaca3c8da279a65e5e06dbb3803711e7f1'):
        raise ValueError('macOS 진단 실행 정보 불일치')
    work = directory / 'work'
    summary = native.summarize(native.read_object(work / 'result.json'), 'line51')
    cases = native.read_object(work / 'cases.json')
    if cases.pop('diagnostic') != {}:
        raise ValueError('예상하지 않은 추가 진단')
    expected = native.patches('line51')
    for name in native.run.DIAGNOSTICS['line51', 'darwin']:
        file = Path(__file__).parents[1] / 'controls' / f'{name}.patch'
        expected[file.name] = sha256(file.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
    native.check_cases(cases, summary['projects'], 'macos', 'line51', expected)
    issues = [row for row in cases['issues'] if row['module'] == CORE]
    return summary, [{key: issue[key] for key in ('classname', 'name', 'status', 'line', 'cause')} for issue in issues]


def hosted(roots, pin, suites):
    original, control, extra = roots
    diag, issues = diagnostic(extra, pin)
    reports = {'original': native.artifact(original, 'original', 'macos', 'line51', pin, {}),
               'control': native.artifact(control, 'control', 'macos', 'line51', pin, native.patches('line51')),
               'diagnostic': diag}
    result = {}
    for variant, report in reports.items():
        projects = report['projects']
        modules = {}
        for name, classes in suites.items():
            row = projects[name]
            if row['reactor'] == 'SKIPPED':
                state = 'blocked-by-core' if projects[CORE]['reactor'] == 'FAILURE' else 'reactor-skipped'
            elif row['tests'] != sum(map(len, classes.values())) or row['xml'] != len(classes):
                state = 'incomplete'
            else:
                state = row['classification']
            modules[name] = dict(row, state=state)
        result[variant] = dict(build=report['build'], core=projects[CORE], integrations=modules)
    result['diagnostic']['core_issues'] = issues
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('git_dir', type=Path, help='Beta-2 Git 객체 저장소')
    parser.add_argument('reference', type=Path, help='기준 source51')
    parser.add_argument('candidate', type=Path, help='대조 source')
    parser.add_argument('--macos', type=Path, nargs=3, metavar=('ORIGINAL', 'CONTROL', 'DIAGNOSTIC'))
    args = parser.parse_args()
    try:
        pin = native.sources()['line51']
        suites = inventory(args.git_dir, args.reference, pin['commit'])
        if inventory(args.git_dir, args.candidate, pin['commit']) != suites:
            raise ValueError('두 실행의 시험 목록 불일치')
        local = {name: compare(classes, *(source / 'AI' / name / 'target/surefire-reports'
                                         for source in (args.reference, args.candidate)))
                 for name, classes in suites.items()}
        report = dict(decision='HOLD', commit=pin['commit'], columns=['reference', 'candidate'], local=local)
        if args.macos:
            report['previous_macos_x64_aggregate'] = hosted(args.macos, pin, suites)
    except (OSError, subprocess.CalledProcessError, KeyError, TypeError, ValueError, ET.ParseError) as exc:
        parser.exit(2, f'AI 연동 근거 오류: {exc}\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(not all(row['all_passed'] for row in local.values()))


if __name__ == '__main__':
    raise SystemExit(main())
