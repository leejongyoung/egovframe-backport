"""Collect a bounded Surefire result per OS and report the complete baseline matrix."""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from . import jdks, matrix, provenance, verification_summary, weekly_health

PROJECT = verification_summary.PROJECT
SNAPSHOT = PROJECT / 'platform-results.json'

HISTORICAL_SYSTEMS = ('linux', 'windows')
SYSTEMS = (*HISTORICAL_SYSTEMS, 'macos')
SCOPE = 'v2-linux-windows-macos'
ARCHES = ('amd64', 'x86_64', 'aarch64')
OUTCOMES = ('success', 'failure', 'skipped', 'cancelled')
COUNTS = ('tests', 'failures', 'errors', 'skipped')
VERSION = re.compile(r'[0-9]{1,3}(?:[._][0-9]{1,5}){1,4}')
FIELDS = {'os', 'profile', 'maven', 'observed', 'arch', 'jdk', 'temurin', 'inventory', 'clean', *COUNTS}
READ_ERRORS = (OSError, KeyError, TypeError, ValueError, RecursionError, csv.Error)


def baselines():
    with jdks.MATRIX.open(encoding='utf-8', newline='') as stream:
        rows = [row for row in csv.DictReader(stream) if row['scope'] == 'baseline']
    if sorted((row['profile'], row['test_jdk']) for row in rows) != [('line43', '8'), ('line51', '17')]:
        raise ValueError('JDK 기준 조합과 운영체제 시험 계획이 다릅니다.')
    return {row['profile']: row for row in rows}


def methods():
    inventory = verification_summary.inventory(verification_summary.PROJECT)
    if not matrix.REQUIRED <= inventory.keys() or not all(inventory.values()):
        raise ValueError('공통 시험 소스 누락')
    return {f'{suite}.{method}' for suite, names in inventory.items() for method in names}


def property_value(root, key):
    matches = root.findall(f"properties/property[@name='{key}']")
    return matches[0].get('value', '') if len(matches) == 1 else ''


def collect(source, system, baseline, maven, expected):
    run = matrix.Run(**baseline)
    environments = set()
    for path in source.glob('TEST-*.xml'):
        try:
            root = ET.parse(path).getroot()
        except (OSError, ET.ParseError, LookupError, ValueError):
            run.issues.append('XML 오류')
            continue
        run.read_suite(root)
        environments.add(tuple(property_value(root, key) for key in ('os.name', 'os.arch', 'java.vendor')))

    # Never serialize messages, test names, paths or unrestricted JVM properties.
    name, arch, vendor = next(iter(environments)) if len(environments) == 1 else ('', '', '')
    observed = 'windows' if name.startswith('Windows ') else {
        'Linux': 'linux', 'Mac OS X': 'macos', 'macOS': 'macos',
    }.get(name)
    version = next(iter(run.versions)) if len(run.versions) == 1 else ''
    return {
        'scope': SCOPE, 'os': system, 'profile': run.profile, 'maven': maven,
        'observed': observed, 'arch': arch if arch in ARCHES else None,
        'jdk': version if VERSION.fullmatch(version) else None,
        'temurin': vendor in ('Temurin', 'Eclipse Adoptium'),
        'inventory': run.tests == expected, 'clean': bool(run.suites) and not run.issues,
        **{key: run.counts[key] for key in COUNTS},
    }


def valid(data, system, profile, run=None, *, historical=False):
    fields = FIELDS if historical else FIELDS | {'scope'}
    return (isinstance(data, dict) and data.keys() == (fields | {'run'} if run else fields)
            and (historical or data['scope'] == SCOPE)
            and (not run or data['run'] == run and all(type(data['run'][key]) is int
                                                      for key in ('run_id', 'run_attempt')))
            and data.get('os') == system and data.get('profile') == profile
            and data.get('maven') in OUTCOMES and data.get('observed') in (*SYSTEMS, None)
            and data.get('arch') in (*ARCHES, None)
            and (data.get('jdk') is None or isinstance(data['jdk'], str) and VERSION.fullmatch(data['jdk']))
            and all(type(data.get(key)) is bool for key in ('temurin', 'inventory', 'clean'))
            and all(type(data.get(key)) is int and data[key] >= 0 for key in COUNTS)
            and all(data[key] <= data['tests'] for key in COUNTS[1:]))


