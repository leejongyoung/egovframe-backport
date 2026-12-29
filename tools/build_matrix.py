"""보관된 Maven 로그·기본 JAR 또는 두 Beta의 게시 POM 근거를 좌표별로 비교한다."""

import argparse
import hashlib
import io
import json
import re
import subprocess
import tarfile
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import cache, jar_compare, manifest_build, maven_changes, phase2, rebuild_report


@dataclass(frozen=True)
class Build:
    tree: str
    line: str
    jdk: str
    maven: str
    plugin: str
    excluded: str = ''
    log: str = ''
    repository: str = ''


MVC = 'org.egovframe.rte.ptl.mvc'
VALIDATION = 'spring-modules-validation'
BUILDS = (
    Build('source43', '4.3.2', '1.8', '3.9.16', '3.5.0', MVC, repository='maven43'),
    Build('control43', '4.3.2', '1.8', '3.9.16', '3.5.0', VALIDATION, repository='maven-control43'),
    Build('javac17-43', '4.3.2', '17', '3.9.16', '3.5.0', VALIDATION, 'maven3916-jdk17', 'maven-control43-jdk17'),
    Build('jdk17-43', '4.3.2', '17', '3.9.12', '3.4.1', VALIDATION, repository='cache-jdk17-43'),
    Build('source51', '5.1.0-Beta-2', '17', '3.9.16', '3.5.0', repository='maven51'),
    Build('jdk17-51', '5.1.0-Beta-2', '17', '3.9.12', '3.4.1', repository='cache-jdk17-51'),
)
NO_SOURCES = {VALIDATION, 'org.egovframe.rte.psl.data.jpa', 'org.egovframe.rte.psl.data.mongodb'}
# macOS arm64 비교용 설치본과 각 실행의 캐시. 센터 빌드에 대한 추정값이 아니다.
JDK_SHA256 = {'1.8': 'eb86e562843302b04183e751e0a807d03a203ad046ef946c7b74d379c9883679',
              '17': '4c2d71b2781c04cb430e27a1e3056720ba9d2bfae49f9d47e0e2f0bb06de9de0'}
MAVEN_SHA256 = {'3.9.16': 'a7e414d6e7dcffbb653625aaa4055b10b67586e2cde42942e91e1cc5979d3f6b',
                '3.9.12': '23fc0111f5da7045282fe814d059f48cfe3a24d45d917ae9272d3e7e48f770f0'}
COMPILER_SHA256 = {'3.14.0': '00b8ade3a8291f22606b08a03cd6d6a4fc3e37f084292bdcea975bde92c403c2',
                   '3.15.0': '899b8ddc68f8ad42766979cf8c0da246e0226e772feb481257f005b3302868be',
                   '3.16.0': '3987b88993c2561ad09fe2d3a231f1ad5ac08230411dd3a5d0ee086b7637e8f3'}


def compiler_runs(build, text, targets):
    expected = {gav[1] for gav in targets}
    if build.excluded == MVC:
        expected.add(MVC)  # 컴파일은 시도했지만 기본 JAR이 없다.
    plugin, release = ('3.14.0', 8) if build.line == '4.3.2' else ('3.16.0', 17)
    pattern = (r'^\[INFO\] --- compiler:([^:\s]+):compile \(([^)]+)\) @ (\S+) ---\n'
               r'(.*?)(?=^\[INFO\] --- |\Z)')
    modules = {}
    for match in re.finditer(pattern, text, re.M | re.S):
        version, goal, name, body = match.groups()
        if (name not in expected or name in modules or goal != 'default-compile' or
                version != ('3.15.0' if name == VALIDATION else plugin)):
            raise ValueError(f'{build.tree}: Compiler 실행 모듈·버전 불일치: {name}')
        messages = re.findall(r'^\[INFO\] (Compiling .*|No sources to compile)$', body, re.M)
        if name in NO_SOURCES:
            if messages != ['No sources to compile']:
                raise ValueError(f'{build.tree}: 소스 없는 모듈 불일치: {name}')
            count = 0
        else:
            flags = rf'Compiling ([1-9]\d*) source files? with javac \[debug parameters release {release}\] to target/classes'
            compiled = re.fullmatch(flags, messages[0]) if len(messages) == 1 else None
            if not compiled or 'Toolchain in maven-compiler-plugin' in body:
                raise ValueError(f'{build.tree}: javac 실행 조건 불일치: {name}')
            count = int(compiled[1])
        modules[name] = {'plugin': version, 'sources': count, 'release': release if count else None}
    if modules.keys() != expected:
        raise ValueError(f'{build.tree}: Compiler 실행 로그 누락')
    return modules


