"""웹 예제 v4.3.0의 원본을 유지하고 실행환경 4.3.2로 별도 빌드한 시험·WAR를 대조한다."""

import argparse
import csv
import hashlib
import os
import shutil
import tempfile
from http.client import HTTPException
from io import BytesIO
from pathlib import Path
from urllib.request import build_opener
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import cache, checksums, web_sample
from .sync import NoRedirect

WORK = web_sample.ROOT / 'build/phase6/15'
SAMPLE = web_sample.SAMPLES[0]
DERIVED = 'pom-4.3.2.xml'
WAR = 'web-example-1.0.0.war'
POM = 'META-INF/maven/egovframework/web-example/pom.xml'
CONTROLLER = 'egovframework/example/sample/web/EgovSampleController.class'
WEB_FILES = ('WEB-INF/web.xml', 'WEB-INF/jsp/egovframework/example/sample/egovSampleList.jsp',
             'WEB-INF/jsp/egovframework/example/sample/egovSampleRegister.jsp')
SPRING = '5.3.39-egov.2'
MODULES = ('aop', 'beans', 'context', 'context-support', 'core', 'expression', 'jcl', 'jdbc',
           'orm', 'test', 'tx', 'web', 'webmvc')
# 센터의 org.egovframe.rte 그룹 바이너리 관측값 (출처: verification/web-sample/line43.md).
RUNTIME = {
    'org.egovframe.rte.ptl.mvc': '400383d531467c826bf5a411a273fae92d0180e276f5734056952f8d6610882b',
    'org.egovframe.rte.psl.dataaccess': 'c33e0482ad9817b4cca38e597a98301e4eafcf34ef82d2bb81798fa8e41ee70c',
    'org.egovframe.rte.fdl.idgnr': '357f388577976991c033f489f30ea7fdac7d897d6ac17718bb189e5a2846dc81',
    'org.egovframe.rte.fdl.property': '31b0c221c55d2f1852c8c25153e81cd1a26d60bb6f764ec3dc257b8ccc9fdaa8',
    'org.egovframe.rte.fdl.cmmn': 'd62cb549fde8f74d6755c30fd44aeb12887efb17b7f77a41214d414e5389da07',
    'org.egovframe.rte.fdl.logging': '40b83fe9284476aa38456c8f625b88409f3b5afb201997578da0d401415cdfa1',
    'spring-modules-validation': '0a777ae009f79810998f9ea98e1cef662c6e3625fc595874a5e6a532c6acac9e',
}
TRACKED = ('org.egovframe.rte.', 'spring-', 'javax.servlet-api-', 'jakarta.servlet-api-')
SERVLET = checksums.jar_path('javax.servlet', 'javax.servlet-api', '4.0.1')


def derive(pom):
    for key, old, new in (('org.egovframe.rte.version', '4.3.0', '4.3.2'),
                          ('spring.maven.artifact.version', '5.3.37', SPRING)):
        original = f'<{key}>{old}</{key}>'.encode()
        if pom.count(original) != 1:
            raise ValueError(f'{SAMPLE.tag}: 원본 POM 속성 불일치: {key}')
        pom = pom.replace(original, f'<{key}>{new}</{key}>'.encode())
    return pom


def source(fetch=False):
    # 기존 고정 ZIP만 재사용한다. 없으면 이 작업의 전용 디렉터리에만 받는다.
    work = web_sample.WORK if (web_sample.WORK / f'{SAMPLE.commit}.zip').exists() else WORK
    with cache.directory(work, fetch) as directory:
        data = web_sample.source(directory, SAMPLE, build_opener(NoRedirect) if fetch else None, work)
    return ZipFile(BytesIO(data))


def prepare(fetch):
    with cache.directory(WORK, True), source(fetch) as archive:
        run = Path(tempfile.mkdtemp(prefix='run-', dir=WORK))
        project = run / SAMPLE.tag
        complete = False
        try:
            web_sample.extract(archive, SAMPLE, project)
            with (project / DERIVED).open('xb') as output:
                output.write(derive((project / 'pom.xml').read_bytes()))
            (run / 'maven').mkdir()
            (run / 'settings.xml').write_text('<settings/>\n', encoding='utf-8')
            complete = True
            return run
        finally:
            if not complete:
                shutil.rmtree(run)


def check_source(project, archive):
    prefix = f'egovframe-web-sample-{SAMPLE.commit}/'
    expected = {item.filename.removeprefix(prefix): item for item in archive.infolist() if not item.is_dir()}
    derived = derive(archive.read(expected['pom.xml']))
    if (project / DERIVED).is_symlink() or (project / DERIVED).read_bytes() != derived:
        raise ValueError('파생 POM은 원본에서 두 속성만 바꿔야 합니다.')
    for root, dirs, files in project.walk():
        if root == project:
            if 'target' in dirs:
                dirs.remove('target')
            files.remove(DERIVED)
        for name in files:
            path = root / name
            relative = path.relative_to(project).as_posix()
            item = expected.pop(relative, None)
            if (not item or path.is_symlink() or path.stat().st_size != item.file_size
                    or path.read_bytes() != archive.read(item)):
                raise ValueError(f'원본 ZIP과 다른 파일: {relative}')
    if expected:
        raise ValueError(f'원본 파일 누락: {min(expected)}')
    return derived


