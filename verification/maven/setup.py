"""원장에 고정한 Apache Maven 배포본을 새 디렉터리에 설치합니다."""

import argparse
import hashlib
import json
import os
import tarfile
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
from urllib.request import build_opener

from tools.catalog import ROOT
from tools.sync import NoRedirect

VERSION = '3.9.16'
DIRECTORY = f'apache-maven-{VERSION}'
URL = f'https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/{VERSION}/{DIRECTORY}-bin.tar.gz'


def checksum():
    inputs = json.loads((ROOT / 'artifacts/build-inputs.json').read_text(encoding='utf-8'))
    matches = [row for row in inputs['reference_tools'] if row['url'] == URL]
    if len(matches) != 1 or matches[0].get('checksum_url') != URL + '.sha512':
        raise ValueError(f'{DIRECTORY}: 원장의 배포본과 체크섬 URL을 확인하세요.')
    return matches[0]['sha512']


def download(stream):
    with build_opener(NoRedirect).open(URL, timeout=30) as response:
        if response.status != 200:
            raise ValueError(f'Maven 다운로드 실패: HTTP {response.status}')
        while chunk := response.read(128 * 1024):
            if stream.tell() + len(chunk) > 16 * 1024 * 1024:
                raise ValueError('Maven 배포본 다운로드가 16 MiB를 초과했습니다.')
            stream.write(chunk)
    stream.seek(0)


def install(output, archive=None):
    if os.path.lexists(output):
        raise FileExistsError(f'이미 있는 경로입니다. 새 설치 경로를 선택하세요: {output}')
    expected = checksum()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as staging:
        with archive.open('rb') if archive is not None else TemporaryFile(dir=staging) as stream:
            if archive is None:
                download(stream)
            if hashlib.file_digest(stream, 'sha512').hexdigest() != expected:
                raise ValueError(f'{DIRECTORY}: 배포본 SHA-512 불일치')
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode='r:gz') as tar:
                tar.extractall(staging, filter='data')
        home = Path(staging) / DIRECTORY
        if not all((home / 'bin' / name).is_file() for name in ('mvn', 'mvn.cmd')):
            raise ValueError('Maven 실행 파일이 누락됐습니다.')
        if os.name != 'nt' and not os.access(home / 'bin/mvn', os.X_OK):
            raise ValueError('bin/mvn을 실행할 수 없습니다.')
        home.rename(output)
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='새 Maven 설치 경로')
    parser.add_argument('--archive', type=Path, help='다운로드 대신 검증할 로컬 배포본(.tar.gz)')
    args = parser.parse_args()
    try:
        digest = install(args.output, args.archive)
    except (OSError, HTTPException, tarfile.TarError, ValueError) as exc:
        parser.error(str(exc))
    print(f'Apache Maven {VERSION} SHA-512: {digest}')


if __name__ == '__main__':
    main()
