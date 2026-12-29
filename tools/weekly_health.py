"""main의 주간 예약 실행과 필수 작업의 완료 여부를 점검한다."""

import argparse
import csv
import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

from . import jdks, matrix
from .provenance import unique_object

REPO = 'leejongyoung/egovframe-backport'
ACTIONS = f'https://github.com/{REPO}/actions'
KST = timezone(timedelta(hours=9))
WEEK = timedelta(weeks=1)
GRACE = timedelta(hours=3)
# Monday in Korea, including the two Sunday UTC schedules.
SCHEDULE = {'upstream.yml': (7, 17), 'advisories.yml': (8, 27),
            'verification.yml': (9, 17), 'web-sample.yml': (9, 47)}


def required_jobs():
    with jdks.MATRIX.open(encoding='utf-8', newline='') as stream:
        plan = (matrix.Run(**row) for row in csv.DictReader(stream))
        java = [f'{run.profile} / JDK {run.test_jdk} / {run.tool.lower()}'
                for run in plan if run.scope != 'excluded']
    return {'upstream.yml': ['observe'], 'advisories.yml': ['disclosures'],
            'verification.yml': [*java, 'matrix-report'], 'web-sample.yml': ['board']}


def timestamp(value):
    instant = datetime.fromisoformat(value)
    if instant.tzinfo is None:
        raise ValueError('시간대 필요')
    return instant.astimezone(KST)


def get(endpoint):
    result = subprocess.run(['gh', 'api', '--hostname', 'github.com', '--method', 'GET',
                             f'repos/{REPO}/actions/{endpoint}'],
                            check=True, capture_output=True, timeout=20)
    return json.loads(result.stdout, object_pairs_hook=unique_object)


def page(payload, key):
    rows = payload[key]
    if (not isinstance(rows, list) or type(payload['total_count']) is not int
            or payload['total_count'] != len(rows) or not all(isinstance(row, dict) for row in rows)):
        raise ValueError('응답이 불완전합니다.')
    return rows


def workflow_info(workflow, now, fixture):
    if fixture is None:
        info = get(f'workflows/{workflow}')
        registered = timestamp(info['created_at'])
        state = info.get('state')
    else:
        dates = fixture.get('created_at', {})
        if not isinstance(dates, dict):
            raise ValueError('등록 시각 목록 오류')
        registered = timestamp(dates[workflow]) if workflow in dates else None
        states = fixture.get('state')
        state = states.get(workflow) if isinstance(states, dict) else None
    if registered is not None and registered > now:
        raise ValueError('등록 시각이 조회 시각보다 늦습니다.')
    return registered, state


