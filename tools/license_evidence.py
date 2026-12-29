"""POM의 SPDX 선언 근거와 JAR별 LICENSE·NOTICE 단서를 분리해 검토표로 내보낸다."""

import argparse
import csv
import hashlib
import re
import zlib
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from xml.parsers import expat
from zipfile import BadZipFile, ZipFile

from tools import (attribution, cache, integration_origins, inventory, jar_compare, notice_audit,
                   notices, pairs, phase2, provenance, rights, rights_gate)

OUTPUT = phase2.ROOT / 'build/phase15/54/license-evidence.csv'
OUTPUT_ROOTS = (OUTPUT.parent, phase2.ROOT / 'build/phase14/52', phase2.ROOT / 'build/phase13/41',
                phase2.ROOT / 'build/phase12/41', phase2.ROOT / 'build/phase11/39',
                phase2.ROOT / 'build/phase10/29',
                phase2.ROOT / 'build/phase8/11', phase2.ROOT / 'build/phase9/16')
PARENT_TRACE = ('parent_declaration_gav', 'parent_declaration_pom_sha256', 'parent_license_offset',
                'parent_license_bytes', 'parent_license_sha256', 'parent_unresolved')
HEADER = (*phase2.GAV, 'declared_spdx', 'parent_spdx', 'binary_apache_text', 'sources_apache_text',
          'review_reasons', 'follow_up', *(key for key in attribution.HEADER if key not in phase2.GAV),
          'parent_check', 'parent_license_url', 'review_routes', 'tags', 'declaration_issue',
          'license_pair', 'notice_pair', 'triage', 'active_lines', 'tag_check',
          'public_gav', 'public_binary_sha256', 'public_notice_texts', 'public_notice', 'public_notice_copyright',
          *PARENT_TRACE)
ROLES = ('binary_license', 'binary_notice', 'sources_license', 'sources_notice')
INDEX_HEADER = ('text_sha256', 'identifier', 'modules', 'occurrences', *ROLES,
                'example_gav', 'example_jar', 'example_jar_sha256', 'example_entry')
SOURCE_HEADER = (*phase2.GAV, 'sources_sha256', 'finding', 'header_sha256', 'files',
                 'example_entry', 'example_file_sha256')
FILE_HEADER = (*phase2.GAV, 'active_lines', 'sources_sha256', 'source_entry', 'file_sha256',
               'finding', 'header_sha256', 'request', 'binary_sha256', 'class_check', 'class_entry', 'class_sha256')
GROUP_FIELDS = ('active_lines', 'tag_check', 'triage', 'review_routes', 'evidence_gaps', 'pom_evidence',
                'declared_spdx', 'parent_spdx', 'parent_check', 'parent_chain', 'declaration_issue',
                'binary_apache_text', 'sources_apache_text', 'license_pair', 'notice_pair',
                'binary_texts', 'sources_texts', 'component_hints', 'third_party_terms',
                'public_notice', 'public_notice_copyright', 'public_notice_texts')
GROUP_HEADER = ('modules', 'priority', *GROUP_FIELDS, 'source_findings', 'source_tasks', 'members')
PRIORITIES = ('recover', 'reconcile', 'scope', 'copies', 'attribution')
PRIORITY_FIELDS = (*phase2.GAV, 'active_lines', 'tags', 'pom_sha256', 'binary_sha256', 'sources_sha256',
                   'declared_spdx', 'parent_spdx', 'parent_chain', 'parent_check', 'license_pair', 'notice_pair',
                   'binary_apache_text', 'binary_notice', 'binary_texts', 'sources_apache_text', 'sources_notice',
                   'sources_texts', 'public_gav', 'public_binary_sha256', 'public_notice_texts', 'public_notice',
                   'public_notice_copyright', 'component_hints', 'third_party_terms', 'evidence_gaps', 'review_routes',
                   *PARENT_TRACE)
PRIORITY_HEADER = (*PRIORITY_FIELDS, 'source_counts', 'source_tasks', 'file_requests',
                   'binary_actions', 'sources_actions', 'disposition')
REDISTRIBUTION_HEADER = (*rights_gate.SCOPE, 'active_lines', 'form', 'pair', 'pom_evidence',
                         'apache_text', 'notice', 'notice_titles', 'texts', 'linked_entries', 'trace_entries',
                         'public_gav', 'public_jar_sha256', 'public_license', 'public_notice', 'public_notice_copyright',
                         'equal_code', 'changed_code', 'public_only', 'center_only', 'changed_source_headers',
                         'form_requests', 'delivery_requests', *rights_gate.CHECKS, 'status')
# 직접 읽은 첫 주석과 바이트가 같은 경우에만 구체적인 확인 항목을 연결한다.
HEADER_REQUESTS = {
    'bc7733295d206b9fc8f5caee3db21e563a3176f60af97153cce588cd1ad9f97d': 'check-asm-terms',
    '17dd420d6c83123ca9f29b488d2f235f48bc1322d2d24a753f4bef6497287804': 'check-asm-terms',
    '2e3a7ab0ebcee86beaeec8cd01b6990f47d0078a773731c285645748d8702760': 'check-asf-notice',
    '139d4c1a93d904cb61eb6e58261b8f51667cb35878985fa466f1871bbf82386a': 'resolve-apache-url',
    'b8bcbe4e0999ad36e718ed93654d393a874fdecac356b5bc13b364bd7e16dd50': 'check-permission-notice',
}
SOURCE_TASKS = {
    'archive-unknown': 'recover-archive',
    'no-jvm-source': 'locate-sources',
    'unreadable': 'recover-header',
    'no-clue': 'request-file-terms',
    'other-clues': 'identify-file-terms',
    'spdx-review': 'review-spdx-expression',
    'spdx-apache': 'check-file-scope',
    'apache-phrases': 'check-file-scope',
}
SOURCE_SUFFIXES = ('.java', '.kt', '.aj', '.groovy')
MAX_SOURCE = 2 << 20
LINE_COMMENT = re.compile(rb'//[^\r\n]*(?:(?:\r\n?|\n)[ \t]*//[^\r\n]*)*')
APACHE_URL = re.compile(r'https?://www\.apache\.org/licenses/LICENSE-2\.0(?:\.txt)?(?=\s|$)')


