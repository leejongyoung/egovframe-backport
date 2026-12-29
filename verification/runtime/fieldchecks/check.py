"""센터·조립본·단독 컴파일의 FieldChecks 선언과 참조 심벌을 대조하고 원본 MVC를 컴파일한다."""

import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple
from urllib.request import Request, build_opener
from zipfile import BadZipFile, ZipFile

from tools import cache, checksums, jdks, validation_inputs as inputs
from tools.phase2 import ROOT
from tools.recovery43 import CONSUMER_CLASS, check_assembly
from tools.reproducibility import manifest
from tools.sync import NoRedirect
from tools.validation_inputs import BINARY, CONSUMER, CONSUMER_SHA256, FIELD, SOURCES

CENTRAL = 'https://repo.maven.apache.org/maven2/'
WORK = ROOT / 'build/phase10/03'
COMMONS = Path(FIELD).parent
SOURCES_09 = ('FieldChecks', 'MessageUtils', 'validwhen/ValidWhenLexer',
              'validwhen/ValidWhenParser', 'validwhen/ValidWhenParserTokenTypes')
CLASSES = tuple((COMMONS / name).as_posix() for name in SOURCES_09)
INHERITED = {
    'protected static java.lang.String extractValue(java.lang.Object, org.apache.commons.validator.Field);',
    'public static void rejectValue(org.springframework.validation.Errors, org.apache.commons.validator.Field, '
    'org.apache.commons.validator.ValidatorAction);',
}
REFERENCE = re.compile(r'\s*#\d+ = (Class|Methodref|InterfaceMethodref|Fieldref)\s+[^/]+// (.+)')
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
            if 'class-path' in manifest(jar) or (pin.relative != BINARY and any(
                    n.startswith('org/springmodules/validation/') for n in jar.namelist())):
                raise ValueError(f'추가 클래스 경로 또는 기존 validation 입력: {path.name}')
    return path


def compile_java(bin_dir, work, out, sources, jars, missing=None, *, legacy=False):
    out.mkdir()
    # 조립본의 이 다섯 클래스와 같은 타깃으로 컴파일해야 JDK 내부 참조까지 비교할 수 있다.
    level = ['-source', '1.3', '-target', '1.3'] if legacy else []
    command = [bin_dir / 'javac', *level, '-encoding', 'UTF-8', '-proc:none', '-XDrawDiagnostics',
               '-sourcepath', work / 'empty', '-extdirs', work / 'empty', '-endorseddirs', work / 'empty',
               '-classpath', os.pathsep.join(map(str, jars)), '-d', out, *sources]
    result = subprocess.run(command, cwd=work, env={'JAVA_HOME': str(bin_dir.parent)},
                            stderr=subprocess.STDOUT, stdout=subprocess.PIPE, text=True)
    if missing == FIELD:
        require_missing_parent(result.returncode, result.stdout)
        print('validation 클래스 없이 MVC 컴파일 실패 확인:', FIELD)
    elif missing:
        if result.returncode != 1 or not any('compiler.err.' in line and missing in line
                                             for line in result.stdout.splitlines()):
            raise ValueError(f'제거 대조 실패: {missing}\n{result.stdout}')
        print('제거 시 컴파일 실패 확인:', missing)
    elif result.returncode:
        raise ValueError(result.stdout)


def require_missing_parent(status, output):
    errors = [line for line in output.splitlines() if 'compiler.err.' in line]
    required = {
        'RteFieldChecks.java:21:44: compiler.err.doesnt.exist: org.springmodules.validation.commons',
        'RteFieldChecks.java:43:37: compiler.err.cant.resolve: kindname.class, FieldChecks, ,',
    }
    other = {line.rstrip() for line in errors if not re.match(
        r'RteFieldChecks\.java:\d+:\d+: compiler\.err\.cant\.resolve\.location: kindname\.variable, FieldChecks,', line)}
    if status != 1 or other != required:
        raise ValueError(f'MVC 상위 클래스 누락 대조 실패:\n{output}')


def require_same(label, expected, actual):
    if expected != actual:
        raise ValueError(f'{label} 불일치: 누락 {sorted(expected - actual)}, 추가 {sorted(actual - expected)}')


class Contract(NamedTuple):
    headers: set[tuple[str, str]]
    api: set[tuple[str, str, str]]
    symbols: set[tuple[str, str, str]]


def contract(text, classes):
    # javap의 순번·파일 경로·줄 번호 대신 각 선언과 참조에 소유 클래스를 붙인다.
    headers, api, refs = set(), set(), set()
    owner = None
    lines = iter(text.splitlines())
    for line in lines:
        if line.startswith('Classfile '):
            owner = None
        elif line.startswith('public '):
            match = re.search(r'\b(?:class|interface) (\S+)', line)
            if not match:
                raise ValueError(f'클래스 선언 판독 실패: {line}')
            owner = match[1].replace('.', '/')
            headers.add((owner, line))
        elif owner and line.startswith(('  public ', '  protected ')):
            descriptor = next(lines, '').strip()
            if not descriptor.startswith('descriptor: '):
                raise ValueError(f'JVM 서술자 누락: {line}')
            api.add((owner, line.strip(), descriptor))
        elif owner and (match := REFERENCE.fullmatch(line)):
            refs.add((owner, *match.groups()))
    require_same('클래스 선언', set(classes), {owner for owner, _ in headers})
    require_same('클래스 참조', set(classes), {owner for owner, kind, ref in refs if kind == 'Class' and owner == ref})
    return Contract(headers, api, refs)


