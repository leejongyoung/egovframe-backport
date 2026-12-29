"""release-0_9의 주 소스만 Ant로 다시 컴파일하고 센터·PavLab 클래스와 대조한다."""

import argparse
import json
import subprocess
from http.client import HTTPException
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, Request, build_opener
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from tools import cache, validation_inputs as vi, validation_sources as release
from tools.phase2 import ROOT
from tools.sync import NoRedirect
from verification.runtime.validation import build, recipe

WORK = ROOT / 'build/phase11/01'
IMAGE = 'maven:3.9.16-eclipse-temurin-8@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175'
TOOLS = (
    cache.Pin(('org.apache.ant', 'ant', '1.7.0'), '.jar',
              '92f72307e7440f1e352c916f2438d2bbab3ffd2cf730c71316117ad04abadea8', 1289806),
    cache.Pin(('org.apache.ant', 'ant-launcher', '1.7.0'), '.jar',
              '72b3d03e0d7d86a56513ec38dd4cd6abe3da6620189be222ab255352cb6eba4a', 11734),
)


def stage_tools(stage, fetch):
    tools = WORK / 'tools'
    result = {}
    for pin in TOOLS:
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


def stage_java(stage, tag):
    files, roots = release.release_files(tag)
    counts = [0, 0, 0]
    for name, data in files.items():
        if not name.endswith('.java'):
            continue
        root = roots[name]
        path = stage / root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        counts[2 if name == release.HANDLER else release.ROOTS[:2].index(root)] += 1
    if counts != [246, 67, 1]:
        raise ValueError(f'Ant 일반·tiger·Handler 소스 수 불일치: {counts}')
    return counts


def compile_classes(stage, ant):
    levels = dict(zip(('main.level', 'tiger.level', 'handler.level'), ant['source_target'], strict=True))
    options = {**ant['compiler_defaults'], **levels}
    # 이 디렉터리만 읽기 전용으로 노출한다. 결과는 임시 파일 시스템에서 표준 출력으로 회수한다.
    for item in stage.rglob('*'):
        item.chmod(0o755 if item.is_dir() else 0o644)
    stage.chmod(0o755)
    command = [
        'docker', 'run', '--rm', '--pull=never', '--network=none', '--read-only', '--cap-drop=ALL',
        '--security-opt=no-new-privileges', '--user=65534:65534', '--pids-limit=128', '--memory=768m',
        '--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=96m,mode=1777', '--env=HOME=/tmp',
        '--mount', f'type=bind,src={stage},dst=/in,readonly', '--workdir=/in', '--entrypoint=/bin/sh', IMAGE,
        '-ec', 'java -Xmx384m -Duser.home=/tmp -cp "/in/*:$JAVA_HOME/lib/tools.jar" '
        'org.apache.tools.ant.Main -f build.xml "$@" compile >&2; cat /tmp/classes.zip',
        'ant', *(f'-D{k}={v}' for k, v in options.items()),
    ]
    output = subprocess.run(command, check=True, stdout=subprocess.PIPE, timeout=90).stdout
    with ZipFile(BytesIO(output)) as archive:
        classes = {item.filename: archive.read(item) for item in archive.infolist()}
        if len(classes) != len(archive.infolist()):
            raise ValueError('Ant 클래스 경로 중복')
    return classes


def reconstruct(source, repository, historical, deps, fetch_tools):
    evidence = recipe.report(source, repository, historical, deps)
    ant = evidence['release']['ant']
    tag = vi.checked(historical / 'tag.zip', recipe.TAG)
    script = Path(__file__).with_name('build.xml').read_bytes()
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as folder:
        stage = Path(folder)
        tools = stage_tools(stage, fetch_tools)
        counts = stage_java(stage, tag)
        (stage / 'build.xml').write_bytes(script)
        (stage / 'deps').mkdir()
        for gav, pin in evidence['reconstruction']['dependencies'].items():
            relative = cache.Pin(tuple(gav.split(':')), '.jar', pin['sha256'], pin['bytes']).relative
            data = vi.checked(deps / relative, {'bytes': pin['bytes'], 'sha256': pin['sha256']})
            (stage / 'deps' / relative.name).write_bytes(data)
        classes = compile_classes(stage, ant)
    reference = vi.pins(ROOT)[vi.BINARY]
    center, _ = vi.unpack(vi.checked(repository / vi.BINARY, reference))
    comparison = build.compare(classes, center, {})
    different = sorted(name for name, data in classes.items() if data != center[name])
    return {'kind': 'ant-reconstruction', 'original_center_command_verified': False,
            'archive': {'commit': release.COMMIT, **recipe.TAG}, 'pavlab': recipe.PAVLAB, 'center': reference,
            'ant_tools': tools, 'image': IMAGE, 'build_xml': vi.fingerprint(script),
            'recipe': evidence, 'source_counts': counts, 'comparison': comparison, 'different_classes': different}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT / 'build/phase9/12/pristine43')
    parser.add_argument('--repository', type=Path, default=ROOT / 'build/phase7/center')
    parser.add_argument('--historical', type=Path, default=release.WORK)
    parser.add_argument('--deps', type=Path, default=ROOT / 'build/phase9/03/deps')
    parser.add_argument('--fetch-tools', action='store_true', help='Maven Central에서 누락된 Ant JAR만 수집')
    args = parser.parse_args()
    try:
        result = reconstruct(**vars(args))
    except (OSError, HTTPException, BadZipFile, KeyError, ValueError, ParseError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'validation 0.9 Ant 재구성 실패: {exc}\n')
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
