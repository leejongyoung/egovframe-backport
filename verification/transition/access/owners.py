"""Beta-2 security 스타터 import와 공개판 Security JAR·컴파일 의존 경로 대조."""

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from tools.upgrade_compatibility import SHA256
from verification.transition.starters.inventory import BOOT, REV, SECURITY, artifact, ga, parse, sources

REPOS = tuple(Path('build') / name for name in (
    'phase12/starters/public/repository', 'phase12/29/repository', 'phase11/32/public/repository',
    'phase11/transition/public/repository', 'phase7/maven51'))
STARTER = BOOT + ':spring-boot-starter-security'
ACCESS = SECURITY + ':spring-security-access'
JAR_PINS = {
    ('spring-security-config', '6.5.11'): '218685930013a2d1c126a896490ac3c44cf6fe90cf3d0286f2266bb877f916f7',
    ('spring-security-core', '6.5.11'): '26ac26527cc015c5c71f3832add705a2410129a8f8de847054f2bc3b1d2e4465',
    ('spring-security-crypto', '6.5.11'): 'dcdd2f3b2d5d2bb1531986b5cc1737b464a76d8b5831f93fc8da9cdd67e6797f',
    ('spring-security-web', '6.5.11'): '50df9fc76162d33cf8b5410cf7a7a969abd42a5ecddb284aab4f453cb5512306',
    ('spring-security-config', '7.1.4'): '58fe0a922eb6b9a5f1d24bcfb09012dccc1db7388668abb4ed9167f3e50de75b',
    ('spring-security-crypto', '7.1.4'): '0927882aadae5056721a56f260a460598883c150b29aaf4172ddd367170f18d3',
}
LEGACY = {SECURITY + '.' + name for name in (
    'access.ConfigAttribute', 'access.SecurityConfig', 'web.access.intercept.FilterInvocationSecurityMetadataSource')}


def imports(files):
    prefix = 'Boot/org.egovframe.boot.starter.security/'
    pom = parse(files[prefix + 'pom.xml'])
    if not any(ga(d) == STARTER and d.findtext('scope', 'compile') == 'compile'
               for d in pom.findall('dependencies/dependency')):
        raise ValueError('원본 security starter 의존성 누락')
    uses = defaultdict(list)
    for path, data in files.items():
        if not path.startswith(prefix + 'src/main/java/') or not path.endswith('.java'):
            continue
        for line, text in enumerate(data.decode().splitlines(), 1):
            match = re.fullmatch(r'\s*import (org\.springframework\.security\.[\w.*]+);\s*', text)
            if match:
                uses[match[1]].append(f'{path}:{line}')
    if not LEGACY <= uses.keys():
        raise ValueError('원본 인가 import 누락')
    return uses


def locate(repos, key, version, extension):
    relative = artifact(Path(), key, version, extension)
    for repo in repos:
        path = repo / relative
        if path.is_file():
            return path
    raise ValueError(f'공개 캐시 누락: {relative}')


def dependencies(pom):
    # 고정한 공개 POM의 Security 경로만 추적한다. 관리 항목은 의존 경로가 아니다.
    for dep in pom.findall('dependencies/dependency'):
        key = ga(dep)
        if not (key.startswith(SECURITY + ':') or key == BOOT + ':spring-boot-security'):
            continue
        if dep.findtext('scope', 'compile') != 'compile' or dep.findtext('optional') == 'true':
            continue
        if dep.find('exclusions') is not None or dep.find('classifier') is not None or dep.findtext('type', 'jar') != 'jar':
            raise ValueError(f'별도 경로 해석 필요: {key}')
        yield key, dep.findtext('version')


