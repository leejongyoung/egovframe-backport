"""같은 JDK에서 Ant 입력·디버그 설정·호출 방식을, 같은 호스트에서 JDK 배포판을 바꾼다."""

from pathlib import Path
from tempfile import TemporaryDirectory

from tools import jdk_vendors, jdks, validation_inputs as vi, validation_sources as release
from tools.phase2 import ROOT
from verification.runtime.validation import build, options, recipe
from . import __main__ as ant

WORK = ROOT / 'build/phase13/08'
PAIRS = {
    'source': ('ant_tag', 'ant_center'),
    'ant_debug': ('ant_center', 'ant_no_debug'),
    'driver_full': ('ant_center', 'javac_full'),
    'driver_none': ('ant_no_debug', 'javac_none'),
    'javac_default': ('javac_full', 'javac_default'),
    'javac_none': ('javac_full', 'javac_none'),
    'jdk_distribution': ('host_base', 'host_other'),
}


def difference(left, right, center):
    # 양쪽 모두 센터와 다른 경로에서도 두 산출물끼리는 같을 수도, 다를 수도 있다.
    if left.keys() != right.keys():
        raise ValueError('대조군 클래스 경로 불일치')
    changed = sorted(name for name in left if left[name] != right[name])
    gained = [name for name in changed if right[name] == center[name]]
    lost = [name for name in changed if left[name] == center[name]]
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


def javac_command(stage, roots, groups, levels):
    # Ant fileset과 같은 파일명 순서. 첫 항목은 앞 단계의 클래스 디렉터리다.
    jars = sorted((stage / 'deps').glob('*.jar'))
    classpath = ':'.join(['/tmp/classes', *('/in/deps/' + jar.name for jar in jars)])
    for index, (names, level) in enumerate(zip(groups, levels, strict=True)):
        args = ['-d', '/tmp/classes', '-classpath', classpath, '-source', level, '-target', level,
                '-proc:none', '-encoding', 'UTF-8', '-sourcepath', '/tmp/empty', '-extdirs', '/tmp/empty',
                '-endorseddirs', '/tmp/empty', *('/in/' + roots[name] + name for name in names)]
        (stage / f'{index}.args').write_text('\n'.join(args) + '\n', encoding='utf-8')
    return ('mkdir /tmp/classes /tmp/empty; for f in /in/*.args; do javac -J-Xmx384m "$@" @"$f"; done; '
            'jar c0Mf /tmp/classes.zip -C /tmp/classes .')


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
