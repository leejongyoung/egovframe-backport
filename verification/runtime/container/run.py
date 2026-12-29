"""준비된 로컬 이미지만 사용해 실행환경 Git 아카이브를 오프라인 빌드한다."""

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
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


FINGERPRINTS = ('source.sha256', 'repository.sha256', 'settings.sha256')
OUTPUT = re.compile(
    r'source/(?:pom\.xml|[A-Za-z0-9_-]+/[A-Za-z0-9_-][A-Za-z0-9_.-]*/'
    r'(?:pom\.xml|target/[A-Za-z0-9_-][A-Za-z0-9_.-]*\.jar))'
)


def unpack(archive, directory, status):
    with tarfile.open(fileobj=archive, mode='r|') as files:
        for member in files:
            name = member.name
            if not member.isfile() or not (
                name in FINGERPRINTS or name == 'maven.exit' or OUTPUT.fullmatch(name)
            ):
                raise ValueError('허용하지 않은 컨테이너 결과 형식입니다.')
            path = directory / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with files.extractfile(member) as src, path.open('xb') as dst:
                shutil.copyfileobj(src, dst)
    if (directory / 'maven.exit').read_text('ascii').strip() != str(status):
        raise ValueError('Maven과 Docker 종료 코드가 다릅니다.')
    pins = {name: (directory / name).read_text('ascii').strip() for name in FINGERPRINTS}
    if not all(re.fullmatch('[a-f0-9]{64}', digest) for digest in pins.values()):
        raise ValueError('컨테이너 입력 지문이 올바르지 않습니다.')
    return pins


def pair(args, job, image, command, source, repository):
    from tools.repeat_build import TIMESTAMP, compare

    out = args.pair.resolve()
    if out.is_relative_to(source) or out.is_relative_to(repository):
        raise ValueError('출력은 소스와 캐시 밖에 두세요.')
    out.mkdir(mode=0o700, parents=True)
    exits = {}
    fingerprints = {}
    for label in ('a', 'b'):
        directory = out / label
        directory.mkdir()
        with (directory / 'build.log').open('xb') as log, tempfile.TemporaryFile(dir=directory) as archive:
            run = subprocess.run([*command, TIMESTAMP], stdout=archive, stderr=log)
            exits[label] = run.returncode
            if not archive.tell():
                raise ValueError(f'{label}: 컨테이너 출력 없음 (종료 {run.returncode}) · {label}/build.log 확인')
            archive.seek(0)
            fingerprints[label] = unpack(archive, directory, run.returncode)
    if fingerprints['a'] != fingerprints['b']:
        raise ValueError('두 실행의 입력 지문이 달라 비교하지 않았습니다.')
    result = compare(args.line, out / 'a/source', out / 'b/source')
    report = {
        'tag': TAGS[args.line], 'target': job, 'platform': args.platform, 'image': image,
        'outputTimestamp': TIMESTAMP, 'inputs': fingerprints['a'], 'exit': exits, 'comparison': result,
    }
    (out / 'pair.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f"종료 코드 {exits}, JAR 일치 {result['identical']}/{result['expected']}")
    return exits['a'] or exits['b'] or int(not result['expected'] or result['identical'] != result['expected'])


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--line', choices=TAGS, required=True)
    parser.add_argument('--platform', choices=('linux/arm64', 'linux/amd64'), required=True)
    parser.add_argument('--source', type=Path, required=True, help='git archive를 푼 루트')
    parser.add_argument('--repository', type=Path, required=True, help='해당 빌드 전용 Maven 캐시')
    parser.add_argument('--exclude-validation', action='store_true', help='4.3.2 센터 JAR 대조군')
    parser.add_argument('--pair', type=Path, metavar='DIR', help='새 결과 디렉터리에 독립 빌드 두 번을 기록·비교')
    args = parser.parse_args()
    try:
        uid, gid = os.getuid(), os.getgid()
        if not uid or not gid:
            raise ValueError('root가 아닌 사용자와 그룹으로 실행하세요.')
        job = target(args.line, args.exclude_validation)
        source, repository = inputs(args.source, args.repository)
        check_inputs(args.line, job, source, repository)
        arch = args.platform.split('/')[1]
        image_dir = 'build/phase9/12' if args.pair is not None else 'build/phase7/15'
        iid = ROOT / image_dir / f'{args.line}-{arch}.iid'
        image = iid.read_text(encoding='ascii').strip()
        if not re.fullmatch(r'sha256:[a-f0-9]{64}', image):
            raise ValueError(f'로컬 이미지 ID 오류: {iid}')
        print(f'{TAGS[args.line]} {job} {args.platform} image={image}', flush=True)
        command = [
            'docker', 'run', '--rm', '--pull=never', '--platform', args.platform,
            '--network=none', '--read-only', '--user', f'{uid}:{gid}',
            '--cap-drop=ALL', '--security-opt=no-new-privileges',
            '--tmpfs', '/tmp:rw,nodev,nosuid,size=2g,mode=1777',
            '--mount', f'type=bind,src={source},dst=/input/source,readonly,bind-recursive=disabled',
            '--mount', f'type=bind,src={repository},dst=/input/repository,readonly,bind-recursive=disabled',
            '--mount', f'type=bind,src={SETTINGS},dst=/input/settings.xml,readonly',
            image, job,
        ]
        if args.pair is not None:
            return pair(args, job, image, command, source, repository)
        os.execvp('docker', command)
    except (OSError, ValueError, csv.Error, tarfile.TarError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
