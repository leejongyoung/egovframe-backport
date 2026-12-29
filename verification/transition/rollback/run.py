"""공개 Boot 3.5.16 → 4.1.4 → 최초 3.5.16 실행 파일로 복귀한다. 운영 전환 판정은 HOLD다."""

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

from tools import upgrade_compatibility as upgrade
from verification.maven.run import check_versions, session
from verification.transition.run import ROOT

HERE = Path(__file__).resolve().parent
PACKAGE = 'org.egovframe.backport.consumer'


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


@dataclass(frozen=True)
class Release:
    folder: Path
    versions: list[str]
    classpath: str
    manifest: dict[str, str]


def inputs(folder, repo, jars):
    classes = folder / 'consumer/target/classes'
    files = [folder / 'office.properties', *sorted(classes.rglob('*.class'))]
    result = {path.relative_to(folder).as_posix(): sha256(path) for path in files}
    for jar in jars:
        result[jar.relative_to(repo).as_posix()] = sha256(jar)
    return result


def build(work, mvn, env, repo, online, name, boot):
    folder = work / name
    shutil.copytree(work / 'source', folder)
    shutil.copyfile(HERE / f'{name}.properties', folder / 'office.properties')
    settings = HERE / 'settings.xml'
    command = [mvn, '-B', '-V', '-ntp', '-s', settings, '-gs', settings, '-Dstyle.color=never',
               f'-Dmaven.repo.local={repo}', f'-Dboot.version={boot}', '-DincludeScope=runtime',
               '-Dmdep.outputFile=target/runtime.txt']
    if not online:
        command.append('-o')
    with (folder / 'compile.log').open('xb') as log:
        subprocess.run([*command, 'compile', 'org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath'],
                       cwd=folder / 'consumer', env=env, stdin=subprocess.DEVNULL,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    with (folder / 'compile.log').open(encoding='utf-8', errors='replace') as log:
        check_versions(log.read(2048), 'line51')

    read = upgrade.reader([repo], False)
    gav = upgrade.BOOT, 'spring-boot-dependencies', boot
    managed = upgrade.managed(read(gav, '.pom'), gav)
    if boot in upgrade.TARGETS:
        for key in upgrade.BOMS.values():
            read((*key, managed[key]), '.pom')
    versions = [boot, *(managed[key] for key in upgrade.BOMS.values())]
    target = folder / 'consumer/target'
    dependencies = (target / 'runtime.txt').read_text(encoding='utf-8').strip()
    jars = [Path(item) for item in dependencies.split(os.pathsep)]
    manifest = inputs(folder, repo, jars)
    (folder / 'sha256.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return Release(folder, versions, str(target / 'classes') + os.pathsep + dependencies, manifest)


def activate(work, release, stage, office, java, env, repo):
    # 별도 JVM에서 동일한 원장과 설정 경로를 쓰되 클래스 경로는 준비한 두 벌 중 하나만 사용한다.
    ledger = work / 'receipts.tsv'
    before = ledger.read_bytes()
    config = work / 'office.properties'
    shutil.copyfile(release.folder / config.name, config)
    observed = work / f'{stage}.tsv'
    command = [java, '-Dfile.encoding=UTF-8', '-cp', release.classpath, PACKAGE + '.ReceiptLedger', observed]
    with (work / f'{stage}.log').open('xb') as log:
        status = subprocess.run(command, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT).returncode
    lines = observed.read_text(encoding='utf-8').splitlines() if observed.is_file() else []
    loaded = lines[0].split('\t') if lines else []
    previous = before.decode('utf-8').splitlines()
    entry = f'{len(previous) + 1}\twriter\t{office} 접수: 변경 신청서\n'
    after = ledger.read_bytes()
    jars = [Path(item) for item in release.classpath.split(os.pathsep)[1:]]
    checks = {
        'versions': loaded == release.versions,
        'inputs': inputs(release.folder, repo, jars) == release.manifest,
        'config': sha256(config) == release.manifest[config.name],
        'history': bool(lines) and lines[1:] == previous,
        'receipt': after == before + entry.encode('utf-8'),
    }
    row = {'stage': stage, 'release': release.folder.name, 'exit': status, 'loaded': loaded,
           'checks': checks, 'before': hashlib.sha256(before).hexdigest(), 'after': hashlib.sha256(after).hexdigest(),
           'passed': status == 0 and all(checks.values())}
    print(json.dumps(row), flush=True)
    return row


def run(args):
    jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
    java = jdk / 'bin' / ('java.exe' if os.name == 'nt' else 'java')
    mvn = args.maven.resolve(strict=True) / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    base = ROOT.parents[1] / 'build/phase11/32'
    base.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(dir=base, prefix='run-'))
    print(work, flush=True)
    source = work / 'source'
    shutil.copytree(ROOT / 'consumer/src/main', source / 'consumer/src/main')
    shutil.copyfile(ROOT / 'pom.xml', source / 'pom.xml')
    shutil.copyfile(ROOT / 'consumer/pom.xml', source / 'consumer/pom.xml')
    shutil.copyfile(HERE / 'ReceiptLedger.java',
                    source / 'consumer/src/main/java' / PACKAGE.replace('.', '/') / 'ReceiptLedger.java')
    with session(base, 'public', jdk) as (env, repo):
        env.pop('MAVEN_BASEDIR')
        baseline = build(work, mvn, env, repo, args.online, 'baseline', '3.5.16')
        candidate = build(work, mvn, env, repo, args.online, 'candidate', '4.1.4')
        (work / 'receipts.tsv').touch(exist_ok=False)
        rows = [activate(work, baseline, 'before', 'Seoul', java, env, repo)]
        if rows[0]['passed']:
            try:
                rows.append(activate(work, candidate, 'switch', 'Busan', java, env, repo))
            finally:
                rows.append(activate(work, baseline, 'restore', 'Seoul', java, env, repo))
    (work / 'results.json').write_text(json.dumps(rows, indent=2) + '\n', encoding='utf-8')
    return int(len(rows) != 3 or not all(row['passed'] for row in rows)
               or any(a['after'] != b['before'] for a, b in zip(rows, rows[1:])))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--maven', type=Path, required=True, help='검증한 Maven 3.9.16 홈 (JAVA_HOME: JDK 17)')
    parser.add_argument('--online', action='store_true', help='컴파일에 필요한 Maven Central 조회 허용')
    args = parser.parse_args()
    try:
        return run(args)
    except (OSError, KeyError, ValueError, ET.ParseError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
