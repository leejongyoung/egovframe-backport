"""센터 0.9의 Java와 v4.3.2-Final의 리소스를 별도로 조립한다. Git 원본 빌드가 아니다.

저장소 루트에서 Python 3.12로 실행한다. 최초 의존성 수집에만 --fetch를 쓴다.
JAVA_HOME=$(python3 -m tools.jdks --home 8) python3 -m verification.runtime.validation.build \
    --source build/phase8/04/source43 --repository build/phase7/center --work build/phase9/03 --fetch

release-0_9의 Ant 소스 구분과 Ivy 버전을 참고한 javac 실험이다. 원래의 컴파일러,
부트 클래스 경로, 센터 조립 절차를 입증하지 않는다. 구버전 의존성은 컴파일 전용이다.
"""

import argparse
import json
import os
import subprocess
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, build_opener
from zipfile import BadZipFile, ZipFile, ZipInfo

from tools import cache, jdks, validation_inputs as inputs
from tools.phase2 import ROOT
from tools.sync import NoRedirect

CENTRAL = 'https://repo.maven.apache.org/maven2/'
# https://github.com/astubbs/spring-modules/tree/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation
# ivy.xml에서 직접 참조하는 API만 선택한다. 단일 spring에 MVC·AOP Alliance가,
# servlet-api에 JSP가 들어 있다. 전이 의존성, 실행·시험용 JAR은 추가하지 않는다.
DEPENDENCIES = (
    ('antlr:antlr:2.7.6', 443432, 'df74f330d36526ff9e717731fd855152fcff51618f0b5785d0049022f89d568b'),
    ('commons-collections:commons-collections:3.1', 559366, 'c1547d185ba6880bcc2da261c5f7533512b6ffdbbc1898db5b793c0cb830fcf0'),
    ('commons-lang:commons-lang:2.2', 243016, 'be6e67bdc8066a03891b7c7f1737fa90ae29708f5a6bafedda2a41336bb4d528'),
    ('commons-logging:commons-logging:1.1', 52915, '9e8d01f172301b966f1f404aa6fc0bdbec478ae9197256ad95bfcad1ef927601'),
    ('commons-validator:commons-validator:1.3.0', 119555, '2b23afd79cb805af08c983673447b3015257912a0fefc0750534df1b0250c4f3'),
    ('javax.persistence:persistence-api:1.0', 52150, '893c691a04a8722c165e3d5dfc94dfd6c1b07b283ab54c6b0d23a3bd3e75a121'),
    ('javax.servlet:servlet-api:2.3', 77977, '8478b902d0815ed066db860fb14cc5d404548d4b6348ab930b46270fcddeba68'),
    ('joda-time:joda-time:1.2.1', 529888, '29e45b51963245ad9bb1ec9cb492b42bd599ac750c2850300c248e682b261cb6'),
    ('ognl:ognl:2.6.7', 166319, '017dd4212c9141b2e8a56c6561230a5bb417d24176ed2771b4a3c1504f7a8da0'),
    ('org.acegisecurity:acegi-security:1.0.1', 444463, 'f56dc7c72ef30700c738d916d68c2f00ad7d1f1489bc6389d3e2b033caf64848'),
    ('org.hibernate:hibernate-annotations:3.2.0.ga', 363721, '01111b051e6b68e826724524c6ab3d1cd48ad721c0956cae170c220e51feb189'),
    ('org.springframework:spring:2.0.3', 2665959, '05f01f0d198b50cb9d38a971d565f0c3065c86b002d5bf14176fbf6d12a9bb09'),
)
CONF = 'org/springmodules/validation/bean/conf/'
HANDLER = CONF + 'namespace/ValidatorNamespaceHandler.java'
PARSER = CONF + 'namespace/AnnotationBasedValidatorBeanDefinitionParser.java'


def dependencies(repository, fetch):
    opener = build_opener(NoRedirect()) if fetch else None
    for gav, size, sha in DEPENDENCIES:
        pin = cache.Pin(tuple(gav.split(':')), '.jar', sha, size)
        path = repository / pin.relative
        try:
            cache.check(repository, pin, None)
        except FileNotFoundError:
            if not opener:
                raise ValueError(f'{gav} 캐시 누락: 최초 수집에는 --fetch가 필요합니다.') from None
            url = CENTRAL + pin.relative.as_posix()
            request = Request(url, headers={'User-Agent': 'egovframe-backport/1.0 (release evidence cache)'})
            with cache.directory(path.parent, True) as fd, cache.open_remote(opener, request) as response:
                if response.status != 200 or response.geturl() != url:
                    raise ValueError(f'{gav} Maven Central 응답 오류: HTTP {response.status}')
                length = response.headers.get('Content-Length')
                cache.store(fd, path.name, pin, response, int(length) if length else None)
        yield path


def compile_sources(temp, javac, jars, sources, *, debug=('-g',)):
    # project.properties와 build.xml의 compile.tiger.source: 마지막 핸들러만 다시 1.3.
    java = {name for name in sources if name.endswith('.java')}
    tiger = {name for name in java if name.startswith(CONF + 'loader/annotation/') or name == PARSER}
    batches = [('1.3', java - tiger - {HANDLER}), ('1.5', tiger), ('1.3', {HANDLER})]
    if HANDLER not in java or [len(files) for _, files in batches] != [246, 67, 1]:
        raise ValueError('센터 Java 314개와 release-0_9 소스 구분 불일치')
    for name in java:
        path = temp / 'src' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(sources[name])
    (temp / 'classes').mkdir()
    (temp / 'empty').mkdir()
    classpath = os.pathsep.join(['classes', *map(str, jars)])
    for level, files in batches:
        subprocess.run([javac, *debug, '-proc:none', '-encoding', 'UTF-8', '-source', level, '-target', level,
                        '-sourcepath', 'empty', '-extdirs', 'empty', '-endorseddirs', 'empty',
                        '-classpath', classpath, '-d', 'classes', *('src/' + name for name in sorted(files))],
                       cwd=temp, env={'JAVA_HOME': str(javac.parent.parent)}, check=True)
    return [{'source_target': level, 'java': len(files)} for level, files in batches]


