"""두 포털 WAR의 Jakarta 타입 참조와 외부 Tomcat의 실제 API 제공 범위를 대조한다."""

import argparse
from collections import defaultdict
import hashlib
from io import BytesIO
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile
import zlib

from tools import classpath_parity, jar_compare, provenance, reproducibility
from tools.notice_audit import POOL_SIZE
from tools.repeat_build import sha256
from tools.validation_delta import Reader
from . import parity, run as portal
from .persistent.war import container_path

APP = 'WEB-INF/classes/'
SERVLET = {
    'org/springframework/boot/web/servlet/support/SpringBootServletInitializer',
    'org/springframework/web/servlet/DispatcherServlet',
    'org/springframework/web/filter/OncePerRequestFilter',
    'org/springframework/security/web/FilterChainProxy',
}
SPRING = SERVLET | {
    'org/springframework/web/HttpRequestMethodNotSupportedException',
    'org/springframework/web/server/ResponseStatusException',
    'org/springframework/web/bind/annotation/ExceptionHandler',
    'org/springframework/web/servlet/mvc/method/annotation/ExceptionHandlerExceptionResolver',
    'org/springframework/web/servlet/mvc/support/DefaultHandlerExceptionResolver',
    'org/springframework/web/servlet/HandlerExecutionChain',
    'org/springframework/web/servlet/HandlerInterceptor',
    'org/springframework/scheduling/annotation/EnableScheduling',
    'org/springframework/scheduling/annotation/Scheduled',
    'org/springframework/scheduling/annotation/ScheduledAnnotationBeanPostProcessor',
    'org/springframework/scheduling/TaskScheduler',
    'org/springframework/scheduling/concurrent/ThreadPoolTaskScheduler',
    'org/springframework/jdbc/core/JdbcTemplate',
    'org/springframework/jdbc/datasource/AbstractDataSource',
    'org/springframework/jdbc/datasource/DriverManagerDataSource',
    'org/springframework/jdbc/datasource/DataSourceTransactionManager',
    'org/springframework/jdbc/datasource/DataSourceUtils',
}
# 프레임워크에 같은 타입이 있어도 해당 앱·스타터의 연결 근거를 대신할 수 없다.
PORTAL = APP + '!org/egovframe/backport/portal/'
REQUIRED = {
    'org/springframework/boot/web/servlet/support/SpringBootServletInitializer': PORTAL + 'PortalApplication',
    'org/springframework/web/bind/annotation/ExceptionHandler': PORTAL + 'PortalErrors',
    'org/springframework/web/HttpRequestMethodNotSupportedException': PORTAL + 'PortalErrors',
    'org/springframework/web/server/ResponseStatusException': PORTAL + 'PortalErrors',
    'org/springframework/web/servlet/HandlerInterceptor':
        'trial-access-1.jar!org/egovframe/boot/access/interceptor/EgovAccessInterceptor',
    'org/springframework/scheduling/annotation/EnableScheduling': PORTAL + 'WorkSummarySchedule',
    'org/springframework/scheduling/annotation/Scheduled': PORTAL,
    'org/springframework/jdbc/core/JdbcTemplate': PORTAL + 'WorkSummary',
    'javax/sql/DataSource': PORTAL + 'PortalApplication',
}
DRIVERS = {'org/h2/Driver', 'org/postgresql/Driver', 'com/mysql/cj/jdbc/Driver', 'org/mariadb/jdbc/Driver'}
DRIVER_SERVICE = 'META-INF/services/java.sql.Driver'
SQL = ('java/sql/', 'javax/sql/')
API = (b'jakarta/', b'javax/', b'java/sql/')
APPLICATION = API + (b'org/egovframe/', b'org/springframework/')
TOMCAT = ('jakarta/servlet/', 'jakarta/el/', 'jakarta/websocket/',
          'org/apache/catalina/', 'org/apache/coyote/', 'org/apache/tomcat/')
