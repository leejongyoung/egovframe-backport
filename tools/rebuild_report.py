"""실행환경 루트의 모듈 선언 순서대로 센터 배포 파일과 Git 재빌드 결과를 대조한다."""

import argparse
import csv
import re
import zlib
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from . import cache, phase2


@dataclass
class Row:
    project: str
    packaging: str
    official: str = '—'
    target: str = '—'
    sources: str = '—'
    counts: dict | None = None
    binary: dict | None = None


def coordinates(project):
    # validation 0.9는 네임스페이스와 packaging이 없고, Boot는 groupId를 재정의한다.
    ns = {} if project.tag == 'project' else phase2.NS
    fields = []
    for key in ('groupId', 'artifactId', 'version'):
        value = project.findtext(key, '', ns).strip()
        if not value and key != 'artifactId':
            value = project.findtext('parent/' + key, '', ns).strip()
        if not re.fullmatch(r'[a-zA-Z0-9][\w.-]*', value, re.ASCII):
            raise ValueError(f'리터럴 Maven 좌표 필요: {key}')
        fields.append(value)
    packaging = project.findtext('packaging', 'jar', ns).strip()
    if packaging not in ('jar', 'pom'):
        raise ValueError(f'지원하지 않는 packaging: {packaging}')
    return tuple(fields), packaging


def reference(repository, pin):
    if pin is None:
        return '원장 없음', None
    try:
        cache.check(repository, pin, None)
    except FileNotFoundError:
        return '캐시 없음', None
    except (ValueError, BadZipFile) as exc:
        raise ValueError(f'{pin.relative}: {exc}') from exc
    return '확인', repository / pin.relative


def observe(module, gav, repository, pins, row):
    _, name, version = gav
    target = module / 'target' / f'{name}-{version}.jar'
    if target.parent.is_symlink() or target.is_symlink():
        raise ValueError(f'{name}: target 심볼릭 링크')
    row.target = '있음' if target.is_file() else '없음'
    binary_pin = pins.get((gav, '.jar'))
    row.official, official = reference(repository, binary_pin)
    if official and row.target == '있음':
        from .jar_compare import compare

        if target.samefile(official):
            raise ValueError(f'{name}: 재빌드와 센터 파일이 같은 입력')
        pair = compare(official, target)
        if pair['official']['sha256'] != binary_pin.sha256:
            raise ValueError(f'{name}: 대조 중 센터 JAR 변경')
        # 모듈별 파일 목록과 ZIP 차이 내역은 개별 비교 도구에서 제공한다.
        row.binary = {k: pair[k] for k in ('official', 'rebuilt', 'identical', 'bytecode_match',
                                           'classes_equal', 'resources_equal', 'metadata_equal',
                                           'signatures_equal')}

    source_pin = pins.get((gav, cache.SOURCE_JAR))
    row.sources, sources = reference(repository, source_pin)
    if sources:
        from .source_compare import compare as compare_sources

        result = compare_sources(module, sources)
        if result['sources_sha256'] != source_pin.sha256:
            raise ValueError(f'{name}: 대조 중 센터 소스 JAR 변경')
        row.counts = result['counts']


def reactor(directory, digest, repository, pins):
    directory = directory.resolve()
    root = phase2.checked_xml(directory / 'pom.xml', digest)
    gav, packaging = coordinates(root)
    rows = [Row(':'.join(gav), packaging)]
    seen = {gav}
    for declaration in root.findall('modules/module', phase2.NS):
        path = declaration.text.strip()
        module = directory / path
        pom = module / 'pom.xml'
        if not pom.is_relative_to(directory) or pom.resolve() != pom:
            raise ValueError(f'모듈 POM 경로 오류: {path}')
        if not pom.is_file():
            rows.append(Row(path, 'POM 누락'))
            continue
        gav, packaging = coordinates(ET.parse(pom).getroot())
        if gav in seen:
            raise ValueError(f'실행환경 모듈 좌표 중복: {path}')
        seen.add(gav)
        row = Row(':'.join(gav), packaging)
        if packaging == 'jar':
            observe(module, gav, repository, pins, row)
        rows.append(row)
    return rows


def summary(tag, rows):
    pairs = [r.binary for r in rows if r.binary]
    counts = [r.counts for r in rows if r.counts]
    matching = sum(p['bytecode_match'] for p in pairs)
    changed = sum(not p['classes_equal'] for p in pairs)
    empty = len(pairs) - matching - changed
    same_sources = sum(not (c['changed'] or c['missing'] or c['extra']) for c in counts)
    cells = (tag, len(rows), sum(r.packaging == 'pom' for r in rows),
             sum(r.packaging == 'POM 누락' for r in rows), sum(r.packaging == 'jar' for r in rows),
             sum(r.official == '확인' for r in rows), sum(r.target == '있음' for r in rows),
             len(pairs), sum(p['identical'] for p in pairs), matching, changed, empty,
             len(counts), same_sources)
    return '| ' + ' | '.join(map(str, cells)) + ' |'


