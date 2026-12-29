"""validation 0.9 보관 기록 대조. --controls는 로컬 컴파일러, --home은 Ant·Docker 대조도 실행한다."""

import argparse
import json
import subprocess
from collections import Counter
from io import BytesIO
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from tools import recovery43, validation_inputs as vi, validation_sources as release
from tools.phase2 import ROOT
from tools.reproducibility import manifest
from tools.validation_delta import RECOVERY
from verification.runtime.validation import build, options, recipe
from verification.runtime.validation.ant import __main__ as ant

# 이번 대조에서 고정한 로컬 관측 기록. 원본 도구·소스·조립본의 기존 핀과 별개다.
ANT_REPORT = '5076a84182447cc3b5cde7cea44c181e4986cd5f8b38a685d53e3a0e76fb41c8'
VARIANTS = '46161c2d7895b3e861cf68de16a271674b38d440d35b78b5a897ef2b344aeca6'


def record(path, sha256):
    data = path.read_bytes()
    if vi.fingerprint(data)['sha256'] != sha256:
        raise ValueError(f'{path.name}: 보관 기록 SHA-256 불일치')
    return json.loads(data)


def tools(directory, archived):
    pins, markers = {}, {}
    for pin in ant.TOOLS:
        name = pin.relative.name
        info = {'bytes': pin.size, 'sha256': pin.sha256}
        with ZipFile(BytesIO(vi.checked(directory / name, info))) as jar:
            attrs = manifest(jar)
            if attrs['ant-version'] != archived or archived != 'Apache Ant ' + pin.gav[2]:
                raise ValueError(f'{name}: PavLab·도구 Ant 버전 표기 불일치')
            markers[name] = {'created_by': attrs['created-by'], 'ant_version': attrs['ant-version']}
            if pin.gav[1] == 'ant':
                version = recipe.properties(jar.read('org/apache/tools/ant/version.txt'))
                if version['VERSION'] != pin.gav[2]:
                    raise ValueError('Ant 내장 버전 불일치')
                markers[name]['version_file'] = version
        pins[':'.join(pin.gav)] = {**info, 'url': build.CENTRAL + pin.relative.as_posix()}
    return pins, markers


def batches(historical, levels):
    # 두 조립기가 같은 개수의 서로 다른 파일을 선택하는 경우도 구별한다.
    _, roots = release.release_files(vi.checked(historical / 'tag.zip', recipe.TAG))
    groups = ant.java_groups(roots)
    for stage, group in enumerate(groups):
        for name in group:
            tiger = name.startswith(build.CONF + 'loader/annotation/') or name == build.PARSER
            if stage != (2 if name == build.HANDLER else int(tiger)):
                raise ValueError(f'Ant·javac 단계별 소스 경로 불일치: {name}')
    return [{'source_target': level, 'java': len(group)} for level, group in zip(levels, groups, strict=True)]


def modes(variants, receipt, center, classes, different):
    for key in ('javac', 'dependencies', 'source_sha256', 'center_sha256', 'batches'):
        if variants[key] != receipt[key]:
            raise ValueError(f'javac 옵션 실험과 조립 입력 불일치: {key}')
    paths = [path for group in variants['full_differences'].values() for path in group]
    if sorted(paths) != different or variants['center_field'] != vi.fingerprint(center[options.FIELD]):
        raise ValueError('javac -g 차이 경로 또는 센터 FieldChecks 불일치')
    full = variants['modes']['full']
    if (full['tree_sha256'] != receipt['tree_sha256']['classes']
            or full['field'] != receipt['field_checks'][options.FIELD]):
        raise ValueError('javac -g 클래스 트리 또는 FieldChecks 불일치')
    matched = classes.keys() - different
    result = {}
    for name, flags in options.MODES.items():
        item = variants['modes'][name]
        gained, lost = item['gained_vs_full'], item['lost_vs_full']
        if (item['flags'] != list(flags) or item['classes'] != receipt['classes']
                or item['class_major'] != receipt['class_major'] or not set(gained).issubset(different)
                or not matched.issuperset(lost) or (name == 'full' and (gained or lost))):
            raise ValueError(f'{name}: 옵션·클래스 구성 또는 증감 경로 불일치')
        same = matched.difference(lost).union(gained)
        majors = Counter(str(int.from_bytes(center[p][6:8], 'big')) for p in same)
        if (item['identical_by_major'] != majors or item['identical_classes'] != len(same)
                or item['field_checks_identical'] != (options.FIELD in same)):
            raise ValueError(f'{name}: 일치 경로와 집계 불일치')
        result[name] = {**item, 'gained_vs_full': len(gained), 'lost_vs_full': len(lost)}
    return result


