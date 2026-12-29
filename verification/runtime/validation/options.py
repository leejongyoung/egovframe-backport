"""validation 0.9 소스와 컴파일 경로를 고정하고 javac 디버그 옵션만 바꿔 센터 클래스와 대조한다."""

import argparse
import json
import os
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from tools import jdks, validation_inputs as inputs
from tools.phase2 import ROOT
from . import build

WORK = ROOT / 'build/phase10/02'
MODES = {'full': ('-g',), 'default': (), 'none': ('-g:none',)}
FIELD = inputs.FIELD + '.class'
# javap가 참조 대상을 주석으로 표시한 명령의 풀 번호와 그 뒤의 정렬 공백만 비교에서 제외한다.
POOL_OPERAND = re.compile(r'^( +\d+: +\w+ +)#\d+(, +\d+)? +// ', re.MULTILINE)


def declarations(text):
    return [line for line in text.splitlines() if line.startswith('    descriptor:')
            or line.strip() and not line.startswith('   ')]


def difference(reference, actual):
    if reference == actual:
        return 'listing_equal'
    if declarations(reference) != declarations(actual):
        return 'declarations_differ'
    if POOL_OPERAND.sub(r'\1#\2 // ', reference) == POOL_OPERAND.sub(r'\1#\2 // ', actual):
        return 'pool_indices_only_in_listing'
    return 'code_listing_differs'


def listings(javap, classpath, paths, temp):
    names = [path[:-6].replace('/', '.') for path in paths]
    text = subprocess.check_output([javap, '-J-Dfile.encoding=UTF-8', '-J-Duser.language=en',
                                    '-p', '-s', '-constants', '-c', '-classpath', classpath, *names],
                                   cwd=temp, env={'JAVA_HOME': str(javap.parent.parent)}, encoding='utf-8')
    # switch 문의 닫는 괄호는 들여쓰기된다. 클래스 경계와 이진 이름을 모두 확인한다.
    for name, block in zip(names, text.removesuffix('\n}\n').split('\n}\n'), strict=True):
        if block.startswith('Compiled from '):
            block = block.partition('\n')[2]
        header = re.search(r'\b(?:class|interface) ([^ <]+)', block.partition('\n')[0])
        if not header or header[1] != name:
            raise ValueError(f'javap 출력 클래스 불일치: {name}')
        yield block


def analyze(javap, binary, classes, paths, temp):
    groups = defaultdict(list)
    if paths:
        reference = listings(javap, binary, paths, temp)
        actual = listings(javap, classes, paths, temp)
        for path, left, right in zip(paths, reference, actual, strict=True):
            groups[difference(left, right)].append(path)
    return groups


def experiment(repository, deps):
    if not os.environ.get('JAVA_HOME'):
        raise ValueError('JAVA_HOME에 JDK 8을 지정하세요.')
    javac = Path(os.environ['JAVA_HOME']).resolve() / 'bin/javac'
    version = jdks.version(javac, jdks.JAVAC)
    if jdks.major(version) != 8:
        raise ValueError('JAVA_HOME에 JDK 8이 필요합니다.')
    pins = inputs.pins(ROOT)
    sources, _ = inputs.unpack(inputs.checked(repository / inputs.SOURCES, pins[inputs.SOURCES]))
    binary = repository.resolve() / inputs.BINARY
    center, _ = inputs.unpack(inputs.checked(binary, pins[inputs.BINARY]))
    jars = list(build.dependencies(deps.resolve(), fetch=False))
    report = {'javac': version, 'source_sha256': pins[inputs.SOURCES]['sha256'],
              'center_sha256': pins[inputs.BINARY]['sha256'], 'center_field': inputs.fingerprint(center[FIELD]),
              'dependencies': {gav: sha for gav, _, sha in build.DEPENDENCIES}, 'modes': {}}
    WORK.mkdir(parents=True, exist_ok=True)
    for mode, flags in MODES.items():
        with TemporaryDirectory(dir=WORK) as folder:
            temp = Path(folder)
            batches = build.compile_sources(temp, javac, jars, sources, debug=flags)
            classes = temp / 'classes'
            files = {p.relative_to(classes).as_posix(): p.read_bytes() for p in classes.rglob('*.class')}
            summary = build.compare(files, center, {})
            matches = {name for name, data in files.items() if data == center[name]}
            if mode == 'full':
                baseline = matches
                report['batches'] = batches
                report['full_differences'] = analyze(javac.with_name('javap'), binary, classes,
                                                     sorted(files.keys() - matches), temp)
            report['modes'][mode] = {
                'flags': flags, 'classes': summary['classes'], 'class_major': summary['class_major'],
                'tree_sha256': summary['tree_sha256']['classes'], 'field': summary['field_checks'][FIELD],
                'identical_classes': len(matches), 'field_checks_identical': FIELD in matches,
                'identical_by_major': Counter(int.from_bytes(files[name][6:8], 'big') for name in matches),
                'gained_vs_full': sorted(matches - baseline), 'lost_vs_full': sorted(baseline - matches),
            }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, required=True, help='센터 0.9 기본·소스 JAR 저장소')
    parser.add_argument('--deps', type=Path, required=True, help='조립기가 준비한 컴파일 전용 의존성 캐시')
    args = parser.parse_args()
    try:
        result = experiment(args.repository, args.deps)
    except (OSError, BadZipFile, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'validation 컴파일 옵션 대조 실패: {exc}\n')
    print(json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
