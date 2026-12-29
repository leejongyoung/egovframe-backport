"""4.3.2 서비스 대조군을 새로 실행하거나, 보관한 두 실행의 시험·클래스를 대조한다."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

from tools import phase2, provenance, runtime43_tests as runtime
from verification.runtime.native.run import PATCHES
from . import repeat


ROOT = phase2.ROOT
OUTPUT = ROOT / 'build/phase15/28'
UNITS = ('holder', 'mysql', 'mongodb', 'redis', 'cassandra')


def lifecycle(run, *, required=False):
    before, after, cleaned, removed = (run / name for name in
                                       ('network.before', 'network.after', 'cleaned', 'cleanup.removed'))
    evidence = (before, after, cleaned, removed)
    if run.is_symlink() or any(path.is_symlink() for path in evidence):
        raise ValueError('다른 실행의 정리 기록 참조 불가')
    ordered = required or any(run.is_relative_to(base) for base in
                              (OUTPUT, ROOT / 'build/phase14/15', ROOT / 'build/phase13/13'))
    if not ordered and not run.is_relative_to(ROOT / 'build/phase12/13') and not any(p.exists() for p in evidence):
        return None  # Phase 10 실행에는 컨테이너 점검 기록이 없다.
    prefix = cleaned.read_text(encoding='ascii').removesuffix('\n')
    snapshot = before.read_bytes()
    if not re.fullmatch(r'egov43-[0-9a-f]{24}', prefix) or snapshot != after.read_bytes():
        raise ValueError('서버 점검 전후 또는 정리 기록 불일치')
    ids = []
    for unit, row in zip(UNITS, snapshot.decode('ascii').splitlines(), strict=True):
        name, ident, running, mode, publish, ports = row.split()
        expected = 'none' if unit == 'holder' else 'container:' + ids[0]
        if (name != f'{prefix}-{unit}' or not re.fullmatch('[0-9a-f]{64}', ident) or ident in ids or
                (running, mode, publish, ports) != ('true', expected, 'false', 'none')):
            raise ValueError(f'{unit}: 컨테이너 실행·격리·정리 기록 불일치')
        ids.append(ident)
    containers = dict(zip(UNITS, ids))
    removal_order = None
    if ordered or removed.exists():
        removal_order = list(reversed(UNITS))
        expected = ''.join(f'{prefix}-{unit} {containers[unit]}\n' for unit in removal_order)
        if removed.read_bytes() != expected.encode('ascii'):
            raise ValueError('제거한 컨테이너 ID 또는 정리 순서 불일치')
    return {'prefix': prefix, 'containers': containers, 'cleaned': True, 'removal_order': removal_order}


def class_hashes(source):
    # repeat가 입력 지문을 확인한 루트 POM의 모듈만 읽는다. 시험 전용 모듈도 포함한다.
    hashes = {}
    for node in ET.parse(source / 'pom.xml').findall('modules/module', phase2.NS):
        module = source / node.text.strip()
        for directory in ('classes', 'test-classes'):
            root = module / 'target' / directory
            if root.resolve() != root:
                raise ValueError(f'{module.name}: 클래스 출력 경로 변경')
            for path in root.rglob('*'):
                if path.is_symlink():
                    raise ValueError(f'{module.name}: 클래스 출력에 심볼릭 링크 불가')
                if path.suffix == '.class' and path.is_file():
                    with path.open('rb') as stream:
                        hashes[path.relative_to(source).as_posix()] = hashlib.file_digest(stream, 'sha256').hexdigest()
    if not hashes:
        raise ValueError('비교할 클래스 출력 없음')
    return hashes


def compare(first, second, *, fresh=False, case_ids=False):
    result = repeat.compare(first, second, case_ids=case_ids)
    checks = [lifecycle(first / 'run'), lifecycle(second / 'run', required=fresh)]
    a, b = checks
    if a and b and (a['prefix'] == b['prefix'] or
                    set(a['containers'].values()).intersection(b['containers'].values())):
        raise ValueError('두 실행이 컨테이너를 공유함')
    left, right = (class_hashes(root / 'input/source43') for root in (first, second))
    for summary, check, hashes in zip(result['runs'], checks, (left, right), strict=True):
        summary.update(lifecycle=check, classes=len(hashes), class_tree_sha256=runtime.tree_sha256(hashes))
    result['isolated_repeat'] = all(check and check['removal_order'] for check in checks)
    result['class_changes'] = repeat.changes(left, right)
    result['paired_match'] = result['reproducible'] and not result['class_changes']
    return result


def save(path, data):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def execute(assembly):
    if OUTPUT.resolve() != OUTPUT:
        raise ValueError('실험 폴더에 심볼릭 링크 불가')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='services-', dir=OUTPUT))
    print('실험 폴더:', work.relative_to(ROOT), file=sys.stderr, flush=True)
    inputs = work / 'input'
    with (work / 'assembly.json').open('xb') as log:
        subprocess.run([sys.executable, '-B', '-m', 'tools.recovery43', '--prepare-only', '--work', inputs,
                        '--assembly', assembly / 'spring-modules-validation-0.9.jar',
                        '--receipt', assembly / 'receipt.json'], cwd=ROOT, stdout=log, check=True)
    source, repo = inputs / 'source43', inputs / 'maven43'
    surefire = 'org/apache/maven/surefire'
    subprocess.run(['rsync', '-a', '--ignore-existing', f'build/phase7/maven-control43/{surefire}/',
                    repo / surefire], cwd=ROOT, check=True)
    controls = ROOT / 'verification/runtime/controls'
    subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '--whitespace=error',
                    *(controls / f'{name}.patch' for name in PATCHES['line43'])], cwd=source,
                   env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(inputs)), check=True)
    save(work / 'inventory.json', runtime.report(source, 'services'))
    run = work / 'run'
    status = subprocess.run(['bash', 'verification/runtime/services/run.sh', source, repo, run],
                            cwd=ROOT, stdout=sys.stderr).returncode
    if status not in (0, 1) or (run / 'maven.status').read_bytes() != f'{status}\n'.encode():
        raise ValueError('서버 준비·실행·정리 또는 Maven 종료 코드 불일치')
    save(work / 'results.json', runtime.report(source, 'services', (run / 'maven.log').read_text(encoding='utf-8'), status))
    return work


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('first', type=Path, help='기준 실험 폴더')
    parser.add_argument('--case-ids', action='store_true', help='결과 조합별로 보고된 모든 사례 ID 포함')
    parser.add_argument('--verify', type=Path, help='두 보관 사본으로 전체 사례 대조표 재검증')
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--assembly', type=Path, help='새 실행에 쓸 조립 JAR·영수증 폴더')
    choice.add_argument('--against', type=Path, help='실행하지 않고 대조할 다른 실험 폴더')
    args = parser.parse_args(argv)
    if args.verify and not args.against:
        parser.error('--verify는 --against와 함께 사용하세요.')
    try:
        first = args.first.resolve(strict=True)
        second = execute(args.assembly.resolve(strict=True)) if args.assembly else args.against.resolve(strict=True)
        result = compare(first, second, fresh=bool(args.assembly),
                         case_ids=bool(args.case_ids or args.assembly or args.verify))
        if args.verify:
            provenance.verify(args.verify, result)
        if args.assembly:
            with (second / 'comparison.json').open('xb') as stream:
                stream.write(provenance.encode(result))
    except (OSError, ValueError, KeyError, ET.ParseError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'서비스 대조 실패: {exc}\n')
    sys.stdout.buffer.write(provenance.encode(result))
    return 0 if result['paired_match'] and result['both_complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
