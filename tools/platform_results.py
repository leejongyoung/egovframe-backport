"""Collect a bounded Surefire result per OS and report the complete baseline matrix."""

import argparse
import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from . import jdks, matrix, verification_summary

SYSTEMS = ('linux', 'windows')
ARCHES = ('amd64', 'x86_64', 'aarch64')
OUTCOMES = ('success', 'failure', 'skipped', 'cancelled')
COUNTS = ('tests', 'failures', 'errors', 'skipped')
VERSION = re.compile(r'[0-9]{1,3}(?:[._][0-9]{1,5}){1,4}')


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
    observed = 'windows' if name.startswith('Windows ') else 'linux' if name == 'Linux' else None
    version = next(iter(run.versions)) if len(run.versions) == 1 else ''
    return {
        'os': system, 'profile': run.profile, 'maven': maven,
        'observed': observed, 'arch': arch if arch in ARCHES else None,
        'jdk': version if VERSION.fullmatch(version) else None,
        'temurin': vendor in ('Temurin', 'Eclipse Adoptium'),
        'inventory': run.tests == expected, 'clean': bool(run.suites) and not run.issues,
        **{key: run.counts[key] for key in COUNTS},
    }


def valid(data, system, profile):
    return (isinstance(data, dict) and data.get('os') == system and data.get('profile') == profile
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


def report(source, plan, expected):
    passed = executed = 0
    rows = []
    for system in SYSTEMS:
        for profile, baseline in plan.items():
            prefix = f"| {system} | {baseline['line']} | {baseline['test_jdk']} | {expected} |"
            try:
                data = json.loads((source / f'{system}-{profile}.json').read_text(encoding='utf-8'))
                if not valid(data, system, profile):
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
    lines = ['# 운영체제별 공통 회귀 시험 · Temurin · 비공식 검증용', '',
             f'예정 {len(rows)}개 조합 · 시험 기록 {executed}개 · **통과 {passed}/{len(rows)}**', '',
             '| 요청 OS | 실행환경 | 기준 JDK | 예정 | 실행 | 실패 | 오류 | 건너뜀 | 관측 OS / CPU | 관측 JDK | 판정 |',
             '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |', *rows, '',
             '실행은 XML의 시험 수에서 건너뜀을 뺀 값이다. 시험 기록은 한 건 이상 실행된 조합이다.',
             '누락은 성공이 아니다. 러너 배정·취소·준비 실패 여부는 해당 작업에서 확인한다.', '']
    return '\n'.join(lines), passed == len(rows)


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
    args = parser.parse_args(argv)
    try:
        expected = methods()
        if args.command == 'collect':
            baseline = plan[args.profile]
            data = collect(args.input, args.os, baseline, args.maven, expected)
            args.output.mkdir(parents=True, exist_ok=True)
            with (args.output / f'{args.os}-{args.profile}.json').open('x', encoding='utf-8') as stream:
                json.dump(data, stream, sort_keys=True)
            return int(bool(verdict(data, baseline, len(expected))))
        text, passed = report(args.input, plan, len(expected))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding='utf-8', newline='\n')
        return int(not passed)
    except (OSError, ValueError):
        print('공통 시험 소스·입출력 경로·기존 결과 파일을 확인하세요.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