def paths(repos, boot, security, extra):
    routes = {STARTER: [STARTER]}
    if extra:
        routes[ACCESS] = [ACCESS]
    pending = list(routes)
    for key in pending:
        version = boot if key.startswith(BOOT + ':') else security
        pom = parse(locate(repos, key, version, 'pom').read_bytes())
        if ga(pom) != key or pom.findtext('version') != version:
            raise ValueError(f'POM 좌표 불일치: {key}')
        for child, declared in dependencies(pom):
            expected = boot if child.startswith(BOOT + ':') else security
            if declared != expected:
                raise ValueError(f'버전 불일치: {child} {declared}')
            if child not in routes:
                routes[child] = routes[key] + [child]
                pending.append(child)
    return {key: route for key, route in routes.items() if key.startswith(SECURITY + ':')}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def owners(uses, jars):
    found = {}
    for key, jar in jars.items():
        with ZipFile(jar) as archive:
            for name in uses:
                if name.endswith('.*') or name.replace('.', '/') + '.class' not in archive.NameToInfo:
                    continue
                if name in found:
                    raise ValueError(f'중복 클래스: {name} ({found[name]}, {key})')
                found[name] = key
    return found


def check_classpath(path, expected):
    actual = {}
    for entry in path.read_text(encoding='utf-8').strip().split(os.pathsep):
        jar = Path(entry)
        if jar.name.startswith('spring-security-'):
            if jar.name in actual:
                raise ValueError(f'중복 JAR: {jar.name}')
            actual[jar.name] = digest(jar)
    if actual != expected:
        raise ValueError('Maven Security 클래스 경로와 POM 경로의 JAR 구성·해시 불일치')


def check_module(module, split, hashes):
    pom = parse((module / 'pom.xml').read_bytes())
    direct = [ga(d) for d in pom.findall('dependencies/dependency')
              if (ga(d) == STARTER or ga(d).startswith(SECURITY + ':'))
              and d.findtext('scope', 'compile') == 'compile' and d.findtext('optional') != 'true']
    if sorted(direct) != ([STARTER, ACCESS] if split else [STARTER]):
        raise ValueError(f'Security 직접 컴파일 의존성 불일치: {direct}')
    check_classpath(module / 'target/classpath.txt', hashes)


def inspect(uses, repos, boot, security, module=None):
    base = paths(repos, boot, security, False)
    split = boot == '4.1.4'
    routes = paths(repos, boot, security, True) if split else base
    jars = {key: locate(repos, key, security, 'jar') for key in routes}
    hashes = {jar.name: digest(jar) for jar in jars.values()}
    for key, jar in jars.items():
        coordinate = key.split(':')[1], security
        pinned = SHA256.get(coordinate) or JAR_PINS.get(coordinate)
        if pinned != hashes[jar.name]:
            raise ValueError(f'공개 JAR 해시 불일치: {jar.name}')
    found = owners(uses, jars)
    unresolved = {name for name in uses if not name.endswith('.*')} - found.keys()
    if unresolved:
        raise ValueError(f'소유 JAR 없음: {sorted(unresolved)}')
    missing = sorted(name for name, key in found.items() if key not in base)
    if set(missing) != (LEGACY if split else set()) or (split and set(routes) - base.keys() != {ACCESS}):
        raise ValueError(f'기본 경로의 누락 import 확인 필요: {missing}')
    if module:
        check_module(module, split, hashes)
    return {'security': security, 'starter_paths': base, 'additional': sorted(set(routes) - base.keys()),
            'missing_without_additional': missing, 'owners': found, 'sha256': hashes,
            'maven_test_classpath_checked': module is not None}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--objects', type=Path, default=Path('build/phase5/runtime/objects.git'))
    parser.add_argument('--repository', type=Path, action='append', help='공개 Maven 저장소 (반복 가능)')
    parser.add_argument('--run', type=Path, help='실제 스타터 실행 루트의 Maven 시험 경로도 대조')
    args = parser.parse_args()
    try:
        uses = imports(sources(args.objects))
        report = {'revision': REV, 'imports': uses, 'wildcards_not_resolved': sorted(k for k in uses if k.endswith('.*'))}
        for phase, boot, security in [('baseline', '3.5.16', '6.5.11'), ('migrated', '4.1.4', '7.1.4')]:
            module = args.run / phase / 'security' if args.run else None
            report[boot] = inspect(uses, args.repository or REPOS, boot, security, module)
    except (OSError, ValueError, ParseError, BadZipFile, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