def audit(source, repository, historical, deps, assembly, ant_dir, variants):
    evidence = recipe.report(source, repository, historical, deps)
    inputs = evidence['release']
    compiler = inputs['ant']
    stages = batches(historical, compiler['source_target'])
    tool_pins, markers = tools(ant_dir / 'tools', inputs['pavlab_manifest']['ant-version'])
    script = vi.fingerprint(Path(__file__).with_name('build.xml').read_bytes())
    pins = vi.pins(ROOT)
    center, _ = vi.unpack(vi.checked(repository / vi.BINARY, pins[vi.BINARY]))
    recovery = json.loads(RECOVERY.read_bytes())
    rebuilt, = (item for item in recovery['evidence'] if item['kind'] == 'javac')
    receipt = record(assembly / 'receipt.json', rebuilt['receipt_sha256'])
    data = (assembly / vi.BINARY.name).read_bytes()
    # recipe.report에서 Git과 센터 리소스가 같은지 먼저 검사했다.
    classes, verified = recovery43.check_assembly(data, receipt, vi.resources(center), center, pins)
    if (verified['sha256'] != rebuilt['input_jar_sha256'] or verified['tree_sha256'] != rebuilt['tree_sha256']
            or verified['module_sha256'] != recovery['git_module_sha256'] or recovery['commit'] != recovery43.COMMIT
            or verified['javac'] != recovery['jdk'] or receipt['batches'] != stages):
        raise ValueError('javac 조립본·도구·단계와 복원 기록 불일치')

    # Ant 출력 클래스는 보존되지 않았다. 검증한 -g JAR로 기록의 트리·경로·집계를 독립 계산한다.
    different = sorted(name for name, raw in classes.items() if raw != center[name])
    summary = build.compare(classes, center, {})
    summary['class_major'] = {str(k): v for k, v in summary['class_major'].items()}
    expected = {'kind': 'ant-reconstruction', 'original_center_command_verified': False,
                'archive': {'commit': release.COMMIT, **recipe.TAG}, 'pavlab': recipe.PAVLAB,
                'center': pins[vi.BINARY], 'ant_tools': tool_pins, 'image': ant.IMAGE, 'build_xml': script,
                'recipe': evidence, 'source_counts': [s['java'] for s in stages], 'comparison': summary,
                'different_classes': different}
    report = record(ant_dir / 'report.json', ANT_REPORT)
    for key, value in expected.items():
        if report[key] != value:
            raise ValueError(f'Ant 보관 기록과 입력·조립본 대조 실패: {key}')
    compared = modes(record(variants, VARIANTS), receipt, center, classes, different)
    selected = evidence['reconstruction']['dependencies']
    omitted = sorted(compiler['ivy'].keys() - {gav.split(':')[1] for gav in selected})
    return {
        'decision': 'HOLD', 'original_center_command_verified': False, 'recompiled': False,
        'original_compile_inputs': {'status': 'UNAVAILABLE', 'compiler': None, 'jdk': None,
                                    'bootclasspath': None, 'debug': None},
        'records_sha256': {'ant': ANT_REPORT, 'options': VARIANTS, 'receipt': rebuilt['receipt_sha256']},
        'git': {'commit': recovery['commit'], 'module_sha256': vi.MODULE_SHA256},
        'center': {key.name: pins[key] for key in (vi.POM, vi.SOURCES, vi.BINARY)},
        'packaging': {k: evidence['center'][k] for k in ('binary_manifest', 'sources_manifest')},
        'pavlab': {**recipe.PAVLAB, 'manifest': inputs['pavlab_manifest'],
                   'center_identical_classes': evidence['center']['pavlab_identical_classes'],
                   'resources_vs_git': Counter(evidence['center']['pavlab_vs_git'].values())},
        'release': {**expected['archive'], 'version': compiler['version'], 'module_pom': compiler['module_pom_version'],
                    'java_vs_center': inputs['java'], 'java_sha256': inputs['java_sha256'], 'batches': stages},
        'compile_dependencies': selected, 'ivy_omitted': omitted,
        'ant': {'image': ant.IMAGE, 'runtime_version_in_report': None,
                'prior_readme_observation': 'Linux aarch64, Temurin 1.8.0_504-b01',
                'tools': tool_pins, 'markers': markers,
                'build_xml': script, 'compiler_defaults': compiler['compiler_defaults'],
                'same_tree_and_difference_paths_as_full': True, 'different_classes': len(different)},
        'javac': {'version': verified['javac'], 'assembly_sha256': verified['sha256'], 'modes': compared},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT / 'build/phase9/12/pristine43')
    parser.add_argument('--repository', type=Path, default=ROOT / 'build/phase7/center')
    parser.add_argument('--historical', type=Path, default=release.WORK)
    parser.add_argument('--assembly', type=Path, default=ROOT / 'build/phase9/03')
    parser.add_argument('--deps', type=Path, default=ROOT / 'build/phase9/03/deps')
    parser.add_argument('--ant-dir', type=Path, default=ant.WORK)
    parser.add_argument('--variants', type=Path, default=options.WORK / 'options.json')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--home', nargs=2, type=Path, metavar=('BASE', 'OTHER'),
                      help='같은 업데이트·다른 공급자의 JDK 8 절대 경로 두 개. 로컬 Docker 이미지도 필요')
    mode.add_argument('--controls', nargs=2, type=Path, metavar=('BASE', 'OTHER'),
                      help='같은 업데이트·다른 공급자의 JDK 8 절대 경로 두 개. 컴파일러·실행 JDK·디버그 반복 대조')
    parser.add_argument('--ecj', type=Path, help='--controls용 Tomcat 9.0.125의 ecj-4.20.jar')
    args = parser.parse_args()
    homes, controls, ecj = args.home, args.controls, args.ecj
    del args.home, args.controls, args.ecj
    if ecj and not controls:
        parser.error('--ecj는 --controls와 함께 지정하세요.')
    try:
        result = audit(**vars(args))
        if homes:
            from .pairs import experiment
            result['paired'] = experiment(result, homes, args.repository, args.historical, args.deps, args.ant_dir)
            result['recompiled'] = True
        elif controls:
            from .pairs import compiler_controls
            result['controls'] = compiler_controls(result, controls, args.repository, args.historical, args.deps, ecj)
            result['recompiled'] = True
    except (OSError, KeyError, ValueError, BadZipFile, ParseError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'validation 0.9 입력 대조 실패: {exc}\n')
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
