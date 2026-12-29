"""공식 Maven의 버전 목록과 고정 배포 파일을 관측하고 원장·이전 관측과 대조한다."""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import stat
from functools import partial
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, build_opener
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from . import cache, phase2, provenance
from .sync import NoRedirect


CORE = ('org.springframework', 'spring-core')
# contribution/supplier.md의 V43·M43·M51과 해당 루트 POM. 두 Beta의 Maven 버전은 같다.
MODULE_FILES = ('.pom', cache.SOURCE_JAR, '.jar')
SUPPLIER_FILES = {
    ('org.egovframe.rte.root', '4.3.2'): ('4.3.2 루트', ('.pom',)),
    ('spring-modules-validation', '0.9'): ('V43', MODULE_FILES),
    ('org.egovframe.rte.ptl.mvc', '4.3.2'): ('M43', MODULE_FILES),
    ('egovframe-rte-root', '5.1.0'): ('5.1.0 루트', ('.pom',)),
    ('egovframe-rte-ptl-mvc', '5.1.0'): ('M51', MODULE_FILES),
}
VERSION = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.+-]*')
SHA = re.compile('[0-9a-f]{64}')


def scope():
    lock, pins, jars = provenance.check(phase2.ROOT)
    poms = phase2.evidence(phase2.ROOT, '.pom', pins)
    targets = {}
    versions = {}
    for gav, tags in pins.items():
        group, name, version = gav
        if not name.endswith('-bom') and gav[:2] != CORE:
            continue
        versions.setdefault(gav[:2], set()).add(version)
        if not tags.isdisjoint(phase2.CURRENT.values()):
            binary = gav[:2] == CORE
            row = (jars if binary else poms)[gav]
            targets[row['url']] = cache.Pin(gav, '.jar' if binary else '.pom', row['sha256'],
                                            int(row['bytes']) if binary else None)
    for ga, known in versions.items():
        group, name = ga
        targets[f"{phase2.MAVEN}{group.replace('.', '/')}/{name}/maven-metadata.xml"] = (ga, known)
    return lock['snapshot_sha256'], dict(sorted(targets.items()))


def supplier_scope(root):
    pins = {(pin.gav, pin.suffix): pin for pin in cache.runtime_pins(root)}
    targets = {}
    for (name, version), (_, suffixes) in SUPPLIER_FILES.items():
        for suffix in suffixes:
            pin = pins.get((('org.egovframe.rte', name, version), suffix))
            if pin is None:
                raise ValueError(f'공급자 대조 기준 누락: {name}-{version}{suffix}')
            targets[phase2.MAVEN + pin.relative.as_posix()] = pin
    # 관리 BOM 잠금과 구분하고, 이 대조에 쓰지 않는 다른 좌표에는 의존하지 않는다.
    selected = {url: {'sha256': pin.sha256, 'bytes': pin.size} for url, pin in targets.items()}
    return hashlib.sha256(provenance.encode(selected)).hexdigest(), targets


def metadata(raw, ga):
    root = ET.fromstring(raw)
    ns = None
    if root.tag == '{http://maven.apache.org/METADATA/1.1.0}metadata':
        ns = {'': 'http://maven.apache.org/METADATA/1.1.0'}
    elif root.tag != 'metadata':
        raise ValueError('metadata 루트 오류')
    for field, expected in zip(('groupId', 'artifactId'), ga, strict=True):
        nodes = root.findall(field, ns)
        if len(nodes) != 1 or len(nodes[0]) or (nodes[0].text or '').strip() != expected:
            raise ValueError('metadata 좌표 불일치')
    lists = root.findall('versioning/versions', ns)
    if len(lists) != 1 or not len(lists[0]):
        raise ValueError('버전 목록 누락')
    nodes = lists[0].findall('version', ns)
    versions = sorted((node.text or '').strip() for node in nodes)
    if (len(nodes) != len(lists[0]) or any(len(node) for node in nodes)
            or len(set(versions)) != len(nodes) or not all(map(VERSION.fullmatch, versions))):
        raise ValueError('버전 목록 오류')
    return versions


