"""Catalog 자체 러너 정책 또는 별도 수동 네이티브 요청을 오프라인으로 대조한다."""

import argparse
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from .local_ci import CATALOG, ROOT, WORKFLOW, catalog_parity


REPOSITORY = 'leejongyoung/egovframe-backport'
CANDIDATE = 'isolated-catalog.yml'
GROUP = 'egovframe-catalog-jit'
NATIVE = {
    'windows-sql': ('windows-2025', 'line43', 'github-hosted', 'dynamic-wfp'),
    'windows-vfs': ('windows-2025', 'line43', 'github-hosted', 'dynamic-wfp'),
    'windows-batch': ('windows-2025', 'line51', 'manual', 'offline'),
    'windows-unc': ('windows-2025', 'line51', 'manual', 'offline-loopback-egov-batch'),
    'macos-premain': ('macos-15-intel', 'line51', 'manual', 'sandbox-exec'),
    'macos-ai': ('macos-15-intel', 'line51', 'manual', 'sandbox-exec'),
}
# 임의 YAML 해석 대신 단일 작업의 검토한 전문만 허용한다. 실행 파일을 만들지 않는다.
HEADER = f"""name: Isolated Catalog

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  validate:
    if: >-
      github.repository == '{REPOSITORY}' && github.event.repository.private &&
      !github.event.repository.fork && github.actor == '{{operator}}' &&
      github.ref == 'refs/heads/main' && github.ref_protected && github.run_attempt == 1
    runs-on:
      group: {GROUP}
      labels: [self-hosted, linux, x64, jit]
    timeout-minutes: 5
"""


def policy_text(catalog, operator):
    catalog_parity(catalog, CATALOG)
    # 업로드하지 않고 VM 안에서 보고서 생성까지만 허용한다.
    start = catalog.index('    steps:\n')
    end = catalog.index('      - uses: actions/upload-artifact@', start)
    return HEADER.format(operator=operator) + catalog[start:end]


def identity_errors(sha, operator):
    errors = []
    if not sha or not re.fullmatch('[0-9a-f]{40}', sha) or sha == '0' * 40:
        errors.append('검토한 전체 커밋 SHA 필요')
    if not operator or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9-]{0,38}', operator):
        errors.append('소유자가 지정한 실행자 로그인 필요')
    return errors


def access_errors(access, sha):
    errors = []
    group = access.get('group') if isinstance(access, dict) else None
    if not isinstance(group, dict) or type(group.get('id')) is not int or group['id'] <= 0:
        return errors + ['전용 러너 그룹 자료 필요']
    if (group.get('name') != GROUP or group.get('default') is not False or group.get('inherited') is not False
            or group.get('visibility') != 'selected' or group.get('allows_public_repositories') is not False):
        errors.append('공유·기본·상속 그룹 금지, 비공개 저장소 개별 지정 필요')
    selected = f'{REPOSITORY}/.github/workflows/{CANDIDATE}@{sha}'
    if group.get('restricted_to_workflows') is not True or group.get('selected_workflows') != [selected]:
        errors.append('검토한 SHA의 전용 워크플로 하나만 그룹에 허용해야 함')
    url = f"https://api.github.com/orgs/{REPOSITORY.split('/')[0]}/actions/runner-groups/{group['id']}/repositories"
    page = access.get(url)
    if (group.get('selected_repositories_url') != url or not isinstance(page, dict)
            or type(page.get('total_count')) is not int or page['total_count'] != 1
            or not isinstance(page.get('repositories'), list) or len(page['repositories']) != 1):
        errors.append('같은 그룹의 단일 저장소 접근 목록 필요')
    else:
        repo = page['repositories'][0]
        if (not isinstance(repo, dict) or repo.get('full_name') != REPOSITORY
                or repo.get('private') is not True or repo.get('fork') is not False):
            errors.append('비공개 원본 저장소 외에는 허용하지 않음')
    return errors


def inventory(text):
    # 기존 저장소의 블록 표기만 요약한다. 이 결과로 작업을 허용하지 않는다.
    def keys(section):
        block = re.search(rf'^{section}:\n((?:[ \t#].*\n|\n)*)', text, re.MULTILINE)
        return re.findall(r'^  ([\w-]+):', block[1], re.MULTILINE) if block else []

    return {'events': keys('on'), 'jobs': keys('jobs'),
            'runs_on': re.findall(r'^    runs-on: *(.*)$', text, re.MULTILINE)}


