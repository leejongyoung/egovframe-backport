"""고정한 소스와 JDK 8만으로 FieldChecks와 4.3.2 MVC의 직접 소비 지점을 컴파일한다."""

import argparse
import hashlib
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, build_opener
from zipfile import ZipFile

from tools import cache, checksums, jdks
from tools.phase2 import ROOT
from tools.reproducibility import manifest
from tools.sync import NoRedirect
from tools.validation_inputs import CONSUMER, CONSUMER_SHA256, FIELD, SOURCES

CENTRAL = 'https://repo.maven.apache.org/maven2/'
WORK = ROOT / 'build/phase9/02'
COMMONS = Path(FIELD).parent
SOURCES_09 = ('FieldChecks', 'MessageUtils', 'validwhen/ValidWhenLexer',
              'validwhen/ValidWhenParser', 'validwhen/ValidWhenParserTokenTypes')
MVC = {CONSUMER: CONSUMER_SHA256, CONSUMER.with_name('RteGenericValidator.java'):
       '4c3cdffe5d7bd95d58f503e09d4c7625b12145fc2c017e620ebf9c7a4329db6c'}
ANTLR = cache.Pin(('antlr', 'antlr', '2.7.7'), '.jar',
                  '88fbda4b912596b9f56e8e12e580cc954bacfb51776ecfddd3e18fc1cf56dc4c')
VALIDATOR = cache.Pin(('commons-validator', 'commons-validator', '1.9.0'), '.jar',
                      'c3c14748e2d78db58df88808740711bd643b32c45ffa7b8a739f00fb467cd7d7')
MVC_LOG = cache.Pin(('org.slf4j', 'slf4j-api', '2.0.17'), '.jar',
                    '7b751d952061954d5abfed7181c1f645d336091b679891591d63329c622eb832')
PACKAGES = {'antlr': 'antlr', 'commons-validator': 'org.apache.commons.validator',
            'spring-context': 'org.springframework.validation', 'spring-jcl': 'org.apache.commons.logging',
            'slf4j-api': 'org.slf4j'}


def dependencies():
    spring = {('org.springframework', name, '5.3.39-egov.2') for name in ('spring-context', 'spring-jcl')}
    selected = [ANTLR, VALIDATOR]
    for gav, _, status, digest, size in checksums.entries(checksums.MANIFEST):
        key = tuple(gav.split(':'))
        if key in spring and status == 'found':
            selected.append(cache.Pin(key, '.jar', digest, size))
            spring.remove(key)
    if spring:
        raise ValueError(f'Spring 체크섬 누락: {sorted(spring)}')
    return tuple(selected)


def prepare(repository, pin, fetch):
    path = repository / pin.relative
    opener = build_opener(NoRedirect) if fetch else None
    if fetch and pin in (ANTLR, VALIDATOR, MVC_LOG) and not path.exists():
        url = CENTRAL + pin.relative.as_posix()
        request = Request(url, headers={'User-Agent': 'egovframe-backport/1.0 (release evidence cache)'})
        with cache.directory(path.parent, True) as fd, cache.open_remote(opener, request) as response:
            if response.status != 200 or response.geturl() != url:
                raise ValueError(f'배포 주소 응답 오류: {url}')
            cache.store(fd, path.name, pin, response, None)
    else:
        cache.check(repository, pin, None if pin in (ANTLR, VALIDATOR, MVC_LOG) else opener)
    if pin.suffix == '.jar':
        with ZipFile(path) as jar:
            if 'class-path' in manifest(jar) or any(n.startswith('org/springmodules/validation/') for n in jar.namelist()):
                raise ValueError(f'추가 클래스 경로 또는 기존 validation 입력: {path.name}')
    return path