@dataclass
class TextEvidence:
    identifier: str
    example: tuple
    modules: int = 0
    counts: Counter = field(default_factory=Counter)


def source_finding(raw):
    """첫 주석의 단서만 식별한다. 파일 본문이나 선언을 다른 파일에 적용하지 않는다."""
    start = raw.removeprefix(b'\xef\xbb\xbf').lstrip()
    if start.startswith(b'/*'):
        end = start.find(b'*/', 2)
        if end == -1:
            return 'unreadable', ''
        header = start[:end + 2]
        content = header[2:-2]
    elif match := LINE_COMMENT.match(start):
        header = content = match[0]
    else:
        return 'no-clue', ''
    try:
        text = content.decode('utf-8')
    except UnicodeDecodeError:
        return 'unreadable', ''
    if '\x00' in text:
        return 'unreadable', ''
    lines = [line.lstrip(' \t*/').strip() for line in text.splitlines()]
    joined = ' '.join(' '.join(lines).split())
    lower = joined.lower()
    if 'spdx-license-identifier' in lower:
        exact = 'SPDX-License-Identifier: Apache-2.0'
        finding = ('spdx-apache' if exact in lines and lower.count('spdx-license-identifier') == 1
                   else 'spdx-review')
    elif 'licensed under the apache license, version 2.0' in lower and APACHE_URL.search(joined):
        finding = 'apache-phrases'
    elif re.search(r'\b(?:licen[cs]e\w*|copyright|redistribution\w*|permission)\b|©', joined, re.I):
        finding = 'other-clues'
    else:
        return 'no-clue', ''
    return finding, hashlib.sha256(header).hexdigest()


def source_headers(repository, gav, digest, *, file_reviews=None, on_no_clue=None):
    """단서별 집계와 대표 위치를 남기며, 요청 시 단서 없는 파일을 각각 전달한다."""
    pin = cache.Pin(gav, cache.SOURCE_JAR, digest)
    counts = Counter()
    examples = {}
    if not digest:
        yield 'archive-unknown', '', 0, '', ''
        return
    try:
        stream = (repository / pin.relative).open('rb')
    except FileNotFoundError:
        yield 'archive-unknown', '', 0, '', ''
        return
    with stream:
        if stream.seek(0, 2) > notices.MAX_JAR:
            raise ValueError(f'{pin.relative.name}: 소스 JAR 크기 제한 초과')
        stream.seek(0)
        if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
            raise ValueError(f'{pin.relative.name}: 소스 JAR SHA-256 불일치')
        stream.seek(0)
        seen = set()
        expanded = 0
        with ZipFile(stream) as archive:
            for info in archive.infolist():
                path = info.filename
                if not path.endswith(SOURCE_SUFFIXES):
                    continue
                expanded += info.file_size
                if (path in seen or not notices.SAFE_PATH.fullmatch(path) or '..' in path.split('/')
                        or len(seen) >= 2048 or info.file_size > MAX_SOURCE or expanded > notices.MAX_JAR):
                    raise ValueError(f'{pin.relative.name}: 소스 경로·중복·개수·크기 확인 필요')
                jar_compare.check_entry(info)
                seen.add(path)
                with archive.open(info) as source:
                    raw = source.read(MAX_SOURCE + 1)
                if len(raw) != info.file_size:
                    raise BadZipFile('소스 크기 불일치')
                key = source_finding(raw)
                review = file_reviews is not None and key[0] in ('other-clues', 'spdx-review', 'unreadable')
                unclassified = on_no_clue is not None and key[0] == 'no-clue'
                if key not in examples or review or unclassified:
                    file_sha = hashlib.sha256(raw).hexdigest()
                    examples.setdefault(key, (path, file_sha))
                    if review:
                        file_reviews[path] = (file_sha, *key, HEADER_REQUESTS.get(key[1], SOURCE_TASKS[key[0]]))
                    if unclassified:
                        on_no_clue(path, file_sha, raw)
                counts[key] += 1
    if not counts:
        yield 'no-jvm-source', '', 0, '', ''
    for key, count in sorted(counts.items()):
        yield *key, count, *examples[key]


def class_evidence(repository, gav, digest, files):
    """기본 JAR에 같은 경로의 .class가 있는지만 확인한다. 빌드 대응을 추정하지 않는다."""
    pin = cache.Pin(gav, '.jar', digest)
    wanted = {path[:-5] + '.class' for path in files if path.endswith('.java')}
    result = {}
    if not wanted:
        return result
    with (repository / pin.relative).open('rb') as stream:
        if stream.seek(0, 2) > notices.MAX_JAR:
            raise ValueError(f'{pin.relative.name}: 기본 JAR 크기 제한 초과')
        stream.seek(0)
        if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
            raise ValueError(f'{pin.relative.name}: 기본 JAR SHA-256 불일치')
        stream.seek(0)
        expanded = 0
        with ZipFile(stream) as archive:
            for info in archive.infolist():
                if info.filename not in wanted:
                    continue
                jar_compare.check_entry(info)
                expanded += info.file_size
                if info.filename in result or expanded > notices.MAX_JAR:
                    raise ValueError(f'{pin.relative.name}: 클래스 중복·크기 확인 필요')
                with archive.open(info) as member:
                    head = member.read(8)
                    if len(head) != 8 or not head.startswith(b'\xca\xfe\xba\xbe'):
                        raise ValueError(f'{pin.relative.name}: 클래스 헤더 오류')
                    result[info.filename] = hashlib.file_digest(member, lambda: hashlib.sha256(head)).hexdigest()
    return result


