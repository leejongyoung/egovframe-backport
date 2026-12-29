"""두 공개 Boot 판의 로컬 포털 기동·JVM RSS·신청 목록 응답을 순차 측정한다."""

import argparse
from datetime import UTC, datetime
from http.client import HTTPException
import json
import os
from pathlib import Path
import platform
import secrets
import signal
from statistics import median
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from tools import jdks, provenance, web_container, web_response, web_timings
from verification.maven.run import session
from . import parity, rollback, run as portal
from .persistent import flow

COUNT = 5
PATH = 'api/requests'


def read_list(response, start):
    body = web_response.read_body(response, None)
    elapsed = perf_counter_ns() - start
    if response.headers.get_content_type() != 'application/json':
        raise ValueError('신청 목록이 JSON 응답이 아닙니다.')
    rows = json.loads(body, object_pairs_hook=provenance.unique_object)
    if rows != flow.SEED or any(type(row['id']) is not int for row in rows):
        raise ValueError('초기 신청 목록 내용 또는 순서 불일치')
    return elapsed / 1_000_000


def request(editor):
    url = editor.base + PATH
    start = perf_counter_ns()
    with editor.client.open(url, timeout=10) as response:
        return read_list(response, start)


def observe(process, log, start, password, boot, check):
    port = rollback.ready_port(process, log)
    startup = (perf_counter_ns() - start) / 1_000_000
    check()
    editor = flow.Session(port, password, 'editor', boot)
    request(editor)  # 로그인 뒤 첫 목록 조회는 예열로만 쓴다.
    ready = web_timings.process_rss_kib(process.pid)
    samples = []
    for _ in range(COUNT):
        check()
        samples.append(request(editor))
    final = web_timings.process_rss_kib(process.pid)
    if process.poll() is not None:
        raise ValueError('측정 중 포털 JVM 종료')
    return {'startup_ms': startup, 'ready_rss_kib': ready, 'requests_ms': samples, 'final_rss_kib': final,
            'min_ms': min(samples), 'median_ms': median(samples), 'max_ms': max(samples)}


def expired(signum, frame):
    raise TimeoutError('포털 기동·측정 제한 시간 초과')


def measure(root, jdk, work, phase, check):
    target = root / phase / 'portal/target'
    cp, hashes = rollback.inputs(target, portal.BASE / phase / 'repository')
    command = [jdk / 'bin/java', '-cp', cp, 'org.egovframe.backport.portal.PortalApplication',
               '--spring.config.location=classpath:/application.properties', f'--server.address={rollback.HOST}',
               '--server.port=0', '--logging.level.org.springframework.boot.availability=DEBUG']
    boot = portal.PHASES[phase]
    with session(work, phase, jdk) as (env, _):
        env['PORTAL_DEMOPASSWORD'] = secrets.token_urlsafe(24)
        home = Path(env['HOME'])
        log = home / 'startup.log'
        with log.open('xb') as stream:
            check()
            start = perf_counter_ns()
            child = subprocess.Popen(command, cwd=home, env=env, stdin=subprocess.DEVNULL, stdout=stream,
                                     stderr=subprocess.STDOUT, start_new_session=True)
            with web_container.managed(child):
                # 소켓 제한과 별도로, 나뉘어 오는 응답을 포함해 한 JVM의 전체 관측을 제한한다.
                previous = signal.signal(signal.SIGALRM, expired)
                try:
                    signal.alarm(90)
                    metrics = observe(child, log, start, env['PORTAL_DEMOPASSWORD'], boot, check)
                finally:
                    signal.alarm(0)
                    signal.signal(signal.SIGALRM, previous)
    return {'phase': phase, 'boot': boot, 'sha256': hashes, **metrics}


def compare(root, output):
    if output.exists() or output.is_symlink():
        raise ValueError('새 출력 파일을 지정하세요.')
    if platform.system() not in ('Darwin', 'Linux'):
        raise ValueError('macOS 또는 Linux의 ps가 필요합니다.')
    root = root.resolve(strict=True)
    evidence = parity.compare(root)
    jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
    java = jdks.version(jdk / 'bin/java', jdks.JAVA)
    if jdks.major(java) != 17 or not (jdk / 'bin/javac').is_file():
        raise ValueError('JAVA_HOME을 JDK 17로 지정하세요.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with web_container.cancellation() as check, TemporaryDirectory(dir=output.parent) as folder:
        rows = [measure(root, jdk, Path(folder), phase, check) for phase in portal.PHASES]
        check()
    result = {'run': root.name, 'revision': evidence['revision'], 'src_sha256': evidence['src_sha256'],
              'war_sha256': {row['phase']: row['war_sha256'] for row in evidence['runs']},
              'completed': datetime.now(UTC).isoformat(timespec='seconds'), 'java': java,
              'system': platform.system(), 'machine': platform.machine(), 'database': 'H2',
              'request': 'GET /' + PATH, 'warmup': 1, 'runs': rows, 'release': 'HOLD'}
    with output.open('xb') as stream:
        stream.write(provenance.encode(result))
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path, help='두 판을 함께 빌드한 포털 실행 폴더')
    parser.add_argument('--output', required=True, type=Path, help='새 JSON 결과 파일')
    args = parser.parse_args(argv)
    try:
        rows = compare(args.run, args.output)
    except KeyboardInterrupt:
        parser.exit(130, '포털 측정 중단\n')
    except (OSError, HTTPException, KeyError, ValueError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    for row in rows:
        print(f"Boot {row['boot']} · 기동 {row['startup_ms']:.3f} ms · RSS {row['ready_rss_kib']} → "
              f"{row['final_rss_kib']} KiB · 응답 {COUNT}회 중앙값 {row['median_ms']:.3f} ms · HOLD")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
