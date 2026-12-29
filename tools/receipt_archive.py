"""원장에 등록한 호스팅 시험 한 시도의 최소 집계를 오프라인으로 보관·복구·대조한다."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
from zipfile import BadZipFile, ZipFile

from . import native_compare as native, phase2, provenance


LEDGER = phase2.ROOT / 'verification/runtime/native/runs.csv'
HEADER = ('run', 'attempt', 'commit', 'artifact', 'id', 'zip_sha256', 'maven_exit',
          'xml', 'tests', 'passed', 'failures', 'errors', 'skipped')
ARTIFACT = re.compile(r'(original|control|diagnostic)-(linux|macos|windows)-(line43|line51)-([1-9][0-9]*)')
DIAGNOSTIC = {('windows', 'line43'), ('windows', 'line51'), ('macos', 'line51')}


def approved(run, attempt, pins):
    if not all(re.fullmatch('[1-9][0-9]*', value) for value in (run, attempt)):
        raise ValueError('실행 ID·시도 번호 오류')
    jobs, ids = {}, set()
    for row in phase2.rows(LEDGER, HEADER):
        if (row['run'], row['attempt']) != (run, attempt):
            continue
        name = row['artifact']
        match = ARTIFACT.fullmatch(name)
        if (not match or match[4] != attempt or name in jobs or row['id'] in ids or
                not re.fullmatch('[1-9][0-9]*', row['id']) or not re.fullmatch('[0-9a-f]{40}', row['commit']) or
                not re.fullmatch('[0-9a-f]{64}', row['zip_sha256']) or row['maven_exit'] not in ('0', '1')):
            raise ValueError('산출물 원장 불일치')
        if not jobs:
            variant, commit = match[1], row['commit']
        elif (match[1], row['commit']) != (variant, commit):
            raise ValueError('실행 구분·커밋 혼합')
        system, line = match[2], match[3]
        ids.add(row['id'])
        totals = {key: int(row[key]) for key in native.run.COUNTS}
        native.check_counts(name, totals)
        if totals['tests'] <= totals['skipped'] or row['maven_exit'] == '0' and (totals['errors'] or totals['failures']):
            raise ValueError('실행 사례 또는 Maven 결과 불일치')
        jobs[name] = dict(id=row['id'], zip_sha256=row['zip_sha256'], os=system, line=line,
                          maven_exit=int(row['maven_exit']), totals=totals)
    if not jobs:
        raise ValueError('원장에 없는 실행 시도')
    expected = DIAGNOSTIC if variant == 'diagnostic' else {(os, line) for os in native.SYSTEMS for line in pins}
    if {(job['os'], job['line']) for job in jobs.values()} != expected:
        raise ValueError('OS·계열 조합 누락 또는 초과')
    if any(not re.fullmatch('[0-9a-f]{40}', pin['commit']) for pin in pins.values()):
        raise ValueError('원본 커밋 오류')
    sources = {line: dict(tag=pin['tag'], commit=pin['commit']) for line, pin in pins.items()}
    return dict(schema='native-receipt-v1', decision='HOLD', signed=False, repository=native.REPOSITORY,
                run=run, attempt=attempt, commit=commit, variant=variant, arch='X64', sources=sources, jobs=jobs)


def read_job(path, record, job, pin, *, extracted=None):
    """검증한 한 ZIP에서 시험 결과와 사례를 읽고, 추출본을 주면 각 파일 바이트도 대조한다."""
    if path.is_symlink() or not path.is_file():
        raise ValueError('일반 ZIP 파일 필요')
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != job['zip_sha256']:
            raise ValueError('ZIP SHA-256 불일치')
        stream.seek(0)
        with ZipFile(stream) as archive:
            names = ['revision.json', 'work/result.json']
            if record['variant'] != 'original':
                names.append('work/cases.json')
            if sorted(item.orig_filename for item in archive.infolist()) != sorted(names):
                raise ValueError('ZIP 항목 불일치')

            def member(name):
                raw = archive.read(name)
                if extracted is not None and raw != native.read_bytes(extracted / name):
                    raise ValueError(f'{path.name}: ZIP과 추출본 {name} 바이트 불일치')
                return native.parse_object(raw, name)

            expected = dict(pin, LINE=job['line'], RUNNER_OS=native.SYSTEMS[job['os']], RUNNER_ARCH=record['arch'],
                            GITHUB_REPOSITORY=record['repository'], GITHUB_SHA=record['commit'],
                            GITHUB_RUN_ID=record['run'], GITHUB_RUN_ATTEMPT=record['attempt'])
            summary, evidence = native.read_reports(member, record['variant'], expected, extracted)
    if summary['exit_code'] != job['maven_exit'] or summary['totals'] != job['totals']:
        raise ValueError('원장과 Maven 결과 불일치')
    return summary, evidence


def from_zips(source, run, attempt):
    if source.is_symlink() or not source.is_dir():
        raise ValueError('일반 ZIP 폴더 필요')
    pins = native.sources()
    record = approved(run, attempt, pins)
    for name, job in record['jobs'].items():
        summary, _ = read_job(source / f'{name}.zip', record, job, pins[job['line']])
        job['reactor'] = summary['reactor']
    return record


def archive(source, output, run, attempt):
    if output.suffix != '.json' or output.resolve().is_relative_to(source.resolve()):
        raise ValueError('입력 폴더 밖에 새 JSON 파일 필요')
    raw = provenance.encode(from_zips(source, run, attempt))
    with output.open('xb') as stream:
        stream.write(raw)
    return hashlib.sha256(raw).hexdigest()


def summary(record):
    lines = [
        f"# 호스팅 시험 복구 · {record['variant']} · 실행 {record['run']} · 시도 {record['attempt']}",
        '',
        '> 비공식 검증용 · 배포 금지 · 미서명 · HOLD',
        '',
        f"검증 커밋 `{record['commit']}` · {record['arch']} · 과거 집계이며 새 시험이 아니다.",
        '',
        '| OS | 계열 | 산출물 ID | Maven 종료 | 프로젝트 성공/실패/생략 | XML | 통과/전체 | 실패/오류/건너뜀 |',
        '| --- | --- | --- | ---: | --- | ---: | --- | --- |',
    ]
    for name in sorted(record['jobs']):
        job = record['jobs'][name]
        states, totals = job['reactor'], job['totals']
        lines.append(f"| {native.SYSTEMS[job['os']]} | {job['line']} | {job['id']} | {job['maven_exit']} | "
                     f"{states['SUCCESS']}/{states['FAILURE']}/{states['SKIPPED']} | {totals['xml']} | "
                     f"{totals['passed']}/{totals['tests']} | "
                     f"{totals['failures']}/{totals['errors']}/{totals['skipped']} |")
    return ('\n'.join(lines) + '\n').encode()


def check_digest(raw, digest):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('영수증 외부 SHA-256 불일치')


def verify(path, digest, run, attempt):
    folder = path.is_dir()
    if folder and (path.is_symlink() or {p.name for p in path.iterdir()} != {'receipt.json', 'summary.md'}):
        raise ValueError('복구 폴더 목록 불일치')
    receipt = path / 'receipt.json' if folder else path
    if receipt.is_symlink() or not receipt.is_file() or receipt.stat().st_size > 64 * 1024:
        raise ValueError('64 KiB 이내의 일반 영수증 파일 필요')
    raw = receipt.read_bytes()
    check_digest(raw, digest)
    saved = json.loads(raw, object_pairs_hook=provenance.unique_object)
    record = approved(run, attempt, native.sources())
    # 원장에 없는 reactor 집계만 영수증에서 읽는다. 나머지는 원장에서 재구성한다.
    for name, job in record['jobs'].items():
        states = saved['jobs'][name]['reactor']
        if (not isinstance(states, dict) or states.keys() != set(native.STATES) or
                any(type(n) is not int or n < 0 for n in states.values()) or
                sum(states.values()) != len(native.PROJECTS[job['line']]) or
                bool(states['FAILURE']) != bool(job['maven_exit']) or
                states['SKIPPED'] and not states['FAILURE']):
            raise ValueError('프로젝트 수 또는 Maven 종료 코드 불일치')
        job['reactor'] = states
    if raw != provenance.encode(record):
        raise ValueError('영수증 형식 또는 원장 불일치')
    if folder:
        report = path / 'summary.md'
        expected = summary(record)
        if (report.is_symlink() or not report.is_file() or report.stat().st_size != len(expected) or
                report.read_bytes() != expected):
            raise ValueError('복구 요약 불일치')
    return raw, record


def restore(source, output, digest, run, attempt):
    """ZIP이 남아 있으면 영수증을 재구성하고, 만료 후에는 보관한 영수증만 사용한다."""
    if source.is_dir():
        if output.resolve().is_relative_to(source.resolve()):
            raise ValueError('ZIP 폴더 밖에 새 복구 폴더 필요')
        record = from_zips(source, run, attempt)
        raw = provenance.encode(record)
        check_digest(raw, digest)
    else:
        raw, record = verify(source, digest, run, attempt)
    output.mkdir(mode=0o700)
    complete = False
    try:
        for name, data in (('receipt.json', raw), ('summary.md', summary(record))):
            with (output / name).open('xb') as stream:
                stream.write(data)
        verify(output, digest, run, attempt)
        complete = True
    finally:
        if not complete:
            shutil.rmtree(output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    save = commands.add_parser('archive', help='한 시도의 원본 ZIP에서 영수증 생성')
    save.add_argument('--input', type=Path, required=True, help='ZIP 폴더')
    save.add_argument('--output', type=Path, required=True, help='새 JSON 파일')
    recover = commands.add_parser('restore', help='별도 해시와 대조한 영수증·요약 복구')
    recover.add_argument('--input', type=Path, required=True, help='영수증 파일 또는 원본 ZIP 폴더')
    recover.add_argument('--output', type=Path, required=True, help='새 복구 폴더')
    check = commands.add_parser('verify', help='영수증 또는 복구본 대조')
    check.add_argument('--input', type=Path, required=True, help='영수증 파일 또는 복구 폴더')
    for command in (check, recover):
        command.add_argument('--digest', required=True, help='별도 보관한 영수증 SHA-256')
    for command in (save, check, recover):
        command.add_argument('--run', required=True, help='실행 ID')
        command.add_argument('--attempt', required=True, help='시도 번호')
    args = parser.parse_args(argv)
    try:
        if args.command == 'archive':
            digest = archive(args.input, args.output, args.run, args.attempt)
            print(f'영수증 SHA-256: {digest}')
        elif args.command == 'restore':
            restore(args.input, args.output, args.digest, args.run, args.attempt)
        else:
            verify(args.input, args.digest, args.run, args.attempt)
        print(f'실행 {args.run} · 시도 {args.attempt} · 자료 대조 완료 · 미서명 · HOLD')
    except (OSError, ValueError, KeyError, TypeError, csv.Error, BadZipFile, RecursionError):
        parser.exit(1, '자료 처리 실패: 입력 파일·원장·실행 시도·외부 해시와 출력 위치를 확인하세요.\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
