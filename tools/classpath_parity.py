"""Compare test dependency JARs within each verification line, without resolving them again."""

import argparse
import csv
import json
import os
import re
import sys
import zipfile
from functools import cache
from pathlib import Path

from . import jdks, matrix, sbom, sbom_diff

CLASSPATH = 'test-classpath.txt'
RECEIPT = 'parity.json'
GROUP = re.compile(r'[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*')
PART = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.+-]*')


def plan():
    with jdks.MATRIX.open(encoding='utf-8', newline='') as stream:
        return [matrix.Run(**row) for row in csv.DictReader(stream) if row['scope'] != 'excluded']


def maven_root(paths, runs):
    # A Maven group spans an unknown number of directories. Anchor a custom
    # repository at a known direct dependency, never at a common path prefix.
    for run in runs:
        if run.scope != 'baseline':
            continue
        group, name, version = run.servlet_api.split(':')
        suffix = (*group.split('.'), name, version, f'{name}-{version}.jar')
        for path in paths:
            if path.parts[-len(suffix):] == suffix:
                return path.parents[len(suffix) - 1]
    return None


def coordinate(path, repository):
    parts = path.parts
    if not path.is_absolute() or '..' in parts or not path.is_file():
        raise ValueError('JAR 경로 오류')
    if len(parts) >= 6 and parts[-6] == 'files-2.1':
        group, name, version, cache_key, filename = parts[-5:]
        # Gradle cache keys may omit leading zeroes. They are not our digest.
        if not re.fullmatch('[a-f0-9]{1,40}', cache_key):
            raise ValueError('Gradle 캐시 형식 오류')
        suffix = parts[-5:]
    else:
        if repository is None:
            repository = next((p for p in path.parents if p.name == 'repository'), None)
        if repository is None or not path.is_relative_to(repository):
            raise ValueError('Maven 저장소 식별 불가')
        suffix = path.relative_to(repository).parts
        if len(suffix) < 4 or any('.' in part for part in suffix[:-3]):
            raise ValueError('Maven 그룹 경로 오류')
        group = '.'.join(suffix[:-3])
        name, version, filename = suffix[-3:]
    match = re.fullmatch(re.escape(f'{name}-{version}') + r'(?:-([\w.+-]+))?\.jar', filename)
    if (not match or path.resolve(strict=True).parts[-len(suffix):] != suffix
            or not zipfile.is_zipfile(path)):
        raise ValueError('JAR 형식 또는 좌표 오류')
    return f'{group}:{name}:{version}' + (f':{match[1]}' if match[1] else '')


def modules(data):
    if not isinstance(data, dict) or not data:
        raise ValueError('의존성 목록 오류')
    result = {}
    for gav, digest in data.items():
        parts = gav.split(':')
        if (len(parts) not in (3, 4) or not GROUP.fullmatch(parts[0])
                or not all(PART.fullmatch(part) for part in parts[1:])
                or not isinstance(digest, str) or not re.fullmatch('[a-f0-9]{64}', digest)):
            raise ValueError('좌표 또는 SHA-256 형식 오류')
        group, name, version, *classifier = parts
        key = (group, name, *classifier)
        if key in result:
            raise ValueError('한 모듈의 버전 중복')
        result[key] = version, digest
    return result


def snapshot(classpath, runs, digest=sbom.sha256):
    paths = [Path(entry) for line in classpath.read_text(encoding='utf-8').splitlines()
             for entry in line.split(os.pathsep)]
    repository = maven_root(paths, runs)
    data = {}
    for path in paths:
        gav = coordinate(path, repository)
        if gav in data:
            raise ValueError('JAR 좌표 중복')
        data[gav] = digest(path)
    return data


def export(classpath, output, runs):
    data = snapshot(classpath, runs)
    modules(data)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, sort_keys=True, indent=2) + '\n', encoding='utf-8', newline='\n')


def compare(baseline, current):
    missing = len(baseline.keys() - current.keys())
    extra = len(current.keys() - baseline.keys())
    versions = hashes = 0
    for key in baseline.keys() & current.keys():
        if baseline[key][0] != current[key][0]:
            versions += 1
        elif baseline[key][1] != current[key][1]:
            hashes += 1
    return missing, extra, versions, hashes


