"""4.3.2 원본 전체 반복의 두 소스 트리·컴파일 로그·기본 JAR을 다시 대조한다."""

import argparse
import csv
import hashlib
import json
import subprocess
import tempfile
import zlib
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from tools import cache, manifest_build, provenance, reactor43, repeat_build, repro_profile

from .build import BUILD, OBJECTS, ROOT
from .repeat import CENTER

MVC = f'org.egovframe.rte:{reactor43.MVC}:4.3.2'
ARMS = ('a', 'b')


def compile_inputs(log, sources):
    """컴파일 목표 호출과 실제 javac 입력 수를 구별한다. 실패한 MVC도 입력은 있다."""
    actual = {}
    project = None
    for line in log.splitlines():
        if match := reactor43.BUILD.fullmatch(line):
            project = match[1]
        elif line.startswith(('[INFO] Compiling ', '[INFO] No sources to compile')):
            if project in actual:
                raise ValueError(f'{project}: 컴파일 입력 기록 중복')
            actual[project] = line
    expected = {name: (f'[INFO] Compiling {count} source files with javac [debug parameters release 8] '
                       'to target/classes' if count else '[INFO] No sources to compile')
                for name, count in sources.items()}
    if actual != expected:
        raise ValueError('모듈별 원본 Java 수 또는 release 8 컴파일 기록 불일치')


def classify(report, receipt):
    """원본 전용 reactor 판정과 실제 산출물·저장된 집계를 서로 대조한다."""
    summary = report['summary']
    for arm in ARMS:
        summary[arm]['classes'] = 0
    missing = 0
    for saved in receipt['jars']:
        gav = saved['gav']
        pair = report['modules'][gav]
        name = gav.split(':')[1]
        for arm, side, build in zip(ARMS, ('left', 'right'), report['builds'], strict=True):
            generated = pair[arm] is not None
            if generated != (build['reactor']['projects'][name] == 'SUCCESS'):
                raise ValueError(f'{arm}: {gav} 빌드 결과와 기본 JAR 유무 불일치')
            if generated:
                classes = saved[side]['classes']
                if gav == repro_profile.VALIDATION and classes:
                    raise ValueError(f'{arm}: 원본 validation에 없는 클래스 보충')
                pair[arm]['classes'] = classes
                summary[arm]['classes'] += classes
        a, b = pair['a'], pair['b']
        if a is None or b is None:
            if gav != MVC:
                raise ValueError(f'{gav}: MVC 외 기본 JAR 누락')
            missing += 1
            status = 'missing-both' if a is b else 'missing-left' if a is None else 'missing-right'
            pair['diagnostic'] = 'RteFieldChecks.java:21,43 FieldChecks'
        else:
            status = 'identical' if a['sha256'] == b['sha256'] else 'different'
        if saved['status'] != status:
            raise ValueError(f'{gav}: 반복 판정 기록 불일치')
        pair['status'] = status
    compared = summary['expected'] - missing
    summary.update(compared=compared, different=compared - summary['identical'], missing=missing,
                   mvc=report['modules'][MVC]['status'])
    passed = all(b['exit'] == 0 for b in report['builds']) and summary['expected'] == summary['identical']
    if (receipt['passed'] is not passed or any(receipt[k] != summary[k] for k in
            ('expected', 'compared', 'different', 'identical', 'missing'))):
        raise ValueError('원본 반복 집계 또는 성공 여부 불일치')


def witness(work):
    raw = (work / 'result.json').read_bytes()
    receipt = json.loads(raw, object_pairs_hook=provenance.unique_object)
    identity, files = repeat_build.git_source('line43', OBJECTS)
    if 'validation' in receipt or any(receipt['source'][k] != v for k, v in identity.items()):
        raise ValueError('4.3.2 Git 원본 전체 반복 기록 필요')
    pins = {':'.join(p.gav): p for p in cache.runtime_pins(ROOT)
            if p.suffix == '.jar' and p.gav[2] in ('4.3.2', '0.9')}
    report = repro_profile.profile('line43', work, CENTER, pins)
    report['settings'].update(identity)
    report['receipt_sha256'] = hashlib.sha256(raw).hexdigest()
    modules = reactor43.projects(work / 'a/source/pom.xml')
    paths = {Path(path).parent.name: Path(path).parent for path in files if path.endswith('/pom.xml')}
    counts = Counter(path.split('/')[1] for path in files if '/src/main/java/' in path and path.endswith('.java'))
    sources = {name: counts[name] for name, kind in modules.items() if kind == 'jar'}
    report['java_sources'] = sources
    for arm, build in zip(ARMS, report['builds'], strict=True):
        source = work / arm / 'source'
        repeat_build.verify_source(source, files, built=True)
        raw = (work / arm / 'package.log').read_bytes()
        build['package_log_sha256'] = hashlib.sha256(raw).hexdigest()
        log = raw.decode('utf-8')
        # recovered=True는 validation 포함 전 프로젝트 성공이라는 로그 형식만 선택한다.
        # 원본 여부는 두 Git 트리·영수증과 validation JAR에서 별도로 확인한다.
        build['reactor'] = reactor43.verify(log, modules, recovered=build['exit'] == 0)
        compile_inputs(log, sources)
        targets = {p.gav[1]: source / paths[p.gav[1]] / 'target' / p.relative.name
                   for gav, p in pins.items() if report['modules'][gav][arm] is not None}
        manifest_build.executions(log.splitlines(), repro_profile.JAR_PLUGIN, targets)
    classify(report, receipt)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--work', type=Path, required=True, help='tools.repeat_build 원본 전체 작업 폴더')
    args = parser.parse_args(argv)
    try:
        report = witness(args.work.resolve(strict=True))
        output = BUILD / 'phase13/33'
        output.mkdir(parents=True, exist_ok=True)
        path = Path(tempfile.mkdtemp(dir=output, prefix='whole-')) / 'report.json'
        with path.open('xb') as stream:
            stream.write(provenance.encode(report))
    except (OSError, ValueError, KeyError, TypeError, csv.Error, ET.ParseError, BadZipFile, RuntimeError,
            subprocess.CalledProcessError, EOFError, zlib.error) as exc:
        parser.exit(2, f'4.3.2 원본 반복 근거 오류: {exc}\n')
    print(path.relative_to(ROOT))
    print(json.dumps(report['summary'], sort_keys=True))
    return int(not report['summary']['local_pass'])


if __name__ == '__main__':
    raise SystemExit(main())
