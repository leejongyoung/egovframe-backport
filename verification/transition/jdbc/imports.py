"""Beta-2와 전환 소비자의 JDBC 구성 순서 참조를 읽기 전용 Boot BOM·JAR에 대조한다."""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from tools import jdks, phase2, upgrade_compatibility as upgrade
from verification.transition.starters.inventory import MOVES

JDBC = 'org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration'
SECURITY = 'org.springframework.boot.autoconfigure.security.servlet.SecurityAutoConfiguration'
IMPORTS = 'META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports'
MODULES = ('access', 'security')


def configuration(module):
    return f'org.egovframe.boot.{module}.Egov{module.capitalize()}Configuration'


def registration(text, name):
    entries = [line.partition('#')[0].strip() for line in text.splitlines()]
    if list(filter(None, entries)) != [name]:
        raise ValueError(f'{name}: AutoConfiguration.imports 등록 불일치')


def ordering(listing, name, expected):
    # 메서드·상수 풀의 같은 문자열은 클래스의 런타임 순서 선언이 아니다.
    owner = re.search(r'^  this_class: +#\d+ +// (\S+)$', listing, re.MULTILINE)
    if not owner or owner[1] != name.replace('.', '/'):
        raise ValueError(f'{name}: 클래스 이름 불일치')
    section = listing.partition('\nRuntimeVisibleAnnotations:\n')[2]
    section = re.split(r'(?m)^\S', section, maxsplit=1)[0]
    bodies = re.findall(r'^    org\.springframework\.boot\.autoconfigure\.AutoConfiguration\(\n'
                        r'((?:      .*\n)*)    \)$', section, re.MULTILINE)
    fields = []
    for key, symbols in expected.items():
        values = ','.join(f'class L{symbol.replace(".", "/")};' for symbol in symbols)
        fields.append(f'{key}=[{values}]')
    if len(bodies) != 1 or sorted(line.strip() for line in bodies[0].splitlines()) != sorted(fields):
        raise ValueError(f'{name}: @AutoConfiguration 순서 불일치: {expected}')


def references(symbol):
    # CONSTANT_Utf8의 독립 이름(내부명·문자열) 또는 필드·메서드 서술자. 접두사가 같은 별개 클래스는 제외한다.
    internal = symbol.replace('.', '/').encode()
    return (b'L' + internal + b';', *(b'\x01' + len(value).to_bytes(2) + value
                                      for value in (internal, symbol.encode())))


def starter(path, module, migrated, javap):
    name = configuration(module)
    entry = name.replace('.', '/') + '.class'
    expected = {'after': (MOVES[JDBC] if migrated else JDBC,)}
    if module == 'security':
        # Boot 4의 사용자 서비스와 서블릿 기본 설정은 독립적인 자동설정이다.
        expected['before'] = (
            MOVES[SECURITY],
            'org.springframework.boot.security.autoconfigure.UserDetailsServiceAutoConfiguration',
            'org.springframework.boot.security.autoconfigure.web.servlet.ServletWebSecurityAutoConfiguration',
        ) if migrated else (SECURITY,)
    stale = {symbol: references(symbol) for symbol in (MOVES if migrated else MOVES.values())}
    with ZipFile(path) as jar:
        names = jar.namelist()
        if names.count(IMPORTS) != 1 or names.count(entry) != 1:
            raise ValueError(f'{name}: 등록 파일 또는 구성 클래스 누락·중복')
        registration(jar.read(IMPORTS).decode('utf-8'), name)
        for item in jar.infolist():
            if not item.filename.endswith('.class'):
                continue
            data = jar.read(item)
            if item.filename == entry and data[:8] != bytes.fromhex('cafebabe 0000 003d'):
                raise ValueError(f'{name}: Java 17 클래스 헤더 불일치')
            for symbol, markers in stale.items():
                if any(marker in data for marker in markers):
                    raise ValueError(f'{item.filename}: 다른 세대의 참조 잔존: {symbol}')
    listing = subprocess.check_output([javap, '-J-Duser.language=en', '-J-Dfile.encoding=UTF-8',
                                       '-verbose', '-classpath', path.resolve(), name], encoding='utf-8')
    ordering(listing, name, expected)
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    stage = '이행' if migrated else '원본'
    order = ', '.join(f'{key}={",".join(values)}' for key, values in expected.items())
    print(f'{stage} {path.name} SHA-256={digest}: 등록 {name}, {order}')