def check_log(build, text, targets):
    status = 'FAILURE' if build.excluded == MVC else 'SUCCESS'
    if re.findall(r'^\[INFO\] BUILD (\w+)$', text, re.M) != [status]:
        raise ValueError(f'{build.tree}: 빌드 결과 불일치')
    if status == 'FAILURE' and not re.search(r'^\[INFO\] ' + re.escape(MVC) + r' .* FAILURE \[', text, re.M):
        raise ValueError('원본 MVC 실패 기록 누락')
    plugins = re.findall(r'^\[INFO\] --- jar:([\d.]+):jar \(default-jar\) @ (\S+) ---$', text, re.M)
    if Counter(plugins) != Counter((build.plugin, gav[1]) for gav in targets):
        raise ValueError(f'{build.tree}: JAR 플러그인 실행 목록 불일치')
    paths = re.findall(r'^\[INFO\] Building jar: (.+\.jar)$', text, re.M)
    binaries = Counter(Path(path.rpartition(f'/{build.tree}/')[2]) for path in paths
                       if not path.endswith(('-sources.jar', '-javadoc.jar')))
    if binaries != Counter(path.relative_to(build.tree) for path in targets.values()):
        raise ValueError(f'{build.tree}: 기본 JAR 생성 경로 불일치')
    return compiler_runs(build, text, targets)


def targets_for(base, build, digest):
    # 여기서는 모듈 선언과 target만 읽고 센터 파일은 계열별로 한 번씩 따로 검사한다.
    rows = rebuild_report.reactor(base / build.tree, digest, base / 'center', {}, False)
    targets = {}
    poms = {}
    for row in rows:
        if not row.gav:
            raise ValueError(f'{build.tree}/{row.path}: 모듈 POM 누락')
        gav = tuple(row.gav.split(':'))
        poms[gav] = row.pom_sha256
        if row.packaging != 'jar':
            continue
        if gav[1] == build.excluded:
            if row.target:
                raise ValueError(f'{build.tree}: 제외 모듈의 target 잔존: {gav[1]}')
            continue
        if not row.target:
            raise ValueError(f'{build.tree}: 기본 JAR 누락: {gav[1]}')
        targets[gav] = Path(build.tree, row.path, row.target['path'])
    log = base / f'{build.log or build.tree}.log'
    modules = check_log(build, log.read_text(encoding='utf-8'), targets)
    return targets, poms, modules


def load(base, *, compiler_logs=None):
    tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
    pins = {pin.gav: pin for pin in cache.runtime_pins(phase2.ROOT) if pin.suffix == '.jar'}
    poms = {}
    center = {}
    runs = {}
    seen = set()
    for build in BUILDS:
        targets, declared, modules = targets_for(base, build, tags[phase2.CURRENT[build.line]])
        if compiler_logs is not None:
            compiler_logs[build.tree] = modules
        if poms.setdefault(build.line, declared) != declared:
            raise ValueError(f'{build.tree}: 모듈 좌표 또는 POM 해시 불일치')
        run = runs[build.tree] = {}
        for gav, path in targets.items():
            if gav not in center:
                _, original = rebuild_report.reference(base / 'center', pins.get(gav))
                if original is None:
                    raise ValueError(f'{gav[1]}: 센터 원장 또는 캐시 누락')
                center[gav] = jar_compare.inventory(original)
                if center[gav].summary['sha256'] != pins[gav].sha256:
                    raise ValueError(f'{gav[1]}: 비교 중 센터 JAR 변경')
                stat = original.stat()
                seen.add((stat.st_dev, stat.st_ino))
            target = base / path
            stat = target.stat()
            identity = stat.st_dev, stat.st_ino
            if identity in seen:
                raise ValueError(f'{path}: 동일 파일 재사용')
            seen.add(identity)
            jar = run[gav] = jar_compare.inventory(target)
            if (jar.main.get('build-jdk-spec') != build.jdk.encode() or
                    jar.main.get('created-by') != f'Maven JAR Plugin {build.plugin}'.encode()):
                raise ValueError(f'{path}: 매니페스트와 실행 조건 불일치')
    return center, runs


