"""Beta-2 원본·로컬 입력 대조·서비스 사본을 같은 태그에 연결하되 실행별로 판독한다."""

import argparse
from hashlib import sha1, sha256
from importlib import import_module
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

from tools import excel_coverage as excel, native_compare as native, reactor51
from .compare import CORE, MODULES


service = import_module('verification.runtime.beta-services.report')
AI = (CORE, *MODULES)
WEB = tuple(excel.BETA)
PROVIDERS = tuple(sorted(service.BETA_SKIPS))
CONTROL_SHA = 'e5f0bd4adc109e921efa22524ec68953e16e8e0be8b141d1da8b1b1c3da2ce5a'


def verify_sources(git_dir, commit, source, modules, group):
    paths = ['pom.xml']
    for name, module in modules.items():
        if name != reactor51.ROOT:
            paths.extend((module / part).relative_to(source).as_posix() for part in ('pom.xml', 'src'))
    tree = subprocess.check_output(['git', f'--git-dir={git_dir}', 'ls-tree', '-r', commit, '--', *paths], text=True)
    blobs = {source / line.split('\t')[1]: line.split()[2] for line in tree.splitlines()}
    files = {file for path in paths for file in ((source / path).rglob('*') if path.endswith('/src')
                                                 else [source / path]) if file.is_file()}
    if blobs.keys() != files:
        raise ValueError(f'{group}: 원본 POM·src 파일 목록 불일치')
    for file, expected in blobs.items():
        data = file.read_bytes()
        if (group == 'control' and file.name == 'FilehandlingServiceTest.java'
                and file.is_relative_to(modules[service.FILES])):
            if sha256(data).hexdigest() != CONTROL_SHA:
                raise ValueError('로컬 스트림 시험 대조본 불일치')
            continue
        if group == 'services' and file.name == 'pom.xml' and file.parent.name in PROVIDERS:
            if data.count(b'<skipTests>false</skipTests>') != 1:
                raise ValueError('서비스 시험 활성화 설정 불일치')
            data = data.replace(b'<skipTests>false</skipTests>', b'<skipTests>true</skipTests>')
        if sha1(f'blob {len(data)}\0'.encode() + data).hexdigest() != expected:
            raise ValueError(f'{file.relative_to(source)}: Beta-2 원본 불일치')


def methods(module):
    if module.name != CORE:
        return set(excel.beta_inventory(module)['methods'])
    # core의 @TempDir 주입은 Surefire ID에 매개변수 타입을 남긴다.
    root = module / 'src/test/java'
    ids = set()
    for path in root.rglob('*Test.java'):
        text = path.read_text(encoding='utf-8')
        owner = '.'.join(path.relative_to(root).with_suffix('').parts)
        matches = re.findall(r'^\s*@Test\s+(?:@DisplayName\([^\n]*\)\s+)?void (\w+)\((@TempDir Path dir)?\)', text, re.M)
        cases = {f'{owner}#{name}' + ('(Path)' if param else '') for name, param in matches}
        if not cases or len(cases) != len(re.findall(r'^\s*@Test\b', text, re.M)):
            raise ValueError(f'{owner}: core 시험 선언 누락·중복')
        ids.update(cases)
    if not ids:
        raise ValueError('core 원본 없음')
    return ids


def identify(module, row, expected, *, provider=False):
    base = Path('/source') / module.parent.name / module.name if provider else module.resolve()
    cases = {}
    for path in sorted((module / 'target/surefire-reports').glob('TEST-*.xml')):
        suite = ET.parse(path).getroot()
        props = {node.get('name'): node.get('value') for node in suite.findall('properties/property')}
        if (props.get('basedir') != str(base) or props.get('os.name') != 'Linux' or props.get('os.arch') != 'aarch64'
                or 'test' in props or suite.get('flakes', '0') != '0' or len(props) != len(suite.findall('properties/property'))):
            raise ValueError(f'{path.name}: 실행 위치·환경·재시도 불일치')
        for node in suite.findall('testcase'):
            owner = node.attrib['classname']
            key = f"{owner}#{node.attrib['name']}"
            if key in cases or key not in expected or owner.partition('$')[0] != suite.attrib['name']:
                raise ValueError(f'{key}: 시험 ID 중복 또는 소속 불일치')
            results = [child.tag for child in node if child.tag not in ('system-out', 'system-err')]
            if results and (len(results) != 1 or results[0] not in excel.OUTCOMES):
                raise ValueError(f'{key}: 재시도 또는 알 수 없는 결과')
            cases[key] = results[0] if results else 'passed'
    missing = sorted(expected - cases.keys())
    passed = row['reactor'] == 'SUCCESS' and not missing and row['passed'] == len(expected)
    return dict(reactor=row['reactor'], xml=row['xml'], passed=row['passed'], tests=row['tests'],
                expected=len(expected), cases=cases, missing=missing, all_passed=passed)