def latest_runs(workflow, start, now, fixture):
    if fixture is None:
        since = start.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        query = urlencode({'event': 'schedule', 'branch': 'main', 'created': f'>={since}', 'per_page': 100})
        payload = get(f'workflows/{workflow}/runs?{query}')
    else:
        payload = fixture['runs'][workflow]
    latest = {}
    for run in page(payload, 'workflow_runs'):
        if run['event'] != 'schedule' or run['head_branch'] != 'main':
            continue
        created = timestamp(run['created_at'])
        if not start <= created <= now:
            continue
        if any(type(run[key]) is not int or run[key] <= 0 for key in ('id', 'run_attempt')):
            raise ValueError('실행 번호 오류')
        due = start + ((created - start) // WEEK) * WEEK
        if due not in latest or (created, run['id']) > (latest[due][0], latest[due][1]['id']):
            latest[due] = created, run
    return latest


def problem(record):
    status = record.get('status')
    if status in ('queued', 'pending', 'requested', 'waiting'):
        return f'미완료({status}): 러너 배정·승인 대기 확인'
    if status != 'completed':
        return '미완료'
    conclusion = record.get('conclusion')
    if conclusion == 'success':
        return ''
    if conclusion in ('failure', 'cancelled', 'timed_out', 'skipped', 'neutral', 'stale', 'action_required'):
        return f'실패({conclusion})'
    return '결론 미확인'


def valid_selector(workflow, event, job):
    # PR 경로 판정은 Java 검증 8건에 포함하지 않는다. 도입 전 실행에는 이 작업이 없다.
    conclusion = 'success' if event == 'pull_request' else 'skipped'
    return (workflow == 'verification.yml' and job['name'] == 'select-java'
            and job['status'] == 'completed' and job['conclusion'] == conclusion)


def job_problems(workflow, run, expected, fixture):
    number, attempt = run['id'], run['run_attempt']
    if fixture is None:
        payload = get(f'runs/{number}/attempts/{attempt}/jobs?per_page=100')
    else:
        payload = fixture['jobs'][str(number)]
    seen = set()
    issues = []
    for job in page(payload, 'jobs'):
        if (type(job['run_id']) is not int or type(job['run_attempt']) is not int
                or job['run_id'] != number or job['run_attempt'] != attempt):
            raise ValueError('다른 실행의 작업입니다.')
        name = job['name']
        if name in seen or (name not in expected and not valid_selector(workflow, run['event'], job)):
            issues.append('예상 외 또는 중복 작업')
            continue
        seen.add(name)
        if name in expected and (reason := problem(job)):
            issues.append(f'`{name}` {reason}')
    issues.extend(f'`{name}` 누락' for name in expected if name not in seen)
    return issues


# Never copy API bodies, CLI diagnostics or unrecognized job names into the summary.
READ_ERRORS = (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError, OverflowError, RecursionError)


def report(now, weeks=1, *, fixture):
    now = now.astimezone(KST)
    monday = now - timedelta(days=now.weekday())
    jobs = required_jobs()
    source = 'GitHub API' if fixture is None else '오프라인 입력'
    lines = ['## 주간 예약 실행 점검', '', f'{source} · `main` · `schedule` · {now:%Y-%m-%d %H:%M} KST', '',
             '| 작업 | 예약(KST) | 실행 · 시도 · 생성(KST) | 결과와 확인할 항목 |', '| --- | --- | --- | --- |']
    failed = before_registration = 0
    alerts = []
    for workflow, (hour, minute) in SCHEDULE.items():
        due = monday.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if due > now:
            due -= WEEK
        url = f'{ACTIONS}/workflows/{workflow}'
        link = f'[{workflow}]({url}?query=event%3Aschedule+branch%3Amain)'
        try:
            registered, state = workflow_info(workflow, now, fixture)
        except READ_ERRORS:
            registered = state = None
        if state != 'active':
            if state in ('disabled_manually', 'disabled_inactivity', 'disabled_fork', 'deleted'):
                reason = f'비활성({state}): 기본 브랜치의 파일과 비활성 사유 확인'
            else:
                reason = '상태 미확인: 워크플로 조회 권한·API 응답 확인'
            alerts.append(f'- [{workflow}]({url}) {reason}')
        try:
            runs = latest_runs(workflow, due - (weeks - 1) * WEEK, now, fixture)
        except READ_ERRORS:
            runs = None
        for index in range(weeks):
            slot = due - index * WEEK
            execution = '—'
            if runs is None:
                issues = ['실행 목록 미확인: 권한·API 응답 확인']
            elif slot not in runs:
                if registered is not None and slot < registered:
                    before_registration += 1
                    lines.append(f'| {link} | {slot:%Y-%m-%d %H:%M} | — | 등록 전: {registered:%Y-%m-%d %H:%M} 등록 |')
                    continue
                if registered is None and state is None:
                    issues = ['등록 시각 미확인: 워크플로 조회 권한·API 응답 확인']
                elif now < slot + GRACE:
                    issues = [f'생성 대기: {slot + GRACE:%H:%M} 이후 재확인']
                else:
                    issues = ['예약 누락: 기본 브랜치·활성 상태·지연 확인']
            else:
                created, run = runs[slot]
                number, attempt = run['id'], run['run_attempt']
                execution = f'[#{number}]({ACTIONS}/runs/{number}) · {attempt} · {created:%m-%d %H:%M}'
                reason = problem(run)
                issues = [f'실행 {reason}'] if reason else []
                if attempt > 1:
                    issues.append(f'재실행: [최초 시도 확인]({ACTIONS}/runs/{number}/attempts/1)')
                try:
                    issues.extend(job_problems(workflow, run, jobs[workflow], fixture))
                except READ_ERRORS:
                    issues.append('작업 목록 미확인: 실행·시도 번호와 조회 권한·API 응답 확인')
            if issues:
                failed += 1
            result = ' · '.join(issues) or f'성공: 작업 {len(jobs[workflow])}개 완료'
            lines.append(f'| {link} | {slot:%Y-%m-%d %H:%M} | {execution} | {result} |')
    expected = len(SCHEDULE) * weeks - before_registration
    verdict = f'확인 필요: {failed}/{expected}' if expected else '예약 실행 확인 대상 없음'
    lines.extend(['', f'**{verdict}** · 등록 전 {before_registration}건 · 수동 실행은 제외합니다.', '',
                  f'**현재 활성 워크플로: {len(SCHEDULE) - len(alerts)}/{len(SCHEDULE)}**', *alerts, '',
                  f'[대응 절차](https://github.com/{REPO}/blob/main/verification/health.md) · '
                  '실행 링크에서 실패 단계·대기 상태와 경고를 확인하세요. 산출물 검증은 별도입니다.'])
    return '\n'.join(lines), expected > 0 and failed == 0 and not alerts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--online', action='store_true', help=f'gh api로 {REPO}의 워크플로 상태·실행·작업 조회 허용')
    source.add_argument('--input', type=Path, help='저장한 워크플로 상태·실행·작업 JSON으로 오프라인 점검')
    parser.add_argument('--weeks', type=int, choices=range(1, 5), default=1, help='최근 예약 주 수(기본 1)')
    args = parser.parse_args(argv)
    fixture = None
    if args.online:
        now = datetime.now(KST)
    else:
        try:
            fixture = json.loads(args.input.read_bytes(), object_pairs_hook=unique_object)
            now = timestamp(fixture['now'])
        except READ_ERRORS:
            print('오프라인 입력 파일·JSON 형식·now 시간대를 확인하세요.', file=sys.stderr)
            return 2
    text, ok = report(now, args.weeks, fixture=fixture)
    print(text)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
