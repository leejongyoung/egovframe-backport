"""백업·복원 지문으로 감싼 DB의 쓰기 방지와 복귀 가능 상태를 확인한다."""

from . import backup
from .flow import require


def exercise(adapter, container, password, baseline, data):
    require(isinstance(data, bytes) and data, '포털 DB 백업 누락')
    return backup.restore_frozen(adapter, container, password, data, baseline)


def check(proof, baseline):
    backup.check_frozen(proof, baseline)
    require(type(proof['dump_bytes']) is int and proof['dump_bytes'] > 0, '백업 크기 기록 오류')