def network(root, commit):
    revision, image, prefix = (root / 'inputs').read_text().splitlines()
    before = (root / 'network.before').read_bytes()
    if (revision != commit or not re.fullmatch('egov51-[0-9a-f]{24}', prefix)
            or (root / 'cleaned').read_text().splitlines() != [prefix] or before != (root / 'network.after').read_bytes()):
        raise ValueError('서비스 커밋·실행 전후·정리 기록 불일치')
    containers, images = {}, {}
    units = ('holder', 'mongodb', 'redis', 'cassandra')
    for unit, line in zip(units, before.decode('ascii').splitlines(), strict=True):
        name, ident, running, mode, publish, ports, digest = line.split()
        expected = 'none' if unit == 'holder' else 'container:' + containers['holder']
        if (name != f'{prefix}-{unit}' or not re.fullmatch('[a-f0-9]{64}', ident) or ident in containers.values()
                or (running, mode, publish, ports) != ('true', expected, 'false', 'none')
                or not re.fullmatch('sha256:[a-f0-9]{64}', digest) or (unit == 'holder' and image != digest)):
            raise ValueError(f'{unit}: 서비스 격리 기록 불일치')
        containers[unit], images[unit] = ident, digest
    return dict(prefix=prefix, containers=containers, images=images, cleaned=True)


def read_run(root, group, git_dir, commit):
    provider = group == 'services'
    directory = root / 'services' if provider else root
    source = directory / ('source' if provider else 'src')
    targets = PROVIDERS if provider else (*AI, *WEB) if group == 'original' else WEB
    names = service.PREREQUISITES | set(PROVIDERS) if provider else (*excel.SELECTED[:-1], *targets)
    projects = reactor51.projects(source)
    modules = {name: projects[name] for name in names}
    verify_sources(git_dir, commit, source, modules, group)
    with (directory / 'maven.log').open(encoding='utf-8') as stream:
        data = reactor51.report(stream, modules)
    rows = data['projects']
    inventory = {name: methods(modules[name]) for name in targets}
    result = dict(run=root.name, build=data['build'], reactor_totals=data['totals'],
                  targets={name: identify(modules[name], rows[name], inventory[name], provider=provider) for name in targets})
    if provider:
        result['network'] = network(root, commit)
        expected = native.read_object(root / 'expected.json')['services']
        if expected.keys() != inventory.keys() or any(sorted(expected[k]) != sorted(v) for k, v in inventory.items()):
            raise ValueError('서비스 선언과 보관 ID 불일치')
        issues = []
        totals = service.service_coverage(modules, rows, expected, issues)
        saved = native.read_object(directory / 'results.json')
        status = int((directory / 'maven.status').read_text())
        if (status != int(data['build'] == 'FAILURE') or saved.get('scope') != group or saved.get('exit_code') != status
                or saved.get('service_totals') != totals or any(saved[key] != value for key, value in data.items())
                or bool(saved['issues']) != bool(issues or status)):
            raise ValueError('서비스 종료·집계·보관 결과 불일치')
        result['provider_totals'] = totals
    else:
        result['filehandling'] = rows[service.FILES]
        if service.cases(modules[service.FILES])[service.IO_CASE] != 1:
            raise ValueError('IOUtils 시험 누락 또는 중복')
        result['io_case'] = next((item['outcome'] for item in rows[service.FILES]['exceptions']
                                  if item['case'] == service.IO_CASE), 'passed')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--git-dir', type=Path, default=Path('build/phase5/runtime/objects.git'))
    groups = ('original', 'control', 'services')
    for group in groups:
        parser.add_argument(group, type=Path)
    args = parser.parse_args(argv)
    try:
        commit = native.sources()['line51']['commit']
        roots = {group: getattr(args, group).resolve(strict=True) for group in groups}
        if len({path.name for path in roots.values()}) != len(groups):
            raise ValueError('실행 ID 중복')
        runs = {group: read_run(root, group, args.git_dir, commit) for group, root in roots.items()}
    except (OSError, subprocess.CalledProcessError, KeyError, TypeError, ValueError, ET.ParseError) as exc:
        parser.exit(2, f'통합 회귀 근거 오류: {exc}\n')
    print(json.dumps(dict(commit=commit, decision='HOLD', runs=runs), ensure_ascii=False, indent=2))
    return int(any(run['build'] != 'SUCCESS' or run.get('io_case', 'passed') != 'passed'
                   or not all(row['all_passed'] for row in run['targets'].values()) for run in runs.values()))


if __name__ == '__main__':
    raise SystemExit(main())
