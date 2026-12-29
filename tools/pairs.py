"""고정한 Maven 좌표별로 로컬 POM·바이너리·소스 JAR의 관측 근거를 대조한다."""

import argparse
import csv
import hashlib
import re
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import phase2, sources
from .checksums import jar_path

HEADER = (*phase2.GAV, 'status', 'tags', 'pom', 'binary', 'source',
          'pom_sha256', 'binary_sha256', 'source_sha256', 'scm', 'scm_tag',
          'binary_version', 'source_version', 'binary_revision', 'source_revision')
ZIP_ERRORS = (BadZipFile, RuntimeError, UnicodeError, EOFError, zlib.error)


@dataclass
class Observation:
    check: str
    digest: str = ''
    scm: str = ''
    scm_tag: str = ''
    version: str = ''
    revision: str = ''


def pom_metadata(raw, gav, reference, digest):
    try:
        project = ET.fromstring(raw)
    except (ET.ParseError, LookupError, ValueError):
        return Observation('invalid-pom', digest)
    ns = None if project.tag == 'project' else phase2.NS
    if project.tag != 'project' and project.tag != f"{{{phase2.NS['']}}}project":
        return Observation('invalid-pom', digest)

    def text(field):
        return project.findtext(field, '', ns).strip()

    declared = (text('groupId') or text('parent/groupId'), text('artifactId'),
                text('version') or text('parent/version'))
    if declared != gav:
        return Observation('gav-mismatch', digest)
    scm = text('scm/url') or text('scm/connection') or text('scm/developerConnection')
    if scm != reference['scm']:
        return Observation('scm-mismatch', digest)
    tag = text('scm/tag')
    # 주소·임의 태그 문자열은 옮기지 않는다. 주소는 같은 GAV의 POM 대조표에 있다.
    tag_state = 'not-declared' if not tag else 'HEAD' if tag == 'HEAD' else 'declared'
    return Observation('match', digest, 'match' if scm else 'not-declared', tag_state)


def manifest(archive):
    """주 섹션의 선언만 읽는다. 줄을 이은 뒤 필드명을 대소문자 구분 없이 비교한다."""
    name = 'META-INF/MANIFEST.MF'
    entries = [entry for entry in archive.infolist() if entry.filename.upper() == name]
    if not entries:
        return None
    if len(entries) != 1:
        raise BadZipFile('중복 매니페스트')
    with archive.open(entries[0]) as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise BadZipFile('매니페스트 크기 제한 초과')
    main = raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n').partition(b'\n\n')[0]
    fields = {}
    for line in main.replace(b'\n ', b'').split(b'\n'):
        key, sep, value = line.partition(b': ')
        key = key.lower()
        if key in (b'implementation-version', b'full-change'):
            if not sep or not value or key in fields:
                raise BadZipFile('잘못된 매니페스트 필드')
            fields[key] = value.decode('utf-8')
    revision = fields.get(b'full-change')
    if revision and not re.fullmatch('[0-9A-Fa-f]{40}', revision):
        revision = 'unrecognized'
    return fields.get(b'implementation-version'), revision.lower() if revision else 'not-declared'


def jar_metadata(path, version, digest, binary):
    with ZipFile(path) as archive:
        if binary:
            has_class = False
            for entry in archive.infolist():
                with archive.open(entry):  # 중앙 디렉터리와 로컬 헤더만 대조한다.
                    if entry.file_size and entry.filename.endswith('.class'):
                        has_class = True
            if not has_class:
                return Observation('no-class', digest)
        metadata = manifest(archive)
    if metadata is None:
        return Observation('match', digest, version='no-manifest', revision='no-manifest')
    declared, revision = metadata
    if declared is None:
        declared = 'not-declared'
    elif declared != version:
        return Observation('version-mismatch', digest, version='mismatch', revision=revision)
    return Observation('match', digest, version=declared, revision=revision)


