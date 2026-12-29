"""준비된 로컬 이미지만 사용해 실행환경 Git 아카이브를 오프라인 빌드한다."""

import argparse
import csv
import os
import re
from pathlib import Path

from tools import checksums, phase2, validation_inputs

ROOT = phase2.ROOT
TAGS = {'line43': 'v4.3.2-Final', 'line51': 'v5.1.0-Beta-2'}
SETTINGS = ROOT / 'verification/web-sample/settings.xml'


def target(line, exclude_validation):
    if not exclude_validation:
        return line
    if line != 'line43':
        raise ValueError('--exclude-validation은 line43 대조군 전용입니다.')
    return 'control43'


def inputs(source, repository):
    source = source.resolve(strict=True)
    repository = repository.resolve(strict=True)
    if source.is_relative_to(repository) or repository.is_relative_to(source):
        raise ValueError('소스와 캐시는 서로 독립된 경로여야 합니다.')
    for path in (source, repository, SETTINGS):
        if any(c in str(path) for c in ',"\r\n'):
            raise ValueError(f'바인드 마운트 경로 오류: {path}')
    for directory in (source, repository):
        if not directory.is_dir():
            raise ValueError(f'디렉터리가 아닙니다: {directory}')
        for name in ('.git', '.m2', 'settings.xml', 'settings-security.xml'):
            if os.path.lexists(directory / name):
                raise ValueError(f'{name} 제외 필요: Git 아카이브와 전용 캐시만 사용하세요.')
    return source, repository


def check_control(repository):
    pins = validation_inputs.pins(ROOT)
    jar = validation_inputs.BINARY
    records = (repository / jar.parent / '_remote.repositories').read_text(encoding='latin-1').splitlines()
    for path in (jar, validation_inputs.POM):
        if f'{path.name}>egovframe=' not in records:
            raise ValueError(f'{path.name}: 센터 저장소 식별자 불일치')
        result = checksums.compare(repository, path, pins[path]['sha256'], pins[path]['bytes'])
        if result != 'match':
            raise ValueError(f'{path.name}: 센터 배포본 불일치 ({result})')


def check_inputs(line, job, source, repository):
    digest = phase2.releases(ROOT / 'artifacts/releases.csv')[TAGS[line]]
    pom = phase2.checked_xml(source / 'pom.xml', digest)
    version = pom.findtext('properties/spring.framework.version', namespaces=phase2.NS)
    core = checksums.jar_path('org.springframework', 'spring-core', version)
    for _, path, status, sha, size in checksums.entries(checksums.MANIFEST):
        if path == core and status == 'found':
            result = checksums.compare(repository, path, sha, size)
            if result != 'match':
                raise ValueError(f'{line} 캐시 불일치: {path} ({result})')
            break
    else:
        raise ValueError(f'체크섬 원장 누락: {core}')
    if job == 'control43':
        check_control(repository)
    elif job == 'line43' and (repository / validation_inputs.BINARY).exists():
        raise ValueError('원본 빌드에는 validation 0.9 JAR이 없는 별도 캐시가 필요합니다.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--line', choices=TAGS, required=True)
    parser.add_argument('--platform', choices=('linux/arm64', 'linux/amd64'), required=True)
    parser.add_argument('--source', type=Path, required=True, help='git archive를 푼 루트')
    parser.add_argument('--repository', type=Path, required=True, help='해당 빌드 전용 Maven 캐시')
    parser.add_argument('--exclude-validation', action='store_true', help='4.3.2 센터 JAR 대조군')
    args = parser.parse_args()
    try:
        uid, gid = os.getuid(), os.getgid()
        if not uid or not gid:
            raise ValueError('root가 아닌 사용자와 그룹으로 실행하세요.')
        job = target(args.line, args.exclude_validation)
        source, repository = inputs(args.source, args.repository)
        check_inputs(args.line, job, source, repository)
        arch = args.platform.split('/')[1]
        iid = ROOT / 'build/phase7/15' / f'{args.line}-{arch}.iid'
        image = iid.read_text(encoding='ascii').strip()
        if not re.fullmatch(r'sha256:[a-f0-9]{64}', image):
            raise ValueError(f'로컬 이미지 ID 오류: {iid}')
        print(f'{TAGS[args.line]} {job} {args.platform} image={image}', flush=True)
        os.execvp('docker', [
            'docker', 'run', '--rm', '--pull=never', '--platform', args.platform,
            '--network=none', '--read-only', '--user', f'{uid}:{gid}',
            '--cap-drop=ALL', '--security-opt=no-new-privileges',
            '--tmpfs', '/tmp:rw,nodev,nosuid,size=2g,mode=1777',
            '--mount', f'type=bind,src={source},dst=/input/source,readonly,bind-recursive=disabled',
            '--mount', f'type=bind,src={repository},dst=/input/repository,readonly,bind-recursive=disabled',
            '--mount', f'type=bind,src={SETTINGS},dst=/input/settings.xml,readonly',
            image, job,
        ])
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
