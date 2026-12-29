"""공통 시험의 Maven·Gradle 의존 경로와 선택 근거를 오프라인으로 대조합니다."""

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from collections import defaultdict
from functools import cache
from pathlib import Path
from xml.etree import ElementTree as ET

from verification.gradle import run as gradle
from verification.maven import run as maven
from . import classpath_parity as parity, jdks, sbom

BUILD = sbom.ROOT / 'build/phase12/38'
MAVEN_ROOT = 'org.egovframe.backport:verification:jar:1.0.0'
ROW = re.compile(r'((?:\|  |   )*)[+\\]- (\()?([^: ]+:[^: ]+):jar:([^: ]+):'
                 r'(compile|provided|system|runtime|test)(?: (?:- |\()(.+)\))?')
# Maven has one test classpath, not separate testCompile and testRuntime scopes.
CONFIGURATIONS = {'compileClasspath': 'compile', 'runtimeClasspath': 'runtime',
                  'testCompileClasspath': 'test', 'testRuntimeClasspath': 'test'}
INCLUDED = {'compile': {'compile', 'provided', 'system'}, 'runtime': {'compile', 'runtime'},
            'test': {'compile', 'runtime', 'provided', 'system', 'test'}}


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
        indent, omitted, ga, candidate, scope, note = match.groups('')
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
        edges[key] = {'candidate': candidate, 'scope': scope, 'note': note}
        if not omitted:
            parents.append(selected)
            winners.add(selected)
    if not winners or winners != {target for _, target in edges}:
        raise ValueError('Maven 중재 후 선택된 노드 누락')
    return edges


def scoped_tree(edges, scope):
    """Retain paths from root, not children of an omitted, out-of-scope parent."""
    if scope == 'test':
        return edges
    children = defaultdict(list)
    for (parent, target), edge in edges.items():
        if edge['scope'] in INCLUDED[scope]:
            children[parent].append((target, edge))
    result, queue = {}, ['root']
    while queue:
        parent = queue.pop()
        for target, edge in children.pop(parent, ()):
            result[parent, target] = edge
            queue.append(target)
    return result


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
    if imports != platforms or bool(platforms) != bool(constraints):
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
            requests[parent, ga] = {'version': field(dep, 'version'), 'scope': field(dep, 'scope') or 'compile'}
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


def selection_delta(before, after):
    """Distinguish version changes from a different digest for the same coordinate."""
    def index(jars):
        return {gav.rsplit(':', 1)[0]: gav for gav in jars}

    left, right = index(before), index(after)
    return {'removed': sorted(left[key] for key in left.keys() - right.keys()),
            'added': sorted(right[key] for key in right.keys() - left.keys()),
            'versions': [[left[key], right[key]] for key in sorted(left.keys() & right.keys()) if left[key] != right[key]],
            'hashes': sorted(gav for gav in before.keys() & after.keys() if before[gav] != after[gav])}


