"""같은 커밋·브랜치에서 요청한 워크플로와 이벤트별 최신 시도를 대조한다."""

import argparse
import json
import re
import sys
from pathlib import Path

from . import platform_results, provenance, weekly_health as actions

CHECKS = ('catalog.yml', 'verification.yml')
CONTROL_BRANCH = 'verify/phase11-runtime-controls'
MANUAL_JOBS = {
    'windows-tests.yml': ['windows'],
    'native.yml': [f'Original / {system} / {line}' for system in ('linux', 'macos', 'windows')
                   for line in ('line43', 'line51')],
    'runtime.yml': ['v4.3.2-Final / Temurin 8', 'v5.1.0-Beta-2 / Temurin 17'],
    'reproducibility.yml': ['Repeat / 5.1.0-Beta-2 original', 'Repeat / 4.3.2 MVC failure control',
                            'Repeat / 4.3.2 rebuilt validation'],
    'services.yml': [f'service ({name})' for name in ('mongodb', 'redis', 'cassandra', 'r2dbc', 'boot')],
}
TRIGGERS = {
    'push': (*CHECKS, 'native.yml'),
    'pull_request': CHECKS,
    'schedule': (*actions.SCHEDULE, 'weekly-health.yml'),
    'workflow_dispatch': (*actions.SCHEDULE, 'catalog.yml', 'platform.yml', 'evidence.yml', *MANUAL_JOBS),
}
RUN_FIELDS = ('id', 'run_attempt', 'head_sha', 'head_branch', 'path', 'event', 'created_at', 'status', 'conclusion')
JOB_FIELDS = ('id', 'run_id', 'run_attempt', 'head_sha', 'head_branch', 'name', 'status', 'conclusion')


def required_jobs():
    platform = [f"{system} / {profile} / Temurin {row['test_jdk']}"
                for profile, row in platform_results.baselines().items() for system in platform_results.SYSTEMS]
    return {**actions.required_jobs(), **MANUAL_JOBS, 'catalog.yml': ['validate'], 'platform.yml': [*platform, 'report'],
            'evidence.yml': ['release-evidence'], 'weekly-health.yml': ['health']}


def fetch_runs(commit):
    rows = []
    for page in range(1, 11):  # GitHub caps filtered run searches at 1,000 results.
        payload = actions.get(f'runs?head_sha={commit}&per_page=100&page={page}')
        if page == 1:
            total = payload['total_count']
        if type(total) is not int or not 0 <= total <= 1000 or payload['total_count'] != total:
            raise ValueError('실행 목록 크기 오류')
        for run in payload['workflow_runs']:
            row = {key: run[key] for key in RUN_FIELDS}
            for key in ('repository', 'head_repository'):
                row[key] = {'full_name': run[key]['full_name']} if run[key] else None
            rows.append(row)
        if len(rows) >= total or not payload['workflow_runs']:
            break
    return {'workflow_runs': rows, 'total_count': total}


def latest(payload, commit, branch, expected):
    wanted = {(f'.github/workflows/{workflow}', event): (workflow, event) for workflow, event in expected}
    latest_runs = {}
    seen = set()
    for run in actions.page(payload, 'workflow_runs'):
        key = wanted.get((run['path'], run['event']))
        if (not key or run['head_sha'] != commit or run['head_branch'] != branch
                or run['repository']['full_name'] != actions.REPO or not run['head_repository']
                or run['head_repository']['full_name'] != actions.REPO):
            continue
        identity = platform_results.identity(run['id'], run['run_attempt'], run['head_sha'])
        number, attempt = identity['run_id'], identity['run_attempt']
        if (number, attempt) in seen:
            raise ValueError('실행·시도 중복')
        seen.add((number, attempt))
        rank = actions.timestamp(run['created_at']), number, attempt
        if key not in latest_runs or rank > latest_runs[key][0]:
            latest_runs[key] = rank, run
    return {key: run for key, (_, run) in latest_runs.items()}


def fetch_jobs(run):
    payload = actions.get(f"runs/{run['id']}/attempts/{run['run_attempt']}/jobs?per_page=100")
    rows = [{key: job[key] for key in JOB_FIELDS} for job in actions.page(payload, 'jobs')]
    return {'total_count': len(rows), 'jobs': rows}


