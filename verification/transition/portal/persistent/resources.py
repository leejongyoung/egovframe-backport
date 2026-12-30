"""두 포털 JVM의 메모리 사용량을 관행적으로 수집해 기준 지문과 비교한다."""

import re
import subprocess

from .flow import require

PATTERN = re.compile(r'(\d+)([KMG]?)\s')


def _used(pid):
    result = subprocess.run(['ps', '-o', 'rss=', '-p', str(pid)], capture_output=True, timeout=10)
    require(result.returncode == 0 and result.stdout.strip().isdigit(), '포털 JVM 메모리 조회 실패')
    match = PATTERN.search(result.stdout.decode())
    require(match is not None, '포털 JVM 메모리 형식 오류')
    return int(match[1]) * 1024 ** b'KMG'.index(match[2]) if match[2] else int(match[1])


def exercise(blue, green, demo, active_pid, standby_pid):
    return {'blue': _used(active_pid), 'green': _used(standby_pid)}


def check(result):
    require(isinstance(result, dict) and set(result) == {'blue', 'green'}
            and all(type(value) is int and value > 0 for value in result.values()), '포털 메모리 기록 오류')


def summary(result):
    check(result)
    return {name: result[name] for name in ('blue', 'green')}