def file_rows(repository, gav, row, files):
    unknown = not row['binary_sha256'] or 'unknown' in (row['binary_license'], row['binary_notice'])
    classes = {} if unknown else class_evidence(repository, gav, row['binary_sha256'], files)
    for path, details in sorted(files.items()):
        entry = path[:-5] + '.class' if path.endswith('.java') else ''
        if not entry:
            state = 'not-checked'
        elif unknown:
            state = 'unknown'
        else:
            state = 'same-path' if entry in classes else 'absent'
        yield (*gav, row['active_lines'], row['sources_sha256'], path, *details, row['binary_sha256'],
               state, entry, classes.get(entry, ''))


def public_binaries(central, coordinates):
    """고정한 Integration 공개판 파일 목록에서 대조할 기본 JAR을 한 번씩만 읽는다."""
    result = {}
    for version in integration_origins.PUBLIC:
        names = {name for group, name, managed in coordinates if group == integration_origins.GROUP
                 and name != integration_origins.BOM and managed.partition('-egov.')[0] == version}
        hashes = integration_origins.public_files(central, version, names, opener=None)
        for name in names:
            path = integration_origins.relative(name, version, '.jar')
            result[name, version] = notice_audit.public_archive(central / path, hashes[path], version)
            result[name, version]['sources_sha256'] = hashes[integration_origins.relative(name, version, '-sources.jar')]
    return result


def compare_public_notice(row, repository, gav, public):
    group, name, version = gav
    if group != integration_origins.GROUP:
        return
    if public is None:
        row['public_notice'] = row['public_notice_copyright'] = 'not-checked'
        return
    base = version.partition('-egov.')[0]
    if (name, base) not in public:
        raise ValueError(f'{name}:{version}: 공개판 대조 근거 누락')
    reference = public[name, base]
    row['public_gav'] = f'{group}:{name}:{base}'
    row['public_binary_sha256'] = reference['jar_sha256']
    row['public_notice_texts'] = ';'.join(f"{item['path']}:{item['raw_sha256']}" for item in reference['notice'])
    if row['binary_notice'] == 'unknown':
        row['public_notice'] = row['public_notice_copyright'] = 'unknown'
        return
    texts = [item.split(':')[:3] for item in row['binary_texts'].split(';') if item.startswith('notice:')]
    path = repository / cache.Pin(gav, '.jar', row['binary_sha256']).relative
    comparison = notice_audit.compare_public(reference, notice_audit.entries(path, texts, version))
    row['public_notice'] = comparison['notice']
    row['public_notice_copyright'] = comparison['notice_copyright']
    if (comparison['notice'] not in ('equal', 'absent', 'title-version-only')
            or comparison['notice_copyright'] not in ('equal', 'absent')):
        row['review_routes'] = ';'.join(filter(None, (row['review_routes'], 'compare-public-notice')))
        row['follow_up'] += ';공개판과 다른 NOTICE 본문·저작권 행의 변경 근거와 해당 버전 고지 요청'


def priority(row, tasks):
    if row['triage'] == 'recover-cache' or tasks.intersection(('recover-archive', 'recover-header', 'locate-sources')):
        return 'recover'
    if (row['triage'] in ('conflict', 'compare-texts', 'declaration') or 'resolve-apache-url' in tasks
            or 'compare-public-notice' in row['review_routes']):
        return 'reconcile'
    if (row['parent_chain'] or row['component_hints'] or 'conditional-source' in row['third_party_terms']
            or tasks.intersection(('identify-file-terms', 'review-spdx-expression'))):
        return 'scope'
    return 'copies' if row['triage'] in ('both-copies', 'one-copy') else 'attribution'


def review_group(row, findings, requests=()):
    """첫 요청만 같더라도 계열·파일별 본문·누락·병행 요청이 다르면 분리한다."""
    tasks = {SOURCE_TASKS[finding] for finding in findings}
    tasks.update(requests)
    return (priority(row, tasks), *(row[field] for field in GROUP_FIELDS),
            ';'.join(sorted(findings)), ';'.join(sorted(tasks)))


def jar_actions(row, jar, counts, exceptions):
    """한쪽 JAR의 미발견·불일치를 다른 쪽에 전가하지 않는다."""
    gaps = row['evidence_gaps'].split(';')
    terms = row['third_party_terms'].split(';')
    routes = row['review_routes'].split(';')
    actions = []
    if jar == 'sources':
        if any(request == 'resolve-apache-url' for *_, request in exceptions.values()):
            actions.append('첫 주석의 https// 주소와 공식 원문 대조·공급자 적용 근거 요청')
        if counts.get('no-clue'):
            actions.append('첫 주석 단서 없는 파일의 별도 적용 근거 요청')
    if row['declaration_issue']:
        actions.append('선언 원문·주소 대조')
    if row['parent_chain']:
        actions.append('부모 선언의 수정분 적용 근거 요청')
    if row[f'{jar}_apache_text'] in ('absent', 'insufficient'):
        actions.append('주 LICENSE 사본 제공 위치 요청')
    if row[f'{jar}_notice'] == 'absent':
        actions.append('해당 버전 NOTICE 원문·제공 위치 요청')
    if f'{jar}-notice:check-jpa-2.7-M2' in gaps:
        actions.append(f"NOTICE 제목 2.7 M2와 {row['version']} 불일치 해명·해당 버전 원문 요청")
    if jar == 'binary' and 'compare-public-notice' in routes:
        actions.append('공개판 대비 NOTICE 본문·저작권 행 변경 근거 요청')
    if 'compare-texts' in routes:
        actions.append('양쪽 JAR의 공통·상이 본문별 적용 대상 대조')
    for gap in gaps:
        if gap.startswith(f'{jar}-license:unidentified:'):
            actions.append(f"{gap.split(':', 2)[2]} 적용 코드·버전 확인")
    for term in terms:
        if not term or (term == 'retain-source-terms' and jar == 'binary') or (
                term == 'reproduce-binary-terms' and jar == 'sources'):
            continue
        actions.append(rights.TERMS[term])
    actions.append('빌드 입력·산출물 대응 및 수정 표시·고지 유지 위치 확인')
    return ';'.join(actions)