def compile_java(bin_dir, work, out, sources, jars, missing=None):
    out.mkdir()
    command = [bin_dir / 'javac', '-encoding', 'UTF-8', '-proc:none', '-XDrawDiagnostics',
               '-sourcepath', work / 'empty', '-extdirs', work / 'empty', '-endorseddirs', work / 'empty',
               '-classpath', os.pathsep.join(map(str, jars)), '-d', out, *sources]
    result = subprocess.run(command, cwd=work, stderr=subprocess.STDOUT, stdout=subprocess.PIPE, text=True)
    if missing:
        if result.returncode != 1 or not any('compiler.err.' in line and missing in line
                                             for line in result.stdout.splitlines()):
            raise ValueError(f'제거 대조 실패: {missing}\n{result.stdout}')
        print('제거 시 컴파일 실패 확인:', missing)
    elif result.returncode:
        raise ValueError(result.stdout)


def check(bin_dir, runtime, repository, fetch):
    compiler = jdks.version(bin_dir / 'javac', jdks.JAVAC)
    if jdks.major(compiler) != 8:
        raise ValueError('JAVA_HOME에 JDK 8을 지정하세요.')
    print('javac', compiler)
    source_pin = next((p for p in cache.runtime_pins(ROOT) if p.relative == SOURCES), None)
    if source_pin is None:
        raise ValueError('센터 validation 0.9 소스 JAR 체크섬 누락')
    archive = prepare(repository, source_pin, fetch)
    deps = dependencies()
    jars = {pin: prepare(repository, pin, fetch) for pin in (*deps, MVC_LOG)}
    cp = [jars[p] for p in deps]
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as tmp:
        work = Path(tmp)
        (work / 'empty').mkdir()
        classes = work / 'validation'
        with ZipFile(archive) as jar:
            sources = [Path(jar.extract((COMMONS / (name + '.java')).as_posix(), work)) for name in SOURCES_09]
        compile_java(bin_dir, work, classes, sources, cp)
        expected = {p.relative_to(work).with_suffix('.class') for p in sources}
        if {p.relative_to(classes) for p in classes.rglob('*.class')} != expected:
            raise ValueError('validation 클래스 집합 불일치')
        for src in sources[1:]:
            compile_java(bin_dir, work, work / src.stem, [s for s in sources if s != src], cp, src.stem)
        for pin in deps:
            name = pin.gav[1]
            compile_java(bin_dir, work, work / name, sources, [j for j in cp if j != jars[pin]],
                         'compiler.err.doesnt.exist: ' + PACKAGES[name])

        mvc = []
        for relative, digest in MVC.items():
            data = (runtime / relative).read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f'{relative.name}: SHA-256 불일치')
            path = work / relative.name
            path.write_bytes(data)
            mvc.append(path)
        compile_java(bin_dir, work, work / 'without-log', mvc, [classes, *cp],
                     'compiler.err.doesnt.exist: ' + PACKAGES['slf4j-api'])
        compile_java(bin_dir, work, work / 'mvc', mvc, [classes, *cp, jars[MVC_LOG]])
        api = subprocess.check_output([bin_dir / 'javap', '-protected', '-classpath', classes,
                                       FIELD.replace('/', '.')], text=True)
        for signature in ('protected static java.lang.String extractValue(java.lang.Object, org.apache.commons.validator.Field);',
                          'public static void rejectValue(org.springframework.validation.Errors, org.apache.commons.validator.Field, org.apache.commons.validator.ValidatorAction);'):
            if signature not in map(str.strip, api.splitlines()):
                raise ValueError(f'상위 클래스 선언 불일치: {signature}')
            print(signature)
        print('validation 5개 클래스 생성, MVC 원본 2개 소스 컴파일 성공')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--runtime', required=True, type=Path, help='4.3.2 Git 소스 루트')
    parser.add_argument('--fetch', action='store_true', help='전용 캐시에 없는 입력만 HTTPS로 준비')
    args = parser.parse_args()
    if not os.environ.get('JAVA_HOME'):
        parser.error('JAVA_HOME에 JDK 8을 지정하세요.')
    try:
        check(Path(os.environ['JAVA_HOME']).resolve() / 'bin', args.runtime, WORK / 'repo', args.fetch)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
