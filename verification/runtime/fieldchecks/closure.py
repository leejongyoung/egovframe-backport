"""FieldChecks의 validation 클래스 의존성과 외부 실행 의존성을 오프라인으로 복원한다."""

import argparse
import json
import os
import re
import shutil
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from tools import cache, jdks, validation_inputs as inputs
from tools.phase2 import ROOT
from tools.validation_delta import sections
from . import assemble, check

JAR = 'fieldchecks-closure.jar'
NAMESPACE = 'org/springmodules/validation/'
COMMONS = (
    cache.Pin(('commons-beanutils', 'commons-beanutils', '1.11.0'), '.jar',
              '9e44ba68ec9a3f21286fa2a8bbb003b735c0f69101bb43144b79f4f8aaa74709'),
    cache.Pin(('commons-collections', 'commons-collections', '3.2.2'), '.jar',
              'eeeae917917144a68a741d4c0dff66aa5c5c5fd85593ff217bced3fc8ca783b8'),
    cache.Pin(('commons-digester', 'commons-digester', '2.1'), '.jar',
              'e0b2b980a84fc6533c5ce291f1917b32c507f62bcad64198fff44368c2196a3d'),
)
# Phase 13-10의 4.3.2 캐시. 아래 원본 POM의 명시적 compile/runtime 간선만 사용한다.
POMS = {
    'antlr': '100f793ba27f8b4e4204edb46171ebf36e54e0f94cfc02527fea07a0bb1fceb7',
    'commons-validator': '9c9db314108e2f5dbe64964a673ed455c6f876c5aec774d999062ae5b992b63b',
    'commons-beanutils': 'cff9eab1d751264bd775b6e3ebed1650794cac9cd8be1c416b48e3a5c6139d93',
    'commons-collections': 'd5d81fcc288c0d8c711c302007cada4aa9a226ed1a112d4baa64cb1d6322170b',
    'commons-digester': '15a59c0e757c6c07c3d1b689d735c8e3a9ec5695d6ceb6a941d4062ab22901b7',
    'spring-context': '0941ce4ce0b830517a49cedca22c80e1c53b6c197cf8f04647114e39fa2ff3c4',
    'spring-core': 'a449029dae6d7425d27bbeecd72ec95cac6996b40c9341ef8ded5086eadd1e70',
    'spring-beans': '223f28991dd5b299a28ca0e17e4092e7398746079c5a2b53b22a0134a3121311',
    'spring-jcl': '3bdae63a326c627846b482a86b7a582c986b0b397ff2974ef1f76246f0d7f489',
    'spring-aop': '1703e9ed461c5398e4bfab4bdf99bda6a0e6c84d1617e1a2c81f6ff6fd373822',
    'spring-expression': 'c7e5a6b7b94ea36e53a75487fc57ad8a173796530b4cc3736cdcc2f0f5675c8b',
}


def references(owner, data):
    # major 47/49: Class 외에 NameAndType, 선언의 JVM 서술자에서만 등장하는 타입도 있다.
    parts = sections(data)
    if parts['class'][2][1][1].decode('ascii') != owner:
        raise ValueError(f'클래스 이름 불일치: {owner}')
    descriptors = {descriptor[1] for kind in ('fields', 'methods') for _, _, descriptor in parts[kind]}
    names = set()
    for entry in parts['pool_entries']:
        if entry[0] == 7:
            name = entry[1][1]
            if name.startswith(b'['):
                descriptors.add(name)
            else:
                names.add(name.decode('ascii'))
        elif entry[0] == 12:
            descriptors.add(entry[2][1])
    for descriptor in descriptors:
        names.update(name.decode('ascii') for name in re.findall(rb'L([^;]+);', descriptor))
    names.discard(owner)
    return names


def closure(jar):
    pending = {inputs.FIELD}
    edges, members = {}, {}
    while pending:
        owner = pending.pop()
        path = owner + '.class'
        try:
            data = jar.read(path)
        except KeyError as exc:
            raise ValueError(f'validation 전이 클래스 누락: {path}') from exc
        members[path] = inputs.fingerprint(data)
        names = references(owner, data)
        edges[owner] = sorted(names)
        pending.update(name for name in names if name.startswith(NAMESPACE) and name not in edges)
    return edges, members


