"""35묶음의 권리·고지 질문을 GAV와 첫 주석 미확정 파일별 근거에 연결한다."""

import argparse
import csv
import hashlib
import io
import re
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from tools import cache, license_evidence, phase2

BASE = phase2.ROOT / 'build/phase12/41'
OUTPUT = phase2.ROOT / 'build/phase14/53'
# 번호는 이 판본의 행 순서에만 유효하다.
GROUPS_SHA256 = 'c3e81e26ad1eae538bbadd736d9a8b702281e0b1287ad1a238d7134573052d3d'
EVIDENCE_SHA256 = '8505ff0c62f46cec5b112e753c33f0d50449b1ae73083be235745327c6c9bf97'
IDENTITY = ('phase12_group', 'cohort', 'active_lines', 'priority')
KINDS = ('package-info.java', 'package-info.groovy', 'antlr-marker', 'no-leading-comment', 'other')
FINDINGS = ('apache-phrases', 'other-clues', 'no-clue')
ANTLR = re.compile(rb'// Generated from ([\w/-]+\.g4) by ANTLR (\d+\.\d+\.\d+)\r?(?:\n|$)')
AUTHOR = re.compile(rb'(?m)^[ \t]*\*[ \t]+@author[ \t]+\S')
GENERATED = re.compile(rb'(?m)^[ \t]*@Generated\("([a-zA-Z_][\w.]*)"\)[ \t]*\r?$')
GROUP_CONTEXT = ('review_routes', 'source_tasks', 'pom_evidence', 'declared_spdx', 'parent_spdx',
                 'license_pair', 'notice_pair', 'component_hints', 'third_party_terms', 'public_notice')
MODULE_CONTEXT = (*phase2.GAV, 'tags', 'pom_sha256', 'binary_sha256', 'sources_sha256',
                  'parent_chain', 'parent_license', 'parent_license_url')
GROUP_HEADER = (*IDENTITY, 'modules', *FINDINGS, *KINDS, 'author_tag_files', 'generated_annotation_files',
                *GROUP_CONTEXT, 'ownership_question', 'notice_question')
MODULE_HEADER = (*IDENTITY, *MODULE_CONTEXT, 'binary_actions', 'sources_actions', 'disposition')
SOURCE_HEADER = (*IDENTITY, *phase2.GAV, 'sources_sha256', 'source_entry', 'file_sha256', 'finding',
                 'header_sha256', 'kind', 'grammar_hint', 'antlr_version_hint', 'generator_hint',
                 'author_tag', 'request', 'source_question')
FILE_QUESTIONS = {
    'identify-file-terms': '미식별 주석의 원본 권리자·적용 조건과 소스·바이너리별 고지 방법은?',
    'check-asm-terms': '어느 ASM 판의 코드인가요? 소스 고지·조건·면책 유지, 바이너리 자료 재현과 추천 제한 근거는?',
    'check-permission-notice': '원저작자와 수정 주체는 누구이며 모든 사본에 저작권·허가문을 어떻게 남기나요?',
    'check-asf-notice': 'ASF의 어느 원본에서 왔으며 그 원본 NOTICE의 관련 귀속 문구를 어디에 싣나요?',
    'resolve-apache-url': 'https// 표기의 원본과 이 파일·수정분에 적용할 공식 조건의 근거는 무엇인가요?',
    'package-info.java': '패키지 설명의 원본·작성 주체와 이 파일에 유지할 귀속 고지는 무엇인가요?',
    'package-info.groovy': 'Groovy DSL 설명의 원본과 Java 설명 파일과 별도로 보존할 고지는 무엇인가요?',
    'antlr-marker': '문법의 권리자·입력 해시와 실제 도구 판본은? 결과에 포함된 원문·도구 코드별 고지는?',
    'generated-annotation': '표기된 생성기·입력 모델의 버전과 권리자는? 생성 부분과 수동 수정분별 적용 조건·고지는?',
    'cglib-path': 'CGLIB 경로의 원본 판본·수정 권한과 고지는? 다른 파일의 ASM 조건과 구분한 근거는?',
    'kotlin': 'Kotlin 원본 커밋·수정 권한과 이 판에 남길 변경 표시·귀속 고지는 무엇인가요?',
    'file-origin': '파일의 원본 커밋·수정 권한과 적용 조건·변경 표시·귀속 고지 위치는 어디인가요?',
}


