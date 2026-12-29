"""보관한 공식 main의 README 패치를 임시 사본에서만 시험한다 (오프라인)."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import briefs, catalog, publication, submission
from .document_reviews import regular_file
from .runtime_watch import MAIN

README_SHA256 = '1f25609aa863bc4afd5a4f7dd173c4cb45b4f0dda236595a22b1d17510714235'
REQUIREMENTS = '## 요구사항\n'.encode()
SETUP = (b'<repositories>', b'<repository>', b'<url>https://maven.egovframe.go.kr/maven/</url>')


def git(*args, cwd=None, data=None):
    # 호출한 작업 트리·인덱스 설정을 물려받지 않고 부분 복제의 누락 객체도 가져오지 않는다.
    env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_REPLACE_OBJECTS='1',
               GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='')
    if cwd:
        env['GIT_CEILING_DIRECTORIES'] = str(Path(cwd).resolve().parent)
    result = subprocess.run(['git', *args], cwd=cwd, env=env, input=data, capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors='replace').strip())
    return result.stdout


def check_base(commit, readme):
    if commit != MAIN:
        raise ValueError(f'보관본 main이 기준 커밋과 다릅니다: {commit}')
    if briefs.EXAMPLE[-1].encode() in readme:
        raise ValueError('이미 spring-webmvc 소스 JAR 링크가 있습니다.')
    if hashlib.sha256(readme).hexdigest() != README_SHA256:
        raise ValueError('README.md 원문 SHA-256 불일치: 기준을 다시 검토하세요.')


def apply_example(readme, patch):
    body = publication.patch_body(patch.decode().removesuffix('\n').split('\n'))
    if hashlib.sha256(patch).hexdigest() != submission.DRAFTS[publication.PATCH]:
        raise ValueError('검토용 ZIP에 지정한 패치와 다릅니다.')
    added = ''.join(line[1:] + '\n' for line in body if line.startswith('+')).encode()
    if added.count(b'\n') != 7 or readme.count(REQUIREMENTS) != 1:
        raise ValueError('예시 분량 또는 요구사항 제목을 확인하세요.')
    with TemporaryDirectory() as folder:
        copy = Path(folder) / 'README.md'
        copy.write_bytes(readme)
        git('apply', '--no-index', '--whitespace=error', '-', cwd=folder, data=patch)
        result = copy.read_bytes()
    if result != readme.replace(REQUIREMENTS, added + REQUIREMENTS):
        raise ValueError('요구사항 직전의 예시 추가 외에 변경이 있습니다.')
    if any(result.count(marker) != 1 for marker in SETUP):
        raise ValueError('기존 Maven 저장소 설정이 없거나 중복됩니다.')
    return result


def trial(git_dir):
    repo = f'--git-dir={git_dir}'
    commit = git(repo, 'rev-parse', '--verify', 'refs/heads/main').decode('ascii').strip()
    readme = git(repo, 'cat-file', 'blob', f'{commit}:README.md')
    check_base(commit, readme)
    patch = regular_file(catalog.ROOT, publication.PATCH).read_bytes()
    return apply_example(readme, patch)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--git-dir', required=True, type=Path, help='공식 실행환경 Git 객체 보관본 경로')
    parser.add_argument('--preview', action='store_true', help='요약 대신 변경본을 표준 출력에 기록')
    args = parser.parse_args()
    try:
        result = trial(args.git_dir)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'README 적용 시험 실패: {exc}\n')
    if args.preview:
        sys.stdout.buffer.write(result)
    else:
        print(f'보관본 main {MAIN} · README.md +7/-0 · Maven 저장소 설정 1건')
        print(f'변경본 SHA-256: {hashlib.sha256(result).hexdigest()}')


if __name__ == '__main__':
    main()
