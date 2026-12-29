"""고정 웹 예제를 임시 Tomcat과 내장 HSQLDB에서 실행하고 Chrome으로 게시판을 검증한다."""

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from http.client import HTTPConnection, HTTPException
from io import BytesIO
from pathlib import Path
from secrets import token_hex
from zipfile import BadZipFile, ZipFile

from . import web_compatibility, web_container, web_sample
from .phase2 import ROOT
from .sbom import sha256

BOARD = ROOT / 'verification/web-sample/board.py'
SCREENS = ('list.png', 'create.png', 'detail.png', 'updated.png', 'deleted.png')
# https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/resources/egovframework/spring/context-datasource.xml
SOURCE_FILES = {
    web_compatibility.POM: 'pom.xml',
    'WEB-INF/web.xml': 'src/main/webapp/WEB-INF/web.xml',
    'WEB-INF/classes/egovframework/spring/context-datasource.xml':
        'src/main/resources/egovframework/spring/context-datasource.xml',
    'WEB-INF/classes/db/hsql/all_sample_ddl_hsql.sql': 'DATABASE/hsql/all_sample_ddl_hsql.sql',
    'WEB-INF/classes/db/hsql/all_sample_data_hsql.sql': 'DATABASE/hsql/all_sample_data_hsql.sql',
}


def check_sample(war, source):
    prefix = f'egovframe-web-sample-{web_sample.DEV.commit}/'
    names = war.namelist()
    for name, original in SOURCE_FILES.items():
        if names.count(name) != 1 or war.read(name) != source.read(prefix + original):
            raise ValueError(f'개발본 원본과 WAR 불일치: {name}')
    for name in (web_compatibility.CONTROLLER, 'WEB-INF/lib/hsqldb-2.7.4.jar'):
        if names.count(name) != 1 or not war.getinfo(name).file_size:
            raise ValueError(f'WAR 필수 파일 누락 또는 중복: {name}')


def check_port(address):
    # 기존 서비스에는 준비 확인용 GET도 보내지 않는다.
    try:
        socket.create_server(address).close()
    except OSError as exc:
        raise OSError(f'{address} 사용 불가: {exc}') from exc


def check_running(server, check):
    check()
    if server.poll() is not None:
        raise ValueError(f'Tomcat 조기 종료: {server.returncode}')


def wait_ready(server, server_id, check):
    deadline = time.monotonic() + 90
    while (remaining := deadline - time.monotonic()) > 0:
        check_running(server, check)
        # 프록시나 리디렉션을 거치지 않고 이번 Connector의 응답만 허용한다.
        try:
            with closing(HTTPConnection(*web_container.ADDRESS, timeout=min(remaining, 2))) as client:
                client.request('GET', '/sample/')
                with client.getresponse() as response:
                    if response.getheader('Server') != server_id or response.status != 200:
                        raise ValueError(f'기동한 예제의 응답이 아닙니다 (HTTP {response.status}).')
                    page = response.read(256 * 1024)
        except (ConnectionError, TimeoutError):
            time.sleep(0.25)
            continue
        if not all(text in page for text in (b'id="listForm"', b'sample-list-table', b'sampleCreate()')):
            raise ValueError('심플 게시판 목록을 찾지 못했습니다.')
        return
    raise TimeoutError('Tomcat 게시판 기동 시간 초과')


def exercise(home, war, base, stage, check):
    server_id = token_hex(16)
    web_container.prepare(home, war, base, server_id=server_id)
    # 입력 경로가 아니라 실제 배포할 복사본을 대조하고 해시한다.
    deployed = base / 'webapps/sample.war'
    dev = web_sample.DEV
    with (web_sample.DEV_WORK / f'{dev.commit}.zip').open('rb') as stream:
        data = web_sample.verified(stream, dev)
    with ZipFile(deployed) as package, ZipFile(BytesIO(data)) as source:
        check_sample(package, source)
    digest = sha256(deployed)
    check()
    check_port(web_container.ADDRESS)
    with web_container.managed(web_container.launch(home, base)) as server:
        wait_ready(server, server_id, check)
        check_running(server, check)
        command = [sys.executable, BOARD, '--screenshots', stage]
        with web_container.managed(subprocess.Popen(command, start_new_session=True), signal.SIGINT) as browser:
            deadline = time.monotonic() + 180
            while browser.poll() is None:
                check_running(server, check)
                if time.monotonic() >= deadline:
                    raise TimeoutError('게시판 브라우저 시험 시간 초과')
                time.sleep(0.25)
            if browser.returncode:
                raise ValueError(f'게시판 브라우저 시험 실패: {browser.returncode}')
            check_running(server, check)
    return digest


def reset_output(directory):
    if directory.is_symlink():
        raise ValueError('화면 폴더는 심볼릭 링크일 수 없습니다.')
    directory.mkdir(parents=True, exist_ok=True)
    names = ('result.json', *SCREENS)
    if any(path.name not in names for path in directory.iterdir()):
        raise ValueError('다른 파일이 없는 화면 전용 폴더를 지정하세요.')
    for name in names:
        (directory / name).unlink(missing_ok=True)


def write_result(stage, digest):
    if {p.name for p in stage.iterdir()} != set(SCREENS):
        raise ValueError('이번 실행의 화면 5개가 필요합니다.')
    screens = {}
    for name in SCREENS:
        path = stage / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size < 45:
            raise ValueError(f'화면 파일 누락 또는 손상: {name}')
        with path.open('rb') as stream:
            signature = stream.read(8)
            stream.seek(-12, os.SEEK_END)
            if signature != b'\x89PNG\r\n\x1a\n' or stream.read() != b'\0\0\0\0IEND\xaeB`\x82':
                raise ValueError(f'PNG 손상: {name}')
        screens[name] = sha256(path)
    if len(set(screens.values())) != len(SCREENS):
        raise ValueError('서로 같은 화면이 있습니다.')
    result = {'schema': 1, 'sample': web_sample.DEV.commit, 'war_sha256': digest, 'screens': screens}
    (stage / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


def run(home, war, screenshots):
    reset_output(screenshots)
    if not os.environ.get('JAVA_HOME'):
        raise ValueError('JAVA_HOME을 JDK 17 경로로 지정하세요.')
    with web_container.cancellation() as check, tempfile.TemporaryDirectory(dir=screenshots.parent) as work:
        stage = Path(work) / 'screens'
        with tempfile.TemporaryDirectory(dir=work) as base:
            digest = exercise(home.resolve(), war, Path(base), stage, check)
        write_result(stage, digest)
        check()
        stage.replace(screenshots)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--home', type=Path, required=True, help='공식 Tomcat 10.1 경로')
    parser.add_argument('--war', type=Path, required=True, help='개발본 5.1.0 WAR')
    parser.add_argument('--screenshots', type=Path, required=True, help='화면 5개와 결과를 저장할 전용 폴더')
    args = parser.parse_args()
    try:
        run(args.home, args.war, args.screenshots)
    except KeyboardInterrupt:
        parser.exit(130, '게시판 검증 중단\n')
    except (OSError, ValueError, KeyError, BadZipFile, HTTPException) as exc:
        parser.exit(1, f'게시판 검증 실패: {exc}\n')
    print(f'게시판 검증 결과: {args.screenshots / "result.json"}')


if __name__ == '__main__':
    main()
