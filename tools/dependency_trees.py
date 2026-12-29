"""공통 시험의 Maven·Gradle 의존 경로와 선택 근거를 오프라인으로 대조합니다."""

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from verification.gradle import run as gradle
from verification.maven import run as maven
from . import classpath_parity as parity, jdks, sbom

BUILD = sbom.ROOT / 'build/phase11/36'
MAVEN_ROOT = 'org.egovframe.backport:verification:jar:1.0.0'
ROW = re.compile(r'((?:\|  |   )*)[+\\]- (\()?([^: ]+:[^: ]+):jar:([^: ]+):test(?: (?:- |\()(.+)\))?')


def maven_tree(text):
    """Keep duplicate routes; a rejected candidate points to the actual winning GAV."""
    lines = text.splitlines()
    if not lines or lines[0] != MAVEN_ROOT:
        raise ValueError('공통 Maven 트리 루트 누락')
    parents = ['root']
    winners, edges = set(), {}
    for line in lines[1:]:
        match = ROW.fullmatch(line)
        if not match:
            raise ValueError(f'Maven 트리 형식 오류: {line}')
        indent, omitted, ga, candidate, note = match.groups('')
        depth = len(indent) // 3 + 1
        if depth > len(parents):
            raise ValueError(f'Maven 상위 노드 누락: {line}')
        del parents[depth:]
        conflict = re.search(r'omitted for conflict with (\S+)$', note)
        if bool(omitted) != bool(conflict or note.endswith('omitted for duplicate')):
            raise ValueError(f'Maven 중재 표시 오류: {line}')
        selected = f'{ga}:{conflict[1] if conflict else candidate}'
        key = parents[-1], selected
        if key in edges or (not omitted and selected in winners):
            raise ValueError(f'Maven 경로 중복: {line}')
        edges[key] = {'candidate': candidate, 'note': note}
        if not omitted:
            parents.append(selected)
            winners.add(selected)
    if not winners or winners != {target for _, target in edges}:
        raise ValueError('Maven 중재 후 선택된 노드 누락')
    return edges


def gradle_tree(data, platforms):
    edges, imports, constraints = {}, set(), []
    for entry in data['edges']:
        parent, target = entry['from'], entry['selected']
        ga, version = entry['requested'].rsplit(':', 1)
        if ga != target.rsplit(':', 1)[0]:
            raise ValueError(f'Gradle 모듈 대체: {ga} → {target}')
        if entry['constraint']:
            constraints.append(entry)
        elif target in platforms and parent == 'root':
            imports.add(target)
        else:
            key = parent, target
            if key in edges:
                raise ValueError(f'Gradle 경로 중복: {key}')
            edges[key] = {'requested': version, 'reasons': entry['reasons']}
    if imports != platforms or not constraints:
        raise ValueError('Gradle 플랫폼 또는 제약 누락')
    return edges, constraints


def pom_inputs(project, run, repository, cache):
    """Read declarations only from the consumer and identical locked module POMs."""
    poms = {'root': ET.parse(project / 'pom.xml').getroot()}
    hashes = {}
    for (group, artifact, version), (digest, jar) in gradle.dependencies(run).items():
        gav = f'{group}:{artifact}:{version}'
        filename = f'{artifact}-{version}.pom'
        source = repository.joinpath(*group.split('.'), artifact, version, filename)
        copies = list((cache / 'modules-2/files-2.1' / group / artifact / version).glob('*/' + filename))
        if len(copies) != 1 or sbom.sha256(copies[0]) != digest or sbom.sha256(source) != digest:
            raise ValueError(f'POM SHA-256 또는 캐시 사본 불일치: {gav}')
        hashes[gav] = digest
        if jar:
            poms[gav] = ET.parse(source).getroot()
    return poms, hashes


