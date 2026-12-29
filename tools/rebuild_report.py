"""실행환경 루트의 모듈 선언 순서대로 센터 배포 파일과 Git 재빌드 결과를 대조한다."""

import argparse
import csv
import hashlib
import json
import re
import zlib
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from . import cache, jar_compare, phase2, provenance, source_compare


STATUS = {'verified': '확인', 'unpinned': '원장 없음', 'cache-missing': '캐시 없음'}
LIMITS = ('커밋은 릴리스 원장의 기준값이다. 루트 POM 일치만으로 작업 트리 전체나 산출물의 출처를 '
          '증명하지 않는다. 센터와 재빌드의 실제 JDK·Maven·플러그인, 빌드 명령, 시험 통과, '
          '서명 유효성이나 배포 승인은 확인하지 않는다.')


@dataclass
class Row:
    path: str
    gav: str | None = None
    packaging: str | None = None
    pom_sha256: str | None = None
    official: dict | None = None
    target: dict | None = None
    sources: dict | None = None
    source_counts: dict | None = None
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
        return {'status': 'unpinned'}, None
    expected = {'url': phase2.MAVEN + pin.relative.as_posix(), 'bytes': pin.size, 'sha256': pin.sha256}
    try:
        cache.check(repository, pin, None)
    except FileNotFoundError:
        return {'status': 'cache-missing', **expected}, None
    except (ValueError, BadZipFile) as exc:
        raise ValueError(f'{pin.relative}: {exc}') from exc
    return {'status': 'verified', **expected}, repository / pin.relative


def observe(module, gav, repository, pins, row, include_details):
    _, name, version = gav
    target = module / 'target' / f'{name}-{version}.jar'
    if target.parent.is_symlink() or target.is_symlink():
        raise ValueError(f'{name}: target 심볼릭 링크')
    binary_pin = pins.get((gav, '.jar'))
    row.official, official = reference(repository, binary_pin)
    if target.is_file():
        if official:
            if target.samefile(official):
                raise ValueError(f'{name}: 재빌드와 센터 파일이 같은 입력')
            row.binary = jar_compare.compare(official, target)
            if row.binary['official']['sha256'] != binary_pin.sha256:
                raise ValueError(f'{name}: 대조 중 센터 JAR 변경')
            if not include_details:
                del row.binary['differences'], row.binary['zip']
            rebuilt = row.binary['rebuilt']
        elif include_details:
            rebuilt = jar_compare.inventory(target).summary
        row.target = {'path': target.relative_to(module).as_posix()}
        if include_details:
            row.target.update(bytes=rebuilt['bytes'], sha256=rebuilt['sha256'])

    source_pin = pins.get((gav, cache.SOURCE_JAR))
    row.sources, sources = reference(repository, source_pin)
    if sources:
        result = source_compare.compare(module, sources)
        if result['sources_sha256'] != source_pin.sha256:
            raise ValueError(f'{name}: 대조 중 센터 소스 JAR 변경')
        row.source_counts = result['counts']


def reactor(directory, digest, repository, pins, include_details):
    directory = directory.resolve()
    pom = directory / 'pom.xml'
    if pom.is_symlink():
        raise ValueError('루트 POM 심볼릭 링크')
    root = phase2.checked_xml(pom, digest)
    gav, packaging = coordinates(root)
    rows = [Row('.', ':'.join(gav), packaging, digest)]
    seen = {gav}
    for declaration in root.findall('modules/module', phase2.NS):
        path = declaration.text.strip()
        module = directory / path
        pom = module / 'pom.xml'
        if Path(path).is_absolute() or not pom.is_relative_to(directory) or pom.resolve() != pom:
            raise ValueError(f'모듈 POM 경로 오류: {path}')
        if not pom.is_file():
            rows.append(Row(path))
            continue
        raw = pom.read_bytes()
        gav, packaging = coordinates(ET.fromstring(raw))
        if gav in seen:
            raise ValueError(f'실행환경 모듈 좌표 중복: {path}')
        seen.add(gav)
        row = Row(path, ':'.join(gav), packaging, hashlib.sha256(raw).hexdigest())
        if packaging == 'jar':
            observe(module, gav, repository, pins, row, include_details)
        rows.append(row)
    return rows