def compare(mvn, gr, requests, rules, scope, maven_jars, gradle_jars, locked):
    issues, rows = [], []
    roots = {ga for (parent, ga), request in requests.items()
             if parent == 'root' and request['scope'] in INCLUDED[scope]}
    for name, graph, jars in (('Maven', mvn, maven_jars), ('Gradle', gr, gradle_jars)):
        if jars:
            parity.modules(jars)
        targets = {target for _, target in graph}
        if targets != jars.keys():
            issues.append(f'{name} 트리와 JAR 불일치: {sorted(targets ^ jars.keys())}')
        changed = {gav for gav, digest in jars.items() if locked.get(gav) != digest}
        if scope == 'test':
            changed.update(locked.keys() - jars.keys())
        if changed:
            issues.append(f'{name} 잠금 좌표·SHA-256 불일치: {sorted(changed)}')
        direct = {target.rsplit(':', 1)[0] for parent, target in graph if parent == 'root'}
        if direct != roots:
            issues.append(f'{name} 직접 의존성 불일치: {sorted(direct ^ roots)}')
    for key in sorted(mvn.keys() | gr.keys()):
        parent, target = key
        ga = target.rsplit(':', 1)[0]
        request = requests.get((parent, ga), {})
        declared = request.get('version')
        left, right = mvn.get(key), gr.get(key)
        rows.append({'from': parent, 'selected': target, 'pomRequested': declared,
                     'pomScope': request.get('scope'), 'maven': left, 'gradle': right})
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
    return {'issues': issues, 'edges': rows, 'exclusions': checks, 'mavenScope': scope,
            'jars': {'maven': maven_jars, 'gradle': gradle_jars},
            'selectionDelta': selection_delta(maven_jars, gradle_jars),
            'changedRequests': sum(bool(row['pomRequested']) and row['pomRequested'] != row['selected'].rsplit(':', 1)[1]
                                   for row in rows),
            'mavenConflicts': sum('omitted for conflict' in item['note'] for item in mvn.values()),
            'gradleConflicts': sorted({target for (_, target), item in gr.items() if 'CONFLICT_RESOLUTION' in item['reasons']})}


def maven_unresolved(log):
    """Only Maven dependency diagnostics, not plugin failures or version mediation."""
    missing = set(re.findall(r'The POM for (\S+) is missing', log))
    result = [{'requested': gav, 'kind': 'pom'} for gav in sorted(missing)]
    if 'Could not resolve dependencies for project' in log:
        requests = re.findall(r'^\[ERROR\]\s+dependency: (\S+) \((\w+)\)', log, re.MULTILINE)
        result.extend({'requested': gav, 'scope': scope, 'kind': 'dependency'} for gav, scope in requests)
        if not requests:
            result.append({'kind': 'dependency'})
    return result