PROVIDERS = {
    'tomcat-embed-core': ('jakarta/servlet/Servlet', 'jakarta/servlet/http/HttpServletRequest',
                          'org/apache/catalina/core/ApplicationFilterChain'),
    'tomcat-embed-el': ('jakarta/el/ELContext',),
    'tomcat-embed-websocket': ('jakarta/websocket/Endpoint',),
    'jakarta.annotation-api': ('jakarta/annotation/Resource',),
}
# javax.sql, javax.crypto, javax.xml.parsers 등 Java SE 패키지는 이전 대상이 아니다.
LEGACY = re.compile(r'javax/(?:activation|annotation(?!/processing/)|batch|decorator|ejb|el|enterprise|faces|'
                    r'inject|interceptor|jms|json|mail|persistence|resource|security/(?:auth/message|enterprise|jacc)|'
                    r'servlet|transaction(?!/xa/)|validation|websocket|ws/rs|xml/(?:bind|soap|ws)|jws)/')
TYPE = re.compile(rb'L([\w$/]+)(?=[;<])')


def references(data, owner, prefixes=API):
    """JVMS 4.4의 Class·서술자와 선언부 타입을 읽는다. 문자열 리터럴은 근거로 쓰지 않는다."""
    reader = Reader(data)
    if reader.take(4) != b'\xca\xfe\xba\xbe':
        raise ValueError(f'{owner}: 클래스 헤더 오류')
    reader.take(4)
    count = reader.number()
    strings, classes, descriptors = {}, {}, set()
    index = 1
    while index < count:
        tag = reader.number(1)
        if tag == 1:
            strings[index] = reader.take(reader.number())
        elif tag == 7:
            classes[index] = reader.number()
        elif tag in (12, 16):  # NameAndType, MethodType
            if tag == 12:
                reader.take(2)
            descriptors.add(reader.number())
        elif tag in POOL_SIZE:
            reader.take(POOL_SIZE[tag])
        else:
            raise ValueError(f'{owner}: 상수 풀 태그 오류 {tag}')
        index += 2 if tag in (5, 6) else 1
    reader.take(2)
    if index != count or strings[classes[reader.number()]] != owner.encode():
        raise ValueError(f'{owner}: 클래스 경로와 선언 불일치')
    reader.take(2)
    reader.take(2 * reader.number())

    def annotation():
        descriptors.add(reader.number())
        for _ in range(reader.number()):
            reader.take(2)
            value()

    def value():
        tag = reader.take(1)
        if tag == b'@':
            annotation()
        elif tag == b'[':
            for _ in range(reader.number()):
                value()
        elif tag in (b'c', b'e'):
            descriptors.add(reader.number())
            if tag == b'e':
                reader.take(2)
        elif tag in b'BCDFIJSZs':
            reader.take(2)
        else:
            raise ValueError(f'{owner}: 애너테이션 값 오류')

    def attributes():
        for _ in range(reader.number()):
            name, size = strings[reader.number()], reader.number(4)
            end = reader.pos + size
            if name == b'Signature':
                descriptors.add(reader.number())
            elif name in (b'RuntimeVisibleAnnotations', b'RuntimeInvisibleAnnotations',
                          b'RuntimeVisibleParameterAnnotations', b'RuntimeInvisibleParameterAnnotations'):
                for _ in range(reader.number(1) if b'Parameter' in name else 1):
                    for _ in range(reader.number()):
                        annotation()
            else:
                reader.take(size)
            if reader.pos != end:
                raise ValueError(f'{owner}: 속성 길이 오류')

    for _ in ('fields', 'methods'):
        for _ in range(reader.number()):
            reader.take(4)
            descriptors.add(reader.number())
            attributes()
    attributes()
    reader.end()
    names = set()
    for index in classes.values():
        name = strings[index]
        if name.startswith(b'['):
            descriptors.add(index)
        elif name.startswith(prefixes):
            names.add(name.decode())
    for index in descriptors:
        names.update(name.decode() for name in TYPE.findall(strings[index]) if name.startswith(prefixes))
    names.discard(owner)
    return names