def reference(source):
    text = source.read_text(encoding='utf-8')
    imports = [line.removeprefix('import org.springframework.').removesuffix(';') for line in text.splitlines()
               if line.startswith('import org.springframework.') and line.endswith('.DataSourceAutoConfiguration;')]
    if len(imports) != 1 or '@AutoConfiguration(after = DataSourceAutoConfiguration.class' not in text:
        raise ValueError(f'{source.name}: JDBC 자동설정 순서 참조 불일치')
    return imports[0]


def compare(beta, read):
    baseline = ET.parse(beta / 'pom.xml').findtext('properties/spring.boot.version', '', phase2.NS)
    if baseline != '3.5.16':
        raise ValueError('Beta-2의 Boot 기준은 3.5.16입니다.')
    old = JDBC.removeprefix('org.springframework.')
    for module in MODULES:
        src = beta / 'Boot' / f'org.egovframe.boot.starter.{module}' / 'src/main'
        source = src / 'java' / (configuration(module).replace('.', '/') + '.java')
        if reference(source) != old:
            raise ValueError(f'{module}: Beta-2 JDBC 자동설정 경로 불일치')
        registration((src / 'resources' / IMPORTS).read_text(encoding='utf-8'), configuration(module))
    sample = Path(__file__).parent / 'src/main'
    new = reference(sample / 'java/org/egovframe/backport/jdbc/AccessLogAutoConfiguration.java')
    if 'org.springframework.' + new != MOVES[JDBC]:
        raise ValueError('표본 JDBC 자동설정 경로 불일치')
    registration((sample / 'resources' / IMPORTS).read_text(encoding='utf-8'),
                 'org.egovframe.backport.jdbc.AccessLogAutoConfiguration')
    for version in (baseline, *upgrade.TARGETS):
        bom = upgrade.BOOT, 'spring-boot-dependencies', version
        managed = upgrade.managed(read(bom, '.pom'), bom)
        classes = {}
        for artifact in ('spring-boot-autoconfigure', 'spring-boot-jdbc'):
            key = upgrade.BOOT, artifact
            if key in managed:
                upgrade.inspect_jar(read((*key, managed[key]), '.jar'), artifact, classes)
        present, absent, owner = ((old, new, 'spring-boot-autoconfigure') if version == baseline
                                  else (new, old, 'spring-boot-jdbc'))
        if classes.get(present) != (owner, 61) or absent in classes:
            raise ValueError(f'Boot {version}: {present} 소속 또는 이전·신규 경로 구분 불일치')
        print(f'Boot {version}: org.springframework.{present} → {owner} (major 61), 표본에 없음: {absent}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--beta', type=Path, required=True, help='5.1.0-Beta-2 소스 루트')
    parser.add_argument('--repository', type=Path, required=True, action='append', help='읽기 전용 Maven 저장소')
    parser.add_argument('--original', type=Path, nargs=2, metavar=('ACCESS', 'SECURITY'), help='3.5.16 원본 시험 JAR 쌍')
    parser.add_argument('--migrated', type=Path, nargs=2, metavar=('ACCESS', 'SECURITY'), help='4.1.4 이행 시험 JAR 쌍')
    args = parser.parse_args()
    if bool(args.original) != bool(args.migrated):
        parser.error('--original과 --migrated를 함께 지정하세요.')
    try:
        compare(args.beta, upgrade.reader(args.repository, False))
        if args.original:
            home = next((home for _, _, home in jdks.discover({17})), None)
            if not home:
                raise ValueError('시험 JAR 대조에는 JDK 17이 필요합니다.')
            for migrated, paths in ((False, args.original), (True, args.migrated)):
                for module, path in zip(MODULES, paths, strict=True):
                    starter(path, module, migrated, home / 'bin/javap')
        else:
            print('실제 스타터 시험 JAR 미지정: 소스와 Boot 표본만 대조했습니다.')
    except (OSError, ValueError, KeyError, ET.ParseError, BadZipFile, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
