"""release-0_9의 주 소스만 Ant로 다시 컴파일하고 센터·PavLab 클래스와 대조한다."""

import argparse
import json
import re
import subprocess
import sys
from http.client import HTTPException
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, Request, build_opener
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from tools import cache, validation_inputs as vi, validation_sources as release
from tools.phase2 import ROOT
from tools.reproducibility import manifest
from tools.sync import NoRedirect
from verification.runtime.validation import build, recipe

WORK = ROOT / 'build/phase11/01'
REPLAY = ROOT / 'build/phase14/09'
IMAGE = 'maven:3.9.16-eclipse-temurin-8@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175'
TOOLS = (
    cache.Pin(('org.apache.ant', 'ant', '1.7.0'), '.jar',
              '92f72307e7440f1e352c916f2438d2bbab3ffd2cf730c71316117ad04abadea8', 1289806),
    cache.Pin(('org.apache.ant', 'ant-launcher', '1.7.0'), '.jar',
              '72b3d03e0d7d86a56513ec38dd4cd6abe3da6620189be222ab255352cb6eba4a', 11734),
)


# The release's init.post and build.prepare need EchoProperties and PropertyFile.
RELEASE_TOOLS = TOOLS + (
    cache.Pin(('org.apache.ant', 'ant-nodeps', '1.7.0'), '.jar',
              '1e01104e96edb64c4c25b444e8e5f630886af6709118c86e8c5acf630162a321', 430311),
)


def stage_tools(stage, fetch, tools=WORK / 'tools', pins=TOOLS):
    result = {}
    for pin in pins:
        name = pin.relative.name
        url = build.CENTRAL + pin.relative.as_posix()
        if fetch and not (tools / name).exists():
            opener = build_opener(ProxyHandler({}), NoRedirect())
            with cache.directory(tools, True) as fd, opener.open(Request(url), timeout=20) as response:
                if response.status != 200 or response.geturl() != url:
                    raise ValueError(f'{name}: Maven Central 응답 오류')
                cache.store(fd, name, pin, response, response.length)
        info = {'bytes': pin.size, 'sha256': pin.sha256}
        (stage / name).write_bytes(vi.checked(tools / name, info))
        result[':'.join(pin.gav)] = {**info, 'url': url}
    return result


def java_groups(roots):
    groups = [[], [], []]
    for name, root in sorted(roots.items()):
        if name.endswith('.java'):
            stage = 2 if name == release.HANDLER else release.ROOTS[:2].index(root)
            groups[stage].append(name)
    if (counts := list(map(len, groups))) != [246, 67, 1]:
        raise ValueError(f'Ant 일반·tiger·Handler 소스 수 불일치: {counts}')
    return groups


def stage_java(stage, files, roots, groups):
    for group in groups:
        for name in group:
            path = stage / roots[name] / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(files[name])


def stage_deps(stage, deps, dependencies, ivy=None):
    for gav, pin in dependencies.items():
        relative = cache.Pin(tuple(gav.split(':')), '.jar', pin['sha256'], pin['bytes']).relative
        data = vi.checked(deps / relative, {'bytes': pin['bytes'], 'sha256': pin['sha256']})
        path = stage / ivy[gav.split(':')[1]]['eclipse_path'] if ivy else stage / 'deps' / relative.name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def ant_command(defaults, targets):
    levels = dict(zip(('main.level', 'tiger.level', 'handler.level'), targets, strict=True))
    options = {**defaults, **levels}
    return ('java -Xmx384m -Duser.home=/tmp -cp "/in/*:$JAVA_HOME/lib/tools.jar" '
            'org.apache.tools.ant.Main -f build.xml "$@" compile',
            'ant', *(f'-D{k}={v}' for k, v in options.items()))


def run_container(stage, script, *args, artifact='/tmp/classes.zip'):
    # 이 디렉터리만 읽기 전용으로 노출한다. 결과는 임시 파일 시스템에서 표준 출력으로 회수한다.
    for item in stage.rglob('*'):
        item.chmod(0o755 if item.is_dir() else 0o644)
    stage.chmod(0o755)
    command = [
        'docker', 'run', '--rm', '--pull=never', '--network=none', '--read-only', '--cap-drop=ALL',
        '--security-opt=no-new-privileges', '--user=65534:65534', '--pids-limit=128', '--memory=768m',
        '--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=96m,mode=1777', '--env=HOME=/tmp',
        '--mount', f'type=bind,src={stage},dst=/in,readonly', '--workdir=/in', '--entrypoint=/bin/sh', IMAGE,
        '-ec', f'{{ {script}; }} >&2; cat {artifact}', *args,
    ]
    output = subprocess.run(command, capture_output=True, timeout=90)
    log = output.stderr.decode(errors='replace')
    if output.returncode:
        sys.stderr.write(log)
        output.check_returncode()
    return output.stdout, log


