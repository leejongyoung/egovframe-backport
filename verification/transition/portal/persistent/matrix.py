"""같은 두 WAR에 대해 JDK별로 외부 Tomcat을 준비하고 DB별 독립 시험을 병렬 실행한다."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import mkdtemp

from tools import jdks, provenance
from . import war
from .run import binding, read

JDKS = (21, 25)


def exercise(root, majors, names, *, base, trial, collect, variants=((),)):
    root = root.resolve(strict=True)
    hashes = binding(root)
    homes = {}
    for major, _, jdk in jdks.discover(majors):
        homes.setdefault(major, jdk)
        if len(homes) == len(majors):
            break
    if missing := set(majors) - homes.keys():
        raise ValueError(f'필요한 JDK 미확인: {sorted(missing)}')
    base.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(prefix='run-', dir=base))
    print(work, flush=True)
    # 각 DB에는 별도 네트워크·컨테이너를 쓴다. 같은 DB의 여러 시나리오는 겹치지 않는다.
    with ThreadPoolExecutor(max_workers=len(names)) as pool:
        for major in majors:
            jdk = homes[major]
            launches = war.prepare(root, work / str(major), jdk, hashes)
            for variant in variants:
                tasks = [pool.submit(trial, work, (major, name, *variant), jdk, launches, hashes) for name in names]
                for task in tasks:
                    task.result()
    result = collect(work, root, hashes)
    (work / 'receipt.json').write_bytes(provenance.encode(result))
    return result


def verify(path, run, collect):
    try:
        root = run.resolve(strict=True)
        result = collect(path, root, binding(root))
        if provenance.encode(read(path / 'receipt.json')) != provenance.encode(result):
            raise ValueError('전환 시험 영수증과 재집계 불일치')
        return result
    except (OSError, KeyError, TypeError, IndexError) as exc:
        raise ValueError(f'전환 시험 근거 누락 또는 형식 오류: {exc}') from exc