def effective_classes(archive, prefix=''):
    """JDK 17에서 보이는 클래스만 선택한다. WAR의 classes는 다중 릴리스 JAR이 아니다."""
    if len(archive.infolist()) != len(archive.NameToInfo) or len(archive.infolist()) > jar_compare.MAX_ENTRIES:
        raise ValueError('ZIP 내부 경로 중복 또는 항목 수 제한 초과')
    multi = not prefix and reproducibility.manifest(archive).get('multi-release', '').lower() == 'true'
    chosen = {}
    for entry in archive.infolist():
        path = entry.filename
        if not path.startswith(prefix) or not path.endswith('.class'):
            continue
        jar_compare.check_entry(entry)
        name = path[len(prefix):-6]
        version = 0
        if name.startswith('META-INF/'):
            match = re.fullmatch(r'META-INF/versions/([1-9][0-9]*)/(.+)', name)
            if not multi or not match or not 9 <= int(match[1]) <= 17:
                continue
            version, name = int(match[1]), match[2]
        if name not in chosen or chosen[name][0] < version:
            chosen[name] = version, entry
    return chosen


def packaging_issues(origin, entries, annotation_jar):
    if origin.startswith(('tomcat-embed-', 'spring-boot-starter-tomcat-')):
        yield f'WAR 내 provided 의존성: {origin}'
    for key in entries:
        if key.startswith(SQL):
            yield f'WAR 내 Java SQL 정의: {origin}!{key}'
        elif key.startswith(TOMCAT) or LEGACY.match(key):
            yield f'WAR 내 컨테이너 또는 구 API 정의: {origin}!{key}'
        elif key.startswith('jakarta/annotation/') and origin != annotation_jar:
            yield f'WAR 내 별도 Jakarta Annotation 정의: {origin}!{key}'


def sql_module(target):
    """외부 WAR 시험이 기록한 JDK에서만 플랫폼 타입을 찾는다."""
    report = target / 'surefire-reports/TEST-org.egovframe.backport.portal.ExternalWarTest.xml'
    root = ET.parse(report)
    homes = root.findall("properties/property[@name='java.home']")
    versions = root.findall("properties/property[@name='java.specification.version']")
    if len(homes) != 1 or len(versions) != 1 or versions[0].get('value') != '17':
        raise ValueError('외부 WAR 시험의 JDK 17 경로 또는 버전 불일치')
    home = Path(homes[0].attrib['value'])
    if not home.is_absolute():
        raise ValueError('외부 WAR 시험의 JDK 절대 경로 누락')
    path = home / 'jmods/java.sql.jmod'
    with ZipFile(path) as module:
        classes = effective_classes(module, 'classes/')
        source = 'javax/sql/DataSource'
        references(module.read(classes[source][1]), source)
        return {'module': 'java.sql', 'sha256': sha256(path),
                'classes': sorted(name for name in classes if name.startswith(SQL))}


def resolve(scope, symbols, parent, web, platform, issues):
    """자식은 부모를 볼 수 있지만 부모는 WEB-INF로 되돌아갈 수 없다."""
    resolved = {}
    for name in sorted(symbols):
        if name.startswith(SQL):
            provider = 'jdk!java.sql' if name in platform else None
        elif name.startswith('javax/'):
            continue  # 이전 대상 여부는 LEGACY로 별도 판정
        elif name in parent:
            provider = 'container!' + parent[name]
        elif scope == 'war' and name in web and not name.startswith(TOMCAT + ('jakarta/annotation/',)):
            provider = 'war!' + web[name]
        else:
            provider = None
        if not provider:
            reason = f'WAR에만 존재: {web[name]}' if name in web else '제공 클래스 없음'
            issues.append(f'{scope}: {name} 참조 불가 ({reason})')
        resolved[name] = provider
    return resolved


def missing_edges(usages):
    for symbol, owner in REQUIRED.items():
        origins = usages.get(symbol, ())
        found = any(loc.startswith(PORTAL) for loc in origins) if owner == PORTAL else owner in origins
        if not found:
            yield f'{owner}: 업무 타입 참조 누락 {symbol}'


