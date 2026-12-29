"""원장에 등록한 호스팅 시험의 최소 집계를 오프라인으로 보관·복구·대조한다."""

import argparse
from contextlib import contextmanager
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat
from zipfile import BadZipFile, ZipFile

from . import native_compare as native, phase2, provenance


LEDGER = phase2.ROOT / 'verification/runtime/native/runs.csv'
HEADER = ('run', 'attempt', 'commit', 'artifact', 'id', 'zip_sha256', 'maven_exit',
          'xml', 'tests', 'passed', 'failures', 'errors', 'skipped')
ARTIFACT = re.compile(r'(original|control|diagnostic)-(linux|macos|windows)-(line43|line51)-([1-9][0-9]*)')
DIAGNOSTIC = {('windows', 'line43'), ('windows', 'line51'), ('macos', 'line51')}
# verification/retention.md에 별도 기록한 native-receipt-v1 해시. 입력 사본에서 계산하지 않는다.
HISTORY = {
    'original': (native.RUNS['original'], '08b97c607cedd736435e9bfe8ad26f6d34ff7a114b5272ec65582486b4c4dde0'),
    'control': (native.RUNS['control'], '10eaf2fe067ffee610dc5eb33b02addbdea0a750f4fc3b0d5a6c4af7069d9327'),
    'diagnostic': (native.DIAGNOSTIC, '2180ddcdba21bc9e2252ccb15e73affde590543a7079b82115944b1fd1c3d288'),
}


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


def independent_file(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f'{path.name}: 링크 없는 독립 파일 필요')
    return info


def read_job(path, record, job, pin, *, extracted=None):
    """검증한 한 ZIP에서 시험 결과와 사례를 읽고, 추출본을 주면 각 파일 바이트도 대조한다."""
    independent_file(path)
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


def from_zips(source, run, attempt, *, capture_ids=None):
    if source.is_symlink() or source.is_junction() or not source.is_dir():
        raise ValueError('일반 ZIP 폴더 필요')
    pins = native.sources()
    record = approved(run, attempt, pins)
    entries = {p.name for p in source.iterdir()}
    if {n for n in entries if n.lower().endswith('.zip')} != {f'{n}.zip' for n in record['jobs']}:
        raise ValueError('원장과 ZIP 목록 불일치')
    # ZIP만 옮긴 경우와 달리 내려받은 원본 묶음에서는 목록·추출본 일부만 무시하지 않는다.
    captured = capture_ids is not None and ('artifacts.json' in entries or not entries.isdisjoint(record['jobs']))
    if captured:
        native.check_inventory(source, record, capture_ids)
    if capture_ids is not None:
        native.hosted_conclusions(source, record['variant'], record)
    for name, job in record['jobs'].items():
        summary, _ = read_job(source / f'{name}.zip', record, job, pins[job['line']],
                              extracted=source / name if captured else None)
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
    if folder and (path.is_symlink() or path.is_junction() or
                   {p.name for p in path.iterdir()} != {'receipt.json', 'summary.md'}):
        raise ValueError('복구 폴더 목록 불일치')
    receipt = path / 'receipt.json' if folder else path
    if independent_file(receipt).st_size > 64 * 1024:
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
        if independent_file(report).st_size != len(expected) or report.read_bytes() != expected:
            raise ValueError('복구 요약 불일치')
    return raw, record


@contextmanager
def new_folder(output):
    output.mkdir(mode=0o700)
    complete = False
    try:
        yield
        complete = True
    finally:
        if not complete:
            shutil.rmtree(output)


def write_recovery(output, raw, record):
    for name, data in (('receipt.json', raw), ('summary.md', summary(record))):
        with (output / name).open('xb') as stream:
            stream.write(data)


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
    with new_folder(output):
        write_recovery(output, raw, record)
        verify(output, digest, run, attempt)


def original_pairs(captures, receipts):
    """세 시도의 ZIP 집계와 별도 보관 영수증을 서로 대체하지 않고 읽는다."""
    if captures is None or captures.keys() != HISTORY.keys() or receipts is None:
        raise ValueError('원본·대조군·진단과 보관 영수증 모두 필요')
    if len({p.resolve() for p in (*captures.values(), receipts)}) != len(HISTORY) + 1:
        raise ValueError('입력 폴더 재사용')
    expected = {f"{pin['id']}-{pin['attempt']}.json" for pin, _ in HISTORY.values()}
    if receipts.is_symlink() or receipts.is_junction() or {p.name for p in receipts.iterdir()} != expected:
        raise ValueError('보관 영수증 목록 불일치')
    capture_ids = set()
    for variant, (pin, digest) in HISTORY.items():
        run, attempt = pin['id'], pin['attempt']
        source = receipts / f'{run}-{attempt}.json'
        if not source.is_file():
            raise ValueError('보관 영수증 파일 필요')
        saved, receipt = verify(source, digest, run, attempt)
        if receipt['variant'] != variant or receipt['commit'] != pin['sha']:
            raise ValueError('실행 구분·커밋 불일치')
        record = from_zips(captures[variant], run, attempt, capture_ids=capture_ids)
        raw = provenance.encode(record)
        if raw != saved:
            raise ValueError('ZIP 집계와 보관 영수증 불일치')
        yield run, (raw, record), (saved, receipt)


