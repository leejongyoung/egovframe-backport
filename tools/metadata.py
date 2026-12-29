"""공식 배포 POM의 선언과 관리 버전을 로컬 캐시에서 대조한다."""

import argparse
import csv
import hashlib
import os
import re
import stat
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from . import cache, inventory, phase2, provenance


def load(repository, pin):
    relative = pin.relative
    with cache.directory(repository / relative.parent, create=False) as fd:
        local = os.open(relative.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(local, 'rb') as stream:
            info = os.fstat(local)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError('일반 파일이 아님')
            if info.st_size > cache.MAX_POM:
                raise ValueError('POM 크기 제한 초과')
            raw = stream.read(info.st_size + 1)
    if len(raw) != info.st_size:
        raise ValueError('POM 크기 변경')
    if hashlib.sha256(raw).hexdigest() != pin.sha256:
        raise ValueError('POM SHA-256 불일치')
    try:
        return ET.fromstring(raw)
    except (ET.ParseError, LookupError) as exc:
        raise ValueError('POM XML 오류') from exc


def validate(project, gav, row, pins, jars):
    declared = inventory.project_declarations(project, gav)
    for field, value in zip(phase2.EVIDENCE['.pom'][1], declared, strict=True):
        if value != row[field]:
            raise ValueError(f'poms.csv: {field} 불일치')

    ns = None if project.tag == 'project' else phase2.NS

    def child(node, name):
        items = node.findall(name, ns)
        if len(items) > 1:
            raise ValueError(f'{name} 중복')
        return items[0] if items else None

    def text(node, name, default=None):
        item = child(node, name)
        if item is None and default is not None:
            return default
        if item is None or len(item) or not (value := (item.text or '').strip()):
            raise ValueError(f'{name} 누락 또는 형식 오류')
        return value

    if text(project, 'modelVersion') != '4.0.0':
        raise ValueError('modelVersion 불일치')
    parent = child(project, 'parent')
    if parent is not None:
        key = tuple(text(parent, field) for field in ('groupId', 'artifactId', 'version'))
        if (key == gav or not re.fullmatch(r'[\w-]+(?:\.[\w-]+)*', key[0])
                or not re.fullmatch(r'[\w.-]+', key[1])
                or not re.fullmatch(r'\d+\.\d+\.\d+(?:-egov\.[12])?', key[2])):
            raise ValueError('parent 좌표 오류')
    # 좌표 일치는 inventory에서 검사한다. 빈 태그를 생략으로 간주하거나 중복을 허용하지 않는다.
    for field in ('groupId', 'artifactId', 'version'):
        text(project, field, '' if parent is not None and field != 'artifactId' else None)

    group, name, version = gav
    bom = jars[gav]['status'] == 'not-applicable'
    expected = 'pom' if bom else 'jar'
    if text(project, 'packaging', 'jar') != expected:
        raise ValueError(f'packaging 불일치 (기준 {expected})')
    for field, value in (('nebula_Implementation_Title', f'{group}#{name};{version}'),
                         ('nebula_Implementation_Version', version)):
        if text(project, f'properties/{field}', value) != value:
            raise ValueError(f'{field} 불일치')

    def jar_key(dep, dep_version):
        key = text(dep, 'groupId'), text(dep, 'artifactId'), dep_version
        if (text(dep, 'type', 'jar') != 'jar' or child(dep, 'classifier') is not None
                or text(dep, 'scope', 'compile') == 'import'):
            raise ValueError(f'JAR 의존성 형식 오류: {":".join(key)}')
        return key

    for dep in project.findall('dependencies/dependency', ns):
        dep_version = text(dep, 'version', '')
        if '-egov.' not in dep_version:
            continue
        key = jar_key(dep, dep_version)
        if (key not in pins or jars[key]['status'] != 'found' or pins[key].isdisjoint(pins[gav])
                or (key[0] == group and dep_version != version)):
            raise ValueError(f'직접 의존성 좌표·버전 불일치: {":".join(key)}')

    if bom:
        # 이 네 릴리스의 BOM은 같은 그룹·버전·태그의 모듈 전체를 한 번씩 관리한다.
        remaining = {key for key, tags in pins.items() if key[0] == group and key[2] == version
                     and tags == pins[gav] and jars[key]['status'] == 'found'}
        management = child(project, 'dependencyManagement')
        deps = child(management, 'dependencies') if management is not None else None
        if not remaining or deps is None:
            raise ValueError('BOM 관리 목록 누락')
        for dep in deps.findall('dependency', ns):
            key = jar_key(dep, text(dep, 'version'))
            if key not in remaining:
                raise ValueError(f'BOM 관리 좌표·버전 불일치 또는 중복: {":".join(key)}')
            remaining.remove(key)
        if remaining:
            raise ValueError(f'BOM 관리 좌표 누락: {":".join(min(remaining))}')


def mismatches(repository, pins, poms, jars):
    for gav in sorted(pins):
        row = poms[gav]
        try:
            project = load(repository, cache.Pin(gav, '.pom', row['sha256']))
            validate(project, gav, row, pins, jars)
        except FileNotFoundError:
            yield gav, '캐시 누락'
        except OSError:
            yield gav, '캐시 읽기 실패'
        except ValueError as exc:
            yield gav, str(exc)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True, help='로컬 Maven 캐시 루트')
    args = parser.parse_args()
    try:
        _, pins, jars = provenance.check(phase2.ROOT)
        poms = phase2.evidence(phase2.ROOT, '.pom', pins)
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        parser.exit(1, f'배포 근거 검사 실패: {exc}\n')

    failures = 0
    for gav, reason in mismatches(args.repository, pins, poms, jars):
        print(f'{":".join(gav)}: {reason}', file=sys.stderr)
        failures += 1
    boms = sum(row['status'] == 'not-applicable' for row in jars.values())
    print(f'total={len(pins)} jar={len(pins) - boms} bom={boms} match={len(pins) - failures} failed={failures}')
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(main())