def inspect(bin_dir, path, classes):
    text = subprocess.check_output(
        [bin_dir / 'javap', '-J-Duser.language=en', '-protected', '-constants', '-s', '-verbose',
         '-classpath', path, *(name.replace('/', '.') for name in classes)],
        env={'JAVA_HOME': str(bin_dir.parent)}, text=True)
    return contract(text, classes)


def compare(label, center, candidate):
    require_same(f'{label} 형식', center.headers, candidate.headers)
    require_same(f'{label} 공개·보호 선언', center.api, candidate.api)
    require_same(f'{label} 참조 심벌', center.symbols, candidate.symbols)


def compare_mvc(bin_dir, work, mvc, cp, center, rebuilt, classes):
    def compile_mvc(label, path):
        output = work / ('mvc-' + label)
        compile_java(bin_dir, work, output, mvc, [path, *cp])
        return inspect(bin_dir, output, [CONSUMER_CLASS.removesuffix('.class')])

    compile_java(bin_dir, work, work / 'without-validation', mvc, cp, FIELD)
    parent = inspect(bin_dir, center, CLASSES)
    declarations = {decl for owner, decl, _ in parent.api if owner == FIELD}
    if missing := INHERITED - declarations:
        raise ValueError(f'상위 클래스 선언 누락: {sorted(missing)}')
    for signature in sorted(INHERITED):
        print(signature)
    baseline = compile_mvc('center', center)
    symbols = {ref for _, kind, ref in baseline.symbols if kind == 'Methodref' and ref.startswith(FIELD + '.')}
    require_same('MVC → FieldChecks', {
        FIELD + '."<init>":()V',
        FIELD + '.extractValue:(Ljava/lang/Object;Lorg/apache/commons/validator/Field;)Ljava/lang/String;',
        FIELD + '.rejectValue:(Lorg/springframework/validation/Errors;Lorg/apache/commons/validator/Field;'
        'Lorg/apache/commons/validator/ValidatorAction;)V',
    }, symbols)
    print('center: MVC 원본 컴파일 및 상위 클래스 참조 확인')
    for label, path in (('rebuilt', rebuilt), ('standalone', classes)):
        compare(label, parent, inspect(bin_dir, path, CLASSES))
        compare('MVC ' + label, baseline, compile_mvc(label, path))
        print(f'{label}: validation {len(CLASSES)}개 클래스 대조, MVC 원본 컴파일 및 참조 확인')
    print(f'FieldChecks 공개·보호 선언 {len(declarations)}개, '
          f'참조 심벌 {sum(owner == FIELD for owner, _, _ in parent.symbols)}개 일치')


def check(bin_dir, runtime, repository, fetch, assembly):
    compiler = jdks.version(bin_dir / 'javac', jdks.JAVAC)
    if jdks.major(compiler) != 8:
        raise ValueError('JAVA_HOME에 JDK 8을 지정하세요.')
    print('javac', compiler)
    pins = inputs.pins(ROOT)
    artifacts = {p.relative: prepare(repository, p, fetch) for p in cache.runtime_pins(ROOT)
                 if p.relative in (SOURCES, BINARY)}
    center = artifacts[BINARY]
    rebuilt = assembly / BINARY.name
    files = inputs.module_files(runtime / inputs.MODULE)
    git = {name.removeprefix('src/main/resources/'): data for name, data in files.items()
           if name.startswith('src/main/resources/')}
    receipt = json.loads((assembly / 'receipt.json').read_bytes())
    check_assembly(rebuilt.read_bytes(), receipt, git, inputs.unpack(center.read_bytes())[0], pins)
    deps = dependencies()
    jars = {pin: prepare(repository, pin, fetch) for pin in (*deps, MVC_LOG)}
    cp = [jars[p] for p in deps]
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as tmp:
        work = Path(tmp)
        (work / 'empty').mkdir()
        classes = work / 'validation'
        with ZipFile(artifacts[SOURCES]) as jar:
            sources = [Path(jar.extract(name + '.java', work)) for name in CLASSES]
        compile_java(bin_dir, work, classes, sources, cp, legacy=True)
        expected = {p.relative_to(work).with_suffix('.class') for p in sources}
        if {p.relative_to(classes) for p in classes.rglob('*.class')} != expected:
            raise ValueError('validation 클래스 집합 불일치')
        for src in sources[1:]:
            compile_java(bin_dir, work, work / src.stem, [s for s in sources if s != src], cp, src.stem, legacy=True)
        for pin in deps:
            name = pin.gav[1]
            compile_java(bin_dir, work, work / name, sources, [j for j in cp if j != jars[pin]],
                         'compiler.err.doesnt.exist: ' + PACKAGES[name], legacy=True)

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
        compare_mvc(bin_dir, work, mvc, [*cp, jars[MVC_LOG]], center, rebuilt, classes)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--runtime', required=True, type=Path, help='4.3.2 Git 소스 루트')
    parser.add_argument('--assembly', type=Path, default=ROOT / 'build/phase9/03',
                        help='validation 조립 JAR과 receipt.json이 있는 디렉터리')
    parser.add_argument('--fetch', action='store_true', help='전용 캐시에 없는 입력만 HTTPS로 준비')
    args = parser.parse_args()
    if not os.environ.get('JAVA_HOME'):
        parser.error('JAVA_HOME에 JDK 8을 지정하세요.')
    try:
        check(Path(os.environ['JAVA_HOME']).resolve() / 'bin', args.runtime,
              WORK / 'repo', args.fetch, args.assembly.resolve())
    except (OSError, BadZipFile, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