def detail(row):
    cells = [f'`{row.project}`', row.packaging, row.official, row.target]
    pair = row.binary
    if pair:
        cells.append('일치' if pair['identical'] else '다름')
        for key in ('classes', 'resources', 'metadata', 'signatures'):
            left, right = pair['official'][key], pair['rebuilt'][key]
            if left == right == 0:
                cells.append('양쪽 없음')
            else:
                state = '일치' if pair[key + '_equal'] else '다름'
                cells.append(f'{state} {left}/{right}')
    else:
        cells.extend(['—'] * 5)
    cells.append('/'.join(str(row.counts[k]) for k in ('equal', 'changed', 'missing', 'extra'))
                 if row.counts else row.sources)
    return '| ' + ' | '.join(cells) + ' |'


def report(line43, line51, repository, root=phase2.ROOT):
    tags = phase2.releases(root / 'artifacts/releases.csv')
    pins = {(p.gav, p.suffix): p for p in cache.runtime_pins(root)}
    lines = ['# 실행환경 모듈별 재빌드 대조', '',
             '루트 POM 해시 기준: `artifacts/releases.csv` · 센터 크기·SHA-256 기준: '
             '`artifacts/build-inputs.json`의 `runtime_comparisons`.', '',
             '| 루트 태그 | 루트 포함 | POM 전용 | POM 누락 | JAR 대상 | 센터 확인 | target 있음 | '
             'JAR 대조 | 전체 일치 | 클래스 일치 | 클래스 다름 | 양쪽 클래스 없음 | 소스 대조 | 소스 일치 |',
             '| --- |' + ' ---: |' * 13]
    details = []
    for label, directory in (('4.3.2', line43), ('5.1.0-Beta-2', line51)):
        tag = phase2.CURRENT[label]
        rows = reactor(directory, tags[tag], repository, pins)
        lines.append(summary(tag, rows))
        details.extend(['', f'## {tag}', '',
                        '| 좌표 또는 경로 | 종류 | 센터 JAR | target | 전체 | 클래스 | 리소스 | 메타데이터 | 서명 | 소스 |',
                        '|' + ' --- |' * 10])
        details.extend(detail(row) for row in rows)
    lines.extend(['', '- 집계 단위는 프로젝트다. POM 전용과 POM 누락은 JAR 대상에서 제외한다. '
                  '센터 확인과 target 존재는 독립적으로 세며, 둘 다 있어야 JAR을 대조한다.',
                  '- 전체는 JAR 파일 바이트, 각 구분은 항목 경로와 비압축 바이트 기준이다. '
                  '숫자는 센터/재빌드 파일 수다. 양쪽 클래스가 없으면 바이트코드 일치로 세지 않는다.',
                  '- 소스는 Git과 센터 소스 JAR의 일치/변경/Git 전용/JAR 전용 파일 수다. '
                  '소스 일치는 변경과 양쪽 전용 파일이 모두 없는 경우다. `—`는 대조하지 않은 칸이다.',
                  '- 루트 해시와 파일 비교만으로 작업 트리 전체, 실제 빌드 절차, 시험 통과나 배포 승인을 확인할 수 없다.'])
    return '\n'.join(lines + details) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--line43', required=True, type=Path, help='v4.3.2-Final 작업 트리')
    parser.add_argument('--line51', required=True, type=Path, help='v5.1.0-Beta-2 작업 트리')
    parser.add_argument('--repository', required=True, type=Path, help='센터 파일 캐시 루트')
    parser.add_argument('--output', required=True, type=Path, help='별도 Markdown 파일')
    args = parser.parse_args(argv)
    out = args.output
    try:
        if out.suffix != '.md' or out.is_symlink() or any(
                out.resolve().is_relative_to(p.resolve()) for p in (args.line43, args.line51, args.repository)):
            parser.error('입력 디렉터리 밖의 별도 .md 파일을 지정하세요.')
        text = report(args.line43, args.line51, args.repository)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding='utf-8', newline='\n')
    except (OSError, ValueError, ET.ParseError, csv.Error, BadZipFile, RuntimeError, EOFError, zlib.error) as exc:
        parser.exit(1, f'실행환경 재빌드 대조 실패: {exc}\n')


if __name__ == '__main__':
    main()