def priority_review(row, group, counts, exceptions):
    if not row['active_lines']:
        return None
    if group[0] == 'recover':
        raise ValueError(f"{row['artifact']}: 우선 검토 분류 전 현행 입력 복구 필요")
    if group[0] != 'reconcile':
        return None
    requests = ';'.join(f'{request}:{path}:{digest}:{header}'
                        for path, (digest, _, header, request) in sorted(exceptions.items()))
    return (*(row[key] for key in PRIORITY_FIELDS),
            ';'.join(f'{key}:{n}' for key, n in sorted(counts.items())), group[-1], requests,
            *(jar_actions(row, jar, counts, exceptions) for jar in ('binary', 'sources')), 'hold')


def changed_headers(path, names, digests):
    """첫 주석이 같더라도 파일 본문까지 같다고 판단하지 않는다."""
    with ZipFile(path) as archive:
        for name in names:
            with archive.open(name) as member:
                raw = member.read(MAX_SOURCE + 1)
            if len(raw) > MAX_SOURCE or hashlib.sha256(raw).digest() != digests[name]:
                raise ValueError(f'{path.name}: {name} 소스 크기 또는 SHA-256 불일치')
            yield ':'.join(source_finding(raw))


def public_form(central, row, form, path, archive, reference):
    """같은 형태의 공개판과만 대조한다. 공개판을 실제 분기 원본으로 가정하지 않는다."""
    base = row['version'].partition('-egov.')[0]
    public_path = central / integration_origins.relative(row['artifact'], base, notice_audit.SUFFIXES[form])
    if form == 'sources':
        reference = notice_audit.public_archive(public_path, reference['sources_sha256'], base)
    comparison = notice_audit.compare_public(reference, archive)
    kind = 'classes' if form == 'binary' else 'sources'
    summary = {'created_by': Counter(), 'class_major': Counter()}
    left = integration_origins.contents(public_path, reference['jar_sha256'], base, kind, summary)
    right = integration_origins.contents(path, row[f'{form}_sha256'], row['version'], kind, summary)
    common = left.keys() & right.keys()
    changed = sorted(name for name in common if left[name] != right[name])
    headers = ''
    if form == 'sources' and changed:
        before = changed_headers(public_path, changed, left)
        after = changed_headers(path, changed, right)
        headers = ';'.join(f'{name}:{a}:{b}' for name, a, b in zip(changed, before, after, strict=True))
    return {'public_gav': row['public_gav'], 'public_jar_sha256': reference['jar_sha256'],
            'public_license': comparison['license'], 'public_notice': comparison['notice'],
            'public_notice_copyright': comparison['notice_copyright'],
            'equal_code': len(common) - len(changed), 'changed_code': ';'.join(changed), 'changed_source_headers': headers,
            'public_only': ';'.join(sorted(left.keys() - right)), 'center_only': ';'.join(sorted(right.keys() - left))}


def form_review(row, form, archive, links, comparison, actions):
    """경로 대응·본문 발견과, 실제 후보에서 아직 입증해야 할 사항을 분리한다."""
    requests = [actions]
    if form == 'binary':
        linked = links['linked_classes']
        trace = sorted((*links['unlocated'], *links['no_source_file'], *links['versioned_root_only']))
        if trace:
            requests.append('미연결 클래스별 원본 소스·생성 과정·적용 고지 요청')
        delivery = '바이너리와 동봉 문서의 사본·귀속 고지 위치 및 변경 표시 대조'
    else:
        linked = links['referenced_sources']
        trace = links['unreferenced']
        if trace:
            requests.append('클래스가 가리키지 않은 소스의 빌드 포함 범위·고지 확인')
        delivery = '소스 파일별 변경 표시·원본 귀속 고지 유지 및 사본 제공 위치 대조'
    if any(item['version_check'] != 'exact' and item['raw_sha256'] != attribution.JPA_27_M2_NOTICE
           for item in archive['notice']):
        requests.append('NOTICE 제목이 센터 수정판에도 적용되는 근거 요청')
    if form == 'sources' and comparison.get('public_notice') not in (None, 'absent', 'equal', 'title-version-only'):
        requests.append('공개판 대비 소스 NOTICE 차이의 근거 요청')
    if comparison.get('changed_code') or comparison.get('center_only') or comparison.get('public_only'):
        requests.append('공개판과 다른 경로별 수정 주체·권리와 변경 표시 근거 요청' if form == 'sources'
                        else '공개판과 다른 클래스별 빌드 도구·옵션·입력 및 변경 내역 요청')
    titles = ';'.join(f"{item['path']}:{item['title_version']}:{item['version_check']}" for item in archive['notice'])
    return {'form': form, 'apache_text': row[f'{form}_apache_text'], 'notice': row[f'{form}_notice'],
            'notice_titles': titles, 'texts': row[f'{form}_texts'], 'linked_entries': linked,
            'trace_entries': ';'.join(trace), **comparison, 'form_requests': ';'.join(requests),
            'delivery_requests': f'원본 전달과 수정·재포장별 후보 해시·수신처·용도·허가 범위 확인;{delivery}'}