def resolve_maven(args, scratch, project, plan, jdk):
    line = plan.profile
    repository = scratch / line / 'repository'
    shutil.copytree(args.maven_work / line / 'repository', repository)
    with maven.session(scratch, line, jdk) as (env, repo):
        env['MAVEN_BASEDIR'] = str(project)
        command = [args.maven.resolve() / 'bin/mvn', '-B', '-V', '-ntp', '-o', '-Dstyle.color=never',
                   '-s', maven.SETTINGS, '-gs', maven.SETTINGS, f'-Dmaven.repo.local={repo}', '-P' + line]
        unresolved, jars = {}, {}
        digest = cache(sbom.sha256)
        for scope in INCLUDED:
            output = project / f'target/{scope}-classpath.txt'
            goals = ['dependency:build-classpath', f'-DincludeScope={scope}', f'-Dmdep.outputFile={output}']
            if scope == 'test':
                goals.extend(['dependency:tree', '-Dverbose', '-DoutputFile=target/tree.txt'])
            log = project / f'maven-{scope}.log'
            with log.open('wb') as stream:
                proc = subprocess.run([*command, *goals], cwd=project, env=env, stdout=stream, stderr=subprocess.STDOUT)
            text = log.read_text(encoding='utf-8')
            maven.check_versions(text, line)
            if missing := maven_unresolved(text):
                unresolved[scope] = missing
            else:
                proc.check_returncode()
                # build-classpath can omit the file for an explicitly empty result.
                if not output.exists() and '[INFO] No dependencies found' in text:
                    jars[scope] = {}
                else:
                    jars[scope] = parity.snapshot(output, [plan], digest)
    return repository, jars, unresolved


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def compare_line(project, plan, expected, repository, cache_dir, maven_jars, missing):
    line = plan.profile
    data = json.loads((project / 'build/tree.json').read_text(encoding='utf-8'))
    if data.keys() != CONFIGURATIONS.keys():
        raise ValueError(f'{line}: Gradle 구성 누락 또는 추가')
    unresolved = {name: item['unresolved'] for name, item in data.items() if item['unresolved']}
    if missing or unresolved:
        print(f'{line}: 미해결 Maven {sorted(missing)}, Gradle {sorted(unresolved)} · 대조 불가', flush=True)
        return {'profile': line, 'unresolved': {'maven': missing, 'gradle': unresolved}, 'issues': ['미해결 의존성']}

    poms, hashes = pom_inputs(project, plan, repository, cache_dir)
    requests, rules, platforms = declarations(poms, line)
    edges = maven_tree((project / 'target/tree.txt').read_text(encoding='utf-8'))
    digest = cache(sbom.sha256)
    scopes, issues = {}, []
    for name, scope in CONFIGURATIONS.items():
        item = data[name]
        gr, constraints = gradle_tree(item, platforms if scope == 'test' else set())
        jars = parity.snapshot(project / f'build/{name}.txt', [plan], digest)
        mvn = scoped_tree(edges, scope)
        result = compare(mvn, gr, requests, rules, scope, maven_jars[scope], jars, expected)
        if item['exclusions']:
            result['issues'].append(f"Gradle 소비자 추가 제외: {item['exclusions']}")
        result['constraints'] = constraints
        scopes[name] = result
        issues.extend(f'{name}: {issue}' for issue in result['issues'])
        print(f"{line} {scope}/{name}: JAR {len(maven_jars[scope])}/{len(jars)}, 경로 {len(mvn)}/{len(gr)}, "
              f"요청 버전 변경 {result['changedRequests']}, 충돌 {result['mavenConflicts']}/{len(result['gradleConflicts'])}, "
              f"차이 {len(result['issues'])}", flush=True)
    deltas = {}
    for before, after in (('compileClasspath', 'runtimeClasspath'), ('testCompileClasspath', 'testRuntimeClasspath'),
                          ('runtimeClasspath', 'testRuntimeClasspath')):
        deltas[f'{before} → {after}'] = {
            tool: selection_delta(scopes[before]['jars'][tool], scopes[after]['jars'][tool])
            for tool in ('maven', 'gradle')}
    return {'profile': line, 'poms': hashes, 'platforms': sorted(platforms), 'configurations': scopes,
            'scopeDeltas': deltas, 'issues': issues, 'unresolved': {'maven': {}, 'gradle': {}}}


def run(args):
    BUILD.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=BUILD, prefix='run-'))
    print(work.relative_to(sbom.ROOT), flush=True)
    lines = [args.line] if args.line else maven.BASELINES
    plans = {plan.profile: plan for plan in parity.plan() if plan.scope == 'baseline'}
    if not plans.keys() >= set(lines):
        raise ValueError('기준 계열 누락')
    results = {}
    with tempfile.TemporaryDirectory(dir=work) as folder:
        scratch = Path(folder)
        command, env = gradle.environment(scratch, args.gradle_cache)
        cache = Path(env['GRADLE_USER_HOME']) / 'caches'
        for line in lines:
            plan = plans[line]
            project = work / line
            expected = gradle.prepare(project, plan)
            jdk = Path(env['JAVA_HOME']) if maven.BASELINES[line] == 17 else next(home for _, _, home in jdks.discover({8}))
            repository, jars, missing = resolve_maven(args, scratch, project, plan, jdk)
            subprocess.run([*command, '--init-script', gradle.HERE / 'trees.init.gradle', f'-Pline={line}', 'exportTree'],
                           cwd=project, env=env, check=True)
            result = compare_line(project, plan, expected, repository, cache, jars, missing)
            write_json(project / 'comparison.json', result)
            results[line] = result
    if len(results) == 2 and all('configurations' in result for result in results.values()):
        left, right = (results[line]['configurations'] for line in ('line43', 'line51'))
        changes = {name: {tool: selection_delta(left[name]['jars'][tool], right[name]['jars'][tool])
                          for tool in ('maven', 'gradle')} for name in CONFIGURATIONS}
        write_json(work / 'line43-to-line51.json', changes)
    return int(any(result['issues'] for result in results.values()))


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