def verify_all(root, captures=None, receipts=None):
    """여섯 복구 폴더를 대조하고 원본이 있으면 같은 세 시도의 입력까지 다시 읽는다."""
    expected = {f"{pin['id']}-{kind}" for pin, _ in HISTORY.values() for kind in ('zips', 'receipt')}
    if root.is_symlink() or root.is_junction() or {p.name for p in root.iterdir()} != expected:
        raise ValueError('전체 복구 폴더 목록 불일치')
    originals = None
    if captures is not None or receipts is not None:
        originals = {run: pair[0] for run, pair, _ in original_pairs(captures, receipts)}
    ids, hashes = set(), set()
    results = []
    for variant, (pin, digest) in HISTORY.items():
        run, attempt = pin['id'], pin['attempt']
        zips, receipt = root / f'{run}-zips', root / f'{run}-receipt'
        if not zips.is_dir() or not receipt.is_dir():
            raise ValueError('두 경로의 복구 폴더 필요')
        raw, record = verify(zips, digest, run, attempt)
        saved, _ = verify(receipt, digest, run, attempt)
        # verify가 각 요약을 영수증에서 재생성해 바이트 단위로 확인했다.
        if record['variant'] != variant or record['commit'] != pin['sha'] or raw != saved:
            raise ValueError('실행 구분·커밋 또는 두 복구본 불일치')
        if originals is not None and originals[run] != raw:
            raise ValueError('원본과 복구본 불일치')
        jobs = record['jobs']
        for job in jobs.values():
            if job['id'] in ids or job['zip_sha256'] in hashes:
                raise ValueError('산출물 ID 또는 ZIP 해시 재사용')
            ids.add(job['id'])
            hashes.add(job['zip_sha256'])
        passed = sum(job['maven_exit'] == 0 for job in jobs.values())
        results.append(f'{variant} · 실행 {run} · 시도 {attempt} · 영수증·요약 일치 · 당시 Maven 성공 {passed}/{len(jobs)}')
    return results


def restore_all(captures, receipts, output):
    """세 시도를 ZIP과 영수증에서 독립적으로 복구한다. 일부만 남기지 않는다."""
    target = output.resolve()
    if any(target.is_relative_to(path.resolve()) for path in (receipts, *captures.values())):
        raise ValueError('입력 폴더 밖에 새 복구 폴더 필요')
    with new_folder(output):
        for run, zips, receipt in original_pairs(captures, receipts):
            for kind, pair in (('zips', zips), ('receipt', receipt)):
                folder = output / f'{run}-{kind}'
                folder.mkdir(mode=0o700)
                write_recovery(folder, *pair)
        return verify_all(output)


class SinglePath(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f'{option_string}: 경로를 한 번만 지정하세요.')
        setattr(namespace, self.dest, values)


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
    batch = commands.add_parser('restore-all', help='과거 세 시도를 ZIP과 보관 영수증에서 각각 복구·대조')
    batch.add_argument('--output', type=Path, action=SinglePath, required=True, help='새 전체 복구 폴더')
    recheck = commands.add_parser('verify-all', help='과거 세 시도의 복구본 여섯 개 대조')
    recheck.add_argument('--input', type=Path, action=SinglePath, required=True, help='전체 복구 폴더')
    for command in (batch, recheck):
        for variant in HISTORY:
            command.add_argument(f'--{variant}', type=Path, action=SinglePath, required=command is batch,
                                 help='해당 시도의 원본 ZIP 폴더')
        command.add_argument('--receipts', type=Path, action=SinglePath, required=command is batch,
                             help='실행ID-시도번호.json 세 개가 있는 폴더')
    args = parser.parse_args(argv)
    try:
        if args.command in ('restore-all', 'verify-all'):
            captures = {key: getattr(args, key) for key in HISTORY if getattr(args, key) is not None}
            if (captures or args.receipts) and (len(captures) != len(HISTORY) or args.receipts is None):
                parser.error('원본 대조에는 --original --control --diagnostic --receipts 모두 필요합니다.')
            if args.command == 'restore-all':
                results = restore_all(captures, args.receipts, args.output)
            else:
                results = verify_all(args.input, captures or None, args.receipts)
            scope = '원본·복구본' if captures else '복구본만'
            print(*results, f'{scope} 자료 대조 완료 · 미서명 · HOLD', sep='\n')
            return 0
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
