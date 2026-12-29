"""5.1.0 개발 예제의 원본 소스·Surefire 시험 클래스 경로와 배포 WAR를 오프라인 대조한다."""

import argparse
import csv
import hashlib
import os
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import checksums, phase2, web_sample

WAR = 'egovframe-web-sample-5.1.0.war'
POM = 'META-INF/maven/egovframework/egovframe-web-sample/pom.xml'
CONTROLLER = 'WEB-INF/classes/egovframework/example/sample/web/EgovSampleController.class'
RUNTIME = {'egovframe-rte-ptl-mvc-5.1.0.jar', 'spring-webmvc-6.2.19-egov.2.jar',
           'hibernate-validator-7.0.5.Final.jar', 'jakarta.servlet.jsp.jstl-2.0.0.jar'}
# Servlet API와 JSTL을 구분한다. EL API만으로는 Validator의 EL 초기화가 되지 않는다.
TEST_PATH = ('jakarta.servlet-api-6.0.0.jar', 'jakarta.el-api-4.0.0.jar',
             'jakarta.el-4.0.2.jar', 'spring-test-6.2.19-egov.2.jar')
EXCLUDED = ('jakarta.servlet-api-', 'javax.servlet-api-', 'servlet-api-', 'jakarta.el-',
            'javax.el-', 'el-api-', 'expressly-', 'tomcat-embed-el-', 'spring-test-')
CONTAINER_CLASSES = {'jakarta/servlet/Servlet.class', 'jakarta/servlet/ServletConnection.class',
                     'javax/servlet/Servlet.class', 'jakarta/el/ExpressionFactory.class',
                     'javax/el/ExpressionFactory.class', 'com/sun/el/ExpressionFactoryImpl.class',
                     'org/apache/el/ExpressionFactoryImpl.class', 'org/glassfish/expressly/ExpressionFactoryImpl.class'}


def check_source(project):
    dev = web_sample.DEV
    with (web_sample.DEV_WORK / f'{dev.commit}.zip').open('rb') as stream:
        data = web_sample.verified(stream, dev)
    prefix = f'egovframe-web-sample-{dev.commit}/'
    with ZipFile(BytesIO(data)) as archive:
        expected = {entry.filename.removeprefix(prefix): entry for entry in archive.infolist() if not entry.is_dir()}
        for root, dirs, files in project.walk():
            if root == project and 'target' in dirs:
                dirs.remove('target')
            for name in files:
                path = root / name
                relative = path.relative_to(project).as_posix()
                entry = expected.pop(relative, None)
                if (not entry or path.is_symlink() or path.stat().st_size != entry.file_size
                        or path.read_bytes() != archive.read(entry)):
                    raise ValueError(f'원본 ZIP과 다른 파일: {relative}')
        if expected:
            raise ValueError(f'원본 파일 누락: {min(expected)}')


def center_inputs(repository):
    """검토한 센터 원본과 일치하는 캐시에서 WAR에 필요한 실행환경 JAR을 고른다."""
    ledger = phase2.ROOT / 'verification/web-sample/center.csv'
    jars = {}
    names = set()
    for row in phase2.rows(ledger, ('path', 'sha256', 'bytes')):
        path = Path(row['path'])
        status = checksums.compare(repository, path, row['sha256'], int(row['bytes']))
        if status != 'match' or path.name in names:
            raise ValueError(f'센터 파일 불일치 또는 중복: {path.name} ({status})')
        names.add(path.name)
        if path.suffix == '.jar':
            jars[path.name] = (repository / path, row['sha256'])
    if len(names) != 12 or len(jars) != 9:
        raise ValueError('센터 대조 목록에 POM 3개와 실행환경 JAR 9개가 필요합니다.')
    return jars


