"""JDK 17로 빌드한 포털 두 판을 JDK 17·21·25에서 각각 기동하고 로그인을 확인한다."""

import argparse
from http.client import HTTPException
from itertools import product
from pathlib import Path
from subprocess import SubprocessError
from tempfile import TemporaryDirectory

from tools import jdk_vendors, jdks, provenance
from . import parity, rollback, run as portal

MAJORS = (17, 21, 25)


def installations():
    found = {}
    for major, _, home in jdks.discover(MAJORS):
        if major in found:
            continue
        # java.home도 실제 실행 파일의 설치 경로와 대조하되 개인 경로는 기록하지 않는다.
        home, runtime = jdk_vendors.probe(home)
        del runtime['java.home']
        found[major] = home, runtime
        if len(found) == len(MAJORS):
            return found
    raise ValueError(f'필요한 JDK 미확인: {sorted(set(MAJORS) - found.keys())}')


def check(rows):
    inputs = {}
    for (major, phase), row in zip(product(MAJORS, portal.PHASES), rows, strict=True):
        if row['phase'] != phase or jdks.major(row['runtime']['java.version']) != major:
            raise ValueError(f'JDK {major} / {phase}: 실행 JVM 또는 포털 판 불일치')
        expected = {'username': 'editor', 'role': 'EDITOR', 'boot': portal.PHASES[phase]}
        if row['me'] != expected:
            raise ValueError(f'JDK {major} / {phase}: /api/me 사용자·권한·Boot 불일치')
        if inputs.setdefault(phase, row['sha256']) != row['sha256']:
            raise ValueError(f'JDK {major} / {phase}: JDK 교체 중 클래스·설정·의존성 변경')
    if inputs['baseline']['dependencies'] == inputs['migrated']['dependencies']:
        raise ValueError('기준판과 이행판의 의존성 미전환')
    if len({row['pid'] for row in rows}) != len(rows):
        raise ValueError('JVM 프로세스 식별자 중복')


def exercise(root, work):
    root = root.resolve(strict=True)
    evidence = parity.compare(root)
    homes = installations()
    rows = []
    for major, phase in product(MAJORS, portal.PHASES):
        home, runtime = homes[major]
        try:
            row = rollback.activate(root, home, work, f'jdk-{major}-{phase}', phase)
        except (OSError, HTTPException, ValueError) as exc:
            raise ValueError(f'JDK {major} / {phase}: {exc}') from exc
        rows.append({**row, 'runtime': runtime})
    check(rows)
    return {'revision': evidence['revision'], 'run': root.name, 'src_sha256': evidence['src_sha256'],
            'war_sha256': {r['phase']: r['war_sha256'] for r in evidence['runs']},
            'runs': rows, 'release': 'HOLD'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', type=Path, required=True, help='기준판·이행판을 함께 빌드한 포털 실행 폴더')
    parser.add_argument('--output', type=Path, required=True, help='새 JSON 파일 (기존 파일 덮어쓰기 금지)')
    args = parser.parse_args(argv)
    try:
        if args.output.exists():
            raise ValueError('새 출력 파일을 지정하세요.')
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.output.parent) as folder:
            result = exercise(args.run, Path(folder))
        with args.output.open('xb') as stream:
            stream.write(provenance.encode(result))
    except (OSError, SubprocessError, KeyError, ValueError) as exc:
        parser.error(str(exc))
    for row in result['runs']:
        print(f"JDK {row['runtime']['java.version']} · {row['phase']} Boot {row['me']['boot']} · 로그인 확인 · HOLD")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