def providers(edges, jars):
    required = {name for names in edges.values() for name in names if name not in edges and not name.startswith('java/')}
    result = {}
    for pin, path in jars.items():
        with ZipFile(path) as jar:
            for entry in jar.infolist():
                if not entry.filename.endswith('.class'):
                    continue
                name = entry.filename[:-6]
                if name in required:
                    if name in result:
                        raise ValueError(f'외부 클래스 중복: {name}')
                    result[name] = ':'.join(pin.gav)
    if missing := required - result.keys():
        raise ValueError(f'외부 클래스 누락: {sorted(missing)}')
    return result


def transitive(repository, roots, jars):
    # 이 고정 조합에서 BeanUtils는 4.3.2 루트 관리 버전, Commons Logging은 spring-jcl 한 공급자로 통일한다.
    selected = {':'.join(pin.gav): pin for pin in jars}
    by_name = {pin.gav[1]: gav for gav, pin in selected.items()}
    pending = {(gav, frozenset()) for gav in roots}
    visited, edges = set(), {}
    while pending:
        gav, exclusions = pending.pop()
        visited.add((gav, exclusions))
        pin = selected[gav]
        pom = repository / pin.relative.with_suffix('.pom')
        data = pom.read_bytes()
        if inputs.fingerprint(data)['sha256'] != POMS[pin.gav[1]]:
            raise ValueError(f'의존성 POM 지문 불일치: {gav}')
        direct = edges.setdefault(gav, {})
        for dep in ElementTree.fromstring(data).findall('{*}dependencies/{*}dependency'):
            if dep.findtext('{*}scope', 'compile') not in ('compile', 'runtime') or dep.findtext('{*}optional') == 'true':
                continue
            ga = (dep.findtext('{*}groupId'), dep.findtext('{*}artifactId'))
            if ga in exclusions:
                continue
            requested = ':'.join((*ga, dep.findtext('{*}version')))
            target = requested
            if ga == ('commons-logging', 'commons-logging'):
                target = by_name['spring-jcl']
            elif ga == ('commons-beanutils', 'commons-beanutils'):
                target = by_name['commons-beanutils']
            if target not in selected:
                raise ValueError(f'전이 의존성 누락: {gav} → {target}')
            direct[requested] = target
            excluded = exclusions.union((x.findtext('{*}groupId'), x.findtext('{*}artifactId'))
                                        for x in dep.findall('{*}exclusions/{*}exclusion'))
            if (target, excluded) not in visited:
                pending.add((target, excluded))
    check.require_same('실행 의존성', set(selected), set(edges))
    return edges


def derive(baseline, repository, out):
    report = json.loads(inputs.checked(baseline / 'mvc.json', assemble.BASELINE))
    inputs.checked(baseline / 'receipt.json', report['assembly_receipt'])
    full = report['assembly']
    data = inputs.checked(baseline / inputs.BINARY.name, {'bytes': full['bytes'], 'sha256': full['sha256']})
    with ZipFile(BytesIO(data)) as jar:
        edges, members = closure(jar)
    if members != report['mvc_linkage']['assembly_members']:
        raise ValueError('전이 클래스와 기존 선별본의 경로·지문 불일치')
    fingerprint = assemble.package(data, out / JAR, members, members=tuple(sorted(members)))
    if fingerprint != assemble.SUBSET:
        raise ValueError('기존 선별 JAR 지문 불일치')
    lib = out / 'lib'
    lib.mkdir()
    pins = check.dependencies(extra_spring=('spring-aop', 'spring-beans', 'spring-core', 'spring-expression'))
    jars = {}
    for pin in (*pins, *COMMONS):
        source = check.prepare(repository, pin, False)
        path = lib / source.name
        shutil.copyfile(source, path)
        if inputs.fingerprint(path.read_bytes())['sha256'] != pin.sha256:
            raise ValueError(f'실행 JAR 복사 지문 불일치: {path.name}')
        jars[pin] = path
    external = providers(edges, jars)
    pom_edges = transitive(repository, set(external.values()), jars)
    result = {
        'kind': 'fieldchecks-closure', 'candidate': 'HOLD', 'baseline_mvc': assemble.BASELINE,
        'assembly_sha256': full['sha256'], 'assembly_classes': full['classes'], 'root': inputs.FIELD,
        'jar': {'name': JAR, **fingerprint}, 'members': members, 'same_as_subset': True,
        'class_references': edges, 'external_providers': external, 'pom_edges': pom_edges,
        'old_runtime': report['mvc_linkage']['runtime_dependencies'],
        'runtime': {':'.join(pin.gav): {'jar_sha256': pin.sha256, 'pom_sha256': POMS[pin.gav[1]]} for pin in jars},
    }
    return result, jars


