"""34 · Beta-2 Logging 스타터로 공개 Boot 3.5.16 → 4.1.4 → 최초 3.5.16을 오프라인 대조한다.

JAVA_HOME은 JDK 17, --starters는 verification.transition.starters.run 실행 디렉터리다.
Logging만 실행한 결과도 받는다. Maven이나 웹 서버를 띄우지 않는다. 기존 소비자·원장
시험은 rollback.run으로 별도 실행한다. 센터 배포판·운영 데이터 복구 판정은 HOLD다.
"""

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import mkdtemp
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from tools import provenance
from tools.repeat_build import sha256
from verification.maven.run import session
from verification.transition.starters import run as starters

HERE = Path(__file__).resolve().parent
BASE = starters.BASE.parent / '34'
REPO = starters.BASE / 'public/repository'
JAR = 'trial-logging-1.jar'
PROBE = 'org.egovframe.backport.rollback.LoggingProbe'
FIELDS = ('java', 'boot', 'request_filter', 'trace_key', 'span_key', 'correlation')


def dependency_hash(jars):
    # 절대 경로 대신 전용 저장소 내 경로·파일 해시를 JVM에 넘기는 순서대로 묶는다.
    digest = hashlib.sha256()
    for jar in jars:
        digest.update(f'{sha256(jar)}  {jar.relative_to(REPO).as_posix()}\n'.encode())
    return digest.hexdigest()


@dataclass(frozen=True)
class Release:
    phase: str
    jar: Path
    config: Path
    dependencies: tuple[Path, ...]
    boot: Path
    expected: dict[str, str]
    hashes: dict[str, str]

    def classpath(self, jar):
        return os.pathsep.join(map(str, (jar, *self.dependencies)))


def release(root, row, request, prefix):
    phase = row['phase']
    module = root / phase / 'logging'
    target = module / 'target'
    jar = target / JAR
    config = HERE / f'logging-{phase}.properties'
    with ZipFile(jar) as archive:
        key = 'META-INF/spring.factories'
        if archive.read(key) != (module / 'src/main/resources' / key).read_bytes():
            raise ValueError(f'{phase}: JAR의 환경 후처리기 등록이 소스와 다릅니다.')
    paths = (target / 'classpath.txt').read_text(encoding='utf-8').strip().split(os.pathsep)
    dependencies = tuple(Path(path).resolve(strict=True) for path in paths)
    version = row['boot']
    boot = REPO / 'org/springframework/boot/spring-boot' / version / f'spring-boot-{version}.jar'
    if boot not in dependencies:
        raise ValueError(f'{phase}: Boot {version} 실행 JAR 누락')
    trace, span = prefix + 'Trace', prefix + 'Span'
    expected = dict(zip(FIELDS, ('17', version, request, trace, span, f'[%X{{{trace}:-}},%X{{{span}:-}}] '), strict=True))
    hashes = {'jar': row['jar_sha256'], 'config': sha256(config), 'dependencies': dependency_hash(dependencies)}
    return Release(phase, jar, config, dependencies, boot, expected, hashes)


def inputs(root):
    recorded = json.loads((root / 'results.json').read_bytes(), object_pairs_hook=provenance.unique_object)
    # 전체 실행에서 다른 모듈의 무수정 컴파일 실패를 이 시험의 성공이나 실패에 넣지 않는다.
    checked = starters.collect(root, ['logging'])
    rows = [row for row in recorded['runs'] if row['module'] == 'logging']
    if recorded['revision'] != checked['revision'] or rows != checked['runs']:
        raise ValueError('Logging 빌드 기록과 산출물이 다릅니다.')
    builds = {row['phase']: row for row in checked['runs'] if row['passed']}
    if not {'baseline', 'migrated'} <= builds.keys():
        raise ValueError('Logging 원본과 이행 사본 모두 패키징·시험 통과가 필요합니다.')
    baseline = release(root, builds['baseline'], 'true', 'office')
    migrated = release(root, builds['migrated'], 'false', 'review')
    if baseline.hashes['jar'] == migrated.hashes['jar']:
        raise ValueError('Logging 원본과 이행 JAR이 같습니다.')
    return baseline, migrated


def activate(work, java, env, stage, build, probe_hash):
    # 동일한 설치 경로의 실행 파일과 설정을 실제로 교체하고 매번 새 JVM을 띄운다.
    jar, config = work / JAR, work / 'logging.properties'
    shutil.copyfile(build.jar, jar)
    shutil.copyfile(build.config, config)
    output = work / f'{stage}.tsv'
    command = [java, '-Dfile.encoding=UTF-8', '-cp', 'classes' + os.pathsep + build.classpath(jar),
               PROBE, build.boot, output]
    with (work / f'{stage}.log').open('xb') as log:
        status = subprocess.run(command, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT).returncode
    values = output.read_text(encoding='utf-8').split('\t') if output.exists() else []
    loaded = dict(zip(FIELDS, values)) if len(values) == len(FIELDS) else {}
    hashes = {'jar': sha256(jar), 'config': sha256(config), 'dependencies': dependency_hash(build.dependencies)}
    checks = {'inputs': hashes == build.hashes, 'probe': starters.tree_digest(work / 'classes') == probe_hash,
              'settings': loaded == build.expected}
    row = {'stage': stage, 'release': build.phase, 'exit': status, 'loaded': loaded, 'sha256': hashes,
           'checks': checks, 'passed': status == 0 and all(checks.values())}
    print(json.dumps(row), flush=True)
    return row


def run(root):
    baseline, migrated = inputs(root)
    jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
    suffix = '.exe' if os.name == 'nt' else ''
    java, javac = (jdk / 'bin' / (name + suffix) for name in ('java', 'javac'))
    BASE.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(prefix='run-', dir=BASE))
    print(work, flush=True)
    with session(work, 'probe', jdk) as (env, _):
        command = [javac, '--release', '17', '-encoding', 'UTF-8', '-proc:none', '-d', 'classes',
                   '-cp', baseline.classpath(baseline.jar), HERE / 'LoggingProbe.java']
        with (work / 'compile.log').open('xb') as log:
            subprocess.run(command, cwd=work, env=env, stdin=subprocess.DEVNULL,
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        probe_hash = starters.tree_digest(work / 'classes')
        rows = [activate(work, java, env, 'before', baseline, probe_hash)]
        if rows[0]['passed']:
            try:
                rows.append(activate(work, java, env, 'switch', migrated, probe_hash))
            finally:
                rows.append(activate(work, java, env, 'restore', baseline, probe_hash))
    restored = (len(rows) == 3 and rows[-1]['passed'] and rows[-1]['sha256'] == rows[0]['sha256']
                and rows[-1]['loaded'] == rows[0]['loaded'])
    result = {'revision': starters.REVISION, 'probe_sha256': probe_hash, 'runs': rows, 'restored': restored,
              'passed': restored and all(row['passed'] for row in rows)}
    (work / 'results.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    return int(not result['passed'])


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     epilog='종료 0: 세 단계 통과, 1: 기동·설정·복구 불일치, 2: 입력·준비 오류')
    parser.add_argument('--starters', required=True, type=Path, help='Logging 빌드의 results.json을 포함한 실행 루트')
    args = parser.parse_args()
    try:
        return run(args.starters.resolve(strict=True))
    except (ValueError, OSError, KeyError, TypeError, ET.ParseError, BadZipFile, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