def declarations(poms, profile):
    requests, rules, imports = {}, [], set()
    for parent, pom in poms.items():
        properties = list(pom.findall('{*}properties/*'))
        if parent == 'root':
            properties.extend(pom.findall(f"{{*}}profiles/{{*}}profile[{{*}}id='{profile}']/{{*}}properties/*"))
        values = {prop.tag.split('}')[-1]: prop.text for prop in properties}

        def field(node, key):
            return re.sub(r'\$\{([^}]+)\}', lambda m: values[m[1]], node.findtext('{*}' + key, ''))

        def module(node):
            return field(node, 'groupId') + ':' + field(node, 'artifactId')

        if parent == 'root':
            for dep in pom.findall('{*}dependencyManagement/{*}dependencies/{*}dependency'):
                if field(dep, 'scope') == 'import':
                    imports.add(module(dep) + ':' + field(dep, 'version'))
        for dep in pom.findall('{*}dependencies/{*}dependency'):
            ga = module(dep)
            requests[parent, ga] = field(dep, 'version')
            for exclusion in dep.findall('{*}exclusions/{*}exclusion'):
                rules.append({'from': parent, 'via': ga, 'exclude': module(exclusion),
                              'optional': field(dep, 'optional') == 'true'})
    return requests, rules, imports


def exclusions(edges, rules):
    """An exclusion applies below its own edge, not to every path to a module."""
    children = defaultdict(set)
    for parent, target in edges:
        children[parent].add(target)
    result = []
    for rule in rules:
        queue = [node for node in children[rule['from']] if node.rsplit(':', 1)[0] == rule['via']]
        active = bool(queue)
        seen = set()
        while queue:
            for child in children[queue.pop()] - seen:
                seen.add(child)
                queue.append(child)
        pattern = rule['exclude'].split(':')
        violations = sorted(node for node in seen if all(a == '*' or a == b for a, b in zip(pattern, node.split(':'))))
        result.append({**rule, 'active': active, 'violations': violations})
    return result


def compare(mvn, gr, requests, rules, jars):
    issues, rows = [], []
    for name, graph in (('Maven', mvn), ('Gradle', gr)):
        if {target for _, target in graph} != set(jars):
            issues.append(f'{name} 트리와 JAR 불일치')
        direct = {target.rsplit(':', 1)[0] for parent, target in graph if parent == 'root'}
        if direct != {ga for parent, ga in requests if parent == 'root'}:
            issues.append(f'{name} 직접 의존성 불일치')
    for key in sorted(mvn.keys() | gr.keys()):
        parent, target = key
        ga = target.rsplit(':', 1)[0]
        declared = requests.get((parent, ga))
        left, right = mvn.get(key), gr.get(key)
        rows.append({'from': parent, 'selected': target, 'pomRequested': declared, 'maven': left, 'gradle': right})
        if not left or not right:
            issues.append(f'{"Maven" if not left else "Gradle"} 경로 누락: {parent} → {target}')
        elif declared != right['requested']:
            issues.append(f'POM·Gradle 요청 불일치: {parent} → {target}')
        elif declared:
            managed = re.search(r'version managed from ([^; ]+)', left['note'])
            if declared != (managed[1] if managed else left['candidate']):
                issues.append(f'POM·Maven 요청 불일치: {parent} → {target}')
            if declared != target.rsplit(':', 1)[1] and not set(right['reasons']) - {'REQUESTED'}:
                issues.append(f'Gradle 버전 선택 근거 누락: {parent} → {target}')
    checks = {'maven': exclusions(mvn, rules), 'gradle': exclusions(gr, rules)}
    if checks['maven'] != checks['gradle'] or any(item['violations'] for item in checks['maven']):
        issues.append('제외 경로 불일치 또는 제외 대상 유입')
    return {'issues': issues, 'edges': rows, 'exclusions': checks,
            'changedRequests': sum(bool(row['pomRequested']) and row['pomRequested'] != row['selected'].rsplit(':', 1)[1]
                                   for row in rows),
            'mavenConflicts': sum('omitted for conflict' in item['note'] for item in mvn.values()),
            'gradleConflicts': sorted({target for (_, target), item in gr.items() if 'CONFLICT_RESOLUTION' in item['reasons']})}