def jdbc_drivers(jar, origin, entries):
    if DRIVER_SERVICE not in jar.NameToInfo:
        return set()
    lines = jar.read(DRIVER_SERVICE).decode('utf-8').splitlines()
    drivers = {name.replace('.', '/') for line in lines if (name := line.partition('#')[0].strip())}
    if not drivers or not drivers <= entries.keys():
        raise ValueError(f'{origin}: JDBC 서비스 구현 클래스 누락')
    return drivers


def assess(target, repository, boot):
    tomcat, servlet, annotation = {'3.5.16': ('10.1.55', '6.0', '2.1.1'),
                                   '4.1.4': ('11.0.30', '6.1', '3.0.0'),
                                   '4.2.1': ('11.0.30', '6.1', '3.0.0')}[boot]
    providers, scans, issues = {}, {}, []
    parent, web = {}, {}
    usages = defaultdict(list)
    consumers, external_refs = set(), set()
    sql = sql_module(target)

    def scan(archive, origin, entries, selected, *, external=False):
        if not selected:
            raise ValueError(f'{origin}: 검사할 클래스 누락')
        scans[origin] = len(selected)
        for name in sorted(selected):
            refs = references(archive.read(entries[name][1]), name, APPLICATION)
            if name in SPRING:
                # 프레임워크의 선택 의존성 전체가 아니라 지정한 경계 사이만 추적한다.
                refs = {ref for ref in refs if ref in SPRING or not ref.startswith('org/springframework/')}
            if external:
                external_refs.update(refs)
            else:
                consumers.update(refs)
                if name in SERVLET and not any(key.startswith('jakarta/servlet/') for key in refs):
                    issues.append(f'{name}: Spring 경계 Servlet 참조 누락')
                if name in DRIVERS and 'java/sql/Driver' not in refs:
                    issues.append(f'{name}: JDBC Driver 참조 누락')
            for symbol in sorted(refs):
                usages[symbol].append(f'{origin}!{name}')

    for path in container_path(target, repository):
        coordinate = classpath_parity.coordinate(path, repository)
        group, name, version = coordinate.split(':')
        expected = ('jakarta.annotation', annotation) if name == 'jakarta.annotation-api' else (
            'org.apache.tomcat.embed', tomcat)
        if (group, version) != expected:
            raise ValueError(f'{boot}: 컨테이너 좌표 불일치 {coordinate}')
        providers[name] = {'coordinate': coordinate, 'sha256': sha256(path), 'jar': path.name}
        with ZipFile(path) as jar:
            entries = effective_classes(jar)
            if name == 'tomcat-embed-core' and (('jakarta/servlet/http/HttpSession$Accessor' in entries)
                                               != (servlet == '6.1')):
                raise ValueError(f'{boot}: Servlet {servlet} API 불일치')
            available = {key for key in entries if key.startswith('jakarta/')}
            providers[name]['jakarta'] = sorted(available)
            scan(jar, path.name, entries, available.union(PROVIDERS[name]), external=True)
            for key in entries:
                if key.startswith(SQL) or (key in parent and key.startswith('jakarta/')):
                    issues.append(f'부모 경로 API 중복: {path.name}!{key}')
                if key.startswith(('org/springframework/', 'org/egovframe/', 'jakarta/')):
                    parent[key] = path.name

    annotation_api = providers['jakarta.annotation-api']
    annotation_api['in_war'] = False
    bridges, drivers, packaged = set(), {}, 0
    with ZipFile(target / 'portal-1.war') as war:
        def inspect(archive, origin, prefix=''):
            entries = effective_classes(archive, prefix)
            issues.extend(packaging_issues(origin, entries, annotation_api['jar']))
            for key in entries:
                if key.startswith(('org/springframework/', 'org/egovframe/', 'jakarta/')) or key in DRIVERS:
                    if key in web:
                        issues.append(f'WAR 클래스 중복: {web[key]}, {origin}!{key}')
                    web[key] = origin
            if prefix or origin.startswith('trial-'):
                scan(archive, origin, entries, entries)
            else:
                selected = SPRING.intersection(entries)
                bridges.update(selected)
                for driver in jdbc_drivers(archive, origin, entries):
                    drivers[driver] = origin
                    selected.add(driver)
                if selected:
                    scan(archive, origin, entries, selected)

        inspect(war, APP, APP)
        for entry in war.infolist():
            if not entry.filename.startswith('WEB-INF/lib/') or not entry.filename.endswith('.jar'):
                continue
            name = Path(entry.filename).name
            if entry.filename != 'WEB-INF/lib/' + name:
                issues.append(f'외부 Tomcat에서 읽지 않는 중첩 JAR: {entry.filename}')
                continue
            packaged += 1
            raw = war.read(entry)
            if name == annotation_api['jar']:
                annotation_api['in_war'] = True
                if hashlib.sha256(raw).hexdigest() != annotation_api['sha256']:
                    issues.append(f'WAR와 부모의 Jakarta Annotation 불일치: {name}')
            with ZipFile(BytesIO(raw)) as jar:
                inspect(jar, name)
    if missing := SPRING - bridges:
        raise ValueError(f'Spring 경계 클래스 누락: {sorted(missing)}')
    if drivers.keys() != DRIVERS:
        raise ValueError(f'JDBC 서비스 불일치: {sorted(drivers.keys() ^ DRIVERS)}')
    platform = set(sql['classes'])
    bindings = {scope: resolve(scope, symbols, parent, web, platform, issues)
                for scope, symbols in [('war', consumers), ('container', external_refs)]}
    jakarta = sorted(key for key in consumers if key.startswith('jakarta/'))
    legacy = sorted(key for key in usages if LEGACY.match(key))
    if legacy:
        issues.append(f'구 Java EE 타입 참조: {legacy}')
    issues.extend(missing_edges(usages))
    if not any(key.startswith('jakarta/servlet/') and any(loc.startswith(APP) for loc in origins)
               for key, origins in usages.items()):
        issues.append('포털 Servlet 참조 누락')
    return {'tomcat': tomcat, 'servlet': servlet, 'providers': providers, 'packaged': packaged,
            'scanned': scans, 'references': usages, 'jakarta': jakarta, 'legacy': legacy, 'issues': issues,
            'bindings': bindings, 'sql_module': sql, 'jdbc_drivers': drivers,
            'other_javax': sorted(key for key in usages if key.startswith('javax/') and not LEGACY.match(key))}


