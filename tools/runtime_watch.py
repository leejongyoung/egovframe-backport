"""공식 실행환경의 브랜치·태그·릴리스를 고정 관측값과 대조한다."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from http.client import HTTPException
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from . import phase2
from .release_history import fetch

API = 'https://api.github.com/repos/eGovFramework/egovframe-runtime'
# 2026-12-29: 서로 다른 두 커밋이 같은 트리를 가리킨다. 배포 원장이 아닌 관측 기준이다.
MAIN = '89b47b26edfc57d2033fe04412ddd9e45960fd31'
BETA = 'v5.1.0-Beta-2'
BETA_COMMIT = '617153f5854ed707b93a3783f2b95743035460b1'
TREE = 'e243504ce9e6cde056ee5866a3275cf84ab685c1'
# 주석 태그도 태그 객체가 아니라 최종 커밋 기준. 당시 공개 릴리스명은 태그와
# 일치했고 Beta를 포함해 모두 prerelease=false였다.
TAGS = {
    BETA: BETA_COMMIT,
    'v5.1.0-Beta': 'cd9938f5471a0f17afc8fbb234b15703f1d8f918',
    'v5.0.2-Final': '8f47a567ec4a8d3969f423c195115648cf562ae0',
    'v5.0.1-Final': '616317435d44270314dfdbe0d3453b42b57e0299',
    'v5.0.0-Final': 'caf2bd2e6cb7446831dad17bb56b124a2908428c',
    'v4.3.2-Final': '34c80d0f2c1dd6aaa491481e27a9961fa7222fb9',
    'v4.3.1-Final': '5454aa0501e17b2683617d5f80e60d9ece67e0c3',
    'v4.3.0-Final': '7db5b2f81e19424710e7ae3a08a19a729c0bbf04',
    'v4.2.0-Final': 'bba5db174340d84105f82944fc496362a98b0ba1',
    'v4.1.0-Final': '6cdfb80f92f32338ccd780bf205fa985dcc0a75a',
    'v4.0.0-Final': 'ab5bef1981abbff9ebd31929602e6f44b98d8932',
    'v3.10.0': 'a4b35d692ab1289d3f28b82afa43ed12a29497cb',
    'v3.9.0': '0aeb293b4b9e79389d37e917af32cb49feb228dc',
}
BRANCHES = {
    'main': MAIN,
    '5.1.x': BETA_COMMIT,
    '5.0.x': 'b7272f25550c9f4836ed901241ac72eec7b0cab1',
    '4.3.x': TAGS['v4.3.2-Final'],
    '4.2.x': 'a90b32cdab32ce1aff9860c7e8cdce2fc83a4d52',
    '4.1.x': '221235e1de6ffbb7b8fa23e4e44894c96501b4c5',
    '4.0.x': TAGS['v4.0.0-Final'],
    '3.10.x': TAGS['v3.10.0'],
    '3.9.x': '82d244ccccd7abd9195adcd3c4df9e9d09df7e73',
}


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
        if kind == 'releases':
            if row['draft'] is not False or not isinstance(row['prerelease'], bool):
                raise ValueError('공개 릴리스 상태 오류')
            datetime.strptime(row['published_at'], '%Y-%m-%dT%H:%M:%SZ')
            name, value = row['tag_name'], (row['published_at'], row['prerelease'])
        else:
            name, value = row['name'], sha(row['commit']['sha'])
        if not isinstance(name, str) or not name or name in result:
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


def moved(before, after):
    return sorted(name for name, commit in before.items() if name in after and after[name] != commit)


def final_5_1(tags, releases, prereleases):
    def names(refs):
        return sorted(name for name in refs if re.fullmatch(r'v5\.1\.[0-9]+-Final', name))

    return {'tags': names(tags), 'releases': names(releases),
            'paired': names((tags.keys() & releases.keys()) - prereleases)}


BUILD_TAGS = ('v4.3.2-Final', 'v5.1.0-Beta', BETA)


def build_sources(tags, commit, tree):
    sources = {}
    for tag in BUILD_TAGS:
        if tag not in tags:
            continue  # 누락은 drift.missing_tags에 남긴다.
        revision = tags[tag]
        data = get(f'/git/commits/{revision}')
        if data['sha'] != revision:
            raise ValueError(f'{tag}: 태그와 커밋 응답 불일치')
        root = sha(data['tree']['sha'])
        if revision == commit and root != tree:
            raise ValueError(f'{tag}: 같은 커밋의 트리 불일치')
        sources[tag] = {'commit': revision, 'tree': root,
                        'same_head_commit': revision == commit, 'same_head_tree': root == tree}
    return sources


def archived_sources(archive, sources):
    def git(*args):
        return subprocess.check_output(['git', '--no-replace-objects', '-C', archive, *args])

    pins = {}
    for row in phase2.rows(phase2.ROOT / 'artifacts/releases.csv', ('tag', 'commit', 'sha256')):
        tag = row['tag']
        if tag in pins:
            raise ValueError(f'{tag}: 중복된 원장 태그')
        pins[tag] = row
    result = {}
    for tag in BUILD_TAGS:
        revision, tree = git('show', '-s', '--format=%H %T', f'refs/tags/{tag}^{{commit}}').decode().split()
        if revision != TAGS[tag] or revision != pins[tag]['commit']:
            raise ValueError(f'{tag}: 보관 커밋과 고정값 불일치')
        digest = hashlib.sha256(git('show', f'{revision}:pom.xml')).hexdigest()
        if digest != pins[tag]['sha256']:
            raise ValueError(f'{tag}: 보관 POM과 원장 불일치')
        current = sources.get(tag)
        if current and current['commit'] == revision and current['tree'] != tree:
            raise ValueError(f'{tag}: 같은 커밋의 공개·보관 트리 불일치')
        result[tag] = {'commit': revision, 'tree': sha(tree), 'pom_sha256': digest}
    return result


def observe():
    branch = get('')['default_branch']
    ref = get('/branches/' + quote(branch, safe=''))
    if ref['name'] != branch:
        raise ValueError('기본 브랜치 불일치')
    commit = sha(ref['commit']['sha'])
    tree = sha(ref['commit']['commit']['tree']['sha'])
    branches = listing('branches')
    if branches.get(branch) != commit:
        raise ValueError('기본 브랜치와 목록의 커밋 불일치')
    tags = listing('tags')
    records = listing('releases')
    releases = {name: published for name, (published, _) in records.items()}
    prereleases = {name for name, (_, pre) in records.items() if pre}
    latest = get('/releases/latest')['tag_name']
    if latest not in releases or latest in prereleases:
        raise ValueError('최신 릴리스와 공개 목록 불일치')
    # GitHub compare의 파일 목록은 공통 조상 기준이다. 양 끝의 Git 트리를 직접 비교한다.
    delta = changes(files(TREE), files(tree)) if tree != TREE else changes({}, {})
    drift = {'default_branch_changed': branch != 'main', 'commit_changed': commit != MAIN,
             'tree_changed': tree != TREE, 'beta_tag_moved': BETA in tags and tags[BETA] != BETA_COMMIT,
             'added_branches': sorted(name for name in branches if name not in BRANCHES
                                      and not name.startswith('dependabot/')),
             'missing_branches': sorted(BRANCHES.keys() - branches.keys()),
             'moved_branches': moved(BRANCHES, branches),
             'added_tags': sorted(tags.keys() - TAGS.keys()), 'missing_tags': sorted(TAGS.keys() - tags.keys()),
             'moved_tags': moved(TAGS, tags),
             'added_releases': sorted(releases.keys() - TAGS.keys()),
             'missing_releases': sorted(TAGS.keys() - releases.keys()),
             'prerelease_changed': sorted(prereleases & TAGS.keys()), 'latest_release_changed': latest != BETA}
    return {'baseline': {'main': MAIN, BETA: BETA_COMMIT, 'shared_tree': TREE,
                         'branches': BRANCHES, 'tags': TAGS, 'latest_release': BETA},
            'head': {'branch': branch, 'commit': commit, 'tree': tree}, 'drift': drift,
            'changes': delta, 'branches': branches, 'tags': tags, 'releases': releases,
            'build_sources': build_sources(tags, commit, tree),
            'prereleases': sorted(prereleases), 'latest_release': latest,
            'final_5_1': final_5_1(tags, releases, prereleases)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--online', required=True, action='store_true', help='GitHub 공개 API 조회 허용')
    parser.add_argument('--strict', action='store_true', help='관측 기준과 차이가 있으면 1로 종료')
    parser.add_argument('--archive', type=Path, help='보관한 실행환경 Git 저장소의 커밋·트리·루트 POM 대조')
    args = parser.parse_args(argv)
    try:
        result = observe()
        if args.archive is not None:
            result['archived_sources'] = archived_sources(args.archive, result['build_sources'])
    except (OSError, HTTPException, subprocess.CalledProcessError, ValueError, KeyError, TypeError, RecursionError) as exc:
        parser.error(str(exc))
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
    print()
    return int(args.strict and any(result['drift'].values()))


if __name__ == '__main__':
    raise SystemExit(main())