def summary(rows):
    pairs = [r.binary for r in rows if r.binary]
    counts = [r.source_counts for r in rows if r.source_counts]
    matching = sum(p['bytecode_match'] for p in pairs)
    changed = sum(not p['classes_equal'] for p in pairs)
    empty = len(pairs) - matching - changed
    same_sources = sum(not (c['changed'] or c['missing'] or c['extra']) for c in counts)
    return {
        'projects': len(rows), 'pom_only': sum(r.packaging == 'pom' for r in rows),
        'missing_poms': sum(r.packaging is None for r in rows),
        'jar_projects': sum(r.packaging == 'jar' for r in rows),
        'verified_jars': sum(r.official['status'] == 'verified' for r in rows if r.official),
        'targets': sum(r.target is not None for r in rows), 'compared': len(pairs),
        'identical': sum(p['identical'] for p in pairs), 'bytecode_match': matching,
        'classes_differ': changed, 'no_classes': empty,
        'sources_compared': len(counts), 'sources_match': same_sources,
        'matched_class_files': sum(p['official']['classes'] for p in pairs if p['bytecode_match']),
    }


def payloads(rows):
    """대조한 JAR만 분류별로 합산한다. 미생성 JAR과 JAR 안의 누락 경로는 별개다."""
    result = {kind: dict(matching_jars=0, different_jars=0, empty_jars=0,
                         equal=0, changed=0, official_only=0, rebuilt_only=0)
              for kind in jar_compare.KINDS}
    missing_targets = []
    missing_references = []
    for row in rows:
        if row.packaging != 'jar':
            continue
        if row.target is None:
            missing_targets.append(row.gav)
        if row.official['status'] != 'verified':
            missing_references.append(row.gav)
        pair = row.binary
        if pair is None:
            continue
        for kind, counts in result.items():
            diff = pair['differences'][kind]
            official = pair['official'][kind]
            if not pair[kind + '_equal']:
                counts['different_jars'] += 1
            elif official:
                counts['matching_jars'] += 1
            else:
                counts['empty_jars'] += 1
            counts['equal'] += official - len(diff['official_only']) - len(diff['changed'])
            for key, paths in diff.items():
                counts[key] += len(paths)
    return {'missing_targets': missing_targets, 'missing_references': missing_references,
            'kinds': result}