def pins():
    result = {}
    for name, digest in RUNTIME.items():
        version = '0.9' if name == 'spring-modules-validation' else '4.3.2'
        result[checksums.jar_path('org.egovframe.rte', name, version)] = digest
    spring = {path: sha for _, path, status, sha, _ in checksums.entries(checksums.MANIFEST) if status == 'found'}
    for module in MODULES:
        path = checksums.jar_path('org.springframework', 'spring-' + module, SPRING)
        if path not in spring:
            raise ValueError(f'센터 관측값 누락: {path.name}')
        result[path] = spring[path]
    return result


def check_classpath(project, repository, expected):
    common = None
    for name in web_sample.TESTS:
        report = project / 'target/surefire-reports' / f'TEST-{name}.xml'
        props = {}
        for item in ET.parse(report).findall('./properties/property'):
            key = item.get('name')
            if key in props:
                raise ValueError(f'{name}: Surefire 속성 중복: {key}')
            props[key] = item.get('value')
        cp = props.get('surefire.test.class.path')
        if (not cp or cp != props.get('java.class.path') or (common is not None and cp != common)
                or props.get('basedir') != str(project) or props.get('maven.repo.local') != str(repository)
                or props.get('reuseForks') != 'false'):
            raise ValueError(f'{name}: 시험 경로 또는 JVM 분리 설정 불일치')
        common = cp
    paths = [Path(p) for p in common.split(os.pathsep)]
    if paths[:2] != [project / 'target/test-classes', project / 'target/classes']:
        raise ValueError('시험·애플리케이션 클래스 경로 불일치')
    selected = sorted(p for p in paths[2:] if p.name.startswith(TRACKED))
    if selected != sorted(repository / p for p in (*expected, SERVLET)):
        raise ValueError('시험 실행환경·Spring·Servlet 좌표 누락, 중복 또는 버전 불일치')
    for path, digest in expected.items():
        with (repository / path).open('rb') as jar:
            if hashlib.file_digest(jar, 'sha256').hexdigest() != digest:
                raise ValueError(f'시험 캐시와 센터 JAR 불일치: {path.name}')
    return {p.name: p for p in paths[2:]}


def check_war(project, derived, expected, classpath):
    required = {p.name: digest for p, digest in expected.items() if not p.name.startswith('spring-test-')}
    with ZipFile(project / 'target' / WAR) as war:
        names = war.namelist()
        if len(names) != len(set(names)) or POM not in names or war.read(POM) != derived:
            raise ValueError('WAR 중복 항목 또는 내장 파생 POM 불일치')
        for path in WEB_FILES:
            if path not in names or war.read(path) != (project / 'src/main/webapp' / path).read_bytes():
                raise ValueError(f'WAR의 웹 예제 원본 누락 또는 불일치: {path}')
        controller = project / 'target/classes' / CONTROLLER
        entry = 'WEB-INF/classes/' + CONTROLLER
        if entry not in names or not controller.stat().st_size or war.read(entry) != controller.read_bytes():
            raise ValueError('WAR의 예제 컨트롤러 누락 또는 빌드 결과 불일치')
        libraries = 0
        servlet = []
        for item in war.infolist():
            path = item.filename
            if not path.startswith('WEB-INF/lib/') or not path.endswith('.jar'):
                continue
            name = path.removeprefix('WEB-INF/lib/')
            if name not in classpath or (name.startswith(TRACKED) and name not in required):
                raise ValueError(f'WAR의 시험 전용·provided 또는 예상 밖 의존성: {name}')
            data = war.read(item)
            digest = required.pop(name, None)
            if digest is None:
                with classpath[name].open('rb') as jar:
                    digest = hashlib.file_digest(jar, 'sha256').hexdigest()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f'WAR JAR 불일치: {name}')
            with ZipFile(BytesIO(data)) as jar:
                if 'javax/servlet/Servlet.class' in jar.namelist():
                    servlet.append(name)
            libraries += 1
        if required:
            raise ValueError(f'WAR 실행 의존성 누락: {", ".join(sorted(required))}')
    return libraries, sorted(servlet)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--fetch', action='store_true', help='고정 ZIP 누락 시 공식 HTTPS 주소에서 받기')
    mode.add_argument('--check', type=Path, metavar='RUN', help='파생 POM으로 clean package를 마친 작업 공간')
    parser.add_argument('--repository', type=Path, help='검사할 별도 Maven 캐시 (기본값: RUN/maven)')
    args = parser.parse_args()
    try:
        if args.check is None:
            if args.repository:
                parser.error('--repository는 --check와 함께 사용하세요.')
            print(prepare(args.fetch))
            return
        project = args.check.resolve() / SAMPLE.tag
        repository = (args.repository or args.check / 'maven').resolve()
        with source() as archive:
            derived = check_source(project, archive)
        count = web_sample.check_tests(project, SAMPLE)
        expected = pins()
        classpath = check_classpath(project, repository, expected)
        libraries, servlet = check_war(project, derived, expected, classpath)
    except (OSError, HTTPException, ValueError, csv.Error, BadZipFile, ET.ParseError) as exc:
        parser.exit(1, f'웹 예제 4.3.2 조합 확인 실패: {exc}\n')
    print(f'{SAMPLE.tag} 원본 + {DERIVED} · JDK 8 · 원본 시험 {count}건 통과(생략 0)')
    print(f'센터 JAR 일치: 실행환경 4.3.2 6개, validation 0.9, Spring {SPRING} 시험 포함 {len(MODULES)}개')
    print(f'{WAR} · WEB-INF/lib {libraries}개 · javax.servlet.Servlet 포함: {", ".join(servlet) or "없음"}')


if __name__ == '__main__':
    main()