def compare(run):
    pair = parity.compare(run)
    rows = {}
    for row in pair['runs']:
        phase = row['phase']
        result = assess(run / phase / 'portal/target', portal.BASE / phase / 'repository', row['boot'])
        rows[phase] = {**row, **result}
    before, after = (set(rows[phase]['jakarta']) for phase in ('baseline', 'migrated'))
    parent = {phase: {key for jar in row['providers'].values() for key in jar['jakarta']}
              for phase, row in rows.items()}
    return {'runs': rows, 'added': sorted(after - before), 'removed': sorted(before - after),
            'container_added': sorted(parent['migrated'] - parent['baseline']),
            'container_removed': sorted(parent['baseline'] - parent['migrated']), 'release': 'HOLD'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', type=Path, required=True, help='기준판·이행판을 함께 빌드한 포털 실행 폴더')
    parser.add_argument('--output', type=Path, required=True, help='새 대조 JSON 파일')
    args = parser.parse_args(argv)
    try:
        report = compare(args.run.resolve(strict=True))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('xb') as stream:
            stream.write(provenance.encode(report))
    except (ValueError, KeyError, OSError, ET.ParseError, BadZipFile, zlib.error) as exc:
        parser.error(str(exc))
    for row in report['runs'].values():
        print(f"Boot {row['boot']} · Tomcat {row['tomcat']} · Servlet {row['servlet']} · "
              f"클래스 {sum(row['scanned'].values())}개 · Jakarta {len(row['jakarta'])}종 · "
              f"구 API {len(row['legacy'])}종 · 문제 {len(row['issues'])}건 · HOLD")
    return int(any(row['issues'] for row in report['runs'].values()))


if __name__ == '__main__':
    raise SystemExit(main())
