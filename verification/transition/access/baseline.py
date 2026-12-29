"""센터 기준 두 계열의 검증 SBOM·JDK로 동일한 인가 메타데이터 소비자를 컴파일하고 실행한다."""

import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory, mkdtemp

from tools import classpath_parity, jdk_vendors, jdks, matrix

SOURCE = Path(__file__).resolve().parent / 'src/main/java/org/egovframe/backport/AccessConsumer.java'
BUILD = jdk_vendors.ROOT / 'build/phase11/29'
SECURITY = {'4.3.2': '5.8.16-egov.2', '5.1.0-Beta-2': '6.5.11-egov.2'}


def baseline(root, run, work):
    major = int(run.test_jdk)
    jdk = next((home for _, _, home in jdks.discover({major})), None)
    if not jdk:
        raise ValueError(f'JDK {major} 필요')
    with TemporaryDirectory(dir=work) as temp:
        folder = Path(temp)
        cp, _, size = jdk_vendors.dependencies(root, run, folder)
        env = {k: os.environ[k] for k in ('SYSTEMROOT', 'LANG', 'LC_ALL') if k in os.environ}
        env.update(HOME=temp, USERPROFILE=temp, TMPDIR=temp, TEMP=temp, TMP=temp, JAVA_HOME=str(jdk))
        opts = [f'-Duser.home={temp}', f'-Djava.io.tmpdir={temp}', '-Dfile.encoding=UTF-8']
        print(f'{run.line} · JDK {major} · JAR {size}개', flush=True)
        with (work / f'{run.line}.log').open('xb') as log:
            for command in (
                [jdk / 'bin/javac', *('-J' + opt for opt in opts), '-encoding', 'UTF-8', '-proc:none',
                 '-classpath', cp, '-d', folder, SOURCE],
                [jdk / 'bin/java', *opts, '-classpath', temp + os.pathsep + cp,
                 matrix.PACKAGE + 'AccessConsumer', SECURITY[run.line]],
            ):
                subprocess.run(command, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=log,
                               stderr=subprocess.STDOUT, timeout=20, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--parity', type=Path, required=True, help='기준 Maven 클래스 경로와 검증 SBOM이 있는 공통 시험 루트')
    args = parser.parse_args()
    try:
        BUILD.mkdir(parents=True, exist_ok=True)
        work = Path(mkdtemp(dir=BUILD, prefix='run-'))
        print(work, flush=True)
        plan = classpath_parity.plan()
        for line in SECURITY:
            run, = [r for r in plan if r.scope == 'baseline' and r.line == line]
            baseline(args.parity, run, work)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
