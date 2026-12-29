"""지정한 Actions 실행·시도별 러너 작업 시간을 집계한다. 청구액은 추정하지 않는다."""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import provenance, weekly_health as actions

FIELDS = ('id', 'run_id', 'run_attempt', 'run_url', 'head_sha', 'status', 'conclusion',
          'started_at', 'completed_at', 'runner_id', 'runner_group_id')
IMAGE = re.compile(r'(?:ubuntu-(?:latest|[0-9]{2}\.[0-9]{2})|windows-(?:latest|[0-9]{4})|'
                   r'macos-(?:latest|[0-9]{2})(?:-intel)?|self-hosted)')


def identity(key):
    if not re.fullmatch('[1-9][0-9]*:[1-9][0-9]*', key):
        raise ValueError('실행 ID:시도 번호 필요')
    number, attempt = key.split(':')
    return int(number), int(attempt)


def fetch(key):
    number, attempt = identity(key)
    page = actions.get(f'runs/{number}/attempts/{attempt}/jobs?per_page=100')
    rows = []
    for job in actions.page(page, 'jobs'):
        row = {field: job[field] for field in FIELDS}
        if not isinstance(job['steps'], list) or not isinstance(job['labels'], list):
            raise ValueError('작업 단계·라벨 형식 오류')
        row['step_count'] = len(job['steps'])
        row['labels'] = sorted(label for label in job['labels'] if IMAGE.fullmatch(label))
        group = job['runner_group_name']
        row['runner_group_name'] = group if group in (None, '', 'GitHub Actions') else 'other'
        rows.append(row)
    return {'total_count': len(rows), 'jobs': rows}


def instant(value):
    if value is None:
        return None
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:Z|[+-][0-9]{2}:[0-9]{2})', value):
        raise ValueError('시간대를 포함한 초 단위 시각 필요')
    return actions.timestamp(value)


def classify(job, *, timed):
    runner, steps = job['runner_id'], job['step_count']
    group, group_id = job['runner_group_name'], job['runner_group_id']
    if (any(n is not None and (type(n) is not int or n < 0) for n in (runner, group_id))
            or type(steps) is not int or steps < 0 or group not in (None, '', 'GitHub Actions', 'other')):
        raise ValueError('러너 배정 정보 오류')
    status, result = job['status'], job['conclusion']
    if (status not in ('queued', 'waiting', 'pending', 'requested', 'in_progress', 'completed')
            or result not in (None, 'success', 'failure', 'cancelled', 'timed_out', 'neutral', 'skipped',
                              'action_required', 'stale', 'startup_failure')):
        raise ValueError('알 수 없는 작업 상태')
    if status != 'completed':
        return '미확인'
    if not runner and not steps and not group and not group_id:
        if result == 'skipped':
            return '건너뜀'
        if runner == 0 and result in ('failure', 'cancelled', 'action_required', 'timed_out', 'startup_failure'):
            return '미시작'
    if runner and steps and timed and result in ('success', 'failure', 'cancelled', 'timed_out', 'neutral'):
        return '실행'
    return '미확인'


def runner_key(job):
    labels = job['labels']
    if not isinstance(labels, list) or not all(IMAGE.fullmatch(label) for label in labels):
        raise ValueError('러너 라벨 형식 오류')
    if 'self-hosted' in labels:
        image = 'self-hosted'
    else:
        image = labels[0] if len(labels) == 1 else '기타'
    if not job['runner_id']:
        group = '—'
    elif job['runner_group_name'] == 'GitHub Actions':
        group = 'GitHub Actions'
    elif job['runner_group_id']:
        group = f"그룹 {job['runner_group_id']}"
    else:
        group = '미확인'
    return group, image


