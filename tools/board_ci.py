"""임시 Tomcat과 내장 HSQLDB 또는 격리된 서버 DB에서 Chrome으로 게시판을 검증한다."""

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

from . import (board_database, jdks, servlet_trial, tomcat9_check, tomcat10_check, web43,
               web_compatibility, web_container, web_response, web_sample)
from .phase2 import ROOT
from .sbom import sha256

BOARD = ROOT / 'verification/web-sample/board.py'
SAMPLES = {'line43': web43.SAMPLE, 'line51': web_sample.DEV}
LIST_MARKERS = {
    'line43': (b'id="listForm"', b'fn_egov_selectList()', b'fn_egov_addView()'),
    'line51': (b'id="listForm"', b'sample-list-table', b'sampleCreate()'),
}
SCREENS = ('list.png', 'create.png', 'detail.png', 'updated.png', 'deleted.png')
# https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/resources/egovframework/spring/context-datasource.xml
SOURCE_FILES = {
    web_compatibility.POM: 'pom.xml',
    'WEB-INF/web.xml': 'src/main/webapp/WEB-INF/web.xml',
    board_database.DATASOURCE: 'src/main/resources/egovframework/spring/context-datasource.xml',
    'WEB-INF/classes/db/hsql/all_sample_ddl_hsql.sql': 'DATABASE/hsql/all_sample_ddl_hsql.sql',
    'WEB-INF/classes/db/hsql/all_sample_data_hsql.sql': 'DATABASE/hsql/all_sample_data_hsql.sql',
}


def legacy_files(source, prefix):
    files = {'index.jsp': 'src/main/webapp/index.jsp'}
    for path in source.namelist():
        if path.endswith('/'):
            continue
        original = path.removeprefix(prefix)
        if original.startswith('src/main/resources/'):
            files['WEB-INF/classes/' + original.removeprefix('src/main/resources/')] = original
        elif original.startswith('src/main/webapp/WEB-INF/'):
            files[original.removeprefix('src/main/webapp/')] = original
    return files


def check_sample(war, source, line='line51', *, variant=False):
    prefix = f'egovframe-web-sample-{SAMPLES[line].commit}/'
    names = set(war.namelist())
    if len(names) != len(war.infolist()):
        raise ValueError('WAR 중복 항목')
    if line == 'line43':
        if war.read(web43.POM) != web43.derive(source.read(prefix + 'pom.xml')):
            raise ValueError('WAR 내장 POM이 4.3.2 파생본과 다릅니다.')
        files = legacy_files(source, prefix)
        # web.xml은 context-*.xml 전체를 읽는다. 원래의 HSQL 설정을 둔 채 다른 설정을 추가해도 거부한다.
        for name in names:
            if name.startswith('WEB-INF/classes/') and name.endswith('.xml') and name not in files:
                raise ValueError(f'WAR에 원본 외 설정 추가: {name}')
        required = {'WEB-INF/lib/hsqldb-2.7.3-jdk8.jar'}
        if not variant:
            required.update(servlet_trial.REMOVED)
    else:
        files = SOURCE_FILES
        required = {board_database.HSQL}
    for name, original in files.items():
        if name not in names or war.read(name) != source.read(prefix + original):
            raise ValueError(f'{line} 원본과 WAR 불일치: {name}')
    for name in (web_compatibility.CONTROLLER, *required):
        if name not in names or not war.getinfo(name).file_size:
            raise ValueError(f'WAR 필수 파일 누락: {name}')


def check_deployed(deployed, line, baseline_war):
    if line == 'line43':
        if baseline_war is not None:
            servlet_trial.check_variant(baseline_war, deployed)
        with ZipFile(deployed) as package, web43.source() as source:
            check_sample(package, source, line, variant=baseline_war is not None)
    else:
        dev = web_sample.DEV
        with (web_sample.DEV_WORK / f'{dev.commit}.zip').open('rb') as stream:
            data = web_sample.verified(stream, dev)
        with ZipFile(deployed) as package, ZipFile(BytesIO(data)) as source:
            check_sample(package, source, line)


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


def wait_ready(server, server_id, check, line):
    deadline = time.monotonic() + 90
    while (remaining := deadline - time.monotonic()) > 0:
        check_running(server, check)
        # 프록시나 리디렉션을 거치지 않고 이번 Connector의 응답만 허용한다.
        try:
            with closing(HTTPConnection(*web_container.ADDRESS, timeout=min(remaining, 2))) as client:
                client.request('GET', '/sample/')
                with client.getresponse() as response:
                    page = web_response.check_response(response, server_id)
        except (ConnectionError, TimeoutError):
            time.sleep(0.25)
            continue
        if not all(text in page for text in LIST_MARKERS[line]):
            raise ValueError(f'{line} 게시판 목록을 찾지 못했습니다.')
        return
    raise TimeoutError('Tomcat 게시판 기동 시간 초과')


