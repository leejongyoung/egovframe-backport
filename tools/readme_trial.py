"""공식 main 보관본에서 README 패치를 시험한다. --preflight만 공식 원격을 조회한다."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from . import briefs, catalog, publication, submission
from .document_reviews import regular_file
from .runtime_watch import BETA, BETA_COMMIT, MAIN, TREE

README_SHA256 = '1f25609aa863bc4afd5a4f7dd173c4cb45b4f0dda236595a22b1d17510714235'
PATCHED_TREE = 'e1549fcd07d7e90aa1b3e9eb149c6c56cd3a0d32'
UPSTREAM = 'https://github.com/eGovFramework/egovframe-runtime.git'
TOPIC = 'docs/503-maven-sources'
README_ONLY = re.compile(rb':100644 100644 [0-9a-f]{40} [0-9a-f]{40} M\0README\.md\0')
REQUIREMENTS = '## 요구사항\n'.encode()
SETUP = (b'<repositories>', b'<repository>', b'<url>https://maven.egovframe.go.kr/maven/</url>')


def git(*args, cwd=None, data=None):
    # 호출한 작업 트리·인덱스 설정을 물려받지 않고 부분 복제의 누락 객체도 가져오지 않는다.
    env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_REPLACE_OBJECTS='1',
               GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='')
    if cwd:
        env['GIT_CEILING_DIRECTORIES'] = str(Path(cwd).resolve().parent)
    if args[0] == 'ls-remote':
        env.update(GIT_ALLOW_PROTOCOL='https', GIT_TERMINAL_PROMPT='0')
    try:
        result = subprocess.run(['git', '--no-optional-locks', *args], cwd=cwd, env=env, input=data,
                                capture_output=True, timeout=20 if args[0] == 'ls-remote' else None)
    except subprocess.TimeoutExpired as exc:
        raise ValueError('공식 원격 참조 조회 시간 초과') from exc
    if result.returncode:
        raise ValueError(result.stderr.decode(errors='replace').strip())
    return result.stdout


def check_remote(refs):
    # 같은 트리라도 분기점은 다르다. contribution 등장이나 기본 브랜치 변경도 재검토한다.
    expected = [
        'ref: refs/heads/main\tHEAD',
        f'{MAIN}\tHEAD',
        f'{MAIN}\trefs/heads/main',
        f'{BETA_COMMIT}\trefs/heads/5.1.x',
        f'{BETA_COMMIT}\trefs/tags/{BETA}',
    ]
    if sorted(refs.splitlines()) != sorted(expected):
        raise ValueError('공식 원격 참조가 기준과 다릅니다. HEAD·main·contribution·5.1.x·태그를 재검토하세요.')


def check_upstream():
    # 저장된 조회 파일과 달리 매번 공식 주소에 직접 질의한다. 현재 저장소의 URL 치환도 적용하지 않는다.
    with TemporaryDirectory() as folder:
        refs = git('ls-remote', '--symref', UPSTREAM, 'HEAD', 'refs/heads/main', 'refs/heads/contribution',
                   'refs/heads/5.1.x', f'refs/tags/{BETA}', f'refs/tags/{BETA}^{{}}', cwd=folder)
    check_remote(refs.decode('ascii'))


def check_candidate(folder, readme, *, committed, base=MAIN, tree=PATCHED_TREE):
    def run(*args):
        return git('-c', 'core.fsmonitor=false', '-c', 'core.fileMode=true', *args, cwd=folder)

    if run('symbolic-ref', 'HEAD').strip() != f'refs/heads/{TOPIC}'.encode():
        raise ValueError(f'작업 브랜치가 {TOPIC}이 아닙니다.')
    if run('rev-parse', '--verify', 'refs/remotes/upstream/main').strip() != base.encode():
        raise ValueError('작업 사본의 upstream/main이 기준 커밋과 다릅니다.')
    head = run('rev-parse', '--verify', 'HEAD').strip()
    if committed:
        # 트리만 같으면 다른 분기점이나 중간 커밋·병합도 통과한다. 실제 커밋의 부모를 전부 본다.
        header = run('cat-file', 'commit', head).partition(b'\n\n')[0].splitlines()
        if [line for line in header if line.startswith(b'parent ')] != [b'parent ' + base.encode()]:
            raise ValueError('공식 main에서 직접 분기한 단일 커밋이 아닙니다.')
        if header[0] != b'tree ' + tree.encode():
            raise ValueError('제출할 커밋의 전체 트리가 검토한 결과와 다릅니다.')
    else:
        if head != base.encode():
            raise ValueError('패치를 적용한 HEAD가 기준 커밋과 다릅니다.')
        delta = run('diff-index', '--cached', '--raw', '-z', '--no-renames', '--no-abbrev', head, '--')
        if not README_ONLY.fullmatch(delta) or run('cat-file', 'blob', ':README.md') != readme:
            raise ValueError('준비한 인덱스가 검토한 README 단독 변경과 다릅니다.')
    status = run('status', '--porcelain=v1', '-z', '--untracked-files=all')
    if status != (b'' if committed else b'M  README.md\0'):
        raise ValueError('작업 사본에 추가 변경이나 미추적 파일이 있습니다.')
    return head.decode('ascii')


def check_base(commit, readme):
    if commit != MAIN:
        raise ValueError(f'보관본 main이 기준 커밋과 다릅니다: {commit}')
    if briefs.EXAMPLE[-1].encode() in readme:
        raise ValueError('이미 spring-webmvc 소스 JAR 링크가 있습니다.')
    if hashlib.sha256(readme).hexdigest() != README_SHA256:
        raise ValueError('README.md 원문 SHA-256 불일치: 기준을 다시 검토하세요.')


def expected_example(readme, patch):
    body = publication.patch_body(patch.decode().removesuffix('\n').split('\n'))
    if hashlib.sha256(patch).hexdigest() != submission.DRAFTS[publication.PATCH]:
        raise ValueError('검토용 ZIP에 지정한 패치와 다릅니다.')
    added = ''.join(line[1:] + '\n' for line in body if line.startswith('+')).encode()
    if added.count(b'\n') != 7 or readme.count(REQUIREMENTS) != 1:
        raise ValueError('예시 분량 또는 요구사항 제목을 확인하세요.')
    result = readme.replace(REQUIREMENTS, added + REQUIREMENTS)
    if any(result.count(marker) != 1 for marker in SETUP):
        raise ValueError('기존 Maven 저장소 설정이 없거나 중복됩니다.')
    return result


def check_rendered(before, after):
    heading = '<h2>요구사항</h2>'
    prefix, marker, suffix = before.partition(heading)
    changed, _, rest = after.partition(heading)
    if not marker or after.count(heading) != 1 or not changed.startswith(prefix) or suffix != rest:
        raise ValueError('요구사항 앞 예시 외에 렌더링 결과가 변경되었습니다.')
    # 전체 HTML이 아닌 새로 생긴 세 블록만 검사한다. 원문에 링크 문법만 있고
    # 코드나 인용문으로 렌더링되면 실제 목록과 그 안의 링크가 만들어지지 않는다.
    try:
        example = ET.fromstring(f'<section>{changed[len(prefix):]}</section>')
    except ET.ParseError as exc:
        raise ValueError('렌더링된 예시의 HTML을 읽을 수 없습니다.') from exc
    if ([block.tag for block in example] != ['p', 'ol', 'p']
            or example[0].findtext('strong/code') != briefs.MODULE
            or [item.tag for item in example[1]] != ['li', 'li']
            or '소스 JAR만으로는' not in (example[2].text or '')):
        raise ValueError('렌더링된 예시 제목·두 단계 번호 목록·주의 문구를 확인하세요.')
    labels = ('루트 POM', 'Spring Framework BOM 버전', '해당 BOM', '모듈 POM', '소스 JAR')
    links = [(a.text, a.get('href')) for a in example.iter('a')]
    if (links != list(zip(labels, briefs.EXAMPLE, strict=True))
            or [len(item.findall('a')) for item in example[1]] != [3, 2]):
        raise ValueError('렌더링된 단계별 링크의 위치·표시명·주소가 다릅니다.')


def apply_tree(git_dir, base, patch):
    # 원본은 대체 객체 저장소로만 읽고 새 blob·tree와 인덱스는 모두 임시 경로에 쓴다.
    with TemporaryDirectory() as folder:
        git('init', '--quiet', '--template=', '--object-format=sha1', cwd=folder)
        objects = (git_dir / 'objects').resolve(strict=True)
        (Path(folder) / '.git/objects/info/alternates').write_bytes(os.fsencode(objects) + b'\n')
        # read-tree만으로는 다른 파일의 blob이 누락된 보관본을 걸러낼 수 없다.
        try:
            sizes = git('ls-tree', '-r', '--format=%(objectsize)', base, cwd=folder)
        except ValueError as exc:
            raise ValueError(f'기준 트리의 파일 객체 확인 실패: {exc}') from exc
        git('read-tree', '-m', '-u', base, cwd=folder)
        git('apply', '--index', '--whitespace=error', '-', cwd=folder, data=patch)
        git('diff', '--cached', '--check', base, '--', cwd=folder)
        if git('diff-files', '--name-only', '-z', cwd=folder):
            raise ValueError('작업 트리와 적용 후 인덱스가 다릅니다.')
        tree = git('write-tree', cwd=folder).decode('ascii').strip()
        delta = git('diff-tree', '-r', '-z', '--raw', '--no-renames', '--no-abbrev', base, tree, cwd=folder)
        if not README_ONLY.fullmatch(delta):
            raise ValueError('루트 README.md 내용 외에 경로나 파일 모드가 변경되었습니다.')
        return (Path(folder) / 'README.md').read_bytes(), sizes.count(b'\n'), tree


def trial(git_dir, *, render=False):
    repo = f'--git-dir={git_dir}'
    commit = git(repo, 'rev-parse', '--verify', 'refs/heads/main').decode('ascii').strip()
    readme = git(repo, 'cat-file', 'blob', f'{MAIN}:README.md')
    check_base(commit, readme)
    if git(repo, 'rev-parse', '--verify', f'{MAIN}^{{tree}}').decode().strip() != TREE:
        raise ValueError('기준 커밋의 전체 트리가 다릅니다.')
    patch = regular_file(catalog.ROOT, publication.PATCH).read_bytes()
    expected = expected_example(readme, patch)
    result, count, tree = apply_tree(git_dir, TREE, patch)
    if result != expected or tree != PATCHED_TREE:
        raise ValueError('요구사항 직전의 예시 추가 외에 변경이 있습니다.')
    if render:
        try:
            from cmarkgfm import github_flavored_markdown_to_html as gfm
        except ImportError as exc:
            raise ValueError('--render에는 cmarkgfm이 필요합니다. contribution/readme-change.md를 참고하세요.') from exc
        check_rendered(gfm(readme.decode()), gfm(result.decode()))
    return result, count, tree


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--git-dir', required=True, type=Path, help='공식 실행환경 Git 객체 보관본 경로')
    parser.add_argument('--preview', action='store_true', help='요약 대신 변경본을 표준 출력에 기록')
    parser.add_argument('--render', action='store_true', help='cmarkgfm으로 변경 전후 HTML과 예시 링크 대조')
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--remote-refs', type=Path, help='공식 git ls-remote --symref 조회 결과 파일')
    source.add_argument('--preflight', action='store_true', help='렌더링 후 공식 GitHub 원격 참조 직접 조회')
    candidate = parser.add_mutually_exclusive_group()
    candidate.add_argument('--staged', type=Path, help='--preflight에서 커밋 전 작업 사본의 인덱스 대조')
    candidate.add_argument('--committed', type=Path, help='--preflight에서 커밋 후 작업 사본의 부모와 트리 대조')
    args = parser.parse_args()
    folder = args.staged or args.committed
    if folder and not args.preflight:
        parser.error('--staged 또는 --committed에는 --preflight가 필요합니다.')
    render = args.render or args.preflight
    try:
        if args.remote_refs is not None:
            check_remote(args.remote_refs.read_text(encoding='ascii'))
        result, count, tree = trial(args.git_dir, render=render)
        if folder:
            head = check_candidate(folder, result, committed=bool(args.committed))
        if args.preflight:
            check_upstream()
    except (OSError, ValueError) as exc:
        parser.exit(1, f'README 적용 시험 실패: {exc}\n')
    if args.preview:
        sys.stdout.buffer.write(result)
    else:
        if args.preflight:
            print('공식 원격 직접 조회 일치 · 공개 승인 아님')
            if folder:
                stage = '단일 커밋' if args.committed else '커밋 전 인덱스'
                print(f'{TOPIC} · {stage} 일치 · HEAD {head}')
            else:
                print('제출 작업 사본 미확인')
        else:
            print('원격 참조 파일 일치' if args.remote_refs is not None else '원격 참조 미확인')
        print(f'보관본 main {MAIN} · README.md +7/-0 · Maven 저장소 설정 1건')
        print(f'변경본 SHA-256: {hashlib.sha256(result).hexdigest()}')
        print(f'전체 파일 {count}개 · 나머지 {count - 1}개 동일 · 파일 모드 변경 0건')
        print(f'적용 후 Git 트리: {tree}')
        print('GFM 렌더링: 예시 외 동일 · 두 단계 HTTPS 링크 3+2개 일치' if render else '렌더링 미확인')


if __name__ == '__main__':
    main()