def locked_files(home, paths, expected):
    files = {}
    for path in paths:
        with path.open('rb') as stream:
            files[path.relative_to(home).as_posix()] = hashlib.file_digest(stream, 'sha256').hexdigest()
    digest = hashlib.sha256()
    for name in sorted(files):
        digest.update(name.encode() + b'\0' + bytes.fromhex(files[name]))
    if digest.hexdigest() != expected:
        raise ValueError(f'{home.name}: 도구 입력 SHA-256 불일치 ({digest.hexdigest()})')
    return {'sha256': expected, 'files': files}


def runtime_lock(home, folders, expected):
    paths = (path for folder in folders for path in (home / folder).rglob('*') if path.is_file())
    return locked_files(home, paths, expected)


def compiler_lock(repository, version, lombok):
    plugin = repository / 'org/apache/maven/plugins/maven-compiler-plugin' / version
    jars = [plugin / f'maven-compiler-plugin-{version}.jar']
    with ZipFile(jars[0]) as archive:
        descriptor = ET.fromstring(archive.read('META-INF/maven/plugin.xml'))
    for dep in descriptor.findall('dependencies/dependency'):
        group, name, number = (dep.findtext(key, '') for key in ('groupId', 'artifactId', 'version'))
        if dep.findtext('type') != 'jar' or not all(re.fullmatch(r'[\w-]+(?:\.[\w-]+)*', part)
                                                    for part in (group, name, number)):
            raise ValueError(f'Compiler {version}: 의존성 좌표 오류')
        jars.append(repository / group.replace('.', '/') / name / number / f'{name}-{number}.jar')
    if lombok:
        jars.append(repository / 'org/projectlombok/lombok' / lombok / f'lombok-{lombok}.jar')
    paths = (path for jar in jars for path in (jar, jar.with_suffix('.pom')))
    return locked_files(repository, paths, COMPILER_SHA256[version])


def toolchain_report(base, maven_home, jdk8, jdk17):
    logs = {}
    load(base, compiler_logs=logs)
    homes = {'3.9.16': maven_home, '3.9.12': base / 'apache-maven-3.9.12'}
    maven, jdks, compilers, builds = {}, {}, {}, {}
    for version, home in homes.items():
        lock = runtime_lock(home, ('bin', 'boot', 'lib', 'conf'), MAVEN_SHA256[version])
        with ZipFile(home / f'lib/maven-core-{version}.jar') as archive:
            properties = archive.read('org/apache/maven/messages/build.properties')
        revision, = re.findall(rb'^buildNumber=([0-9a-f]{40})$', properties, re.M)
        maven[version] = {**lock, 'revision': revision.decode('ascii')}
    for spec, home in (('1.8', jdk8), ('17', jdk17)):
        paths = [home / 'release']
        paths.extend(path for folder in ('bin', 'lib', 'jre', 'conf')
                     for path in (home / folder).rglob('*') if path.is_file())
        lock = locked_files(home, paths, JDK_SHA256[spec])
        keys = 'IMPLEMENTOR|IMPLEMENTOR_VERSION|JAVA_VERSION|OS_ARCH|OS_NAME'
        release = (home / 'release').read_text(encoding='utf-8')
        jdks[spec] = {**lock, 'release': dict(re.findall(rf'^({keys})="([^"]+)"$', release, re.M))}
    for build in BUILDS:
        repository = base / build.repository
        version, plugin, _ = manifest_build.bindings(homes[build.maven], repository)
        if (version, plugin) != (build.maven, build.plugin):
            raise ValueError(f'{build.tree}: Maven 버전·기본 JAR 바인딩 불일치')
        root = ET.parse(base / build.tree / 'pom.xml')
        lombok = root.findtext('properties/lombok.version', '', phase2.NS)
        modules = logs[build.tree]
        for compiler in sorted({module['plugin'] for module in modules.values()}):
            # 같은 버전이라도 여섯 캐시를 따로 검사한 뒤 결과만 공유한다.
            compilers[compiler] = compiler_lock(repository, compiler, None if compiler == '3.15.0' else lombok)
        builds[build.tree] = {'maven': version, 'jdk': build.jdk, 'jar_plugin': plugin, 'lombok': lombok,
                              'repository': build.repository, 'modules': modules,
                              'result': 'FAILURE' if build.excluded == MVC else 'SUCCESS'}
    return {'maven': maven, 'jdk': jdks, 'compilers': compilers, 'builds': builds, 'release': 'HOLD'}