def compile_classes(stage, script, *args):
    data, log = run_container(stage, script, *args)
    classes, _ = vi.unpack(data)
    return classes, log


def offline_targets(common):
    """모듈 build.xml과 javac·jar 본문은 그대로 두고 공통 파일의 Ivy·시험 분기만 우회한다."""
    project = ET.fromstring(common)
    for node in project.findall('taskdef') + project.findall('presetdef'):
        project.remove(node)
    # 원래 statics.post와 compile.post는 주 소스·시험을 모두 antcall한다.
    # 주 소스만 같은 프로젝트에서 실행해야 init의 경로·필터 참조를 그대로 쓴다.
    for name, depends in (
        ('statics', 'build.prepare, statics.pre, statics.main, statics.web, tiger.resources'),
        ('compile', 'gen, compile.pre, compile.main, compile.source, compile.tiger.source'),
    ):
        project.find(f"target[@name='{name}']").set('depends', depends)
    project.find("target[@name='statics.main']/antcall[@target='copy.resources']").set('inheritrefs', 'true')
    return ET.tostring(project, encoding='utf-8')


def stage_release(stage, tag, deps, evidence):
    module = stage / 'projects/validation'
    scripts = {}
    with ZipFile(BytesIO(tag)) as archive:
        for name in ('validation/build.xml', 'validation/project.properties', 'validation/ivy.xml',
                     'validation/custom-resolver.xml', 'common-build/project.properties',
                     'common-build/common-targets.xml', 'common-build/clover-targets.xml',
                     'common-build/doc-targets.xml', 'common-build/m2-targets.xml',
                     'common-build/ivyconf.xml', 'common-build/ivyconf.properties'):
            data = archive.read(f'spring-modules-{release.COMMIT}/projects/{name}')
            path = stage / 'projects' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            scripts[name] = vi.fingerprint(data)
            if name == 'common-build/common-targets.xml':
                adjusted = offline_targets(data)
                (stage / 'offline.xml').write_bytes(adjusted)
                scripts['offline.xml'] = vi.fingerprint(adjusted)
        tests = sum(n.startswith((release.MODULE + 'src/test/', release.MODULE + 'tiger/src/test/'))
                    and n.endswith('.java') for n in archive.namelist())
    (stage / 'projects/common-build/lib').mkdir()
    files, roots = release.release_files(tag)
    groups = java_groups(roots)
    resources = vi.resources(files)
    stage_java(module, files, roots, [*groups, resources])
    ivy = evidence['release']['ant']['ivy']
    selected = evidence['reconstruction']['dependencies']
    stage_deps(module, deps, selected, ivy)
    return resources, list(map(len, groups)), {
        'scripts': scripts, 'omitted_test_java': tests,
        'omitted_ivy': sorted(ivy.keys() - {gav.split(':')[1] for gav in selected})}


# 원본 실패로 생긴 target이나 속성이 두 번째 실행에 섞이지 않도록 각각 복사한다.
RELEASE_COMMAND = '''
run_jar() {
    java -Xmx384m -Duser.home=/tmp -Dfile.encoding=UTF-8 -cp "/in/*:$JAVA_HOME/lib/tools.jar" \
        org.apache.tools.ant.Main -f build.xml jar
}
cp -R /in/projects /tmp/original
cd /tmp/original/validation
status=0
run_jar || status=$?
printf '\\noriginal-jar-exit=%s\\n' "$status"
cp -R /in/projects /tmp/replay
cp /in/offline.xml /tmp/replay/common-build/common-targets.xml
cd /tmp/replay/validation
java -XshowSettings:properties -version
javac -version
run_jar'''


def trace(log, counts):
    from .pairs import image_jdk

    marker = re.search(r'^original-jar-exit=(\d+)$', log, re.M)
    if not marker:
        raise ValueError('원본 Ant 종료 기록 누락')
    original, replay = log[:marker.start()], log[marker.end():]
    failure = original.partition('BUILD FAILED')[2].strip()
    if marker[1] != '1' or 'ivy' not in failure.lower():
        raise ValueError('보관 입력만 사용한 원본 jar 결과가 예상한 Ivy 중단과 다릅니다.')
    targets = re.findall(r'^([\w.-]+):\s*$', replay, re.M)
    required = ('init', 'build.prepare', 'statics.main', 'tiger.resources', 'statics', 'gen',
                'compile.main', 'compile.source', 'compile.tiger.source', 'compile', 'jar.pre', 'jar.main',
                'jar.post', 'jar')
    compiled = [int(n) for n in re.findall(r'\[javac\] Compiling (\d+) source files? to ', replay)]
    if (tuple(t for t in targets if t in required) != required or compiled != counts
            or 'BUILD SUCCESSFUL' not in replay):
        raise ValueError(f'Ant 대상 순서 또는 실제 컴파일 수 불일치: {targets}, {compiled}')
    return {'unmodified': {'exit': int(marker[1]), 'error': failure},
            'jdk': image_jdk(replay, False), 'targets': targets, 'source_counts': compiled}