def read_body(stream, length, limit):
    if length is not None and not 0 < length <= limit:
        raise ValueError('크기 제한 초과 또는 빈 응답')
    raw = stream.read(limit + 1)
    if not raw or len(raw) > limit or (length is not None and length != len(raw)):
        raise ValueError('응답 크기 불일치')
    return raw


def fetch(opener, url, limit):
    request = Request(url, headers={'User-Agent': 'egovframe-backport/1.0 (Maven release monitor)'})
    with opener.open(request, timeout=15) as response:
        if response.status != 200 or response.geturl() != url:
            raise ValueError('공식 URL 응답 오류')
        size = response.headers.get('Content-Length')
        return read_body(response, int(size) if size is not None else None, limit)


def local(repository, url, limit):
    path = repository / url.removeprefix(phase2.MAVEN)
    with cache.directory(path.parent, create=False) as fd:
        file = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(file, 'rb') as stream:
            info = os.fstat(file)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError('일반 파일이 아님')
            return read_body(stream, info.st_size, limit)


def observe(url, target, reader):
    try:
        raw = reader(url, 4 * 1024 * 1024 if url.endswith('.jar') else cache.MAX_POM)
        receipt = provenance.fingerprint(raw)
        if not isinstance(target, cache.Pin):
            receipt['versions'] = metadata(raw, target[0])
        elif receipt['sha256'] != target.sha256:
            # 소스 JAR과 기본 JAR의 확장자는 같지만 기대하는 내용은 다르다.
            cache.verify_type(io.BytesIO(raw), target)
        return receipt
    except HTTPError as exc:
        exc.close()
        return {'error': f'HTTP {exc.code}'}
    except FileNotFoundError:
        return {'error': '캐시 누락'}
    except (OSError, HTTPException):
        return {'error': '읽기 실패'}
    except (ValueError, ET.ParseError, LookupError, BadZipFile, RuntimeError, EOFError):
        return {'error': '응답 형식·좌표·크기 오류'}


def snapshot(history, lock, targets, repository):
    reader = (partial(fetch, build_opener(NoRedirect)) if repository is None
              else partial(local, repository))
    rows = {url: observe(url, target, reader) for url, target in targets.items()}
    raw = provenance.encode({'version': 1, 'lock': lock, 'source': 'online' if repository is None else 'cache',
                             'receipts': rows})
    digest = hashlib.sha256(raw).hexdigest()
    history.mkdir(parents=True, exist_ok=True)
    target = history / f'{digest}.json'
    with TemporaryDirectory(dir=history) as temp:
        pending = Path(temp) / target.name
        pending.write_bytes(raw)
        try:
            target.hardlink_to(pending)
        except FileExistsError:
            if target.is_symlink() or not target.is_file() or target.read_bytes() != raw:
                raise ValueError(f'{digest}: 기존 관측 기록 손상')
    return digest


def load(history, digest, lock, targets):
    if not SHA.fullmatch(digest):
        raise ValueError('관측 ID는 SHA-256 소문자 64자리입니다.')
    path = history / f'{digest}.json'
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'{digest}: 관측 기록 파일 필요')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f'{digest}: 관측 ID 불일치')
    doc = json.loads(raw, object_pairs_hook=provenance.unique_object)
    rows = doc['receipts']
    if (doc.keys() != {'version', 'lock', 'source', 'receipts'}
            or type(doc['version']) is not int or doc['version'] != 1
            or doc['lock'] != lock or doc['source'] not in ('online', 'cache')
            or not isinstance(rows, dict) or rows.keys() != targets.keys()):
        raise ValueError(f'{digest}: 근거 잠금 또는 관측 범위 불일치')
    for url, row in rows.items():
        if not isinstance(row, dict):
            raise ValueError('관측 영수증 오류')
        if 'error' in row:
            if set(row) != {'error'} or not re.fullmatch('HTTP [0-9]{3}|캐시 누락|읽기 실패|응답 형식·좌표·크기 오류', row['error']):
                raise ValueError('관측 실패 사유 오류')
            continue
        expected = {'sha256', 'bytes', 'versions'} if url.endswith('.xml') else {'sha256', 'bytes'}
        if (row.keys() != expected or not SHA.fullmatch(row['sha256'])
                or type(row['bytes']) is not int or row['bytes'] <= 0):
            raise ValueError('관측 영수증 오류')
        target = targets[url]
        if (isinstance(target, cache.Pin) and target.size is not None
                and row['sha256'] == target.sha256 and row['bytes'] != target.size):
            raise ValueError(f'{url}: 같은 SHA-256의 원장과 관측 크기가 다릅니다.')
        if url.endswith('.xml'):
            versions = row['versions']
            if not versions or versions != sorted(set(versions)) or not all(map(VERSION.fullmatch, versions)):
                raise ValueError('관측 버전 목록 오류')
    return doc