def review(directory, access=None, sha=None, operator=None):
    if directory.resolve() != directory.absolute():
        raise ValueError('워크플로 디렉터리 링크 금지')
    errors = identity_errors(sha, operator) + access_errors(access, sha)
    rows = {}
    for path in sorted(directory.iterdir()):
        if path.suffix.lower() not in ('.yaml', '.yml'):
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'워크플로 일반 파일 필요: {path.name}')
        text = path.read_text(encoding='utf-8')
        row = rows[path.name] = inventory(text)
        if path.name == CANDIDATE:
            approved = policy_text((ROOT / WORKFLOW).read_text(encoding='utf-8'), operator)
            if text != approved:
                errors.append('전용 수동 조건·러너 그룹·Catalog 작업 전문 불일치')
            row['blocked_by'] = errors
        else:
            reasons = ['전용 Catalog 워크플로 아님']
            if row['events'] != ['workflow_dispatch']:
                reasons.append('수동 전용 아님')
            if f'      group: {GROUP}\n' not in text:
                reasons.append('전용 그룹 지정 없음')
            if path.name == 'native.yml':
                reasons.append('네이티브 실행기는 github-hosted 필수')
            row['blocked_by'] = reasons
    if CANDIDATE not in rows:
        errors.append(f'{CANDIDATE} 없음')
    return {'status': 'HOLD' if errors else 'STATIC_MATCH_ONLY', 'blocked_by': errors, 'workflows': rows}


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('입력 자료에 중복 JSON 키가 있습니다.')
    return result


def native_review(target, request=None, approved_digest=None, sha=None, operator=None):
    from .native_compare import sources

    system, line, route, isolation = NATIVE[target]
    expected = {
        'repository': REPOSITORY, 'target': target, 'route': route, 'os': system, 'arch': 'x64',
        'translated': False, 'line': line, 'source_commit': sources()[line]['commit'],
        'jdk': 8 if line == 'line43' else 17, 'isolation': isolation, 'disposable': True,
        'credentials': False, 'shared_cache': False, 'operator': operator, 'reviewed_sha': sha,
    }
    errors = identity_errors(sha, operator)
    if route != 'manual':
        errors.append('github-hosted 전용 실행기: 로컬 수동 요청 불가')
    if request is None:
        errors.append('수동 실행 요청서 없음')
    else:
        if request.resolve() != request.absolute() or not request.is_file():
            raise ValueError('수동 실행 요청서는 링크가 아닌 일반 파일이어야 합니다.')
        raw = request.read_bytes()
        if not approved_digest or hashlib.sha256(raw).hexdigest() != approved_digest:
            errors.append('소유자가 별도로 지정한 요청서 SHA-256 필요')
        data = json.loads(raw, object_pairs_hook=unique_keys)
        if not isinstance(data, dict) or data.keys() != expected.keys() | {'expires_utc'}:
            errors.append('요청서 필드 누락 또는 추가 입력')
        else:
            for key, value in expected.items():
                if type(data[key]) is not type(value) or data[key] != value:
                    errors.append(f'요청 조건 불일치: {key}')
            try:
                deadline = datetime.strptime(data['expires_utc'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=UTC)
            except (TypeError, ValueError):
                errors.append('UTC 기한 필요')
            else:
                if deadline <= datetime.now(UTC):
                    errors.append('검토 기한 경과')
    return {'status': 'HOLD' if errors else 'STATIC_MATCH_ONLY', 'blocked_by': errors,
            'required': expected, 'execution': 'HOLD', 'release': 'HOLD'}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--workflows', type=Path, help='검토할 워크플로 디렉터리')
    parser.add_argument('--native', choices=NATIVE, help='Catalog와 별개인 수동 실행 대상')
    parser.add_argument('--request', type=Path, help='수동 실행 요청 JSON')
    parser.add_argument('--approved-request-sha256', help='소유자가 별도로 지정한 요청서 지문')
    parser.add_argument('--access', type=Path, help='그룹과 해당 접근 목록의 보관 JSON')
    parser.add_argument('--reviewed-sha', help='소유자가 별도로 검토한 전체 커밋 SHA')
    parser.add_argument('--operator', help='소유자가 지정한 실행자 로그인')
    args = parser.parse_args()
    try:
        if args.native:
            if args.access or args.workflows:
                parser.error('Catalog 그룹·워크플로를 수동 실행 근거로 사용할 수 없습니다.')
            result = native_review(args.native, args.request, args.approved_request_sha256,
                                   args.reviewed_sha, args.operator)
        else:
            if args.request or args.approved_request_sha256 is not None:
                parser.error('수동 요청서에는 --native가 필요합니다.')
            access = json.loads(args.access.read_bytes(), object_pairs_hook=unique_keys) if args.access else None
            result = review(args.workflows or (ROOT / WORKFLOW).parent, access, args.reviewed_sha, args.operator)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result['status'] == 'HOLD')


if __name__ == '__main__':
    raise SystemExit(main())