def redistribution_rows(repository, central, public, tables, row, priority):
    """현행 우선 GAV의 세 원본과 권리 관문을 재대조한다. 별도 검토 기록은 입력받지 않는다."""
    gav = tuple(row[key] for key in phase2.GAV)
    observed = pairs.pair(repository, gav, row['tags'].split(';'), tables)
    pair = dict(zip(pairs.HEADER, observed, strict=True))
    gate = rights_gate.assess(pair, row, {}, None, None)
    if gate['pair'] != 'match' or 'unverified-hash' in gate['blockers']:
        raise ValueError(f'{gav}: 우선 검토 POM·기본·소스 JAR 대응 불일치')
    scope = {key: gate[key] for key in (*rights_gate.SCOPE, 'pair', 'pom_evidence', *rights_gate.CHECKS, 'status')}
    scope['active_lines'] = row['active_lines']
    paths = {form: repository / cache.Pin(gav, suffix, row[f'{form}_sha256']).relative
             for form, suffix in notice_audit.SUFFIXES.items()}
    with ZipFile(paths['binary']) as binary, ZipFile(paths['sources']) as sources:
        links = notice_audit.correspondence(binary, sources)
    for form, path in paths.items():
        texts = [item.split(':')[:3] for item in row[f'{form}_texts'].split(';') if item]
        archive = notice_audit.entries(path, texts, row['version'])
        comparison = {}
        if row['public_gav']:
            reference = public[row['artifact'], row['version'].partition('-egov.')[0]]
            comparison = public_form(central, row, form, path, archive, reference)
        yield {**scope, **form_review(row, form, archive, links, comparison, priority[f'{form}_actions'])}


def write_groups(groups, path):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(GROUP_HEADER)
        for key in sorted(groups, key=lambda k: (not k[1], PRIORITIES.index(k[0]), k)):
            members = groups[key]
            writer.writerow((len(members), *key, ';'.join(sorted(members))))


def compare_texts(row, index):
    """본문 단위로만 중복을 제거한다. 같은 내용도 JAR·경로별 출현 횟수는 유지한다."""
    digests = {role: set() for role in ROLES}
    for jar in ('binary', 'sources'):
        for text in row[f'{jar}_texts'].split(';'):
            if not text:
                continue
            kind, entry, digest, identifier = text.split(':')
            if identifier == 'unknown':
                continue
            role = f'{jar}_{kind}'
            digests[role].add(digest)
            if index is not None:
                if digest not in index:
                    gav = ':'.join(row[key] for key in phase2.GAV)
                    index[digest] = TextEvidence(identifier, (gav, jar, row[f'{jar}_sha256'], entry))
                index[digest].counts[role] += 1
    if index is not None:
        for digest in set.union(*digests.values()):
            index[digest].modules += 1

    def compare(kind):
        binary, sources = f'binary_{kind}', f'sources_{kind}'
        if 'unknown' in (row[binary], row[sources]):
            return 'unknown'
        left, right = digests[binary], digests[sources]
        if not left:
            return 'sources-only' if right else 'both-missing'
        if not right:
            return 'binary-only'
        if left == right:
            return 'same'
        return 'different' if left.isdisjoint(right) else 'overlap'

    return compare('license'), compare('notice')


def declaration_issue(row):
    if row['pom_evidence'] in ('absent', 'unknown'):
        return row['pom_evidence']
    if row['pom_evidence'] == 'parent':
        return 'unrecognized'
    name, url = row['pom_license'], row['pom_license_url']
    if ';' in name or ';' in url:
        return 'multiple'
    if not name or not url:
        return 'incomplete'
    if name in rights.APACHE_NAMES or url.replace('http://', 'https://', 1).removesuffix('.txt') == rights.APACHE:
        return 'name-url-mismatch'
    return 'unrecognized'


def triage(routes, issue, gaps):
    """우선 요청 한 건을 고른다. 병행할 요청은 review_routes에 모두 남긴다."""
    if 'recover-cache' in routes:
        return 'recover-cache'
    if issue == 'name-url-mismatch' or 'check-jpa-2.7-M2' in gaps:
        return 'conflict'
    if issue or 'parent-chain' in routes:
        return 'declaration'
    if 'compare-texts' in routes:
        return 'compare-texts'
    if 'binary-copy' in routes and 'sources-copy' in routes:
        return 'both-copies'
    if 'binary-copy' in routes or 'sources-copy' in routes:
        return 'one-copy'
    if 'supplier-notice' in routes:
        return 'supplier-notice'
    return 'manual-review'


def read_pom(pin, repositories):
    """지정한 캐시에 같은 좌표가 여럿이면 모두 원장과 일치해야 한다."""
    relative = pin.relative
    raw = None
    for repository in repositories:
        try:
            with (repository / relative).open('rb') as stream:
                raw = stream.read(cache.MAX_POM + 1)
        except FileNotFoundError:
            continue
        if len(raw) > cache.MAX_POM or hashlib.sha256(raw).hexdigest() != pin.sha256:
            raise ValueError(f'{relative.name}: POM 크기 또는 SHA-256 불일치')
    if raw is None:
        raise ValueError(f'{relative.name}: 부모 선언 대조에 필요한 POM 누락')
    project = ET.fromstring(raw)
    name, url, _ = inventory.project_declarations(project, pin.gav)
    ns = phase2.NS if project.tag != 'project' else None
    return project, ns, name, url, raw


def single_text(element, field, ns):
    nodes = element.findall(field, ns)
    if len(nodes) != 1:
        raise ValueError(f'부모 POM의 {field} 누락 또는 중복')
    return (nodes[0].text or '').strip()