def exercise(home, war, base, stage, check, line, baseline_war, database):
    server_id = token_hex(16)
    web_container.prepare(home, war, base, server_id=server_id, line=line)
    # 입력 경로가 아니라 실제 배포할 복사본을 대조하고 해시한다.
    deployed = base / 'webapps/sample.war'
    check_deployed(deployed, line, baseline_war)
    database_env = browser_env = None
    if database:
        database_env = board_database.configure(deployed, database, os.environ)
        browser_env = {k: v for k, v in os.environ.items()
                       if not k.startswith(('WEB_DB_', 'EGOV_DB_', 'PG', 'MYSQL'))}
    digest = sha256(deployed)
    check()
    check_port(web_container.ADDRESS)
    with web_container.managed(web_container.launch(home, base, database_env=database_env)) as server:
        wait_ready(server, server_id, check, line)
        if not database:
            # 두 HTTP 검사는 내장 DB의 초기 자료를 확인한다. 외부 DB는 별도 SQL로 검증한다.
            probe = tomcat9_check.probe if line == 'line43' else tomcat10_check.probe
            probe(server_id)
        check_running(server, check)
        board = BOARD.with_name('board43.py') if line == 'line43' else BOARD
        command = [sys.executable, board, '--screenshots', stage]
        if line == 'line43':
            command.extend(['--server-id', server_id])
        elif database:
            command.append('--crud-only')
        child = subprocess.Popen(command, env=browser_env, start_new_session=True)
        with web_container.managed(child, signal.SIGINT) as browser:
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


def write_result(stage, digest, line='line51', *, variant=False, database=None):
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
    result = {'schema': 1, 'sample': SAMPLES[line].commit, 'war_sha256': digest, 'screens': screens}
    if line == 'line43':
        result['servlet_api_removed'] = variant
    elif database:
        result.update(schema=2, database=database, driver_sha256=board_database.DRIVERS[database][2])
    (stage / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


def run(home, war, screenshots, line='line51', baseline_war=None, database=None):
    if database and line != 'line51':
        raise ValueError('--database는 line51의 검증용 WAR에서만 사용할 수 있습니다.')
    reset_output(screenshots)
    if baseline_war is not None and line != 'line43':
        raise ValueError('--baseline-war는 line43의 Servlet API 제외 실험에만 사용하세요.')
    jdk = SAMPLES[line].jdk
    java_home = os.environ.get('JAVA_HOME')
    if not java_home or any(jdks.major(jdks.version(Path(java_home) / 'bin' / tool, pattern)) != jdk
                            for tool, pattern in (('java', jdks.JAVA), ('javac', jdks.JAVAC))):
        raise ValueError(f'JAVA_HOME을 JDK {jdk} 경로로 지정하세요.')
    with web_container.cancellation() as check, tempfile.TemporaryDirectory(dir=screenshots.parent) as work:
        stage = Path(work) / 'screens'
        with tempfile.TemporaryDirectory(dir=work) as base:
            digest = exercise(home.resolve(), war, Path(base), stage, check, line, baseline_war, database)
        write_result(stage, digest, line, variant=baseline_war is not None, database=database)
        check()
        stage.replace(screenshots)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--line', choices=SAMPLES, default='line51', help='line43: JDK 8, line51: JDK 17(기본)')
    parser.add_argument('--home', type=Path, required=True, help='공식 Tomcat 경로 (line43: 9.0, line51: 10.1)')
    parser.add_argument('--war', type=Path, required=True, help='4.3.2 파생본 또는 개발본 5.1.0 WAR')
    parser.add_argument('--baseline-war', type=Path, help='line43 Servlet API 제외 실험의 비교 기준 WAR')
    parser.add_argument('--screenshots', type=Path, required=True, help='화면 5개와 결과를 저장할 전용 폴더')
    parser.add_argument('--database', choices=board_database.DRIVERS, help='line51: DB별 web.sh 안에서만 지정')
    args = parser.parse_args()
    try:
        run(args.home, args.war, args.screenshots, args.line, args.baseline_war, args.database)
    except KeyboardInterrupt:
        parser.exit(130, '게시판 검증 중단\n')
    except (OSError, ValueError, KeyError, BadZipFile, HTTPException) as exc:
        parser.exit(1, f'게시판 검증 실패: {exc}\n')
    print(f'게시판 검증 결과: {args.screenshots / "result.json"}')


if __name__ == '__main__':
    main()