def verdict(data, baseline, expected):
    reasons = []
    if data['maven'] != 'success':
        reasons.append('Maven ' + data['maven'])
    if not data['tests']:
        reasons.append('시험 XML 없음 또는 오류')
    else:
        if data.get('observed') != data['os'] or not data.get('arch'):
            reasons.append('OS·아키텍처 확인 필요')
        if not data['temurin'] or jdks.major(data.get('jdk')) != int(baseline['test_jdk']):
            reasons.append('Temurin·JDK 불일치')
        if not data['inventory'] or data['tests'] != expected:
            reasons.append('소스 목록 불일치')
        if any(data[key] for key in COUNTS[1:]):
            reasons.append('실패·오류·건너뜀')
        elif not data['clean']:
            reasons.append('계열·JVM·XML 집계 또는 중복 확인 필요')
    return ', '.join(reasons)


def report(source, plan, expected, run=None):
    passed = executed = 0
    rows = []
    for system in SYSTEMS:
        for profile, baseline in plan.items():
            prefix = f"| {system} | {baseline['line']} | {baseline['test_jdk']} | {expected} |"
            try:
                data = json.loads((source / f'{system}-{profile}.json').read_bytes(),
                                  object_pairs_hook=provenance.unique_object)
                if not valid(data, system, profile, run):
                    raise ValueError('조합 형식 오류')
            except FileNotFoundError:
                rows.append(f'{prefix} — | — | — | — | — | — | 자료 누락 |')
                continue
            except (OSError, ValueError, RecursionError):
                rows.append(f'{prefix} — | — | — | — | — | — | 자료 오류 |')
                continue
            ran = data['tests'] - data['skipped']
            executed += ran > 0
            reason = verdict(data, baseline, expected)
            passed += not reason
            runtime = f"{data.get('observed') or '—'} / {data.get('arch') or '—'}"
            rows.append(f"{prefix} {ran} | {data['failures']} | {data['errors']} | {data['skipped']} | "
                        f"{runtime} | {data.get('jdk') or '—'} | {reason or '통과'} |")
    lines = [f'# 운영체제별 공통 회귀 시험 · Temurin · {SCOPE} · 비공식 검증용', '',
             f'예정 {len(rows)}개 조합 · 시험 기록 {executed}개 · **통과 {passed}/{len(rows)}**', '',
             '| 요청 OS | 실행환경 | 기준 JDK | 예정 | 실행 | 실패 | 오류 | 건너뜀 | 관측 OS / CPU | 관측 JDK | 판정 |',
             '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |', *rows, '',
             '실행은 XML의 시험 수에서 건너뜀을 뺀 값이다. 시험 기록은 한 건 이상 실행된 조합이다.',
             '누락은 성공이 아니다. 러너 배정·취소·준비 실패 여부는 해당 작업에서 확인한다.', '']
    return '\n'.join(lines), passed == len(rows)


def identity(run_id, run_attempt, head_sha):
    if (any(type(value) is not int or value <= 0 for value in (run_id, run_attempt))
            or not re.fullmatch('[0-9a-f]{40}', head_sha)):
        raise ValueError('실행·시도·커밋 형식 오류')
    return {'run_id': run_id, 'run_attempt': run_attempt, 'head_sha': head_sha}


def actions_run():
    if os.environ['GITHUB_REPOSITORY'] != weekly_health.REPO:
        raise ValueError('다른 저장소의 실행')
    return identity(int(os.environ['GITHUB_RUN_ID']), int(os.environ['GITHUB_RUN_ATTEMPT']),
                    os.environ['GITHUB_SHA'])


def inputs_digest(revision=None, *, historical=False):
    # Compare the tested tree with the current project, not with HEAD: the snapshot
    # itself necessarily lands after the tested commit. Ignore checkout CRLF only.
    def digest(files):
        hashes = {name: hashlib.sha256(raw.replace(b'\r\n', b'\n')).hexdigest() for name, raw in files}
        return hashlib.sha256(provenance.encode(hashes)).hexdigest()

    paths = ('verification/pom.xml', 'verification/jdks.csv')
    if not historical:
        paths += ('.github/workflows/platform.yml', 'tools/platform_results.py')
    if revision:
        raw = subprocess.run(['git', 'archive', '--format=zip', revision, '--', *paths, 'verification/src'],
                             cwd=PROJECT.parent, check=True, capture_output=True, timeout=20).stdout
        with ZipFile(io.BytesIO(raw)) as tree:
            return digest((item.filename, tree.read(item)) for item in tree.infolist() if not item.is_dir())
    files = [PROJECT.parent / path for path in paths]
    files.extend(path for path in (PROJECT / 'src').rglob('*') if path.is_file())
    return digest((path.relative_to(PROJECT.parent).as_posix(), path.read_bytes()) for path in files)