def snapshot(path, digest):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
            raise ValueError(f'{path}: 12차 보관표와 다릅니다. 묶음 번호를 재사용하지 마세요.')
        stream.seek(0)
        with io.TextIOWrapper(stream, encoding='utf-8', newline='') as text:
            yield from csv.DictReader(text, strict=True)


def describe(path, raw):
    """파일명과 맨 앞의 생성 표지만 기록한다. 실제 생성 방식이나 권리는 추정하지 않는다."""
    name = path.rsplit('/', 1)[-1]
    if name in ('package-info.java', 'package-info.groovy'):
        return name, '', ''
    leading = raw.removeprefix(b'\xef\xbb\xbf').lstrip()
    if marker := ANTLR.match(leading):
        return 'antlr-marker', marker[1].decode('ascii'), marker[2].decode('ascii')
    return ('other' if leading.startswith((b'//', b'/*')) else 'no-leading-comment'), '', ''


def source_request(path, kind, generator):
    if kind in ('package-info.java', 'package-info.groovy', 'antlr-marker'):
        return kind
    if generator:
        return 'generated-annotation'
    if path.startswith('org/springframework/cglib/'):
        return 'cglib-path'
    return 'kotlin' if path.endswith('.kt') else 'file-origin'


def questions(group):
    owner = '공급자·법무: 원판 권리자와 센터 수정 주체·권한의 근거는? '
    if group['pom_evidence'] == 'parent':
        declaration = group['parent_chain'].split(';')[-1].split('@')[0]
        owner += f'부모 {declaration}의 선언이 어느 파일과 수정분에 적용되나요?'
    else:
        owner += '모듈 직접 선언과 달리 별도 조건이 붙은 수정분은 무엇인가요?'
    if hints := group['component_hints']:
        owner += f' {hints} 중 실제 포함한 코드의 버전·권리자는?'
    if 'conditional-source' in group['third_party_terms'].split(';'):
        owner += ' 소스 제공 조건의 대상과 이행 방법은?'

    if 'check-jpa-2.7-M2' in group['evidence_gaps']:
        notice = '양쪽 NOTICE 제목 2.7 M2의 근거와 해당 판의 원문은?'
    elif group['notice_pair'] == 'same':
        notice = '두 JAR의 같은 NOTICE가 어느 원본·수정분의 귀속을 다루나요?'
    elif group['notice_pair'] == 'binary-only':
        notice = '기본 JAR과 별개로 소스 NOTICE 제공 위치 또는 비대상 근거는?'
    else:
        notice = '기본·소스 각각 원본 NOTICE 유무와 제공 위치 또는 비대상 근거는?'
    if group['public_notice'] == 'conflict':
        notice += ' 공개판과 다른 기본 JAR 저작권 연도의 변경 근거는?'
    elif group['public_notice'] == 'title-version-only':
        notice += ' 기본 JAR 제목의 버전만 달라진 근거는?'
    return owner, '공급자·배포: ' + notice