def compare(left, right):
    counts = Counter()
    fields = Counter()
    for gav, b in right.items():
        a = left[gav]
        ac, bc = a.files['classes'], b.files['classes']
        counts['jar'] += 1
        counts['empty'] += not ac and not bc
        counts['modules'] += bool(ac) and ac == bc
        counts['removed'] += len(ac.keys() - bc.keys())
        counts['added'] += len(bc.keys() - ac.keys())
        for path in ac.keys() & bc.keys():
            counts['equal' if ac[path] == bc[path] else 'changed'] += 1
        counts['whole'] += a.summary['sha256'] == b.summary['sha256']
        if a.manifest_sha256 is None or b.manifest_sha256 is None:
            raise ValueError(f'{gav[1]}: 매니페스트 누락')
        counts['manifest'] += a.manifest_sha256 == b.manifest_sha256
        fields.update(k for k in a.main.keys() | b.main.keys() if a.main.get(k) != b.main.get(k))
    return counts, fields


def row(label, left, right):
    c, fields = compare(left, right)
    changes = ', '.join(f'`{key}` {value}' for key, value in sorted(fields.items())) or '없음'
    return (f"| {label} | {c['jar']} | {c['modules']}/{c['jar'] - c['empty']} | {c['equal']} | "
            f"{c['changed']} | {c['removed']}/{c['added']} | {c['manifest']} | {c['whole']} | {changes} |")


def report(base):
    center, runs = load(base)
    lines = ['# Maven·JDK 조합별 기본 JAR 비교', '',
             '2026-12-29 KST · [4.3.2](../verification/runtime/line43.md)와 '
             '[5.1.0 Beta-2](../verification/runtime/line51.md)의 기존 산출물만 읽었다. '
             '새 빌드나 시험 실행이 아니다.', '',
             '| 작업 트리 | 계열 | 비교에서 빠진 모듈 | Build-Jdk-Spec | Maven | JAR 플러그인 | 로그 |',
             '| --- | --- | --- | --- | --- | --- | --- |']
    for b in BUILDS:
        excluded = {MVC: 'MVC 실패', VALIDATION: 'validation 제외', '': '없음'}[b.excluded]
        lines.append(f'| `{b.tree}` | {b.line} | {excluded} | {b.jdk} | {b.maven} | {b.plugin} | '
                     f'`{b.log or b.tree}.log` |')
    lines += ['', 'Maven 본체 버전은 [실행 기록](jar-comparison.md)의 조건이다. 로그의 JAR 플러그인 버전과 '
              '생성 경로, 매니페스트의 `Created-By`·`Build-Jdk-Spec`을 대조했다. '
              '`javac17-43.log`는 webservice 의존성 해석에 실패한 앞선 실행이므로 합산하지 않았다.', '',
              '## 같은 좌표의 차이', '',
              '위 여섯 행의 기준은 센터이고 아래 세 행은 빌드끼리 직접 비교한다. 클래스 모듈은 양쪽 모두 클래스가 없는 '
              'JPA·MongoDB를 분모에서 뺀 경로·바이트 일치 수다. 클래스 파일은 같은 경로의 일치·변경과 '
              '한쪽에만 있는 경로를 구분했다. 매니페스트와 전체 JAR은 각각 SHA-256 일치 수이며, '
              '주 속성별 차이는 추가·삭제도 포함한다.', '',
              '| 기준 → 대상 | JAR 쌍 | 클래스 모듈 | 파일 일치 | 파일 변경 | 기준만/대상만 | 매니페스트 | 전체 JAR | 주 속성 차이(쌍) |',
              '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |']
    for name, run in runs.items():
        lines.append(row(f'센터 → `{name}`', center, run))
    for left, right in (('control43', 'javac17-43'), ('javac17-43', 'jdk17-43'), ('source51', 'jdk17-51')):
        if runs[left].keys() != runs[right].keys():
            raise ValueError(f'{left}·{right}: 비교 좌표 불일치')
        lines.append(row(f'`{left}` → `{right}`', runs[left], runs[right]))
    lines += ['', '4.3 원본은 MVC 대신 로컬 validation이 들어간다. 센터 validation을 입력으로 쓴 세 대조군과 '
              'JAR 수가 같아도 같은 집합이 아니다. 4.3의 컴파일 대상은 Java 8, 5.1은 17이다. '
              'JDK 전환 때 의존성 해석도 달라질 수 있고, Maven 전환 때 기본 JAR 플러그인도 바뀌었다. '
              '컴파일러나 Maven 하나의 효과로 단정하거나 센터 도구 버전을 역산할 수 없다. '
              '[ZIP 시각·권한 차이](jar-comparison.md)와 전체 파일 일치는 별개다.', '',
              '## 다시 집계하기', '', '```sh', 'python3 -m tools.build_matrix --input build/phase7', '```', '',
              '위 트리와 로그, `center` 캐시가 필요하다. [루트 POM 해시](releases.csv)와 계열 내 모듈별 POM 해시, '
              '[센터 원장](build-inputs.json)의 크기·SHA-256을 검사한다. 로그와 파일 이름의 대응만으로 '
              '작업 트리 전체나 생성 이력이 증명되지는 않는다.', '']
    return '\n'.join(lines)