def supplier_pair(history, cached, online):
    lock, targets = supplier_scope(phase2.ROOT)
    prior = load(history, cached, lock, targets)
    current = load(history, online, lock, targets)
    if prior['source'] != 'cache' or current['source'] != 'online':
        raise ValueError('공급자 대조에는 --before 로컬 캐시 ID와 공식 저장소 관측 ID가 순서대로 필요합니다.')
    lines = ['# 실행환경 게시 파일 대조', '', f'- 근거 잠금: `{lock}`',
             f'- 로컬 캐시: `{cached}`', f'- 공식 저장소: `{online}`', '',
             '| 역할 | 파일 | 원장 SHA-256 · 바이트 | 로컬 캐시 | 공식 저장소 |',
             '| --- | --- | --- | --- | --- |']
    kinds = {'.pom': 'POM', cache.SOURCE_JAR: '소스 JAR', '.jar': '기본 JAR'}
    changed = unknown = matched = 0
    for url, pin in targets.items():
        role, _ = SUPPLIER_FILES[pin.gav[1:]]
        results = []
        mismatch = failed = False
        for doc in (prior, current):
            row = doc['receipts'][url]
            if 'error' in row:
                failed = True
                results.append(f'확인 불가: {row["error"]}')
            elif row['sha256'] != pin.sha256:
                mismatch = True
                results.append(f'불일치: `{row["sha256"]}` · {row["bytes"]}')
            else:
                results.append('일치')
        changed += mismatch
        unknown += failed
        matched += not (mismatch or failed)
        lines.append(f'| {role} {kinds[pin.suffix]} | `{pin.relative.name}` | `{pin.sha256}` · {pin.size} '
                     f'| {results[0]} | {results[1]} |')
    lines.extend(['', f'양쪽 원장 일치 {matched}/{len(targets)} · 불일치 {changed} · 확인 불가 {unknown}',
                  '', '같은 `5.1.0` 주소만으로 Beta 차수·빌드 커밋·게시 시각을 확정하지 않습니다.'])
    return '\n'.join(lines), 1 if changed else 3 if unknown else 0


