"""공식 실행환경의 기본 브랜치·태그·릴리스를 고정 관측값과 대조한다."""

import argparse
import json
import re
import sys
from http.client import HTTPException
from pathlib import PurePosixPath
from urllib.parse import quote

from .release_history import fetch

API = 'https://api.github.com/repos/eGovFramework/egovframe-runtime'
# 2026-12-29: 서로 다른 두 커밋이 같은 트리를 가리킨다. 배포 원장이 아닌 관측 기준이다.
MAIN = '89b47b26edfc57d2033fe04412ddd9e45960fd31'
BETA = 'v5.1.0-Beta-2'
BETA_COMMIT = '617153f5854ed707b93a3783f2b95743035460b1'
TREE = 'e243504ce9e6cde056ee5866a3275cf84ab685c1'
OBSERVED = {BETA, 'v5.1.0-Beta', 'v5.0.2-Final', 'v5.0.1-Final', 'v5.0.0-Final',
            'v4.3.2-Final', 'v4.3.1-Final', 'v4.3.0-Final', 'v4.2.0-Final', 'v4.1.0-Final',
            'v4.0.0-Final', 'v3.10.0', 'v3.9.0'}


def get(path):
    return json.loads(fetch(API + path, 'application/json'))


def sha(value):
    if not re.fullmatch('[0-9a-f]{40}', value):
        raise ValueError('Git 객체 ID 형식 오류')
    return value


def listing(kind):
    rows = get(f'/{kind}?per_page=100')
    if not isinstance(rows, list) or not 0 < len(rows) < 100:
        raise ValueError(f'{kind}: 목록 누락 또는 한 페이지로 확인 불가')
    result = {}
    for row in rows:
        if kind == 'tags':
            name, value = row['name'], sha(row['commit']['sha'])
        else:
            name, value = row['tag_name'], row['published_at']
        if not isinstance(name, str) or not name or name in result or not value:
            raise ValueError(f'{kind}: 이름·값 누락 또는 중복')
        result[name] = value
    return result


def files(tree):
    data = get(f'/git/trees/{tree}?recursive=1')
    if data['sha'] != tree or data['truncated'] is not False or not isinstance(data['tree'], list):
        raise ValueError('트리 불일치 또는 목록 잘림')
    entries = {}
    for entry in data['tree']:
        if entry['type'] != 'tree':
            entries[entry['path']] = (entry['mode'], sha(entry['sha']))
    return entries


def changes(before, after):
    added = after.keys() - before.keys()
    removed = before.keys() - after.keys()
    modified = {path for path in before.keys() & after.keys() if before[path] != after[path]}
    modules, docs, poms = set(), [], []
    for name in sorted(added | removed | modified):
        path = PurePosixPath(name)
        if path.name == 'pom.xml':
            poms.append(name)
        if (path.suffix.lower() in {'.md', '.adoc', '.rst'} or path.stem.upper() in {'LICENSE', 'NOTICE'}
                or name.startswith(('docs/', '.github/ISSUE_TEMPLATE/'))):
            docs.append(name)
        for parent in path.parents:
            if parent.parts and (f'{parent}/pom.xml' in before or f'{parent}/pom.xml' in after):
                modules.add(str(parent))
                break
    return {'added': sorted(added), 'removed': sorted(removed), 'modified': sorted(modified),
            'modules': sorted(modules), 'documents': docs, 'poms': poms}


def observe():
    branch = get('')['default_branch']
    ref = get('/branches/' + quote(branch, safe=''))
    if ref['name'] != branch:
        raise ValueError('기본 브랜치 불일치')
    commit = sha(ref['commit']['sha'])
    tree = sha(ref['commit']['commit']['tree']['sha'])
    tags = listing('tags')
    releases = listing('releases')
    # GitHub compare의 파일 목록은 공통 조상 기준이다. 양 끝의 Git 트리를 직접 비교한다.
    delta = changes(files(TREE), files(tree)) if tree != TREE else changes({}, {})
    drift = {'default_branch_changed': branch != 'main', 'commit_changed': commit != MAIN,
             'tree_changed': tree != TREE, 'beta_tag_moved': BETA in tags and tags[BETA] != BETA_COMMIT,
             'added_tags': sorted(tags.keys() - OBSERVED), 'missing_tags': sorted(OBSERVED - tags.keys()),
             'added_releases': sorted(releases.keys() - OBSERVED), 'missing_releases': sorted(OBSERVED - releases.keys())}
    return {'baseline': {'main': MAIN, BETA: BETA_COMMIT, 'shared_tree': TREE},
            'head': {'branch': branch, 'commit': commit, 'tree': tree}, 'drift': drift,
            'changes': delta, 'tags': tags, 'releases': releases}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--online', required=True, action='store_true', help='GitHub 공개 API 조회 허용')
    parser.add_argument('--strict', action='store_true', help='관측 기준과 차이가 있으면 1로 종료')
    args = parser.parse_args(argv)
    try:
        result = observe()
    except (OSError, HTTPException, ValueError, KeyError, TypeError, RecursionError) as exc:
        parser.error(str(exc))
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
    print()
    return int(args.strict and any(result['drift'].values()))


if __name__ == '__main__':
    raise SystemExit(main())