def replay_jar(source, repository, historical, deps, fetch_tools):
    evidence = recipe.report(source, repository, historical, deps)
    tag = vi.checked(historical / 'tag.zip', recipe.TAG)
    REPLAY.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=REPLAY) as folder:
        stage = Path(folder)
        tools = stage_tools(stage, fetch_tools, pins=RELEASE_TOOLS)
        resources, counts, inputs = stage_release(stage, tag, deps, evidence)
        data, log = run_container(stage, RELEASE_COMMAND,
                                  artifact='/tmp/replay/validation/target/artifacts/lib/spring-modules-validation.jar')
        sys.stderr.write(log)
    observed = trace(log, counts)
    with ZipFile(BytesIO(data)) as jar:
        attrs = manifest(jar)
    pavlab = evidence['release']['pavlab_manifest']
    if (any(attrs[key] != pavlab[key] for key in ('implementation-title', 'implementation-vendor', 'ant-version'))
            or not re.fullmatch(r'0\.9-\d{14}', attrs['implementation-version'])):
        raise ValueError('Ant JAR 매니페스트와 릴리스 속성 불일치')
    result, _ = vi.unpack(data)
    result.pop('META-INF/MANIFEST.MF')
    reference = vi.pins(ROOT)[vi.BINARY]
    center, _ = vi.unpack(vi.checked(repository / vi.BINARY, reference))
    comparison = build.compare(result, center, resources)
    different = sorted(k for k, v in result.items() if k.endswith('.class') and v != center[k])
    return {'kind': 'ant-release-jar', 'decision': 'HOLD', 'original_center_command_verified': False,
            'archive': {'commit': release.COMMIT, **recipe.TAG}, 'center': reference, 'pavlab': recipe.PAVLAB,
            'image': IMAGE, 'ant_tools': tools, 'recipe': evidence, **inputs, **observed,
            'jar': {**vi.fingerprint(data), 'manifest': attrs}, 'comparison': comparison,
            'resources_vs_center': vi.compare_resources(vi.resources(center), vi.resources(result)),
            'different_classes': different}


def reconstruct(source, repository, historical, deps, fetch_tools):
    evidence = recipe.report(source, repository, historical, deps)
    ant = evidence['release']['ant']
    tag = vi.checked(historical / 'tag.zip', recipe.TAG)
    script = Path(__file__).with_name('build.xml').read_bytes()
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as folder:
        stage = Path(folder)
        tools = stage_tools(stage, fetch_tools)
        files, roots = release.release_files(tag)
        groups = java_groups(roots)
        stage_java(stage, files, roots, groups)
        (stage / 'build.xml').write_bytes(script)
        stage_deps(stage, deps, evidence['reconstruction']['dependencies'])
        classes, log = compile_classes(stage, *ant_command(ant['compiler_defaults'], ant['source_target']))
        sys.stderr.write(log)
    reference = vi.pins(ROOT)[vi.BINARY]
    center, _ = vi.unpack(vi.checked(repository / vi.BINARY, reference))
    comparison = build.compare(classes, center, {})
    different = sorted(name for name, data in classes.items() if data != center[name])
    return {'kind': 'ant-reconstruction', 'original_center_command_verified': False,
            'archive': {'commit': release.COMMIT, **recipe.TAG}, 'pavlab': recipe.PAVLAB, 'center': reference,
            'ant_tools': tools, 'image': IMAGE, 'build_xml': vi.fingerprint(script),
            'recipe': evidence, 'source_counts': list(map(len, groups)), 'comparison': comparison,
            'different_classes': different}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT / 'build/phase9/12/pristine43')
    parser.add_argument('--repository', type=Path, default=ROOT / 'build/phase7/center')
    parser.add_argument('--historical', type=Path, default=release.WORK)
    parser.add_argument('--deps', type=Path, default=ROOT / 'build/phase9/03/deps')
    parser.add_argument('--fetch-tools', action='store_true', help='Maven Central에서 누락된 Ant JAR만 수집')
    parser.add_argument('--release-jar', action='store_true', help='릴리스 build.xml의 jar 대상과 오프라인 주 코드 경로 대조')
    args = parser.parse_args()
    try:
        run = replay_jar if args.release_jar else reconstruct
        result = run(args.source, args.repository, args.historical, args.deps, args.fetch_tools)
    except (OSError, HTTPException, BadZipFile, KeyError, ValueError, ET.ParseError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'validation 0.9 Ant 재구성 실패: {exc}\n')
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