def compare(history, lock, targets, after, before=None):
    current = load(history, after, lock, targets)
    prior = load(history, before, lock, targets) if before else None
    changes, unknown, matches, indexes = [], [], [], []
    for url, target in targets.items():
        if isinstance(target, cache.Pin):
            label = f'`{":".join(target.gav)}` · `{target.relative.name}`'
            baseline = target.sha256
        else:
            ga, baseline = target
            label = f'`{":".join(ga)}`'
        now = current['receipts'][url]
        old = prior['receipts'][url] if prior else None
        if 'error' in now:
            unknown.append(f'{label}: {now["error"]}')
            continue
        if old and 'error' in old:
            unknown.append(f'{label}: 이전 관측 {old["error"]} · 두 시점 비교 불가')
            old = None
        if not isinstance(target, cache.Pin):
            versions = set(now['versions'])
            indexes.append(f'{label}: {len(versions)}개 버전')
            if old:
                previous = set(old['versions'])
                for kind, values in [('추가', versions - previous), ('목록에서 제외', previous - versions)]:
                    if values:
                        changes.append(f'{label} {kind}: `{", ".join(sorted(values))}`')
                if previous == versions and old['sha256'] != now['sha256']:
                    changes.append(f'{label} 버전 집합 동일 · 메타데이터 바이트 변경')
            elif extra := versions - baseline:
                changes.append(f'{label} 원장 밖 버전: `{", ".join(sorted(extra))}`')
        else:
            actual = now['sha256']
            if actual != baseline:
                changes.append(f'경고: {label} 동일 버전 SHA-256 불일치 · 원장 `{baseline}` → 관측 `{actual}`')
            else:
                matches.append(label)
            if old and old['sha256'] not in (baseline, actual):
                changes.append(f'경고: {label} 동일 버전 변경 · 이전 `{old["sha256"]}` → 관측 `{actual}`')
    source = {'online': '공식 저장소', 'cache': '로컬 캐시'}
    lines = ['# Maven 배포 변경 대조', '', f'- 근거 잠금: `{lock}`',
             f'- 현재: {source[current["source"]]} `{after}`']
    if prior:
        lines.append(f'- 이전: {source[prior["source"]]} `{before}`')
    if all(isinstance(target, cache.Pin) for target in targets.values()):
        lines.append('- 실행환경 게시 파일 대조입니다. 동일한 `5.1.0` 주소만으로 Beta 차수·빌드 커밋·게시 시각을 확정하지 않습니다.')
    elif not prior:
        lines.append('- 첫 대조: 버전 목록은 원장 밖 항목만 표시하며 신규 배포로 단정하지 않습니다.')
    lines.extend(['', f'검토 {len(changes)}건 · 확인 불가 {len(unknown)}건 · 원장 일치 파일 {len(matches)}건'])
    for title, items in [('변경·검토 대상', changes), ('확인 불가', unknown),
                         ('확인한 메타데이터', indexes), ('원장 일치 파일', matches)]:
        if items:
            lines.extend(['', f'## {title}', '', *(f'- {item}' for item in items)])
    return '\n'.join(lines), 1 if changes else 3 if unknown else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)
    save = commands.add_parser('snapshot', help='관측 기록 보관 후 ID 출력', allow_abbrev=False)
    source = save.add_mutually_exclusive_group(required=True)
    source.add_argument('--online', action='store_true', help='공식 HTTPS 주소만 조회')
    source.add_argument('--repository', type=Path, help='기존 Maven 캐시에서만 읽기')
    diff = commands.add_parser('compare', help='오프라인 대조 결과를 Markdown으로 출력', allow_abbrev=False)
    for command in (save, diff):
        command.add_argument('--history', type=Path, required=True)
        command.add_argument('--supplier', action='store_true', help='관리 BOM 대신 실행환경 기술 문의의 게시 파일 11개 대조')
    diff.add_argument('after')
    diff.add_argument('--before')
    diff.add_argument('--paired', action='store_true', help='--supplier의 캐시·공식 저장소 기록을 원장과 각각 엄격 대조')
    diff.add_argument('--strict', action='store_true', help='변경·검토 대상 1, 확인 불가만 있으면 3 반환')
    args = parser.parse_args(argv)
    try:
        if args.command == 'compare' and args.paired:
            if not args.supplier or not args.before:
                parser.error('--paired에는 --supplier와 --before 캐시 ID가 필요합니다.')
            report, status = supplier_pair(args.history, args.before, args.after)
            print(report)
            return status
        lock, targets = supplier_scope(phase2.ROOT) if args.supplier else scope()
        if args.command == 'snapshot':
            print(snapshot(args.history, lock, targets, args.repository))
            return 0
        report, status = compare(args.history, lock, targets, args.after, args.before)
        print(report)
        return status if args.strict else 0
    except (OSError, ValueError, csv.Error, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
