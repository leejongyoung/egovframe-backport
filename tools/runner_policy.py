"""자체 러너의 워크플로와 전용 그룹 접근 범위만 오프라인으로 대조한다."""

import argparse
import json
import re
from pathlib import Path

from .local_ci import CATALOG, ROOT, WORKFLOW, catalog_parity


REPOSITORY = 'leejongyoung/egovframe-backport'
CANDIDATE = 'isolated-catalog.yml'
GROUP = 'egovframe-catalog-jit'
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


def access_errors(access, sha):
    errors = []
    if not sha or not re.fullmatch('[0-9a-f]{40}', sha) or sha == '0' * 40:
        errors.append('검토한 전체 커밋 SHA 필요')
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
    errors = access_errors(access, sha)
    if not operator or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9-]{0,38}', operator):
        errors.append('소유자가 지정한 실행자 로그인 필요')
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
        raise ValueError('그룹 자료에 중복 JSON 키가 있습니다.')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--workflows', type=Path, default=(ROOT / WORKFLOW).parent, help='검토할 워크플로 디렉터리')
    parser.add_argument('--access', type=Path, help='그룹과 해당 접근 목록의 보관 JSON')
    parser.add_argument('--reviewed-sha', help='소유자가 별도로 검토한 전체 커밋 SHA')
    parser.add_argument('--operator', help='소유자가 지정한 실행자 로그인')
    args = parser.parse_args()
    try:
        access = json.loads(args.access.read_bytes(), object_pairs_hook=unique_keys) if args.access else None
        result = review(args.workflows, access, args.reviewed_sha, args.operator)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result['status'] == 'HOLD')


if __name__ == '__main__':
    raise SystemExit(main())
