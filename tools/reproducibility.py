"""실행환경 태그별로 공개 JAR의 재빌드 근거를 오프라인에서 대조한다."""

import argparse
import csv
import hashlib
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import phase2
from .checksums import jar_path
from .phase2 import GAV, NS, ROOT


FIELDS = ('tag', 'runtime_commit', 'root_modules', 'root_java', 'root_release', 'root_compiler_plugin',
          'root_output_timestamp', *GAV, 'source_reference', 'source_check', 'pom_check', 'jar_check',
          'source_root_build', 'source_embedded_pom', 'source_created_by', 'implementation_version',
          'created_by', 'built_by', 'build_jdk_spec', 'build_java_version', 'compile_target_jdk',
          'gradle_version', 'build_date_utc', 'multi_release', 'zip_first', 'zip_last',
          'pom_revision', 'source_revision', 'jar_revision', 'revision_check', 'rebuild', 'assessment')
ROOT_BUILD = {'pom.xml', 'mvnw', 'mvnw.cmd', 'build.gradle', 'build.gradle.kts', 'settings.gradle',
              'settings.gradle.kts', 'gradlew', 'gradlew.bat'}
# 자유 형식인 Created-By에서 제품·버전으로 식별되는 형식만 남긴다.
CREATOR = re.compile(r'Maven (?:JAR|Source) Plugin [0-9.]+|(?:JDK )?[0-9._+]+(?:-LTS)? '
                     r'\((?:Oracle Corporation|Eclipse Adoptium|GraalVM Community|Temurin)\)')


class ReleaseError(ValueError):
    """경로나 외부 메타데이터를 포함하지 않는 진단."""


def presence(value):
    return 'present' if value else 'absent'


def revision(value):
    return value.lower() if re.fullmatch('[a-fA-F0-9]{40}', value) else ''


def manifest(archive):
    """주 섹션만 읽는다. 개별 파일의 속성은 JAR 전체의 빌드 정보가 아니다."""
    try:
        raw = archive.read('META-INF/MANIFEST.MF')
    except KeyError:
        return {}
    main = raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n').split(b'\n\n', 1)[0]
    fields = {}
    for line in main.replace(b'\n ', b'').decode('utf-8').split('\n'):
        key, sep, value = line.partition(': ')
        if sep:
            fields[key.lower()] = value
    return fields


def archive_metadata(stream, key, source):
    group, name, version = key
    with ZipFile(stream) as archive:
        attrs = manifest(archive)
        creator = attrs.get('created-by', '')
        if creator and not CREATOR.fullmatch(creator):
            creator = 'redacted'
        change = revision(attrs.get('full-change', ''))
        if source:
            embedded = f'META-INF/maven/{group}/{name}/pom.xml'
            entries = archive.infolist()
            return {'source_root_build': presence(any(e.filename in ROOT_BUILD for e in entries)),
                    'source_embedded_pom': presence(any(e.filename == embedded for e in entries)),
                    'source_created_by': creator, 'source_revision': change}

        first = last = None
        for entry in archive.infolist():
            if not entry.is_dir():
                if first is None or entry.date_time < first:
                    first = entry.date_time
                if last is None or entry.date_time > last:
                    last = entry.date_time
        if first is None:
            raise BadZipFile('빈 JAR')
        impl = attrs.get('implementation-version')
        date = attrs.get('build-date-utc', '')
        result = {
            'implementation_version': 'absent' if not impl else 'match' if impl == version else 'mismatch',
            'created_by': creator, 'built_by': presence(attrs.get('built-by')),
            'build_date_utc': date if re.fullmatch(r'[0-9-]+T[0-9:.]+Z', date) else '',
            'multi_release': 'yes' if attrs.get('multi-release', '').lower() == 'true' else 'no',
            'zip_first': datetime(*first).isoformat(), 'zip_last': datetime(*last).isoformat(),
            'jar_revision': change,
        }
        for column, field in (('build_jdk_spec', 'build-jdk-spec'), ('build_java_version', 'build-java-version'),
                              ('compile_target_jdk', 'x-compile-target-jdk'), ('gradle_version', 'gradle-version')):
            value = attrs.get(field, '')
            result[column] = value if re.fullmatch(r'[0-9]+(?:\.[0-9]+)*', value) else ''
        return result


def inspect(repository, key, suffix, reference):
    """고정한 원본과 일치하는 파일의 메타데이터만 같은 스트림에서 읽는다."""
    if reference['status'] != 'found':
        return 'reference-' + reference['status'], {}
    jar = jar_path(*key)
    relative = jar.with_name(jar.stem + suffix)
    try:
        path = (repository / relative).resolve(strict=True)
        if not path.is_relative_to(repository):
            return 'outside-cache', {}
        if not path.is_file():
            return 'unreadable', {}
        if suffix == '.jar' and path.stat().st_size != int(reference['bytes']):
            return 'size-mismatch', {}
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != reference['sha256']:
                return 'sha256-mismatch', {}
            stream.seek(0)
            if suffix == '.pom':
                pom = ET.parse(stream).getroot()
                if key[1].endswith('-bom'):
                    if tuple(pom.findtext(k, '', NS) for k in ('groupId', 'artifactId', 'version')) != key:
                        return 'gav-mismatch', {}
                    return 'match', dict(phase2.managed(pom))
                value = pom.findtext('properties/nebula_Full_Change', '', NS)
                return 'match', {'pom_revision': revision(value)}
            return 'match', archive_metadata(stream, key, suffix == '-sources.jar')
    except FileNotFoundError:
        return 'local-missing', {}
    except (OSError, RuntimeError, BadZipFile, ET.ParseError, ValueError):
        return 'unreadable', {}