def declaration_span(raw, project):
    """재직렬화하지 않고 직접 선언한 project/licenses/license의 원본 바이트 범위를 찾는다."""
    namespace = project.tag.removesuffix('project')
    target = [namespace + tag for tag in ('project', 'licenses', 'license')]
    stack = []
    parser = expat.ParserCreate(namespace_separator='}')
    start = end = None

    def opening(name, attrs):
        nonlocal start
        stack.append('{' + name if '}' in name else name)
        if stack == target:
            start = parser.CurrentByteIndex

    def closing(name):
        nonlocal end
        if stack == target and raw.startswith(b'</', parser.CurrentByteIndex):
            end = raw.find(b'>', parser.CurrentByteIndex) + 1
        stack.pop()

    parser.StartElementHandler = opening
    parser.EndElementHandler = closing
    parser.Parse(raw, True)
    if start is None or not end or end <= start:
        raise ValueError('부모 라이선스 원문 위치 미확인')
    return start, end - start, hashlib.sha256(memoryview(raw)[start:end]).hexdigest()


def verify_parent_chain(row, repository, parent_repositories, *, trace=None):
    """XML의 경로를 따르지 않고 고정한 좌표별로 실제 상위 참조와 첫 선언을 대조한다."""
    chain = attribution.PARENTS.get(row['pom_sha256'])
    if (not chain or row['pom_evidence'] != 'parent' or row['parent_chain'] != ';'.join(chain)
            or row['pom_license'] or row['pom_license_url']):
        raise ValueError(f"{row['artifact']}: 부모 근거 불일치")
    child = cache.Pin(tuple(row[key] for key in phase2.GAV), '.pom', row['pom_sha256'])
    project, ns, _, _, _ = read_pom(child, (repository,))
    for ref in chain:
        coordinate, digest = ref.split('@')
        gav = tuple(coordinate.split(':'))
        parents = project.findall('parent', ns)
        if (project.find('licenses/license', ns) is not None or len(parents) != 1
                or tuple(single_text(parents[0], key, ns) for key in ('groupId', 'artifactId', 'version')) != gav):
            raise ValueError(f'{coordinate}: 상위 참조 또는 중간 라이선스 선언 불일치')
        project, ns, name, url, raw = read_pom(cache.Pin(gav, '.pom', digest), parent_repositories)
        if single_text(project, 'packaging', ns) != 'pom':
            raise ValueError(f'{coordinate}: 부모 POM 패키징 불일치')
    if (len(project.findall('licenses/license', ns)) != 1
            or name != row['parent_license'] or name not in rights.APACHE_NAMES or url != rights.APACHE
            or single_text(project, 'licenses/license/name', ns) != name
            or single_text(project, 'licenses/license/url', ns) != url):
        raise ValueError(f'{coordinate}: 부모 라이선스 이름 또는 주소 불일치')
    if trace is not None:
        offset, size, sha = declaration_span(raw, project)
        trace.update(parent_declaration_gav=coordinate, parent_declaration_pom_sha256=digest,
                     parent_license_offset=offset, parent_license_bytes=size, parent_license_sha256=sha)
    return url


def apache_text(row, jar):
    status = row[f'{jar}_license']
    if status != 'present':
        return status
    if f'{jar}-license:check-apache-text' in row['evidence_gaps'].split(';'):
        return 'insufficient'
    return 'phrases'


def assess(row, repository=None, parent_repositories=(), *, index=None, assigned=(), replayed=False, public=None):
    declared = parent = 'NOASSERTION'
    issue = ''
    reasons = []
    routes = []
    follow_up = []
    parent_check = parent_url = ''
    trace = dict.fromkeys(PARENT_TRACE, '')
    if parent_repositories and (row['pom_evidence'] == 'parent' or row['pom_sha256'] in attribution.PARENTS):
        parent_url = verify_parent_chain(row, repository, parent_repositories, trace=trace)
        parent_check = 'verified'
    texts = {jar: apache_text(row, jar) for jar in ('binary', 'sources')}
    if row['pom_evidence'] == 'unknown' or any(
            texts[jar] == 'unknown' or row[f'{jar}_notice'] == 'unknown' for jar in texts):
        routes.append('recover-cache')
    if rights.apache_declared(row):
        if row['pom_evidence'] == 'direct':
            declared = 'Apache-2.0'
        else:
            parent = 'Apache-2.0'
            reasons.append('parent-only')
            if not parent_check:
                parent_check = 'recorded'
                routes.append('parent-chain')
                follow_up.append('부모 POM 원문·해시와 선언 경로 재대조')
            routes.append('parent-scope')
    else:
        issue = declaration_issue(row)
        reasons.append('unresolved-declaration')
        routes.append('declaration')
        follow_up.append('해당 버전의 선언 원문·주소와 적용 범위 확인')
    if row['evidence_gaps']:
        reasons.append('evidence-gaps')
    license_pair, notice_pair = compare_texts(row, index)
    if row['pom_evidence'] == 'parent':
        unresolved = []
        if parent_check != 'verified':
            unresolved.append('declaration-not-replayed')
        for jar, status in texts.items():
            if status != 'phrases':
                unresolved.append(f'{jar}-license:{status}')
        if license_pair in ('overlap', 'different'):
            unresolved.append('license-bytes-differ')
        # JAR 간 사본 일치도 공급자의 소스 개정판이나 센터 수정분 적용 범위를 증명하지 않는다.
        unresolved.extend(('source-revision', 'modified-scope'))
        trace['parent_unresolved'] = ';'.join(unresolved)
        follow_up.append('센터 소스 개정판과 두 JAR의 대응·부모 선언의 수정분 적용 근거 요청')
    if any(pair in ('overlap', 'different') for pair in (license_pair, notice_pair)):
        routes.append('compare-texts')
        reasons.append('text-difference')
        follow_up.append('바이너리·소스의 서로 다른 본문별 적용 대상과 제공 위치 대조')
    for jar, status in texts.items():
        if status in ('absent', 'insufficient'):
            routes.append(f'{jar}-copy')
    if any(row[f'{jar}_notice'] == 'absent' for jar in texts) or 'check-jpa-2.7-M2' in row['evidence_gaps']:
        routes.append('supplier-notice')
    if '-license:unidentified:' in row['evidence_gaps']:
        routes.append('unidentified-license')
    if row['component_hints'] or row['third_party_terms']:
        reasons.append('third-party-clues')
        routes.append('third-party')
    follow_up.extend(rights.follow_up(row))
    for term in row['third_party_terms'].split(';'):
        if term:
            follow_up.append(f'제3자 조건 대조: {rights.TERMS[term]}')
    result = dict(row, declared_spdx=declared, parent_spdx=parent,
                  binary_apache_text=texts['binary'], sources_apache_text=texts['sources'],
                  review_reasons=';'.join((*reasons, 'manual-review')), follow_up=';'.join(follow_up),
                  parent_check=parent_check, parent_license_url=parent_url, review_routes=';'.join(routes),
                  declaration_issue=issue, license_pair=license_pair, notice_pair=notice_pair,
                  triage=triage(routes, issue, row['evidence_gaps']), tags=';'.join(sorted(assigned)),
                  active_lines=';'.join(line for line, tag in phase2.CURRENT.items() if tag in assigned),
                  tag_check='replayed' if replayed else 'recorded',
                  public_gav='', public_binary_sha256='', public_notice='', public_notice_copyright='',
                  public_notice_texts='', **trace)
    compare_public_notice(result, repository, tuple(row[key] for key in phase2.GAV), public)
    return result


