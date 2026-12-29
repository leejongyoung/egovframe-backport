"""실행환경 4.3.2 예제에서 Servlet API 중복 JAR 제외 전후의 첫 목록과 HTTP 경과 시간을 대조한다."""

import argparse
import os
import re
import tempfile
import time
from contextlib import closing
from datetime import UTC, datetime
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from secrets import token_hex
from statistics import median
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import board_ci, jdks, servlet_trial, web_container
from .phase2 import ROOT
from .sbom import sha256

WORK = ROOT / 'build/phase7/24'
LIST = '/sample/egovSampleList.do'
LIMIT = 256 * 1024
COUNT = 5
# v4.3.0의 sampledb.sql 마지막 10건, ID 내림차순. 첫 열은 전체 건수부터 감소한다.
FIRST_PAGE = tuple((str(n), f'SAMPLE-{n:05d}', 'Runtime Environment', 'Y', 'Integration Layer', 'eGov')
                   for n in range(114, 104, -1))


def check_list(page):
    if not all(marker in page for marker in board_ci.LIST_MARKERS['line43']):
        raise ValueError('4.3 게시판 목록이 아닙니다.')
    # 고정 JSP의 표는 XHTML이다. 세션별 URL이 달라질 수 있는 나머지 문서는 비교하지 않는다.
    html = page.decode('utf-8')
    start = html.find('<table ')
    end = html.find('</table>')
    if start < 0 or end < start or html.count('<table ') != 1:
        raise ValueError('목록 표 누락 또는 중복')
    table = ET.fromstring(html[start:end + len('</table>')].replace('&nbsp;', ' '))
    rows = table.findall('tr')
    if len(rows) != len(FIRST_PAGE) + 1 or len(rows[0].findall('th')) != 6:
        raise ValueError('목록 표의 행 수 또는 열 제목 수 불일치')
    for index, (row, expected) in enumerate(zip(rows[1:], FIRST_PAGE), 1):
        cells = tuple(''.join(cell.itertext()).strip() for cell in row.findall('td'))
        if cells != expected:
            raise ValueError(f'초기 목록 {index}행의 값 또는 순서 불일치')


def check_response(response, server_id):
    if response.getheader('Server') != server_id or response.status != 200:
        raise ValueError(f'이번 Tomcat의 정상 응답이 아닙니다 (HTTP {response.status}).')
    if response.headers.get_content_type() != 'text/html' or response.headers.get_content_charset() != 'utf-8':
        raise ValueError('UTF-8 HTML 응답이 아닙니다.')
    body = response.read(LIMIT + 1)
    if len(body) > LIMIT or response.length:
        raise ValueError('응답 본문 256 KiB 초과 또는 전송 중단')
    return body


def request(client, server_id):
    start = time.perf_counter_ns()
    client.request('GET', LIST, headers={'Connection': 'close', 'Accept-Language': 'ko'})
    with client.getresponse() as response:
        page = check_response(response, server_id)
        elapsed = time.perf_counter_ns() - start
    check_list(page)
    return elapsed / 1_000_000


def measure(home, base, server_id, check):
    check()
    board_ci.check_port(web_container.ADDRESS)
    with web_container.managed(web_container.launch(home, base)) as server:
        # 첫 연결 거부만 기다린다. HTTP 요청은 준비용 1번을 포함해 재시도하지 않는다.
        deadline = time.monotonic() + 90
        with closing(HTTPConnection(*web_container.ADDRESS)) as warmup:
            while (remaining := deadline - time.monotonic()) > 0:
                board_ci.check_running(server, check)
                warmup.timeout = remaining
                try:
                    warmup.connect()
                    break
                except ConnectionRefusedError:
                    time.sleep(0.25)
            else:
                raise TimeoutError('Tomcat 기동 시간 초과')
            request(warmup, server_id)
        times = []
        for _ in range(COUNT):
            board_ci.check_running(server, check)
            with closing(HTTPConnection(*web_container.ADDRESS, timeout=10)) as client:
                times.append(request(client, server_id))
        board_ci.check_running(server, check)
    return times