def inspect_group(repository, number, group, records, modules, writer):
    line = group['active_lines']
    cohort = 'historical' if not line else ('priority' if group['priority'] == 'reconcile' else 'current-other')
    identity = (f'{number:02}', cohort, line, group['priority'])
    counts = Counter()
    members = group['members'].split(';')
    if len(members) != int(group['modules']) or group['tag_check'] != 'replayed':
        raise ValueError(f'{number}: 태그·구성원 대조 실패')
    for name in members:
        row = records.pop(name, None)
        if row is None:
            raise ValueError(f'{name}: 중복 또는 원장에 없는 좌표')
        gav = tuple(row[k] for k in phase2.GAV)
        source = (*identity, *gav, row['sources_sha256'])

        def record(path, digest, raw):
            kind, grammar, version = describe(path, raw)
            counts[kind] += 1
            author = AUTHOR.search(raw) is not None
            counts['author_tag_files'] += author
            marker = GENERATED.search(raw)
            generator = marker[1].decode('ascii') if marker else ''
            counts['generated_annotation_files'] += bool(marker)
            request = source_request(path, kind, generator)
            question = FILE_QUESTIONS[request]
            if author:
                question += ' @author 표기와 실제 권리자의 관계는?'
            writer.writerow((*source, path, digest, 'no-clue', '', kind, grammar, version,
                             generator, 'present' if author else 'not-found', request, question))

        findings = Counter()
        exceptions = {}
        for finding, _, files, _, _ in license_evidence.source_headers(
                repository, gav, row['sources_sha256'], file_reviews=exceptions, on_no_clue=record):
            findings[finding] += files
        if findings.keys() != set(group['source_findings'].split(';')):
            raise ValueError(f'{name}: 소스 누락 또는 12차 첫 주석 분류와 불일치')
        counts.update(findings)
        for path, (digest, finding, header, request) in exceptions.items():
            if request not in FILE_QUESTIONS:
                raise ValueError(f'{name}: 별도 주석의 적용 조건 재확인 필요')
            writer.writerow((*source, path, digest, finding, header, '', '', '', '', 'not-checked',
                             request, FILE_QUESTIONS[request]))
        modules.writerow((*identity, *(row[k] for k in MODULE_CONTEXT),
                          *(license_evidence.jar_actions(row, jar, findings, exceptions)
                            for jar in ('binary', 'sources')), 'hold'))
    return (*identity, len(members), *(counts[k] for k in (*FINDINGS, *KINDS)),
            counts['author_tag_files'], counts['generated_annotation_files'],
            *(group[k] for k in GROUP_CONTEXT), *questions(group))


def export(repository, parents):
    records = {':'.join(row[k] for k in phase2.GAV): row
               for row in snapshot(BASE / 'license-evidence.csv', EVIDENCE_SHA256)}
    pins = cache.pins(phase2.ROOT, None, False)
    if len(records) != len(pins):
        raise ValueError('12차 소스 JAR 목록과 현재 원장 불일치')
    for pin in pins:
        row = records.get(':'.join(pin.gav))
        if not row or pin.sha256 != row['sources_sha256']:
            raise ValueError('12차 소스 JAR 목록·SHA-256과 현재 원장 불일치')
        if row['pom_evidence'] == 'parent':
            url = license_evidence.verify_parent_chain(row, repository, parents)
            if url != row['parent_license_url']:
                raise ValueError(f"{row['artifact']}: 부모 라이선스 주소 불일치")
    if OUTPUT.resolve() != OUTPUT or any(OUTPUT.is_relative_to(p.resolve()) for p in (repository, *parents)):
        raise ValueError('결과 디렉터리를 캐시·링크와 분리하세요.')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as temp:
        summary = Path(temp) / 'group-evidence.csv'
        members = Path(temp) / 'module-questions.csv'
        details = Path(temp) / 'source-questions.csv'
        with (summary.open('w', encoding='utf-8', newline='') as groups,
              members.open('w', encoding='utf-8', newline='') as coordinates,
              details.open('w', encoding='utf-8', newline='') as files):
            table = csv.writer(groups, lineterminator='\n')
            table.writerow(GROUP_HEADER)
            modules = csv.writer(coordinates, lineterminator='\n')
            modules.writerow(MODULE_HEADER)
            entries = csv.writer(files, lineterminator='\n')
            entries.writerow(SOURCE_HEADER)
            for n, group in enumerate(snapshot(BASE / 'review-groups.csv', GROUPS_SHA256), 1):
                table.writerow(inspect_group(repository, n, group, records, modules, entries))
        if records:
            raise ValueError('검토 묶음에 없는 소스 JAR')
        for path in (details, members, summary):
            path.replace(OUTPUT / path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--parent-repository', type=Path, action='append', required=True)
    args = parser.parse_args()
    try:
        export(args.repository, args.parent_repository)
    except (OSError, ValueError, csv.Error, BadZipFile, ParseError) as exc:
        parser.error(str(exc))
    print(f'{OUTPUT}: 묶음·파일 대조 완료 (권리 판단 아님)')


if __name__ == '__main__':
    main()