def observe(repository, relative, gav, reference):
    if reference['status'] != 'found':
        return Observation('reference-' + reference['status'])
    digest = ''
    try:
        path = (repository / relative).resolve(strict=True)
        if not path.is_relative_to(repository) or not path.is_file():
            return Observation('unreadable')
        if relative.suffix == '.pom':
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if digest != reference['sha256']:
                return Observation('sha256-mismatch', digest)
            return pom_metadata(raw, gav, reference, digest)

        binary = 'bytes' in reference
        if not binary:
            try:
                digest, notices = sources.evidence(path)
            except ZIP_ERRORS:
                # 소스 자리에 바이너리를 놓아도 실제 해시 불일치를 놓치지 않는다.
                notices = None
        if not digest:
            with path.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != reference['sha256']:
            return Observation('sha256-mismatch', digest)
        if binary:
            if path.stat().st_size != int(reference['bytes']):
                return Observation('size-mismatch', digest)
        elif notices is None:
            return Observation('invalid-source', digest)
        elif notices != reference['license_evidence']:
            return Observation('notice-mismatch', digest)
        return jar_metadata(path, gav[2], digest, binary)
    except FileNotFoundError:
        return Observation('local-missing')
    except OSError:
        return Observation('unreadable', digest)
    except ZIP_ERRORS:
        return Observation('invalid-jar', digest)


def pair(repository, gav, tags, tables):
    binary_path = jar_path(*gav)
    source_path = binary_path.with_name(binary_path.stem + '-sources.jar')
    pom = observe(repository, binary_path.with_suffix('.pom'), gav, tables['.pom'][gav])
    binary = observe(repository, binary_path, gav, tables['.jar'][gav])
    source = observe(repository, source_path, gav, tables['-sources.jar'][gav])
    checks = (pom.check, binary.check, source.check)
    revisions_disagree = (len(binary.revision) == len(source.revision) == 40
                           and binary.revision != source.revision)
    if revisions_disagree or any(check.endswith('-mismatch') for check in checks):
        status = 'mismatch'
    elif 'local-missing' in checks:
        status = 'missing'
    elif any(check != 'match' for check in checks):
        status = 'unknown'
    else:
        status = 'match'
    return (*gav, status, ';'.join(sorted(tags)), *checks, pom.digest, binary.digest, source.digest,
            pom.scm, pom.scm_tag, binary.version, source.version, binary.revision, source.revision)


def pairs(repository, root=phase2.ROOT):
    releases = phase2.releases(root / 'artifacts/releases.csv')
    pins = phase2.coordinates(root / 'artifacts/coordinates.csv', releases)
    tables = {ext: phase2.evidence(root, ext, pins) for ext in phase2.EVIDENCE}
    for gav in sorted(pins):
        if not gav[1].endswith('-bom'):
            yield pair(repository, gav, pins[gav], tables)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, required=True, help='로컬 Maven 저장소 루트')
    parser.add_argument('--output', type=Path, required=True, help='대조 결과 CSV')
    args = parser.parse_args()
    counts = Counter()
    try:
        repository = args.repository.resolve()
        output = args.output.resolve()
        if not repository.is_dir():
            parser.error('로컬 Maven 저장소 디렉터리를 지정하세요.')
        inputs = {'artifacts/releases.csv', 'artifacts/coordinates.csv',
                  *(name for name, _ in phase2.EVIDENCE.values())}
        if output.is_relative_to(repository) or output in {phase2.ROOT / name for name in inputs}:
            parser.error('저장소와 근거 목록 밖에 출력하세요.')
        rows = list(pairs(repository))
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream, lineterminator='\n')
            writer.writerow(HEADER)
            for row in rows:
                writer.writerow(row)
                counts[row[3]] += 1
    except (OSError, ValueError, RuntimeError, csv.Error) as exc:
        parser.error(str(exc))
    print(' '.join(f'{key}={counts[key]}' for key in sorted(counts)))
    return int(bool(counts.keys() - {'match'}))


if __name__ == '__main__':
    raise SystemExit(main())