def detail(row):
    cells = [f'`{row.gav or row.path}`', row.packaging or 'POM 누락',
             STATUS[row.official['status']] if row.official else '—',
             ('있음' if row.target else '없음') if row.packaging == 'jar' else '—']
    pair = row.binary
    if pair:
        cells.append('일치' if pair['identical'] else '다름')
        for key in jar_compare.KINDS:
            left, right = pair['official'][key], pair['rebuilt'][key]
            if left == right == 0:
                cells.append('양쪽 없음')
            else:
                state = '일치' if pair[key + '_equal'] else '다름'
                cells.append(f'{state} {left}/{right}')
    else:
        cells.extend(['—'] * 5)
    if row.source_counts:
        cells.append('/'.join(str(row.source_counts[k]) for k in ('equal', 'changed', 'missing', 'extra')))
    else:
        cells.append(STATUS[row.sources['status']] if row.sources else '—')
    return '| ' + ' | '.join(cells) + ' |'


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile('w', encoding='utf-8', newline='\n', dir=path.parent, delete_on_close=False) as stream:
        if isinstance(content, str):
            stream.write(content)
        else:
            json.dump(content, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write('\n')
        stream.close()
        Path(stream.name).replace(path)


def document(records):
    return {'schema_version': 1, 'release_ledger': provenance.RELEASES,
            'center_ledger': 'artifacts/build-inputs.json#runtime_comparisons',
            'limits': LIMITS, 'lines': records}


def line_record(tag, commit, digest, rows, totals):
    return {'tag': tag, 'reference_commit': commit, 'root_pom_sha256': digest,
            'summary': totals, 'payloads': payloads(rows), 'modules': [vars(row) for row in rows]}


def pair_rows(work, rows, comparison, repository, pins):
    """후보 검토서의 한 좌표에 두 벌 중 더 나쁜 결과를 남긴다. 누락 > 불일치 > 일치."""
    from .repro_profile import VALIDATION

    jars = [r for r in rows if r.packaging == 'jar']
    if not pins or {r.gav for r in jars} != pins.keys():
        raise ValueError('원본 전체 빌드와 센터 원장의 JAR 범위 불일치')
    modules = {}
    for row, pair in zip(jars, comparison['jars'], strict=True):
        pin = pins[row.gav]
        if row.gav != pair['gav'] or row.pom_sha256 != pair['pom_sha256']:
            raise ValueError(f'{row.gav}: 반복 빌드 모듈 또는 POM 불일치')
        outputs = {'a': pair['left'], 'b': pair['right']}
        matches = {}
        for arm, jar in outputs.items():
            matches[arm] = None if jar is None else (jar['sha256'], jar['bytes']) == (pin.sha256, pin.size)
            if jar is not None:
                if row.gav == VALIDATION and jar['classes']:
                    raise ValueError(f'{row.gav}: {arm} 원본 validation에 클래스 보충')
                target = work / arm / 'source' / row.path / 'target' / pin.relative.name
                if target.samefile(repository / pin.relative):
                    raise ValueError(f'{row.gav}: {arm} 센터 JAR 재사용')
        selected = min(matches, key=lambda arm: (matches[arm] is not None, bool(matches[arm])))
        row.target = None
        observe(work / selected / 'source' / row.path, pin.gav, repository, {(pin.gav, '.jar'): pin}, row, True)
        row.sources = None  # Linux 전체 실행은 소스 파일을 보관하지 않는다.
        if (row.official['status'] != 'verified'
                or (row.binary['rebuilt'] if row.binary else None) != outputs[selected]):
            raise ValueError(f'{row.gav}: 센터 또는 원본 JAR 대조 불일치')
        modules[row.gav] = {**outputs, 'status': pair['status'], 'center_match': matches, 'selected': selected}
    return modules


def original_pair(line, work, release, repository, pins, root):
    # 반복 실행기와 Linux 로그 대조기도 이 모듈의 reactor를 사용한다.
    from . import artifact_pairs, jar_metadata, repeat_build, repro_profile

    mac = line == 'line43'
    receipt = work / ('result.json' if mac else 'pair.json')
    record = jar_metadata.record(receipt)
    log = 'package.log' if mac else 'build.log'
    if mac:
        if 'validation' in record or record['comparison'] != 'independent-builds':
            raise ValueError('Validation 보충본은 원본 빌드가 아닙니다.')
        repro_profile.settings(line, work, record)
    elif 'mode' in record or record['target'] != line:
        raise ValueError('Beta-2 Linux 원본 전체 빌드가 아닙니다.')
    for name in ('source', log):
        a, b = (work / arm / name for arm in ('a', 'b'))
        if a.resolve() != a or b.resolve() != b or a.samefile(b):
            raise ValueError(f'{line}: 독립된 두 원본 {name} 필요')
    digest = release['sha256']
    comparison = repeat_build.compare(line, work / 'a/source', work / 'b/source', root=root)
    saved = record if mac else record['comparison']
    if any(saved[key] != value for key, value in comparison.items()):
        raise ValueError(f'{line}: 반복 빌드 기록과 원본 JAR 불일치')
    rows = repeat_build.projects(work / 'a/source', digest)
    if mac:
        files = artifact_pairs.source_inventory(line, work, record)
        exits = {}
        for arm, build in zip(('a', 'b'), record['builds'], strict=True):
            source = work / arm / 'source'
            projects = rows if arm == 'a' else repeat_build.projects(source, digest)
            artifact_pairs.extraction(source, files, projects)
            contents = (work / arm / log).read_text('utf-8')
            repro_profile.toolchain(line, contents, build, repeat_build.selected(projects, None))
            artifact_pairs.executions(line, contents, projects, source)
            exits[arm] = build['exit']
    else:
        settings = {'tag': release['tag'], 'root_pom_sha256': digest, 'outputTimestamp': repeat_build.TIMESTAMP,
                    'settings_sha256': repeat_build.sha256(repeat_build.SETTINGS)}
        artifact_pairs.linux_full(line, work, settings, comparison['jars'])
        exits = record['exit']
    if exits.keys() != {'a', 'b'} or any(type(code) is not int for code in exits.values()):
        raise ValueError(f'{line}: 원본 A·B의 Maven 종료 코드 필요')
    logs = {arm: repeat_build.sha256(work / arm / log) for arm in ('a', 'b')}
    if logs['a'] == logs['b']:
        raise ValueError(f'{line}: 독립된 두 실행 로그 미확인')
    modules = pair_rows(work, rows, comparison, repository, pins)
    result = line_record(release['tag'], release['commit'], digest, rows, summary(rows))
    result['original_pair'] = {
        'platform': 'macOS arm64' if mac else 'linux/arm64', 'goals': 'clean package' if mac else 'clean verify',
        'receipt_sha256': repeat_build.sha256(receipt), 'exit': exits,
        'log_sha256': logs,
        'summary': {k: v for k, v in comparison.items() if k != 'jars'}, 'modules': modules}
    return result


def paired_report(line43, line51, repository, root=phase2.ROOT):
    releases = root / provenance.RELEASES
    phase2.releases(releases)
    refs = {r['tag']: r for r in phase2.rows(releases, ('tag', 'commit', 'sha256'))}
    jars = [p for p in cache.runtime_pins(root) if p.suffix == '.jar']
    records = []
    for line, work, label, versions in (('line43', line43, '4.3.2', ('4.3.2', '0.9')),
                                        ('line51', line51, '5.1.0-Beta-2', ('5.1.0',))):
        pins = {':'.join(p.gav): p for p in jars if p.gav[2] in versions}
        records.append(original_pair(line, work.resolve(), refs[phase2.CURRENT[label]], repository, pins, root))
    return document(records)


def raw_verdict(record):
    """실물 대조가 끝난 원본 두 벌만 판정한다. 한쪽만 생성된 좌표도 분모에서 빼지 않는다."""
    pair = record['original_pair']
    exits, counts = pair['exit'], pair['summary']
    expected = counts['expected']
    matches = [module['center_match'] for module in pair['modules'].values()]
    both = sum(m['a'] is True and m['b'] is True for m in matches)
    repeated = exits['a'] == exits['b'] == 0 and counts['identical'] == expected
    reproduced = repeated and both == expected
    arms = ' · '.join(f'{arm.upper()} {sum(m[arm] is True for m in matches)}/'
                      f'{sum(m[arm] is not None for m in matches)}' for arm in ('a', 'b'))
    text = (f"{record['tag']} Maven 종료 A/B {exits['a']}/{exits['b']} · "
            f"A↔B {counts['identical']}/{expected} (한쪽 이상 미생성 {counts['missing']} · 다름 {counts['different']}) · "
            f"원본 전체 반복 {'충족' if repeated else '미충족'} · 센터 일치/생성 {arms} · "
            f"두 벌 모두 센터 일치 {both}/{expected} · 센터 원본 재현 {'충족' if reproduced else '미충족'}")
    return reproduced, text


def next_check(module, pair):
    if pair['a'] is None or pair['b'] is None:
        absent = '·'.join(arm.upper() for arm in ('a', 'b') if pair[arm] is None)
        return f'{absent} 미생성: `{module["path"]}` 빌드 로그에서 컴파일·패키징 실패 확인'
    if pair['status'] == 'different':
        return '반복 불일치: A·B의 입력 지문과 컴파일·포장 조건부터 대조'
    binary = module['binary']
    if binary['identical']:
        return '센터 원시 바이트 일치'
    checks = []
    classes = binary['differences']['classes']
    if classes['official_only']:
        checks.append(f"클래스 {len(classes['official_only'])}개 누락: 원본 소스·생성 입력 확인")
    if classes['changed'] or classes['rebuilt_only']:
        checks.append('클래스 변경·추가: JDK·컴파일러 옵션·의존성 대조')
    if not binary['resources_equal']:
        checks.append('리소스 포함·제외 규칙 대조')
    if not binary['metadata_equal']:
        checks.append('매니페스트·Maven 메타데이터 생성 조건 대조')
    if not binary['signatures_equal']:
        checks.append('서명 관련 파일의 공급자 기록 확인')
    return '; '.join(checks) or '비압축 파일 일치: ZIP 순서·시각·권한·압축 조건 대조'


def verdict_markdown(records, verdicts):
    lines = ['# 원본 JAR 재현 판정', '',
             '분모는 POM 전용을 제외한 기본 JAR 좌표 전체다. 원본 A·B의 정상 종료와 모든 좌표의 '
             'A·B·센터 전체 SHA-256 일치가 필요하다. 보충본·별도 컴파일·재포장으로 대체하지 않는다. '
             '재현 판정은 시험·서명·배포 승인이 아니다.']
    states = {True: '일치', False: '다름', None: '미생성'}
    for record, (_, text) in zip(records, verdicts, strict=True):
        pair = record['original_pair']
        lines.extend(['', f"## {record['tag']} · {pair['platform']} · `{pair['goals']}`", '', text, '',
                      f"실행 영수증 SHA-256 `{pair['receipt_sha256']}`", '',
                      '| 좌표 | A↔B | A↔센터 | B↔센터 | 판정·다음 확인 |', '|---|---|---|---|---|'])
        for module in record['modules']:
            if module['packaging'] != 'jar':
                continue
            gav = module['gav']
            item = pair['modules'][gav]
            matches = item['center_match']
            local = '비교 불가' if None in matches.values() else states[item['status'] == 'identical']
            lines.append(f"| `{gav}` | {local} | {states[matches['a']]} | {states[matches['b']]} | "
                         f"{next_check(module, item)} |")
    return '\n'.join(lines) + '\n'


def report(line43, line51, repository, root=phase2.ROOT, *, json_output=None):
    releases = root / 'artifacts/releases.csv'
    tags = phase2.releases(releases)
    commits = {r['tag']: r['commit'] for r in phase2.rows(releases, ('tag', 'commit', 'sha256'))}
    pins = {(p.gav, p.suffix): p for p in cache.runtime_pins(root)}
    lines = ['# 실행환경 모듈별 재빌드 대조', '',
             '루트 POM 해시 기준: `artifacts/releases.csv` · 센터 크기·SHA-256 기준: '
             '`artifacts/build-inputs.json`의 `runtime_comparisons`.', '',
             '| 루트 태그 | 루트 포함 | POM 전용 | POM 누락 | JAR 대상 | 센터 확인 | target 있음 | '
             'JAR 대조 | 전체 일치 | 클래스 일치 | 클래스 다름 | 양쪽 클래스 없음 | 소스 대조 | 소스 일치 | '
             '일치 모듈의 클래스 파일 |',
             '| --- |' + ' ---: |' * 14]
    details = []
    records = []
    for label, directory in (('4.3.2', line43), ('5.1.0-Beta-2', line51)):
        tag = phase2.CURRENT[label]
        rows = reactor(directory, tags[tag], repository, pins, json_output is not None)
        totals = summary(rows)
        lines.append(f'| {tag} | ' + ' | '.join(map(str, totals.values())) + ' |')
        if json_output is not None:
            records.append(line_record(tag, commits[tag], tags[tag], rows, totals))
        details.extend(['', f'## {tag}', '',
                        f'기준 커밋 `{commits[tag]}` · 대조한 루트 POM SHA-256 `{tags[tag]}`', '',
                        '| 좌표 또는 경로 | 종류 | 센터 JAR | target | 전체 | 클래스 | 리소스 | 메타데이터 | 서명 | 소스 |',
                        '|' + ' --- |' * 10])
        details.extend(detail(row) for row in rows)
    lines.extend(['', '- 마지막 열만 클래스 일치 모듈의 파일 수 합계다. 나머지는 프로젝트 수다. '
                  'POM 전용과 POM 누락은 JAR 대상에서 제외한다. '
                  '센터 확인과 target 존재는 독립적으로 세며, 둘 다 있어야 JAR을 대조한다.',
                  '- 전체는 JAR 파일 바이트, 각 구분은 항목 경로와 비압축 바이트 기준이다. '
                  '숫자는 센터/재빌드 파일 수다. 양쪽 클래스가 없으면 바이트코드 일치로 세지 않는다.',
                  '- 소스는 Git과 센터 소스 JAR의 일치/변경/Git 전용/JAR 전용 파일 수다. '
                  '소스 일치는 변경과 양쪽 전용 파일이 모두 없는 경우다. `—`는 대조하지 않은 칸이다.',
                  '- ' + LIMITS])
    if json_output is not None:
        save(json_output, document(records))
    return '\n'.join(lines + details) + '\n'


def main(argv=None, *, root=phase2.ROOT):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--line43', required=True, type=Path, help='v4.3.2-Final 작업 트리 또는 원본 반복 폴더')
    parser.add_argument('--line51', required=True, type=Path, help='v5.1.0-Beta-2 작업 트리 또는 Linux 전체 반복 폴더')
    parser.add_argument('--repository', required=True, type=Path, help='센터 파일 캐시 루트')
    parser.add_argument('--output', type=Path, help='단일 트리 대조 또는 원본 두 벌의 좌표별 판정 Markdown 파일')
    parser.add_argument('--original-pair', action='store_true', help='원본 두 벌을 대조해 후보 검토용 JSON 생성 또는 검증')
    parser.add_argument('--strict', action='store_true', help='원본 두 벌이 센터 전체를 재현하지 못하면 종료 1')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--json-output', type=Path, help='같은 대조 결과와 출처를 담을 별도 JSON 파일')
    output.add_argument('--verify', type=Path, help='원본 두 벌과 다시 대조할 기존 JSON')
    args = parser.parse_args(argv)
    if args.original_pair:
        if not (args.json_output or args.verify):
            parser.error('--original-pair에는 --json-output 또는 --verify가 필요합니다.')
    elif not args.output or args.verify or args.strict:
        parser.error('단일 트리 대조에는 --output이 필요하며 --verify와 --strict는 원본 두 벌 전용입니다.')
    try:
        inputs = [p.resolve() for p in (args.line43, args.line51, args.repository, root / 'artifacts')]
        for out, suffix in ((args.output, '.md'), (args.json_output, '.json')):
            if out is None:
                continue
            path = out.resolve()
            if (out.suffix != suffix or out.is_symlink() or path.is_dir()
                    or any(path.is_relative_to(p) for p in inputs)):
                parser.error(f'입력 디렉터리 밖의 별도 {suffix} 파일을 지정하세요.')
            if args.original_pair and (out.exists() or not path.is_relative_to(root / 'build')):
                parser.error(f'build/ 아래의 새 {suffix} 파일을 지정하세요.')
        if args.output and args.json_output:
            md, data = args.output.resolve(), args.json_output.resolve()
            if md.is_relative_to(data) or data.is_relative_to(md):
                parser.error('Markdown과 JSON은 서로 다른 파일을 지정하세요.')
        if args.original_pair:
            data = paired_report(args.line43, args.line51, args.repository, root)
            if args.verify:
                provenance.verify(args.verify, data)
            else:
                args.json_output.parent.mkdir(parents=True, exist_ok=True)
                with args.json_output.open('xb') as stream:
                    stream.write(provenance.encode(data))
            verdicts = [raw_verdict(record) for record in data['lines']]
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                with args.output.open('x', encoding='utf-8', newline='\n') as stream:
                    stream.write(verdict_markdown(data['lines'], verdicts))
            for _, text in verdicts:
                print(text)
            if args.strict and not all(passed for passed, _ in verdicts):
                parser.exit(1)
            return
        text = report(args.line43, args.line51, args.repository, root, json_output=args.json_output)
        save(args.output, text)
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError, csv.Error, BadZipFile, RuntimeError,
            EOFError, zlib.error) as exc:
        parser.exit(2 if args.strict else 1, f'실행환경 재빌드 대조 실패: {exc}\n')


if __name__ == '__main__':
    main()