def run(baseline, repository, work, bin_dir):
    if ROOT / 'build' not in work.parents or work.exists() or os.pathsep in str(work) or any(
            work.is_relative_to(path) or path.is_relative_to(work) for path in (baseline, repository)):
        raise ValueError('입력과 분리된 build/ 아래 아직 없는 경로가 필요합니다.')
    if any(jdks.version(bin_dir / tool, pattern) != check.JAVAC
           for tool, pattern in [('javac', jdks.JAVAC), ('java', jdks.JAVA)]):
        raise ValueError(f'JAVA_HOME에 JDK {check.JAVAC}를 지정하세요.')
    work.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=work.parent) as folder:
        temp = Path(folder)
        (temp / 'empty').mkdir()
        out = temp / 'out'
        out.mkdir()
        result, jars = derive(baseline, repository, out)
        source = Path(__file__).with_name('DependencyCaller.java').resolve()
        caller = temp / 'caller'
        paths = [out / JAR, *jars.values()]
        check.compile_java(bin_dir, temp, caller, [source], paths)
        output = 'validWhen=true,false;value:probe.invalid:probe.value'
        check.run_caller(bin_dir, temp, caller, paths, main=source.stem, expected=output + '\n')
        check.run_caller(bin_dir, temp, caller, list(jars.values()), inputs.FIELD, main=source.stem)
        previous = {pin: jars[pin] for pin in check.dependencies()}
        previous[check.MVC_LOG] = check.prepare(repository, check.MVC_LOG, False)
        if {':'.join(pin.gav): pin.sha256 for pin in previous} != result['old_runtime']:
            raise ValueError('이전 실행 의존성 지문 불일치')
        missing = 'org/apache/commons/collections/FastHashMap'
        check.run_caller(bin_dir, temp, caller, [out / JAR, *previous.values()], missing, main=source.stem)
        result['probe'] = {'javac': check.JAVAC, 'source': inputs.fingerprint(source.read_bytes()),
                           'output': output, 'without_jar': inputs.FIELD, 'old_runtime_missing': missing}
        (out / 'closure.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n', encoding='utf-8')
        out.rename(work)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--baseline', type=Path, required=True, help='check.py의 성공 출력 경로')
    parser.add_argument('--repository', type=Path, required=True, help='4.3.2 Maven 캐시')
    parser.add_argument('--work', type=Path, required=True, help='build/ 아래 아직 없는 출력 경로')
    args = parser.parse_args()
    if not os.environ.get('JAVA_HOME'):
        parser.error('JAVA_HOME에 JDK 8을 지정하세요.')
    try:
        result = run(args.baseline.resolve(), args.repository.resolve(), args.work.resolve(),
                     Path(os.environ['JAVA_HOME']).resolve() / 'bin')
    except (OSError, ValueError, BadZipFile) as exc:
        parser.error(str(exc))
    print(f"{JAR}: {len(result['members'])}개 클래스, 외부 {len(result['runtime'])}개 JAR, "
          f"{result['probe']['output']} · HOLD")


if __name__ == '__main__':
    main()