def resolve_maven(args, scratch, project, line, jdk):
    repository = scratch / line / 'repository'
    shutil.copytree(args.maven_work / line / 'repository', repository)
    with maven.session(scratch, line, jdk) as (env, repo):
        env['MAVEN_BASEDIR'] = str(project)
        command = [args.maven.resolve() / 'bin/mvn', '-B', '-V', '-ntp', '-o', '-Dstyle.color=never',
                   '-s', maven.SETTINGS, '-gs', maven.SETTINGS, f'-Dmaven.repo.local={repo}', '-P' + line,
                   'dependency:tree', '-Dverbose', '-DoutputFile=target/tree.txt', 'dependency:build-classpath']
        log = project / 'maven.log'
        with log.open('wb') as stream:
            subprocess.run(command, cwd=project, env=env, check=True, stdout=stream, stderr=subprocess.STDOUT)
        maven.check_versions(log.read_text(encoding='utf-8'), line)
    return repository


def run(args):
    BUILD.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=BUILD, prefix='run-'))
    print(work.relative_to(sbom.ROOT), flush=True)
    lines = [args.line] if args.line else maven.BASELINES
    plans = {plan.profile: plan for plan in parity.plan() if plan.scope == 'baseline'}
    if not plans.keys() >= set(lines):
        raise ValueError('기준 계열 누락')
    passed = True
    with tempfile.TemporaryDirectory(dir=work) as folder:
        scratch = Path(folder)
        command, env = gradle.environment(scratch, args.gradle_cache)
        cache = Path(env['GRADLE_USER_HOME']) / 'caches'
        for line in lines:
            plan = plans[line]
            project = work / line
            expected = gradle.prepare(project, plan)
            jdk = Path(env['JAVA_HOME']) if maven.BASELINES[line] == 17 else next(home for _, _, home in jdks.discover({8}))
            repository = resolve_maven(args, scratch, project, line, jdk)
            subprocess.run([*command, '--init-script', gradle.HERE / 'trees.init.gradle', f'-Pline={line}', 'exportTree'],
                           cwd=project, env=env, check=True)
            for directory in ('target', 'build'):
                if parity.snapshot(project / directory / parity.CLASSPATH, [plan]) != expected:
                    raise ValueError(f'{line}/{directory}: 선택 JAR 좌표·SHA-256 불일치')
            poms, hashes = pom_inputs(project, plan, repository, cache)
            requests, rules, platforms = declarations(poms, line)
            mvn = maven_tree((project / 'target/tree.txt').read_text(encoding='utf-8'))
            data = json.loads((project / 'build/tree.json').read_text(encoding='utf-8'))
            gr, constraints = gradle_tree(data, platforms)
            result = compare(mvn, gr, requests, rules, expected)
            if data['exclusions']:
                result['issues'].append(f"Gradle 소비자 추가 제외: {data['exclusions']}")
            result.update(profile=line, jars=expected, poms=hashes, platforms=sorted(platforms), constraints=constraints)
            (project / 'comparison.json').write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + '\n',
                                                     encoding='utf-8')
            print(f"{line}: JAR {len(expected)}, POM {len(hashes)}, 경로 {len(result['edges'])}, "
                  f"요청 버전 변경 {result['changedRequests']}, 차이 {len(result['issues'])}", flush=True)
            if result['issues']:
                passed = False
    return int(not passed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--maven', type=Path, required=True, help='Maven 3.9.16 설치 경로')
    parser.add_argument('--maven-work', type=Path, required=True, help='line43·line51 저장소 상위 작업 폴더')
    parser.add_argument('--gradle-cache', type=Path, required=True, help='modules-2 상위 caches 폴더')
    parser.add_argument('--line', choices=maven.BASELINES, help='생략하면 두 계열 실행')
    try:
        return run(parser.parse_args())
    except (OSError, ValueError, ET.ParseError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