def runtime(project):
    props = {p.tag.split('}')[-1]: p.text for p in project.findall('properties/*', NS)}
    plugins = project.findall('build/pluginManagement/plugins/plugin', NS)
    compiler = next(p for p in plugins if p.findtext('artifactId', '', NS) == 'maven-compiler-plugin')
    release = compiler.findtext('configuration/release', '', NS)
    return {'root_modules': len(project.findall('modules/module', NS)), 'root_java': props['java.version'],
            'root_release': props[release[2:-1]] if release.startswith('${') else release,
            'root_compiler_plugin': props['maven.compiler.plugins.version'],
            'root_output_timestamp': presence(props.get('project.build.outputTimestamp'))}


def release_metadata(repository, inputs, tags, pins, poms):
    # 두 Beta의 루트 버전이 같으므로 태그를 기준으로 BOM까지 다시 대조한다.
    metadata = {}
    for row in phase2.rows(ROOT / 'artifacts/releases.csv', ('tag', 'commit', 'sha256')):
        tag = row['tag']
        try:
            root = phase2.checked_xml(inputs / f'{tag}.xml', tags[tag])
        except (OSError, ValueError, ET.ParseError) as exc:
            raise ReleaseError(f'{tag}.xml: 루트 POM 원본과 SHA-256을 확인하세요.') from exc
        actual = set()
        for key, imported in phase2.managed(root):
            actual.add(key)
            if imported:
                status, modules = inspect(repository, key, '.pom', poms[key])
                if status != 'match':
                    raise ReleaseError(f'{tag}: {":".join(key)} BOM {status}')
                if any(modules.values()):
                    raise ReleaseError(f'{tag}: 중첩 BOM 검토 필요')
                actual.update(modules)
        if actual != {k for k, assigned in pins.items() if tag in assigned}:
            raise ReleaseError(f'{tag}: 관리 좌표 불일치')
        metadata[tag] = {'tag': tag, 'runtime_commit': row['commit'], **runtime(root)}
    return metadata


def module(repository, key, tables):
    row = dict(zip(GAV, key), source_reference=tables['-sources.jar'][key]['status'], rebuild='not-run')
    verified = True
    for suffix, column in (('.pom', 'pom_check'), ('-sources.jar', 'source_check'), ('.jar', 'jar_check')):
        status, metadata = inspect(repository, key, suffix, tables[suffix][key])
        row[column] = status
        row.update(metadata)
        if status != 'match':
            verified = False
    revisions = [row.get(field) for field in ('pom_revision', 'source_revision', 'jar_revision')]
    if len(set(filter(None, revisions))) > 1:
        row['revision_check'] = 'mismatch'
    else:
        row['revision_check'] = 'match' if all(revisions) else 'insufficient'
    if not verified:
        row['assessment'] = 'input-unverified'
    elif 'mismatch' in (row['revision_check'], row['implementation_version']):
        row['assessment'] = 'evidence-conflict'
    else:
        row['assessment'] = 'insufficient-evidence'
    return row


def report(repository, inputs, output):
    tags = phase2.releases(ROOT / 'artifacts/releases.csv')
    pins = phase2.coordinates(ROOT / 'artifacts/coordinates.csv', tags)
    tables = {suffix: phase2.evidence(ROOT, suffix, pins) for suffix in phase2.EVIDENCE}
    releases = release_metadata(repository, inputs, tags, pins, tables['.pom'])
    counts = Counter()
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile('w', encoding='utf-8', newline='', dir=output.parent, delete_on_close=False) as stream:
        writer = csv.DictWriter(stream, FIELDS, lineterminator='\n')
        writer.writeheader()
        for key, assigned in sorted(pins.items()):
            if key[1].endswith('-bom'):
                continue
            row = module(repository, key, tables)
            counts[row['assessment']] += 1
            for tag in sorted(assigned):
                writer.writerow({**releases[tag], **row})
        stream.close()
        Path(stream.name).replace(output)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, required=True, help='로컬 Maven 저장소 루트')
    parser.add_argument('--inputs', type=Path, default=ROOT / 'build/release-poms', help='태그별 원본 XML 폴더')
    parser.add_argument('--output', type=Path, required=True, help='결과 CSV 파일')
    args = parser.parse_args()
    try:
        repository = args.repository.resolve()
        output = args.output.resolve()
        if output.is_relative_to(repository) or output.suffix != '.csv' or output in {
                ROOT / filename for filename, _ in phase2.EVIDENCE.values()} | {
                ROOT / 'artifacts/releases.csv', ROOT / 'artifacts/coordinates.csv'}:
            parser.error('캐시와 원본 목록을 제외한 별도 CSV 파일을 지정하세요.')
        counts = report(repository, args.inputs, output)
    except ReleaseError as exc:
        parser.exit(2, f'재현 근거 작성 실패: {exc}\n')
    except (OSError, RuntimeError, ValueError, KeyError, ET.ParseError, csv.Error) as exc:
        parser.exit(2, f'재현 근거 작성 실패({type(exc).__name__}): 원본 XML·BOM·목록·출력 경로를 확인하세요.\n')
    print('고유 모듈 좌표', dict(counts))
    return int(bool(counts.keys() - {'insufficient-evidence'}))


if __name__ == '__main__':
    raise SystemExit(main())
