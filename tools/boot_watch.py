"""Spring Boot 3.5.x 이후의 공개 지원표를 검토한 계열별 일정과 대조한다."""

import argparse
import json
import re
import sys
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError

from .catalog import require
from .provenance import unique_object
from .release_history import bounded, fetch

URL = 'https://spring.io/page-data/projects/spring-boot/page-data.json'
REVIEWED = '2026-12-29'
FIELDS = ('initialRelease', 'ossSupportEnd', 'enterpriseSupportEnd')
BASELINE = {
    '3.5.x': ('2025-05', '2026-06', '2032-06'),
    '4.0.x': ('2025-11', '2026-12', '2027-12'),
    '4.1.x': ('2026-06', '2027-07', '2028-07'),
    '4.2.x': ('2026-11', '2027-12', '2028-12'),
}


def generations(raw):
    data = json.loads(raw, object_pairs_hook=unique_object)
    try:
        fields = data['result']['data']['page']['fields']
        require(fields['slug'] == 'spring-boot', 'slug', 'Spring Boot 문서가 아님')
        rows = fields['support']['generations']
    except (KeyError, TypeError) as exc:
        raise ValueError('Spring Boot 지원표 경로 확인 필요') from exc
    require(isinstance(rows, list), 'generations', '배열 필요')
    observed = {}
    for index, row in enumerate(rows):
        name = row.get('generation') if isinstance(row, dict) else None
        match = isinstance(name, str) and re.fullmatch(r'([1-9][0-9]*)\.(0|[1-9][0-9]*)\.x', name)
        require(match, f'generations[{index}]', '계열 형식 오류')
        if (int(match[1]), int(match[2])) < (3, 5):
            continue
        require(name not in observed, name, '계열 중복')
        months = tuple(row.get(field) for field in FIELDS)
        for field, month in zip(FIELDS, months):
            require(isinstance(month, str) and re.fullmatch(r'[1-9][0-9]{3}-(0[1-9]|1[0-2])', month),
                    name, f'{field} 연월 형식 오류')
        require(months[0] <= months[1] <= months[2], name, '지원 기간 순서 오류')
        observed[name] = months
    require(observed, 'generations', '3.5.x 이후의 지원표 없음')
    return observed


def observe(path):
    result = {'url': URL, 'mode': 'online' if path is None else 'json', 'reviewed': REVIEWED,
              'baseline': {name: dict(zip(FIELDS, months)) for name, months in BASELINE.items()},
              'status': 'unknown'}
    try:
        if path is None:
            raw = fetch(URL, 'application/json')
        else:
            require(path.is_file(), 'JSON', '저장한 원문 파일 필요')
            with path.open('rb') as stream:
                raw = bounded(stream)
        rows = generations(raw)
    except HTTPError as exc:
        result['error'] = f'HTTP {exc.code}'
    except (OSError, HTTPException, UnicodeError, RecursionError) as exc:
        result['error'] = f'지원표 조회 또는 해석 실패: {type(exc).__name__}'
    except ValueError as exc:
        result['error'] = str(exc)
    else:
        observed = {name: dict(zip(FIELDS, months)) for name, months in rows.items()}
        baseline = result['baseline']
        drift = {name: {'baseline': baseline.get(name), 'observed': observed.get(name)}
                 for name in baseline.keys() | observed.keys() if baseline.get(name) != observed.get(name)}
        result.update(status='changed' if drift else 'unchanged', observed=observed, drift=drift)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--online', action='store_true', help='Spring Boot 지원표 조회 허용')
    mode.add_argument('--json', type=Path, metavar='PATH', help='저장한 page-data.json으로 오프라인 대조')
    parser.add_argument('--strict', action='store_true', help='변경 또는 미확인 시 1로 종료')
    args = parser.parse_args(argv)
    result = observe(args.json)
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
    print()
    return int(args.strict and result['status'] != 'unchanged')


if __name__ == '__main__':
    raise SystemExit(main())