def download(artifact, run):
    source = artifact['workflow_run']
    number = artifact['id']
    if (type(number) is not int or number <= 0 or artifact['expired'] is not False
            or not 0 < artifact['size_in_bytes'] <= 16384
            or source['id'] != run['run_id'] or source['head_sha'] != run['head_sha']):
        raise ValueError('산출물 출처 오류')
    raw = subprocess.run(['gh', 'api', '--hostname', 'github.com', '--method', 'GET',
                          f'repos/{weekly_health.REPO}/actions/artifacts/{number}/zip'],
                         check=True, capture_output=True, timeout=20).stdout
    filename = artifact['name'].removeprefix(f"platform-{run['run_attempt']}-") + '.json'
    return unpack(raw, artifact, filename)


def unpack(raw, artifact, filename):
    digest = hashlib.sha256(raw).hexdigest()
    if len(raw) != artifact['size_in_bytes'] or artifact['digest'] != f'sha256:{digest}':
        raise ValueError('산출물 해시 불일치')
    with ZipFile(io.BytesIO(raw)) as archive:
        if archive.namelist() != [filename] or archive.getinfo(filename).file_size > 4096:
            raise ValueError('영수증 파일 구성 오류')
        receipt = json.loads(archive.read(filename), object_pairs_hook=provenance.unique_object)
    return {'id': artifact['id'], 'zip_sha256': digest, 'receipt': receipt}


def ingest(run, plan):
    path = f"runs/{run['run_id']}"
    attempt = run['run_attempt']
    job = weekly_health.get(f'{path}/attempts/{attempt}')
    if (identity(job['id'], job['run_attempt'], job['head_sha']) != run
            or job['repository']['full_name'] != weekly_health.REPO
            or job['head_repository']['full_name'] != weekly_health.REPO
            or job['path'] != '.github/workflows/platform.yml' or job['event'] != 'workflow_dispatch'
            or job['status'] != 'completed' or job['conclusion'] != 'success'):
        raise ValueError('검토한 워크플로·시도가 아니거나 미통과')
    listing = weekly_health.get(f'{path}/artifacts?per_page=100')
    selected = {}
    for item in weekly_health.page(listing, 'artifacts'):
        name = item['name']
        if isinstance(name, str) and name.startswith(f'platform-{attempt}-'):
            if name in selected:
                raise ValueError('중복 산출물')
            selected[name] = item
    if selected.keys() != artifact_names(attempt, plan).keys():
        raise ValueError('시도별 산출물 구성 오류')
    artifacts = {name: download(item, run) for name, item in selected.items()}
    evidence = {'scope': SCOPE, 'run': run, 'inputs_sha256': inputs_digest(run['head_sha']), 'artifacts': artifacts}
    return {'evidence': evidence, 'sha256': hashlib.sha256(provenance.encode(evidence)).hexdigest()}


def artifact_names(attempt, plan, *, historical=False):
    systems = HISTORICAL_SYSTEMS if historical else SYSTEMS
    return {f'platform-{attempt}-{system}-{profile}': (system, profile)
            for system in systems for profile in plan}


def assess(snapshot, plan, expected, *, historical=False):
    # Only an explicit historical check can select the old untagged schema.
    # Neither the artifact count nor missing fields may shrink the current plan.
    evidence = snapshot['evidence']
    if snapshot['sha256'] != hashlib.sha256(provenance.encode(evidence)).hexdigest():
        raise ValueError('보관본 무결성 오류')
    fields = {'run', 'inputs_sha256', 'artifacts'}
    if not historical:
        fields.add('scope')
    if (not isinstance(evidence, dict) or evidence.keys() != fields
            or not historical and evidence['scope'] != SCOPE):
        raise ValueError('보관본 시험 범위 불일치')
    if evidence['inputs_sha256'] != inputs_digest(historical=historical):
        raise ValueError('공통 시험 입력 변경')
    run = identity(**evidence['run'])
    artifacts = evidence['artifacts']
    names = artifact_names(run['run_attempt'], plan, historical=historical)
    if not isinstance(artifacts, dict) or artifacts.keys() != names.keys():
        raise ValueError('조합 누락 또는 시도 불일치')
    seen = set()
    holds = {}
    for name, (system, profile) in names.items():
        item = artifacts[name]
        number, data = item['id'], item['receipt']
        if (type(number) is not int or number <= 0 or number in seen
                or not re.fullmatch('[0-9a-f]{64}', item['zip_sha256'])
                or not valid(data, system, profile, None if historical else run, historical=historical)):
            raise ValueError('산출물 식별자·해시·실행 또는 조합 불일치')
        seen.add(number)
        if reason := verdict(data, plan[profile], expected):
            holds[profile] = f'{system} 공통 시험 미통과: {reason}'
    return holds