def report(fixture):
    if not isinstance(fixture, dict) or not fixture:
        raise ValueError('실행 목록 필요')
    lines = ['## Actions 작업 시간', '', '| 실행 · 시도 | 작업 | 그룹 | 라벨 | 구분 | API 시각 차(초) |',
             '| --- | --- | --- | --- | --- | ---: |']
    runs = ['', '| 실행 · 시도 | 실행 | 미시작 | 건너뜀 | 미확인 | 실행 구간(초) | 누적 초 | 작업별 올림 분 |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    seen = set()
    commits = {}
    groups = defaultdict(Counter)
    totals = Counter()
    for key in sorted(fixture, key=identity):
        number, attempt = identity(key)
        link = f'[{key}]({actions.ACTIONS}/runs/{number}/attempts/{attempt})'
        counts = Counter()
        first = last = None
        jobs = actions.page(fixture[key], 'jobs')
        if not jobs:
            raise ValueError('작업 목록 없음')
        for job in sorted(jobs, key=lambda row: row['id']):
            jid, sha = job['id'], job['head_sha']
            if (any(type(job[field]) is not int or job[field] <= 0 for field in ('id', 'run_id', 'run_attempt'))
                    or (job['run_id'], job['run_attempt']) != (number, attempt) or jid in seen
                    or job['run_url'] != f'https://api.github.com/repos/{actions.REPO}/actions/runs/{number}'
                    or not re.fullmatch('[0-9a-f]{40}', sha) or commits.setdefault(number, sha) != sha):
                raise ValueError('작업 출처 불일치 또는 중복')
            seen.add(jid)
            start, end = instant(job['started_at']), instant(job['completed_at'])
            timed = start is not None and end is not None
            kind = classify(job, timed=timed)
            seconds = None
            # 러너 배정 없이 건너뛴 작업의 API 시각은 역전될 수 있으며 실행 구간이 아니다.
            if timed and kind != '건너뜀':
                if end < start:
                    raise ValueError('작업 종료 시각 오류')
                seconds = int((end - start).total_seconds())
            group, image = runner_key(job)
            job_link = f'[{jid}]({actions.ACTIONS}/runs/{number}/job/{jid})'
            delta = seconds if seconds is not None else '—'
            lines.append(f'| {link} | {job_link} | {group} | {image} | {kind} | {delta} |')
            counts[kind] += 1
            if kind == '실행':
                first = min(first, start) if first else start
                last = max(last, end) if last else end
                usage = groups[group, image]
                usage['count'] += 1
                minutes = (seconds + 59) // 60
                for counter in (usage, counts):
                    counter['seconds'] += seconds
                    counter['minutes'] += minutes
        span = int((last - first).total_seconds()) if first else '—'
        runs.append(f"| {link} | {counts['실행']} | {counts['미시작']} | {counts['건너뜀']} | {counts['미확인']} | "
                    f"{span} | {counts['seconds']} | {counts['minutes']} |")
        totals.update(counts)
    lines.extend(runs)
    lines.extend(['', '| 실행한 그룹 | 라벨 | 작업 | 누적 초 | 작업별 올림 분 |', '| --- | --- | ---: | ---: | ---: |'])
    for (group, image), row in sorted(groups.items()):
        lines.append(f"| {group} | {image} | {row['count']} | {row['seconds']} | {row['minutes']} |")
    lines.extend([f"| 합계 | — | {totals['실행']} | {totals['seconds']} | {totals['minutes']} |", '',
                  f"미시작 {totals['미시작']} · 건너뜀 {totals['건너뜀']} · 미확인 {totals['미확인']} 작업은 제외했습니다.",
                  '작업별 올림은 비교용입니다. 청구 시간·단가·지출액은 미확인입니다.'])
    return '\n'.join(lines), not totals['미확인']


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--online', action='store_true', help=f'gh api로 {actions.REPO}의 작업 목록만 읽기')
    source.add_argument('--input', type=Path, help='저장한 JSON 전체를 오프라인 집계')
    parser.add_argument('--run', action='append', default=[], metavar='ID:ATTEMPT', help='조회할 실행:시도 (반복 가능)')
    parser.add_argument('--save-input', type=Path, help='조회한 메타데이터를 build/ 아래 새 JSON으로 저장')
    args = parser.parse_args(argv)
    if args.input and (args.run or args.save_input):
        parser.error('--run과 --save-input은 --online 전용입니다.')
    if args.online and (not args.run or len(args.run) != len(set(args.run))):
        parser.error('중복 없이 --run을 지정하세요.')
    try:
        if args.input:
            fixture = json.loads(args.input.read_bytes(), object_pairs_hook=provenance.unique_object)
        else:
            if args.save_input and args.save_input.exists():
                raise ValueError('기존 파일 덮어쓰기 금지')
            fixture = {key: fetch(key) for key in sorted(args.run, key=identity)}
        text, complete = report(fixture)
        if args.save_input:
            provenance.save(args.save_input, fixture)
    except actions.READ_ERRORS:
        print('집계 불가: 실행·시도, API 권한, 작업 목록·시각, 입출력 경로를 확인하세요.', file=sys.stderr)
        return 2
    print(text)
    return 0 if complete else 1


if __name__ == '__main__':
    sys.exit(main())