def class_paths(files):
    return {name for name in files if name.endswith('.class')}


def compare(files, center, resources):
    expected = class_paths(center)
    actual = class_paths(files)
    if expected != actual:
        raise ValueError(f'센터와 클래스 경로 불일치: 누락 {sorted(expected - actual)}, 추가 {sorted(actual - expected)}')
    if files.keys() - actual != resources.keys() or any(files[name] != data for name, data in resources.items()):
        raise ValueError('Git 리소스 경로 또는 바이트 불일치')
    result = inputs.inventory(files, entries=False)
    for name in actual:
        if files[name][6:8] != center[name][6:8]:
            raise ValueError(f'{name}: 센터와 클래스 major 불일치')
    result['identical_classes'] = sum(files[name] == center[name] for name in actual)
    result['field_checks_identical'] = files[inputs.FIELD + '.class'] == center[inputs.FIELD + '.class']
    return result


def build(source, repository, work, fetch):
    work = work.resolve()
    if ROOT / 'build' not in work.parents or os.pathsep in str(work):
        raise ValueError('작업 경로는 저장소 build/ 아래 전용 디렉터리여야 합니다.')
    for directory in (source.resolve(), repository.resolve()):
        if work.is_relative_to(directory) or directory.is_relative_to(work):
            raise ValueError('작업 경로와 읽기 전용 입력 경로가 겹칩니다.')
    work.mkdir(parents=True, exist_ok=True)
    receipt = work / 'receipt.json'
    receipt.unlink(missing_ok=True)
    if not os.environ.get('JAVA_HOME'):
        raise ValueError('JAVA_HOME에 JDK 8을 지정하세요.')
    javac = Path(os.environ['JAVA_HOME']).resolve() / 'bin/javac'
    version = jdks.version(javac, jdks.JAVAC)
    if jdks.major(version) != 8:
        raise ValueError('JAVA_HOME에 JDK 8이 필요합니다.')
    pins = inputs.pins(ROOT)
    sources, _ = inputs.unpack(inputs.checked(repository / inputs.SOURCES, pins[inputs.SOURCES]))
    module = inputs.module_files(source / inputs.MODULE)
    resources = {path.removeprefix('src/main/resources/'): data for path, data in module.items()
                 if path.startswith('src/main/resources/')}
    jars = list(dependencies(work / 'deps', fetch))
    with TemporaryDirectory(dir=work) as folder:
        temp = Path(folder)
        batches = compile_sources(temp, javac, jars, sources)
        jar = temp / inputs.BINARY.name
        classes = temp / 'classes'
        # ZipInfo 기본 시각(1980-01-01)과 무압축을 사용한다. 센터 메타데이터는 복제하지 않는다.
        with ZipFile(jar, 'x') as archive:
            for path in sorted(classes.rglob('*.class')):
                archive.writestr(ZipInfo(path.relative_to(classes).as_posix()), path.read_bytes())
            for name, data in sorted(resources.items()):
                archive.writestr(ZipInfo(name), data)
        # 센터 기본 JAR은 컴파일·조립이 끝난 뒤 대조에만 사용한다.
        center, _ = inputs.unpack(inputs.checked(repository / inputs.BINARY, pins[inputs.BINARY]))
        data = jar.read_bytes()
        files, _ = inputs.unpack(data)
        result = compare(files, center, resources)
        result.update(inputs.fingerprint(data), kind='javac', javac=version, batches=batches,
                      source_java=sum(batch['java'] for batch in batches),
                      source_sha256=pins[inputs.SOURCES]['sha256'], module_sha256=inputs.MODULE_SHA256,
                      center_sha256=pins[inputs.BINARY]['sha256'],
                      dependencies={gav: sha for gav, _, sha in DEPENDENCIES})
        pending = temp / receipt.name
        pending.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n', encoding='utf-8')
        jar.replace(work / jar.name)
        pending.replace(receipt)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source', type=Path, required=True, help='v4.3.2-Final 원본 루트')
    parser.add_argument('--repository', type=Path, required=True, help='센터 0.9 기본·소스 JAR 저장소')
    parser.add_argument('--work', type=Path, required=True, help='의존성 캐시와 조립 JAR·receipt.json 전용 경로')
    parser.add_argument('--fetch', action='store_true', help='Maven Central에서 누락된 컴파일 의존성만 수집')
    args = parser.parse_args()
    try:
        result = build(args.source, args.repository, args.work, args.fetch)
    except (OSError, HTTPException, BadZipFile, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'validation 0.9 조립 실패: {exc}\n')
    print(f"Java {result['source_java']}개 컴파일, 센터 클래스 경로·major {result['classes']}개 일치, "
          f"바이트 {result['identical_classes']}개 일치, "
          f"Git 리소스 {result['resources']}개 일치, 조립 JAR SHA-256 {result['sha256']}")


if __name__ == '__main__':
    main()
