"""Validation 0.9의 컴파일러·실행 JDK·디버그 대조와 별도 Ant 호출 방식 대조."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import jdk_vendors, jdks, sbom, validation_inputs as vi, validation_sources as release
from tools.phase2 import ROOT
from verification.runtime.validation import build, options, recipe
from . import __main__ as ant

WORK = ROOT / 'build/phase14/10'
ECJ = ROOT / 'build/phase6/tomcat/apache-tomcat-9.0.125/lib/ecj-4.20.jar'
ECJ_PIN = {'bytes': 3133846, 'sha256': 'ac0ba5876eaf7ebb47749a0d1be179c51f194b9dd0b875d1c09e1b530f5a2db5'}
PAIRS = {
    'source': ('ant_tag', 'ant_center'),
    'ant_debug': ('ant_center', 'ant_no_debug'),
    'driver_full': ('ant_center', 'javac_full'),
    'driver_none': ('ant_no_debug', 'javac_none'),
    'javac_default': ('javac_full', 'javac_default'),
    'javac_none': ('javac_full', 'javac_none'),
    'jdk_distribution': ('host_base', 'host_other'),
}


def difference(left, right, center, *, allow_path_changes=False):
    # 다른 컴파일러가 생성한 합성 클래스의 추가·누락도 바이트 일치 증감에 반영한다.
    paths = left.keys()
    if paths != right.keys():
        if not allow_path_changes:
            raise ValueError('대조군 클래스 경로 불일치')
        paths = paths | right.keys()
    changed = sorted(name for name in paths if left.get(name) != right.get(name))
    gained = [name for name in changed if name in center and right.get(name) == center[name]]
    lost = [name for name in changed if name in center and left.get(name) == center[name]]
    return {'changed': len(changed), 'changed_paths': changed,
            'gained_vs_center': gained, 'lost_vs_center': lost,
            'changed_both_unmatched': len(changed) - len(gained) - len(lost),
            'field_checks_changed': options.FIELD in changed}


def host_pair(homes):
    pair = jdk_vendors.group(map(jdk_vendors.probe, homes), (8,))[8]
    if pair[0][1]['java.version'] != pair[1][1]['java.version']:
        raise ValueError('JDK 배포판 대조에는 동일한 java.version이 필요합니다.')
    return pair


def image_jdk(log, using_ant):
    props = jdk_vendors.properties(log)
    compiler = jdks.JAVAC.search(log)
    if not compiler or jdks.major(compiler[1]) != 8 or compiler[1] != props['java.version']:
        raise ValueError('이미지의 java·javac 8 버전 불일치')
    if using_ant:
        marker = f"; {props['java.vendor']} {props['java.runtime.version']}; "
        if not any('Apache Ant version ' + ant.TOOLS[0].gav[2] + ' ' in line and marker in line
                   for line in log.splitlines()):
            raise ValueError('Ant 실행 버전·JDK 출력 불일치')
    del props['java.home']
    return {**props, 'javac': compiler[1]}


def compiler_args(stage, roots, groups, levels, prefix, output, empty, separator):
    # Ant fileset과 같은 파일명 순서. 첫 항목은 앞 단계의 클래스 디렉터리다.
    jars = sorted((stage / 'deps').glob('*.jar'))
    classpath = separator.join([output, *(prefix + 'deps/' + jar.name for jar in jars)])
    for names, level in zip(groups, levels, strict=True):
        yield ['-d', output, '-classpath', classpath, '-source', level, '-target', level,
               '-proc:none', '-encoding', 'UTF-8', '-sourcepath', empty, '-extdirs', empty,
               '-endorseddirs', empty, *(prefix + roots[name] + name for name in names)]


def javac_command(stage, roots, groups, levels):
    batches = compiler_args(stage, roots, groups, levels, '/in/', '/tmp/classes', '/tmp/empty', ':')
    for index, args in enumerate(batches):
        (stage / f'{index}.args').write_text('\n'.join(args) + '\n', encoding='utf-8')
    return ('mkdir /tmp/classes /tmp/empty; for f in /in/*.args; do javac -J-Xmx384m "$@" @"$f"; done; '
            'jar c0Mf /tmp/classes.zip -C /tmp/classes .')


def control_run(stage, home, compiler, boot, flag, batches):
    # 같은 상대 경로에 소스와 의존성을 두고 매번 빈 출력으로 시작한다.
    with TemporaryDirectory(dir=stage) as folder:
        output = Path(folder) / 'classes'
        output.mkdir()
        command = [home / 'bin/java', '-Xmx384m', '-Dfile.encoding=UTF-8', '-cp', *compiler,
                   flag, '-bootclasspath', boot]
        for index, args in enumerate(batches, start=1):
            proc = subprocess.run([*command, *args], cwd=folder, env={'JAVA_HOME': str(home)},
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
            if proc.returncode:
                raise ValueError(f'{compiler[1]} {flag} {index}단계 종료 {proc.returncode}:\n'
                                 + proc.stdout.decode(errors='replace'))
        return {p.relative_to(output).as_posix(): p.read_bytes() for p in output.rglob('*.class')}


def control_summary(files, center, expected):
    if options.FIELD not in files:
        raise ValueError('컴파일 결과에 FieldChecks.class 누락')
    info = vi.inventory(files, entries=False)
    return {'classes': info['classes'], 'class_major': info['class_major'],
            'tree_sha256': info['tree_sha256']['classes'], 'field': info['field_checks'][options.FIELD],
            'identical_classes': sum(data == center.get(path) for path, data in files.items()),
            'field_checks_identical': files[options.FIELD] == center[options.FIELD],
            'missing_vs_center': sorted(expected - files.keys()), 'extra_vs_center': sorted(files.keys() - expected),
            'different_major': sorted(p for p in files if p in expected and files[p][6:8] != center[p][6:8])}


def compiler_controls(audit, homes, repository, historical, deps, ecj):
    (base, first), (other, second) = host_pair(homes)
    tools, boot = base / 'lib/tools.jar', base / 'jre/lib/rt.jar'
    pins = audit['center']
    center, _ = vi.unpack(vi.checked(repository / vi.BINARY, pins[vi.BINARY.name]))
    expected = {p for p in center if p.endswith('.class')}
    sources, _ = vi.unpack(vi.checked(repository / vi.SOURCES, pins[vi.SOURCES.name]))
    _, roots = release.release_files(vi.checked(historical / 'tag.zip', recipe.TAG))
    groups = ant.java_groups(roots)
    levels = [batch['source_target'] for batch in audit['release']['batches']]
    hosts = {'base': (base, first), 'other': (other, second)}
    runtimes = {}
    for name, (home, props) in hosts.items():
        runtimes[name] = {k: v for k, v in props.items() if k != 'java.home'}
        runtimes[name]['java_sha256'] = sbom.sha256(home / 'bin/java')
    compilers = {'javac': (tools, 'com.sun.tools.javac.Main'),
                 'ecj': ('../ecj.jar', 'org.eclipse.jdt.internal.compiler.batch.Main')}
    baseline = {'runtime': 'base', 'compiler': 'javac', 'debug': '-g'}
    variants = {'baseline': {}, 'jdk_runtime': {'runtime': 'other'}, 'compiler': {'compiler': 'ecj'},
                'no_vars': {'debug': '-g:lines,source'}, 'no_lines': {'debug': '-g:vars,source'},
                'no_source': {'debug': '-g:lines,vars'}}
    result = {'jdks': runtimes, 'tools_jar_sha256': sbom.sha256(tools), 'rt_jar_sha256': sbom.sha256(boot),
              'ecj': ECJ_PIN, 'runs': {}, 'comparisons': {}}
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as folder:
        stage = Path(folder)
        (stage / 'ecj.jar').write_bytes(vi.checked(ecj or ECJ, ECJ_PIN))
        (stage / 'empty').mkdir()
        ant.stage_deps(stage, deps, audit['compile_dependencies'])
        ant.stage_java(stage, sources, roots, groups)
        batches = list(compiler_args(stage, roots, groups, levels, '../', 'classes', '../empty', os.pathsep))
        for name, change in variants.items():
            settings = baseline | change
            home, _ = hosts[settings['runtime']]
            compiler = compilers[settings['compiler']]
            files = control_run(stage, home, compiler, boot, settings['debug'], batches)
            summary = control_summary(files, center, expected)
            if files != control_run(stage, home, compiler, boot, settings['debug'], batches):
                raise ValueError(f'{name}: 두 차례 컴파일 결과의 경로 또는 바이트 불일치')
            retained = [mode for mode, item in audit['javac']['modes'].items()
                        if item['tree_sha256'] == summary['tree_sha256']]
            result['runs'][name] = {**settings, **summary, 'identical_repeats': 2, 'same_tree_as_retained': retained}
            if not change:
                reference = files
            else:
                result['comparisons'][name] = difference(reference, files, center, allow_path_changes=True)
    return result


def experiment(audit, homes, repository, historical, deps, ant_dir):
    hosts = host_pair(homes)
    pins = audit['center']
    center, _ = vi.unpack(vi.checked(repository / vi.BINARY, pins[vi.BINARY.name]))
    sources, _ = vi.unpack(vi.checked(repository / vi.SOURCES, pins[vi.SOURCES.name]))
    tag, roots = release.release_files(vi.checked(historical / 'tag.zip', recipe.TAG))
    groups = ant.java_groups(roots)
    levels = [batch['source_target'] for batch in audit['release']['batches']]
    defaults = audit['ant']['compiler_defaults']
    script = vi.checked(Path(__file__).with_name('build.xml'), audit['ant']['build_xml'])
    runs, files, jdks_used = {}, {}, {}

    def collect(name, classes, jdk, source, settings, mode):
        summary = build.compare(classes, center, {})
        tree = summary['tree_sha256']['classes']
        runs[name] = {'jdk': jdk, 'source': source, **settings, 'classes': summary['classes'],
                      'class_major': summary['class_major'], 'tree_sha256': tree,
                      'identical_classes': summary['identical_classes'],
                      'field_checks_identical': summary['field_checks_identical'],
                      'field': summary['field_checks'][options.FIELD],
                      'historical_javac_mode': mode,
                      'same_tree_as_historical_mode': tree == audit['javac']['modes'][mode]['tree_sha256']}
        files[name] = classes

    WORK.mkdir(parents=True, exist_ok=True)
    for source, data in (('tag', tag), ('center', sources)):
        with TemporaryDirectory(dir=WORK) as folder:
            stage = Path(folder)
            ant.stage_tools(stage, False, ant_dir / 'tools')
            ant.stage_deps(stage, deps, audit['compile_dependencies'])
            ant.stage_java(stage, data, roots, groups)
            (stage / 'build.xml').write_bytes(script)
            commands = [('ant_' + source, 'full', {'ant_debug': True}, ant.ant_command(defaults, levels))]
            if source == 'center':
                commands.append(('ant_no_debug', 'none', {'ant_debug': False},
                                 ant.ant_command({**defaults, 'debug': 'false'}, levels)))
                direct = javac_command(stage, roots, groups, levels)
                for mode, flags in options.MODES.items():
                    commands.append(('javac_' + mode, mode, {'javac_flags': flags}, (direct, 'javac', *flags)))
            for name, mode, settings, (command, *args) in commands:
                probe = 'java -XshowSettings:properties -version; javac -version; '
                classes, log = ant.compile_classes(stage, probe + command, *args)
                actual = image_jdk(log, 'ant_debug' in settings)
                if jdks_used.setdefault('image', actual) != actual:
                    raise ValueError('이미지 대조 중 JDK 변경')
                collect(name, classes, 'image', source, settings, mode)

    jars = list(build.dependencies(deps.resolve(), fetch=False))
    for name, (home, props) in zip(('host_base', 'host_other'), hosts, strict=True):
        jdks_used[name] = {key: value for key, value in props.items() if key != 'java.home'}
        with TemporaryDirectory(dir=WORK) as folder:
            temp = Path(folder)
            batches = build.compile_sources(temp, home / 'bin/javac', jars, sources, debug=options.MODES['full'])
            if batches != audit['release']['batches']:
                raise ValueError('로컬 javac 단계 불일치')
            output = temp / 'classes'
            classes = {p.relative_to(output).as_posix(): p.read_bytes() for p in output.rglob('*.class')}
            collect(name, classes, name, 'center', {'javac_flags': options.MODES['full']}, 'full')

    comparisons = {axis: {'left': left, 'right': right, **difference(files[left], files[right], center)}
                   for axis, (left, right) in PAIRS.items()}
    return {'jdks': jdks_used, 'runs': runs, 'comparisons': comparisons}