BETAS = ('v5.1.0-Beta', 'v5.1.0-Beta-2')


def beta_inputs(objects, commit, digest):
    archive = subprocess.check_output([
        'git', '--no-replace-objects', '--git-dir', objects, 'archive', '--format=tar',
        commit, 'pom.xml', '*/pom.xml'])
    with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
        files = {item.name: tree.extractfile(item).read() for item in tree if item.isfile()}
    root = files.get('pom.xml')
    if not root or hashlib.sha256(root).hexdigest() != digest:
        raise ValueError(f'{commit}: 루트 POM 해시 불일치')
    paths = ['pom.xml', *(f'{m.text.strip()}/pom.xml'
                          for m in ET.fromstring(root).findall('modules/module', phase2.NS))]
    result = {}
    for path in paths:
        if path not in files:
            raise ValueError(f'{commit}: 모듈 POM 누락: {path}')
        raw = files[path]
        gav, packaging = rebuild_report.coordinates(ET.fromstring(raw))
        if gav in result:
            raise ValueError(f'{commit}: 모듈 좌표 중복: {path}')
        result[gav] = (path, packaging, raw)
    return result


def published_poms(gav, packaging, center, repositories, pins):
    """단독 POM과 내장 POM을 구분하고 로컬 install 산출물은 제외한다."""
    files = {}
    pin = pins.get((gav, '.pom'))
    group, artifact, version = gav
    relative = Path(*group.split('.'), artifact, version, f'{artifact}-{version}.pom')
    url = phase2.MAVEN + relative.as_posix()
    if pin:
        cache.check(center, pin, None)
        files['.pom'] = maven_changes.local(center, url, cache.MAX_POM)
    for repository in repositories:
        marker = repository / relative.parent / '_remote.repositories'
        if not marker.is_file():
            continue
        if f'{relative.name}>egovframe=' not in marker.read_text(encoding='utf-8').splitlines():
            continue
        raw = maven_changes.local(repository, url, cache.MAX_POM)
        if files.setdefault('.pom', raw) != raw:
            raise ValueError(f'{url}: 저장소별 게시 POM 불일치')
    if packaging == 'jar':
        for suffix in ('.jar', cache.SOURCE_JAR):
            _, jar = rebuild_report.reference(center, pins.get((gav, suffix)))
            if jar is None:
                raise ValueError(f'{gav[1]}{suffix}: 원장 또는 센터 캐시 누락')
            with ZipFile(jar) as archive:
                name = f'META-INF/maven/{gav[0]}/{gav[1]}/pom.xml'
                if archive.namelist().count(name) != 1:
                    raise ValueError(f'{jar}: 내장 POM 누락 또는 중복')
                files[suffix] = archive.read(name)
    if not files:
        raise ValueError(f'{url}: 게시 POM 누락')
    raw = next(iter(files.values()))
    if any(other != raw for other in files.values()):
        raise ValueError(f'{url}: 게시·내장 POM 불일치')
    project = ET.fromstring(raw)
    if project.tag != '{http://maven.apache.org/POM/4.0.0}project' or (
            rebuild_report.coordinates(project) != (gav, packaging)):
        raise ValueError(f'{url}: 게시 좌표 또는 패키징 불일치')
    urls = {kind: url if kind == '.pom' else phase2.MAVEN + pins[gav, kind].relative.as_posix()
            for kind in files}
    return raw, urls


def pom_matches(first, second, published, *, declarations=False):
    def key(raw):
        return ET.canonicalize(raw, strip_text=True) if declarations else raw

    observed = key(published)
    return {(True, True): 'both', (True, False): 'Beta', (False, True): 'Beta-2',
            (False, False): 'neither'}[key(first) == observed, key(second) == observed]