def job_evidence(workflow, run, payload, required):
    jobs = {}
    ids = set()
    problems = []
    for job in actions.page(payload, 'jobs'):
        if (any(type(job[key]) is not int or job[key] <= 0 for key in ('id', 'run_id', 'run_attempt'))
                or job['run_id'] != run['id'] or job['run_attempt'] != run['run_attempt']
                or job['head_sha'] != run['head_sha'] or job['head_branch'] != run['head_branch']):
            raise ValueError('작업 출처 불일치')
        name = job['name']
        if (name in jobs or job['id'] in ids
                or (name not in required and not actions.valid_selector(workflow, run['event'], job))):
            problems.append('예상 외 또는 중복 작업')
            continue
        jobs[name] = job
        ids.add(job['id'])
    evidence = []
    passed = 0
    for name in required:
        if name not in jobs:
            evidence.append(f'`{name}` 누락')
            continue
        job = jobs[name]
        issue = actions.problem(job)
        passed += not issue
        link = f"{actions.ACTIONS}/runs/{run['id']}/job/{job['id']}"
        evidence.append(f"[`{name}`]({link}) {issue or '성공'}")
    return f'{passed}/{len(required)}', '<br>'.join(evidence + problems), passed == len(required) and not problems


def report(commit, branch, expected, *, fixture=None, save_input=None):
    online = fixture is None
    if online:
        fixture = {'runs': fetch_runs(commit), 'jobs': {}}
    selected = latest(fixture['runs'], commit, branch, expected)
    plan = required_jobs()
    lines = ['## 커밋별 Actions 검증', '', f'`{actions.REPO}` · `{branch}` · `{commit}`', '',
             '| 워크플로 | 이벤트 | 실행 ID · 시도 | 실행 결과 | 성공/필수 | 작업 근거 |',
             '| --- | --- | --- | --- | --- | --- |']
    passed = 0
    for workflow, event in expected:
        prefix = f'| `{workflow}` | `{event}` |'
        required = plan[workflow]
        if workflow == 'native.yml' and branch == CONTROL_BRANCH:
            required = [name.replace('Original / ', 'Control / ') for name in required]
        run = selected.get((workflow, event))
        if not run:
            lines.append(f'{prefix} — | 실행 누락 | —/{len(required)} | — |')
            continue
        number, attempt = run['id'], run['run_attempt']
        link = f'[#{number} · {attempt}]({actions.ACTIONS}/runs/{number}/attempts/{attempt})'
        issue = actions.problem(run)
        try:
            if online:
                fixture['jobs'][str(number)] = fetch_jobs(run)
            count, evidence, ok = job_evidence(workflow, run, fixture['jobs'][str(number)], required)
        except actions.READ_ERRORS:
            count, evidence, ok = f'—/{len(required)}', '작업 목록 미확인: 출처·시도·응답 확인', False
        passed += ok and not issue
        lines.append(f"{prefix} {link} | {issue or '성공'} | {count} | {evidence} |")
    if save_input:
        provenance.save(save_input, fixture)
    lines.extend(['', f'**실행과 필수 작업 모두 성공: {passed}/{len(expected)}**'])
    return '\n'.join(lines), passed == len(expected)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--online', action='store_true', help=f'gh api로 {actions.REPO}만 읽기')
    source.add_argument('--input', type=Path, help='저장한 JSON으로 오프라인 집계')
    parser.add_argument('--save-input', type=Path, help='조회한 실행·작업 정보를 build/ 아래 JSON으로 저장')
    parser.add_argument('--commit', required=True, help='검증할 head SHA 40자리')
    parser.add_argument('--branch', required=True, help='검증할 head 브랜치')
    choices = [f'{workflow}:{event}' for event, workflows in TRIGGERS.items() for workflow in workflows]
    parser.add_argument('--expect', action='append', required=True, choices=choices, help='필수 워크플로:이벤트 (반복 가능)')
    args = parser.parse_args(argv)
    if not re.fullmatch('[0-9a-f]{40}', args.commit) or not re.fullmatch(r'[\w./-]+', args.branch):
        parser.error('전체 커밋 SHA와 브랜치(문자·숫자·_./-)를 확인하세요.')
    if len(set(args.expect)) != len(args.expect):
        parser.error('중복된 --expect 항목입니다.')
    if args.input and args.save_input:
        parser.error('--save-input은 --online 전용입니다.')
    expected = [tuple(item.split(':')) for item in args.expect]
    try:
        fixture = None
        if args.input:
            fixture = json.loads(args.input.read_bytes(), object_pairs_hook=provenance.unique_object)
            if not isinstance(fixture, dict):
                raise ValueError('입력 형식 오류')
        text, ok = report(args.commit, args.branch, expected, fixture=fixture, save_input=args.save_input)
    except actions.READ_ERRORS:
        print('집계 불가: 실행 목록·API 권한·입출력 파일·검증 계획을 확인하세요.', file=sys.stderr)
        return 2
    print(text)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
