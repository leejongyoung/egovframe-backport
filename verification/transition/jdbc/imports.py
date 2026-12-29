"""Beta-2와 전환 소비자의 JDBC 구성 순서 참조를 읽기 전용 Boot BOM·JAR에 대조한다."""

import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from tools import phase2, upgrade_compatibility as upgrade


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
    legacy = set()
    for module in ('access', 'security'):
        src = beta / 'Boot' / f'org.egovframe.boot.starter.{module}' / 'src/main/java/org/egovframe/boot' / module
        legacy.add(reference(src / f'Egov{module.capitalize()}Configuration.java'))
    if len(legacy) != 1:
        raise ValueError('Beta-2 access와 security의 JDBC 자동설정 경로가 다릅니다.')
    old = legacy.pop()
    new = reference(Path(__file__).parent / 'src/main/java/org/egovframe/backport/jdbc/AccessLogAutoConfiguration.java')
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
    args = parser.parse_args()
    try:
        compare(args.beta, upgrade.reader(args.repository, False))
    except (OSError, ValueError, KeyError, ET.ParseError, BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