def write_index(index, path):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(INDEX_HEADER)
        for digest, text in sorted(index.items()):
            writer.writerow((digest, text.identifier, text.modules, text.counts.total(),
                             *(text.counts[role] for role in ROLES), *text.example))


def module_inputs(release_poms, locked):
    tables = None
    if locked:
        _, coordinates, tables = provenance.checked_tables(phase2.ROOT, release_poms)
    else:
        tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
        coordinates = phase2.coordinates(phase2.ROOT / 'artifacts/coordinates.csv', tags)
        if release_poms is not None:
            poms = phase2.evidence(phase2.ROOT, '.pom', coordinates)
            if phase2.replay(release_poms, tags, poms) != coordinates:
                raise ValueError('원본 POM·BOM과 관리 좌표별 태그 불일치')
    return {gav: assigned for gav, assigned in coordinates.items() if not gav[1].endswith('-bom')}, tables


def export(repository, output, parent_repositories=(), text_index=None, *, source_index=None, review_groups=None,
           file_review=None, release_poms=None, central=None, priority_report=None, redistribution_report=None):
    repository = repository.resolve()
    parent_repositories = tuple(dict.fromkeys(path.resolve() for path in parent_repositories))
    inputs = (repository, *parent_repositories, *(p.resolve() for p in (release_poms, central) if p is not None))
    target = output.resolve()
    if not all(path.is_dir() for path in inputs):
        raise ValueError('기존 로컬 저장소·원본 POM 디렉터리를 지정하세요.')
    if (output.is_symlink() or target.is_dir() or not any(target.is_relative_to(root) for root in OUTPUT_ROOTS)
            or target.suffix != '.csv' or any(target.is_relative_to(path) for path in inputs)):
        raise ValueError('캐시와 분리된 build/phase15/54/ 아래의 CSV를 지정하세요.')
    outputs = {target.name.casefold()}
    reports = (text_index, source_index, review_groups, file_review, priority_report, redistribution_report)
    for path in reports:
        if path is None:
            continue
        destination = path.resolve()
        if (path.is_symlink() or destination.parent != target.parent or destination.suffix != '.csv'
                or destination.name.casefold() in outputs or destination.is_dir()
                or any(destination.is_relative_to(root) for root in inputs)):
            raise ValueError('각 색인·요청표는 검토표와 같은 디렉터리의 별도 CSV를 지정하세요.')
        outputs.add(destination.name.casefold())
    if priority_report is not None and (not parent_repositories or release_poms is None or central is None):
        raise ValueError('현행 우선 검토에는 --parent-repository, --release-poms, --central이 모두 필요합니다.')
    if redistribution_report is not None and priority_report is None:
        raise ValueError('재배포 근거 대조에는 --priority-review가 필요합니다.')
    coordinates, tables = module_inputs(release_poms, redistribution_report is not None)
    public = public_binaries(central, coordinates) if central is not None else None
    index = {}
    priorities = Counter()
    missing = Counter()
    unavailable = Counter()
    groups = defaultdict(list)
    header_texts = set()
    source_files = Counter()
    source_modules = Counter()
    scan_sources = any(path is not None for path in (source_index, review_groups, file_review, priority_report))
    priority_lines = Counter()
    form_status = Counter()
    target.parent.mkdir(parents=True, exist_ok=True)
    total = declared = parents = verified = gaps = 0
    with TemporaryDirectory(dir=target.parent) as tmp:
        pending = Path(tmp) / target.name
        with pending.open('w', encoding='utf-8', newline='') as stream, ExitStack() as stack:
            if source_index is not None:
                source_stream = stack.enter_context((Path(tmp) / source_index.name).open(
                    'w', encoding='utf-8', newline=''))
                sources = csv.writer(source_stream, lineterminator='\n')
                sources.writerow(SOURCE_HEADER)
            if file_review is not None:
                file_stream = stack.enter_context((Path(tmp) / file_review.name).open(
                    'w', encoding='utf-8', newline=''))
                files_writer = csv.writer(file_stream, lineterminator='\n')
                files_writer.writerow(FILE_HEADER)
            if priority_report is not None:
                priority_stream = stack.enter_context((Path(tmp) / priority_report.name).open(
                    'w', encoding='utf-8', newline=''))
                priority_writer = csv.writer(priority_stream, lineterminator='\n')
                priority_writer.writerow(PRIORITY_HEADER)
            if redistribution_report is not None:
                review_stream = stack.enter_context((Path(tmp) / redistribution_report.name).open(
                    'w', encoding='utf-8', newline=''))
                review_writer = csv.DictWriter(review_stream, REDISTRIBUTION_HEADER, lineterminator='\n')
                review_writer.writeheader()
            writer = csv.DictWriter(stream, HEADER, lineterminator='\n')
            writer.writeheader()
            for evidence in attribution.records(repository):
                gav = evidence[:3]
                if gav not in coordinates:
                    raise ValueError(f'{gav}: 중복 또는 미등록 모듈')
                row = assess(dict(zip(attribution.HEADER, evidence, strict=True)), repository, parent_repositories,
                             index=index, assigned=coordinates.pop(gav), replayed=release_poms is not None, public=public)
                priorities[row['triage']] += 1
                missing.update(role for role in ROLES if row[role] == 'absent')
                unavailable.update(role for role in ROLES if row[role] == 'unknown')
                if scan_sources:
                    findings = Counter()
                    requests = set()
                    current = priority_report is not None and row['active_lines']
                    exceptions = {} if file_review is not None or current else None
                    for item in source_headers(repository, gav, row['sources_sha256'], file_reviews=exceptions):
                        finding, digest, files, _, _ = item
                        findings[finding] += files
                        source_files[finding] += files
                        if digest:
                            header_texts.add(digest)
                            if digest in HEADER_REQUESTS:
                                requests.add(HEADER_REQUESTS[digest])
                        if source_index is not None:
                            sources.writerow((*gav, row['sources_sha256'], *item))
                    source_modules.update(findings.keys())
                    group = review_group(row, findings, requests)
                    groups[group].append(':'.join(gav))
                    if priority_report is not None and (item := priority_review(row, group, findings, exceptions)):
                        priority_writer.writerow(item)
                        priority_lines[row['active_lines']] += 1
                        if redistribution_report is not None:
                            priority = dict(zip(PRIORITY_HEADER, item, strict=True))
                            for review in redistribution_rows(repository, central, public, tables, row, priority):
                                review_writer.writerow(review)
                                form_status[review['form'], review['status']] += 1
                    if file_review is not None and exceptions:
                        files_writer.writerows(file_rows(repository, gav, row, exceptions))
                writer.writerow(row)
                total += 1
                declared += row['declared_spdx'] != 'NOASSERTION'
                parents += row['parent_spdx'] != 'NOASSERTION'
                verified += row['parent_check'] == 'verified'
                gaps += bool(row['evidence_gaps'])
        if not total or coordinates:
            raise ValueError('조사 대상 없음 또는 모듈 누락')
        if text_index is not None:
            write_index(index, Path(tmp) / text_index.name)
        if review_groups is not None:
            write_groups(groups, Path(tmp) / review_groups.name)
        for path in (*reports, target):
            if path is not None:
                (Path(tmp) / path.name).replace(path)
    summary = f'total={total} direct={declared} parent_only={parents} with_gaps={gaps} manual_review={total}'
    if parent_repositories:
        summary += f' parent_verified={verified}'
    occurrences = sum(text.counts.total() for text in index.values())
    print(f'{summary} texts={occurrences} unique_texts={len(index)}')
    print('triage:', ' '.join(f'{key}={count}' for key, count in sorted(priorities.items())))
    for status, counts in (('absent', missing), ('unknown', unavailable)):
        print(f'{status}:', ' '.join(f'{role}={counts[role]}' for role in ROLES))
    if priority_report is not None:
        print(f'current_reconcile={priority_lines.total()} hold={priority_lines.total()}',
              ' '.join(f'{line}={n}' for line, n in sorted(priority_lines.items())))
    if redistribution_report is not None:
        print('redistribution:', ' '.join(f'{form}_{status}={n}' for (form, status), n in sorted(form_status.items())))
    if scan_sources:
        print(f'source_files={source_files.total()} unique_headers={len(header_texts)} review_groups={len(groups)}')
        for label, counts in (('files', source_files), ('modules', source_modules)):
            print(f'source_{label}:', ' '.join(f'{key}={counts[key]}' for key in sorted(SOURCE_TASKS)))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--parent-repository', type=Path, action='append', default=[],
                        help='부모 선언을 재대조할 로컬 Maven 저장소 (여러 번 지정 가능)')
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--text-index', type=Path, help='검토표와 같은 디렉터리에 본문 SHA-256별 색인 저장')
    parser.add_argument('--source-index', type=Path, help='소스 JAR의 첫 주석 단서·해시별 색인 CSV')
    parser.add_argument('--review-groups', type=Path, help='현행 계열·우선순위·배포 근거별 요청 묶음 CSV')
    parser.add_argument('--file-review', type=Path, help='별도 검토할 첫 주석과 같은 경로의 클래스 대조 CSV')
    parser.add_argument('--priority-review', type=Path, help='현행 reconcile 좌표별 기본·소스 JAR 검토 요청 CSV')
    parser.add_argument('--redistribution-review', type=Path, help='현행 우선 좌표의 배포 형태별 근거·미확인 사항 CSV')
    parser.add_argument('--release-poms', type=Path, help='태그 원본 XML과 BOM POM 대조 디렉터리')
    parser.add_argument('--central', type=Path, help='공개 Integration JAR을 대조할 기존 캐시')
    args = parser.parse_args()
    try:
        export(args.repository, args.output, args.parent_repository, args.text_index,
               source_index=args.source_index, review_groups=args.review_groups, file_review=args.file_review,
               release_poms=args.release_poms, central=args.central, priority_report=args.priority_review,
               redistribution_report=args.redistribution_review)
    except (OSError, ValueError, RuntimeError, KeyError, ET.ParseError, expat.ExpatError,
            csv.Error, BadZipFile, EOFError, zlib.error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