def baseline_matches(inventory, line, bom):
    # 두 도구가 함께 바뀌어도 이전 SBOM은 허용하지 않는다. 방금 대조한 Maven 해시를 재사용한다.
    if bom.line != line or bom.kind != 'verification-resolved' or len(inventory) != len(bom.modules):
        return False
    for key, (version, digest) in inventory.items():
        versions = bom.modules.get(':'.join(key))
        if not versions or versions.keys() != {version} or versions[version].hashes != {'SHA-256': digest}:
            return False
    return True


def report(source, runs):
    lines = ['## 공통 시험 · Maven과 Gradle의 JAR 대조', '']
    expected = {run.directory for run in runs}
    inputs = [p for p in source.rglob('*') if p.name in (CLASSPATH, RECEIPT)]
    if (len({p.name for p in inputs}) > 1 or any(p.parent.parent != source or p.parent.name not in expected
            or p.is_symlink() or not p.is_file() for p in inputs)
            or any(p.name not in expected for p in source.glob('line*-jdk*'))):
        return '\n'.join([*lines, '미통과: 입력 종류 혼용 또는 예상하지 않은 조합·파일 위치입니다.', '']), False, {}
    files = {p.parent.name: p for p in inputs}
    inventories = {}
    issues = []
    servlet_apis = {run.servlet_api for run in runs}
    digest = cache(sbom.sha256)  # Gradle JDKs often share the same cached JAR.
    for run in runs:
        path = files.get(run.directory)
        if path is None:
            issues.append(f'- `{run.directory}`: 입력 누락')
            continue
        try:
            if path.name == RECEIPT:
                data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=sbom_diff.unique_object)
            else:
                data = snapshot(path, runs, digest)
            inventory = modules(data)
        except (OSError, ValueError, RuntimeError):
            issues.append(f'- `{run.directory}`: JAR·좌표·SHA-256 읽기 오류 또는 중복')
            continue
        if servlet_apis.intersection(data) != {run.servlet_api}:
            issues.append(f'- `{run.directory}`: 해당 계열의 Servlet API 누락 또는 불일치')
            continue
        inventories[run.directory] = inventory

    baselines = {run.profile: run for run in runs if run.scope == 'baseline'}
    lines.extend(['| 실행환경 | Maven JDK | Gradle JDK | Maven JAR | Gradle JAR | 누락 | 추가 | 버전 차이 | SHA-256 차이 | 판정 |',
                  '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |'])
    passed = not issues
    for run in runs:
        if run.scope != 'exploratory':
            continue
        baseline = baselines[run.profile]
        prefix = f'| {run.line} | {baseline.test_jdk} | {run.test_jdk} |'
        if baseline.directory not in inventories or run.directory not in inventories:
            lines.append(f'{prefix} — | — | — | — | — | — | 비교 불가 |')
            continue
        left, right = inventories[baseline.directory], inventories[run.directory]
        differences = compare(left, right)
        matched = not any(differences)
        status = '일치' if matched else '차이 있음'
        passed = passed and matched
        counts = ' | '.join(map(str, (len(left), len(right), *differences)))
        lines.append(f'{prefix} {counts} | {status} |')
    if issues:
        lines.extend(['', *issues])
    lines.extend(['', f"**{'통과' if passed else '미통과'}** · 누락·추가는 Maven 기준, SHA-256은 같은 좌표에서만 비교합니다.", ''])
    return '\n'.join(lines), passed, inventories


def main(argv=None):
    parser = argparse.ArgumentParser(description='공통 시험의 Maven·Gradle 의존성 좌표와 SHA-256을 대조합니다.')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--input', type=Path, help='한 실행의 조합별 결과 루트')
    mode.add_argument('--classpath', type=Path, help='한 조합의 test-classpath.txt')
    parser.add_argument('--output', type=Path, help='한 조합의 parity.json')
    args = parser.parse_args(argv)
    if bool(args.classpath) != bool(args.output):
        parser.error('--classpath와 --output은 함께 지정하세요.')
    try:
        runs = plan()
        if args.classpath:
            export(args.classpath, args.output, runs)
            return 0
        text, ok, _ = report(args.input, runs)
    except (OSError, ValueError, RuntimeError, csv.Error):
        print('의존성 입력·좌표 또는 결과 기록 오류', file=sys.stderr)
        return 1
    print(text, end='')
    return int(not ok)


if __name__ == '__main__':
    sys.exit(main())
