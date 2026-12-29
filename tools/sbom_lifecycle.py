"""빌드 순서에 따라 계열별 Maven 시험 의존성의 관측 이력을 작성합니다."""

import argparse
import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory

from . import sbom, sbom_diff, sbom_history


@dataclass
class Observation:
    first: int
    last: int
    item: sbom_diff.Component
    events: list[str] = field(default_factory=list)


def evidence(key, previous, number, current):
    before = previous.item
    prefix = f'| {sbom_diff.cell(key)} | {previous.last} → {number} |'
    for algorithm in sorted(before.hashes.keys() | current.hashes.keys()):
        old, new = before.hashes.get(algorithm), current.hashes.get(algorithm)
        if old != new:
            label = '해시 불일치' if old and new else '해시 기재 차이'
            yield f'{prefix} {algorithm} {label} | {old or "미기재"} | {new or "미기재"} |'
    if before.licenses != current.licenses:
        yield (f'{prefix} 라이선스 | {sbom_diff.listing(before.licenses)} | '
               f'{sbom_diff.listing(current.licenses)} |')
    if before.scope != current.scope:
        yield f'{prefix} scope | {before.scope or "미기재"} | {current.scope or "미기재"} |'


class Timeline:
    def __init__(self):
        self.seen = {}
        self.previous = set()
        self.summary = []
        self.details = []
        self.changed = False

    def observe(self, number, inventory):
        present = set()
        added = returned = changed = 0
        for module in sorted(inventory.modules):
            for version, item in sorted(inventory.modules[module].items()):
                key = f'{module}@{version}'
                present.add(key)
                previous = self.seen.get(key)
                if previous is None:
                    entry = self.seen[key] = Observation(number, number, item)
                    if number > 1:
                        added += 1
                        entry.events.append(f'{number} 추가')
                    continue
                if previous.last != number - 1:
                    returned += 1
                    previous.events.append(f'{number} 재등장')
                # A gap does not erase the last observed evidence for this exact coordinate.
                if previous.item != item:
                    changed += 1
                    previous.events.append(f'{number} 기록 변경')
                    self.details.extend(evidence(key, previous, number, item))
                    previous.item = item
                previous.last = number
        absent = self.previous - present
        for key in absent:
            self.seen[key].events.append(f'{number} 미관측')
        self.changed |= bool(added or absent or returned or changed)
        self.summary.append(f'| {number} | {len(present)} | {added} | {len(absent)} | {returned} | {changed} |')
        self.previous = present

    def rows(self, line):
        yield f'## {line}'
        yield ''
        yield '| 순서 | 관측 | 추가 | 미관측 전환 | 재등장 | 기록 변경 |'
        yield '| ---: | ---: | ---: | ---: | ---: | ---: |'
        yield from self.summary
        yield ''
        yield '| 좌표 | 배포 JAR 대조 | 최초 관측 | 마지막 관측 | 최종 상태 | 변동 순서 |'
        yield '| --- | --- | ---: | ---: | --- | --- |'
        # Receipt verification binds every managed JAR to this line's pinned version and hash.
        matched = {f'{group}:{name}@{version}' for (group, name), (version, _) in sbom.pinned_jars(line).items()}
        for key, entry in sorted(self.seen.items()):
            scope = '일치' if key in matched else '범위 밖'
            state = '관측' if key in self.previous else '미관측'
            events = ' · '.join(entry.events) or '—'
            yield f'| {sbom_diff.cell(key)} | {scope} | {entry.first} | {entry.last} | {state} | {events} |'
        yield ''
        if self.details:
            yield '| 좌표 | 직전 관측 → 이번 관측 | 항목 | 이전 값 | 이번 값 |'
            yield '| --- | --- | --- | --- | --- |'
            yield from self.details
            yield ''


def report(history, records):
    if len(records) < 2:
        raise ValueError('빌드 기록을 실행 순서대로 두 개 이상 지정하세요.')
    rows = ['# Maven 검증 의존성 관측 이력', '',
            '시험 클래스 경로에서 관측한 JAR만 다룹니다. 운영 설치·제거, 공식 배포 여부나 지원 종료를 판정하지 않습니다.',
            '배포 JAR 대조는 해당 계열의 관리 좌표와 SHA-256 기준입니다. 범위 밖 JAR의 출처는 확인하지 않습니다.', '',
            '| 순서 | 빌드 기록 | SBOM 시점 ID |', '| ---: | --- | --- |']
    labels = set()
    lines = {line: Timeline() for line in sbom_history.FILES}
    previous = None
    for number, (label, digest) in enumerate(records, 1):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}', label) or label in labels:
            raise ValueError('빌드 식별자는 영숫자로 시작하는 고유한 ASCII 영숫자·점·밑줄·붙임표 1~80자입니다.')
        labels.add(label)
        if previous != digest:
            directory = sbom_history.point(history, digest)
            sbom_history.verify(directory)
            inventories = {line: sbom_diff.load(directory / name)
                           for line, (name, _) in sbom_history.FILES.items()}
            previous = digest
        rows.append(f'| {number} | `{label}` | `{digest}` |')
        for line, inventory in inventories.items():
            lines[line].observe(number, inventory)
    rows.extend(['', '첫 기록은 기준입니다. 미관측 전환은 직전 목록에서 사라진 첫 회만 셉니다.',
                 '재등장 때도 마지막 관측과 비교하므로 재등장과 기록 변경이 겹칠 수 있습니다.', ''])
    for line, timeline in lines.items():
        rows.extend(timeline.rows(line))
    return '\n'.join(rows), any(timeline.changed for timeline in lines.values())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--history', type=Path, required=True, help='SBOM 시점 보관소')
    parser.add_argument('--record', nargs=2, action='append', required=True, metavar=('BUILD', 'ID'),
                        help='빌드 식별자와 시점 ID를 오래된 실행부터 순서대로 반복 지정')
    parser.add_argument('--output', type=Path, required=True, help='보관소 밖 Markdown 파일')
    parser.add_argument('--strict', action='store_true', help='중간 변동도 있으면 보고서 작성 후 1로 종료')
    args = parser.parse_args(argv)
    output = args.output
    try:
        if (output.suffix != '.md' or output.is_symlink()
                or output.resolve().is_relative_to(args.history.resolve())):
            raise ValueError('보관소 밖의 .md 파일을 지정하세요.')
        text, changed = report(args.history, args.record)
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=output.parent) as temp:
            pending = Path(temp) / output.name
            pending.write_text(text, encoding='utf-8', newline='\n')
            pending.replace(output)
    except OSError as exc:
        parser.error(exc.strerror)
    except (csv.Error, KeyError, IndexError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    print('SBOM 이력: 차이 있음' if changed else 'SBOM 이력: 비교 항목 차이 없음')
    return int(args.strict and changed)


if __name__ == '__main__':
    raise SystemExit(main())