def check_classpath(project, center=None):
    common = None
    for name in web_sample.DEV_TESTS:
        report = project / 'target/surefire-reports' / f'TEST-{name}.xml'
        props = {}
        for item in ET.parse(report).findall('./properties/property'):
            key = item.get('name')
            if key in props:
                raise ValueError(f'{name}: Surefire 속성 중복: {key}')
            props[key] = item.get('value', '')
        cp = props.get('surefire.test.class.path')
        if (not cp or cp != props.get('java.class.path') or props.get('basedir') != str(project)
                or (common is not None and common != cp)):
            raise ValueError(f'{name}: Surefire 시험 경로 불일치')
        if (any(props.get(key, '').lower() == 'true' for key in ('skipTests', 'maven.test.skip'))
                or 'jakarta.servlet-api.version' in props):
            raise ValueError(f'{name}: 시험 생략 또는 Servlet 버전 강제 지정')
        common = cp

    paths = common.split(os.pathsep)
    if paths[:2] != [str(project / 'target/test-classes'), str(project / 'target/classes')]:
        raise ValueError('시험·애플리케이션 클래스 경로 불일치')
    if center is not None:
        runtime = sorted(Path(path) for path in paths[2:] if Path(path).name.startswith('egovframe-rte-'))
        if runtime != sorted(path for path, _ in center.values()):
            raise ValueError('Surefire 실행환경 JAR이 대조한 센터 캐시 경로와 다릅니다.')
    libraries = [Path(path).name for path in paths[2:]]
    selected = [jar for jar in libraries if jar.startswith(EXCLUDED)]
    if sorted(selected) != sorted(TEST_PATH) or not RUNTIME.issubset(libraries):
        raise ValueError(f'Surefire 의존성 누락·중복 또는 버전 불일치: {", ".join(selected)}')
    return selected


def check_war(project, center=None):
    if center is not None:
        forks = {path.name: sha for _, path, status, sha, _ in checksums.entries(checksums.MANIFEST)
                 if status == 'found'}
    with ZipFile(project / 'target' / WAR) as war:
        names = war.namelist()
        if names.count(POM) != 1 or war.read(POM) != (project / 'pom.xml').read_bytes():
            raise ValueError('WAR 내장 POM과 원본 불일치')
        if names.count(CONTROLLER) != 1 or not war.getinfo(CONTROLLER).file_size:
            raise ValueError('WAR에 예제 컨트롤러 누락')
        libraries = set()
        for entry in war.infolist():
            path = entry.filename
            if path.startswith('WEB-INF/classes/') and path.removeprefix('WEB-INF/classes/') in CONTAINER_CLASSES:
                raise ValueError(f'WAR에 컨테이너 클래스 포함: {path}')
            if not path.startswith('WEB-INF/lib/') or not path.lower().endswith('.jar'):
                continue
            name = path.removeprefix('WEB-INF/lib/')
            if name in libraries or name.startswith(EXCLUDED):
                raise ValueError(f'WAR에 중복 또는 시험·컨테이너 의존성 포함: {name}')
            libraries.add(name)
            # JAR 이름을 바꾸거나 클래스만 합쳐도 Servlet·EL 중복을 놓치지 않는다.
            data = war.read(entry)
            if center is not None and (name.startswith('egovframe-rte-') or '-egov.' in name):
                expected = center[name][1] if name in center else forks.get(name)
                if hashlib.sha256(data).hexdigest() != expected:
                    raise ValueError(f'WAR의 {name}이 센터 JAR 관측값과 다릅니다.')
            with ZipFile(BytesIO(data)) as jar:
                for item in jar.infolist():
                    if item.filename in CONTAINER_CLASSES:
                        raise ValueError(f'WAR의 {name}에 컨테이너 클래스 포함: {item.filename}')
        required = RUNTIME if center is None else RUNTIME.union(center)
        if missing := required - libraries:
            raise ValueError(f'WAR 실행 의존성 누락: {", ".join(sorted(missing))}')
    return len(libraries)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('project', type=Path, help='원본 clean package를 마친 dev-5.1.0 디렉터리')
    parser.add_argument('--repository', type=Path, help='센터 배포 파일 검증용 독립 Maven 저장소 (소스 빌드에는 생략)')
    args = parser.parse_args()
    try:
        project = args.project.resolve()
        check_source(project)
        count = web_sample.check_tests(project, web_sample.DEV)
        center = center_inputs(args.repository.resolve()) if args.repository else None
        selected = check_classpath(project, center)
        libraries = check_war(project, center)
    except (OSError, ValueError, csv.Error, ET.ParseError, BadZipFile) as exc:
        parser.exit(1, f'웹 예제 호환성 확인 실패: {exc}\n')
    print(f'{web_sample.DEV.commit[:12]} 원본 · JDK {web_sample.DEV.jdk} · 시험 {count}건 통과(생략 0)')
    print(f'Surefire {len(web_sample.DEV_TESTS)}개 클래스 공통: {", ".join(selected)}')
    print(f'{WAR} · WEB-INF/lib {libraries}개: Servlet API·EL API/구현체·Spring Test 미포함')
    if center is not None:
        print(f'센터 대조: POM 3개, 시험·WAR 실행환경 JAR {len(center)}개 및 WAR의 -egov.N JAR 해시 일치')


if __name__ == '__main__':
    main()
