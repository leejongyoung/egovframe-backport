"""Intel macOS AI core의 제한 시험을 보관 대조군 및 로컬 원본 반복과 구분해 판독한다."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tarfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from verification.runtime.controls.premain import intel as machine
from . import run


WORK = Path('build/phase15/22')


def compare_samples(archived, samples, limit):
    """호스팅은 미통과만 기록한다. 상태가 없는 회차를 통과로 보간하지 않는다."""
    observed = [case for case in samples if case is not None]
    comparisons = {}
    for variant, outcome in archived.items():
        known = outcome not in (None, 'no_issue_recorded')
        compared = len(observed) if known else 0
        comparisons[variant] = dict(
            compared=compared, missing_outcomes=len(samples) - compared,
            changed=sum(case['status'] != outcome for case in observed) if known else 0,
            missing_timing_pairs=len(samples))
    return dict(
        archived_missing_times=len(archived),
        local_missing_times=len(samples) - len(observed),
        local_method_seconds=[case['seconds'] if case else None for case in samples],
        local_method_at_or_above_call_limit=[
            i for i, case in enumerate(samples, 1) if case and case['seconds'] >= limit['seconds_per_call']],
        local_deadline_signals=[
            i for i, case in enumerate(samples, 1) if case and case['status'] == 'junit_timeout_signal'],
        versus_archived=comparisons)


def deadlines(history, limits, batch):
    """보관본에는 메서드별 경과 시간이 없다. 진단의 예외와 행까지 같은 Intel 회차만 센다."""
    result = {}
    for key, limit in limits.items():
        archived = {}
        for variant, record in history.items():
            issues = record['issues']
            if issues is None:
                archived[variant] = None
            elif key not in issues:
                archived[variant] = 'no_issue_recorded'
            else:
                row = issues[key]
                archived[variant] = 'junit_timeout_signal' if row['junit_timeout_signal'] else row['status']
        matches = None
        if (archived['diagnostic'] == 'junit_timeout_signal' and 'intel_environment' in batch
                and 'case_seconds' in batch):
            signal = history['diagnostic']['issues'][key]
            matches = [number for number, row in enumerate(batch['runs'], 1)
                       if row['evidence'].get(key) == signal]
        samples = [row.get('timed', {}).get(key) for row in batch.get('runs', ())]
        samples.extend([None] * (batch.get('planned', len(samples)) - len(samples)))
        result[key] = dict(limit, archived=archived, matching_intel_runs=matches,
                           samples=compare_samples(archived, samples, limit))
    return result


def assess(args):
    batch = {}
    if args.replay:
        batch, methods, limits = run.replay(args.replay)
        if args.baseline:
            batch['baseline'] = run.compare(run.replay(args.baseline)[0], batch)
    else:
        methods, limits = run.inputs(args.source)
    roots = (args.original, args.control, args.diagnostic)
    history = run.intel(roots, methods, limits)
    report = dict(decision='HOLD', revision=run.REVISION, inputs_sha256=run.INPUTS, archived_intel=history,
                  deadlines=deadlines(history, limits, batch), new_intel_runs=0)
    if batch:
        report['replay'] = batch
        report['replay_scope'] = 'local-intel' if 'intel_environment' in batch else 'reference-only'
    if args.preflight or args.runs:
        WORK.mkdir(parents=True, exist_ok=True)
        try:
            java, mvn, environment = machine.preflight(WORK.resolve(), args.repo, mockito=False)
        except machine.ReplayError as exc:
            report['preflight'] = dict(status='unavailable', reason=str(exc))
            return report, 2
        report['preflight'] = dict(status='ready', environment=environment)
        if args.runs:
            host = dict(intel_environment=environment, java_home_sha256=sha256(str(java).encode()).hexdigest(),
                        cpu=environment['cpu'], macos=environment['macos'], machine=environment['machine'],
                        java=environment['java'], javac=environment['java'])
            base, batch, _, _ = run.repeat(args.runs, WORK, java, mvn, host, args.repo)
            batch['decision'] = 'HOLD'
            with (base / 'summary.json').open('x', encoding='utf-8') as stream:
                json.dump(batch, stream, indent=2, sort_keys=True, allow_nan=False)
                stream.write('\n')
            report.update(summary=str(base.relative_to(Path.cwd()) / 'summary.json'),
                          new_intel_runs=len(batch['runs']), local=batch,
                          deadlines=deadlines(history, limits, batch))
    if batch and 'case_seconds' not in batch:
        return report, 2
    return report, int(any(row['status'] != 'passed' for row in batch.get('runs', ())))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for variant in ('original', 'control', 'diagnostic'):
        parser.add_argument('--' + variant, required=True, type=Path, help='macOS line51 ZIP 보관 폴더')
    parser.add_argument('--repo', type=Path, default=run.CACHE, help='읽기 전용 Beta-2 Maven 캐시')
    parser.add_argument('--source', type=Path, default=Path('build/phase7/source51'),
                        help='보관 ZIP 대조용 Beta-2 소스 (판독 시에는 해당 회차의 소스 사용)')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--replay', type=Path, help='기존 반복 폴더 판독. arm64는 참고 자료만 가능')
    mode.add_argument('--runs', type=int, choices=run.RUNS, help='Intel 실기에서 새로 실행할 직렬 회차 수')
    parser.add_argument('--baseline', type=Path, help='판독 시 동일 환경의 별도 반복 폴더')
    parser.add_argument('--preflight', action='store_true', help='시험 없이 Intel 로컬 실행 조건 확인')
    args = parser.parse_args()
    if args.baseline and not args.replay:
        parser.error('--baseline에는 --replay가 필요합니다.')
    if args.preflight and args.runs:
        parser.error('--runs는 사전 확인을 포함합니다. --preflight와 함께 지정하지 마세요.')
    try:
        report, status = assess(args)
        print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError, BadZipFile, machine.ReplayError,
            tarfile.TarError, subprocess.SubprocessError) as exc:
        parser.exit(2, f'Intel AI core 판독·실행 불가: {exc}\n')
    return status


if __name__ == '__main__':
    raise SystemExit(main())