def render(java, tomcat, results):
    host, port = web_container.ADDRESS
    lines = ['# 실행환경 4.3.2 · Servlet API 중복 포장 전후의 목록 응답', '',
             f'완료 {datetime.now(UTC).isoformat(timespec="seconds")} · Java {java} · Tomcat {tomcat}', '',
             f'`GET http://{host}:{port}{LIST}` · 각 WAR에서 준비 1회와 측정 {COUNT}회 모두 HTTP 200. '
             '각 응답의 첫 페이지 10행 × 6열이 초기 자료와 순서까지 일치했다 '
             '(`SAMPLE-00114` → `SAMPLE-00105`).', '',
             '| 순서 | 측정 순서대로 (ms) | 최솟값 | 중앙값 | 최댓값 | WAR SHA-256 |',
             '| --- | --- | ---: | ---: | ---: | --- |']
    for label, digest, times in results:
        samples = ', '.join(f'{value:.3f}' for value in times)
        lines.append(f'| {label} | {samples} | {min(times):.3f} | {median(times):.3f} | '
                     f'{max(times):.3f} | `{digest}` |')
    lines.extend(['', '각각 새 JVM·임시 배포 폴더·메모리 DB에서 한 번에 한 요청만 보냈다. '
                  '새 TCP 연결부터 본문 수신까지의 경과 시간이며 기동·준비 요청·목록 해석은 제외했다. '
                  '고정 순서의 소수 관측으로 JIT·캐시·다른 작업의 영향을 분리할 수 없다. '
                  '성능 우열, 처리량, 브라우저 표시 시간 또는 등록·수정·삭제의 검증 결과가 아니다.', ''])
    return '\n'.join(lines)


def stage(home, war, work):
    base = Path(tempfile.mkdtemp(dir=work))
    server_id = token_hex(16)
    web_container.prepare(home, war, base, line='line43', server_id=server_id)
    return base, server_id, base / 'webapps/sample.war'


def run(home, before, after, output):
    if output.suffix != '.md' or output.exists() or output.is_symlink():
        raise ValueError('결과는 새 .md 경로로 지정하세요.')
    java_home = os.environ.get('JAVA_HOME')
    java = java_home and jdks.version(Path(java_home) / 'bin/java', jdks.JAVA)
    if jdks.major(java) != 8:
        raise ValueError('JAVA_HOME을 JDK 8 경로로 지정하세요.')
    with ZipFile(home / 'lib/catalina.jar') as jar:
        info = jar.read('org/apache/catalina/util/ServerInfo.properties')
    version = re.search(rb'^server\.info=Apache Tomcat/(9\.0\.\d+)\s*$', info, re.MULTILINE)
    if not version:
        raise ValueError('공식 Tomcat 9.0 배포판이 필요합니다.')
    WORK.mkdir(parents=True, exist_ok=True)
    with web_container.cancellation() as check, tempfile.TemporaryDirectory(dir=WORK) as work:
        # 첫 기동 전 실제 배포할 두 복사본을 함께 대조한다.
        base, first_id, baseline = stage(home, before, work)
        trial, second_id, variant = stage(home, after, work)
        board_ci.check_deployed(baseline, 'line43', None)
        servlet_trial.check_variant(baseline, variant)
        results = [
            ('기준', sha256(baseline), measure(home, base, first_id, check)),
            ('두 JAR 제외', sha256(variant), measure(home, trial, second_id, check)),
        ]
        check()
        report = render(java, version[1].decode('ascii'), results)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('x', encoding='utf-8') as stream:
            stream.write(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--home', required=True, type=Path, help='공식 Tomcat 9.0 경로')
    parser.add_argument('--before', required=True, type=Path, help='실행환경 4.3.2 기준 WAR')
    parser.add_argument('--after', required=True, type=Path, help='tools.servlet_trial로 만든 비교 WAR')
    parser.add_argument('--output', required=True, type=Path, help='새 Markdown 결과 경로')
    args = parser.parse_args()
    try:
        run(args.home.resolve(), args.before, args.after, args.output)
    except KeyboardInterrupt:
        parser.exit(130, '목록 응답 대조 중단\n')
    except (OSError, ValueError, KeyError, BadZipFile, HTTPException, ET.ParseError) as exc:
        parser.exit(1, f'목록 응답 대조 실패: {exc}\n')
    print(f'목록 응답 대조 결과: {args.output}')


if __name__ == '__main__':
    main()