def declaration_changes(first, second):
    """직접 선언만 대조한다. 부모·BOM을 해석한 Maven 유효 POM이 아니다."""
    def declarations(raw):
        pom = ET.fromstring(raw)
        properties = {p.tag.split('}')[-1]: p.text for p in pom.findall('properties/*', phase2.NS)}
        dependencies = {':'.join(d.findtext(k, '', phase2.NS) for k in ('groupId', 'artifactId'))
                        for d in pom.findall('dependencies/dependency', phase2.NS)}
        return properties, dependencies

    before, old = declarations(first)
    after, new = declarations(second)
    return {'properties': {key: [before.get(key), after.get(key)] for key in before.keys() | after.keys()
                           if before.get(key) != after.get(key)},
            'added_dependencies': sorted(new - old), 'removed_dependencies': sorted(old - new)}


def beta_report(objects, center, repositories):
    ledger = phase2.ROOT / 'artifacts/releases.csv'
    digests = phase2.releases(ledger)
    commits = {r['tag']: r['commit'] for r in phase2.rows(ledger, ('tag', 'commit', 'sha256'))
               if r['tag'] in BETAS}
    first, second = (beta_inputs(objects, commits[tag], digests[tag]) for tag in BETAS)
    if first.keys() != second.keys():
        raise ValueError('Beta 간 모듈 좌표 불일치')
    pins = {(p.gav, p.suffix): p for p in cache.runtime_pins(phase2.ROOT)}
    for repository in repositories:
        if not repository.is_dir():
            raise ValueError(f'{repository}: Maven 보관본 없음')
    modules = []
    for gav, (path, packaging, b) in second.items():
        old_path, old_packaging, a = first[gav]
        if (path, packaging) != (old_path, old_packaging):
            raise ValueError(f'{path}: Beta 간 경로 또는 패키징 불일치')
        published, urls = published_poms(gav, packaging, center, repositories, pins)
        row = {'gav': ':'.join(gav), 'path': path, 'urls': urls,
               'bytes': len(published), 'sha256': hashlib.sha256(published).hexdigest(),
               'git_sha256': {tag: hashlib.sha256(raw).hexdigest() for tag, raw in zip(BETAS, (a, b))},
               'raw': pom_matches(a, b, published),
               'xml': pom_matches(a, b, published, declarations=True)}
        if a != b:
            row['git_changes'] = declaration_changes(a, b)
        parent = ET.fromstring(published).find('parent', phase2.NS)
        if parent is not None:
            row['parent'] = ':'.join(parent.findtext(key, '', phase2.NS)
                                     for key in ('groupId', 'artifactId', 'version'))
        modules.append(row)
    summary = {'all': {field: dict(Counter(r[field] for r in modules)) for field in ('raw', 'xml')}}
    for kind in ('.pom', '.jar', cache.SOURCE_JAR):
        summary[kind] = {field: dict(Counter(r[field] for r in modules if kind in r['urls']))
                         for field in ('raw', 'xml')}
    return {'commits': commits, 'modules': modules, 'release': 'HOLD', 'summary': summary}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True, help='보관한 빌드 트리·로그·center 상위 경로')
    parser.add_argument('--output', type=Path, help='Markdown 파일 (기본: 표준 출력), Beta·도구 대조는 JSON')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--beta-poms', type=Path, action='append', help='센터 게시 POM의 Maven 캐시 (반복 가능)')
    mode.add_argument('--toolchains', type=Path, nargs=3, metavar=('MAVEN_3916', 'JDK8', 'JDK17'),
                      help='비교용 설치 경로와 실행별 컴파일 입력의 SHA-256 대조')
    parser.add_argument('--objects', type=Path, default=Path('build/phase5/runtime/objects.git'))
    args = parser.parse_args(argv)
    try:
        if args.beta_poms or args.toolchains:
            if not args.output or args.output.exists() or args.output.is_symlink():
                parser.error('Beta·도구 비교에는 새 --output 경로 필요')
            data = (toolchain_report(args.input, *args.toolchains) if args.toolchains else
                    beta_report(args.objects, args.input / 'center', args.beta_poms))
            with args.output.open('x', encoding='utf-8') as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2, sort_keys=True)
                stream.write('\n')
            return
        text = report(args.input)
        if args.output:
            rebuild_report.save(args.output, text)
        else:
            print(text, end='')
    except (OSError, ValueError, ET.ParseError, BadZipFile, zlib.error, subprocess.CalledProcessError,
            tarfile.TarError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