def platform_hold(profile):
    try:
        plan = baselines()
        if profile not in plan:
            return '교차 OS 시험 대상 계열을 확인하세요.'
        snapshot = json.loads(SNAPSHOT.read_bytes(), object_pairs_hook=provenance.unique_object)
        return assess(snapshot, plan, len(methods())).get(profile)
    except READ_ERRORS:
        return '교차 OS 근거 누락·불일치: 같은 커밋·시도의 여섯 조합과 시험 입력을 확인하세요(verification/platform.md).'


def main(argv=None):
    parser = argparse.ArgumentParser(description='운영체제별 공통 Maven 회귀 시험 대조')
    try:
        plan = baselines()
    except (OSError, KeyError, ValueError, csv.Error):
        parser.exit(1, 'verification/jdks.csv의 기준 조합을 확인하세요.\n')
    commands = parser.add_subparsers(dest='command', required=True)
    cell = commands.add_parser('collect', help='Surefire에서 조합별 수치와 판정 근거만 기록')
    cell.add_argument('--os', choices=SYSTEMS, required=True)
    cell.add_argument('--profile', choices=plan, required=True)
    cell.add_argument('--maven', choices=OUTCOMES, required=True)
    summary = commands.add_parser('report', help='기준 조합 전체를 Markdown으로 대조')
    for command in (cell, summary):
        command.add_argument('--input', type=Path, required=True)
        command.add_argument('--output', type=Path, required=True)
        command.add_argument('--actions', action='store_true', help='현재 Actions 실행·시도·커밋과 연결')
    fetch = commands.add_parser('ingest', help='gh api로 지정한 시도의 여섯 영수증을 검증해 보관')
    fetch.add_argument('--run', type=int, required=True)
    fetch.add_argument('--attempt', type=int, required=True)
    fetch.add_argument('--revision', required=True)
    fetch.add_argument('--output', type=Path, required=True, help='build/ 아래의 JSON')
    check = commands.add_parser('check', help='보관본과 현재 공통 시험 입력을 오프라인 대조')
    check.add_argument('--input', type=Path, default=SNAPSHOT)
    check.add_argument('--historical', action='store_true', help='과거 Linux·Windows 네 조합만 대조(현행 근거 아님)')
    args = parser.parse_args(argv)
    try:
        expected = methods()
        if args.command in ('ingest', 'check'):
            historical = args.command == 'check' and args.historical
            if args.command == 'ingest':
                snapshot = ingest(identity(args.run, args.attempt, args.revision), plan)
            else:
                snapshot = json.loads(args.input.read_bytes(), object_pairs_hook=provenance.unique_object)
            if assess(snapshot, plan, len(expected), historical=historical):
                raise ValueError('교차 OS 시험 미통과')
            if args.command == 'ingest':
                provenance.save(args.output, snapshot)
            run = snapshot['evidence']['run']
            scope = '과거 v1-linux-windows (현행 근거 아님)' if historical else SCOPE
            count = len(snapshot['evidence']['artifacts'])
            print(f"실행 {run['run_id']} · 시도 {run['run_attempt']} · {run['head_sha']} · "
                  f"{scope} · 통과 {count}/{count} · 총 {count * len(expected)}건")
            return 0
        run = actions_run() if args.actions else None
        if args.command == 'collect':
            baseline = plan[args.profile]
            data = collect(args.input, args.os, baseline, args.maven, expected)
            if run:
                data['run'] = run
            args.output.mkdir(parents=True, exist_ok=True)
            with (args.output / f'{args.os}-{args.profile}.json').open('x', encoding='utf-8') as stream:
                json.dump(data, stream, sort_keys=True)
            return int(bool(verdict(data, baseline, len(expected))))
        text, passed = report(args.input, plan, len(expected), run)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding='utf-8', newline='\n')
        return int(not passed)
    except (*READ_ERRORS, subprocess.SubprocessError, BadZipFile, RuntimeError):
        print('공통 시험 입력·영수증·실행 정보와 경로를 확인하세요. 반입 시 gh 읽기 권한과 커밋도 필요합니다.',
              file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
