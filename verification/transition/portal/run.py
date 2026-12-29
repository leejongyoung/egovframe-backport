"""같은 업무 포털을 두 공개 Boot BOM과 각각의 실제 시험 스타터로 빌드한다."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import mkdtemp
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from tools import phase2, provenance, upgrade_compatibility as upgrade
from tools.repeat_build import sha256
from verification.maven.run import check_versions, session
from verification.transition.starters import run as starters

HERE = Path(__file__).resolve().parent
BASE = phase2.ROOT / 'build/phase13/portal'
PHASES = {key: starters.PHASES[key] for key in ('baseline', 'migrated')}
GROUP = Path('org/egovframe/backport')


def trial_inputs(folder):
    source = folder.resolve(strict=True)
    if source.parent != starters.BASE or not source.name.startswith('run-'):
        raise ValueError('네 스타터 실행 디렉터리를 지정하세요.')
    result = starters.verify(source)
    packages = {phase: {} for phase in PHASES}
    for row in result['runs']:
        if row['phase'] not in packages:
            continue  # 무수정 단계는 test-compile까지만 수행하므로 포장한 JAR이 없다.
        if not row['passed'] or not row['jar_sha256']:
            raise ValueError('두 판의 네 스타터 패키징 및 시험 통과가 필요합니다.')
        packages[row['phase']][row['module']] = row['jar_sha256']
    return source, packages


def stage_starters(source, repository):
    # 두 판의 GAV는 같지만 바이트가 다르다. 전용 저장소 외부에 install하지 않는다.
    def place(path, name, suffix):
        target = repository / GROUP / name / '1' / f'{name}-1.{suffix}'
        if target.exists():
            if sha256(target) != sha256(path):
                raise ValueError(f'같은 좌표의 다른 시험 파일: {target}. 기존 실행의 캐시를 분리하세요.')
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)

    place(source / 'pom.xml', 'transition', 'pom')
    for name in starters.SOURCES:
        artifact = f'trial-{name}'
        place(source / name / 'pom.xml', artifact, 'pom')
        place(source / name / 'target' / f'{artifact}-1.jar', artifact, 'jar')


def check_war(module, packages, boot):
    target = module / 'target'
    war = target / 'portal-1.war'
    with ZipFile(war) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('WAR에 중복 경로가 있습니다.')
        expected = {f'WEB-INF/lib/trial-{name}-1.jar': packages[name] for name in starters.SOURCES}
        if {p for p in names if p.startswith('WEB-INF/lib/trial-')} != expected.keys():
            raise ValueError('WAR 스타터 구성 불일치')
        for path, digest in expected.items():
            with archive.open(path) as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                    raise ValueError(f'WAR와 시험 스타터 불일치: {path}')
        if archive.read('META-INF/maven/org.egovframe.backport/portal/pom.xml') != (module / 'pom.xml').read_bytes():
            raise ValueError('WAR 내장 POM 불일치')
        classes = target / 'classes'
        files = {p.relative_to(classes).as_posix() for p in classes.rglob('*') if p.is_file()}
        if ('org/egovframe/backport/portal/PortalApplication.class' not in files or
                {p.removeprefix('WEB-INF/classes/') for p in names
                 if p.startswith('WEB-INF/classes/') and not p.endswith('/')} != files):
            raise ValueError('WAR 포털 클래스·리소스 누락 또는 추가')
        for item in files:
            if archive.read('WEB-INF/classes/' + item) != (classes / item).read_bytes():
                raise ValueError(f'WAR 내용 불일치: {item}')
        if f'WEB-INF/lib/spring-boot-{boot}.jar' not in names:
            raise ValueError('WAR Boot 버전 불일치')
    return sha256(war)


def collect(work, source, packages):
    src_hash = starters.tree_digest(HERE / 'src')
    runs = []
    for phase, boot in PHASES.items():
        module = work / phase / 'portal'
        if ((module.parent / 'pom.xml').read_bytes() != starters.parent_pom(boot)
                or (module / 'pom.xml').read_bytes() != (HERE / 'pom.xml').read_bytes()
                or starters.tree_digest(module / 'src') != src_hash):
            raise ValueError(f'{phase}: 포털 소스·POM 불일치')
        log = (module / 'maven.log').read_text(encoding='utf-8', errors='replace')
        check_versions(log[:2048], 'line51')
        if ((module / 'exit.txt').read_text().strip() != '0'
                or [line for line in log.splitlines() if line.startswith('[INFO] BUILD ')] != ['[INFO] BUILD SUCCESS']
                or ':war (default-war) @ portal ---' not in log or ':test (default-test) @ portal ---' not in log):
            raise ValueError(f'{phase}: WAR 빌드·시험 기록 불일치')
        repo = BASE / phase / 'repository'
        read = upgrade.reader([repo], False)
        read((upgrade.BOOT, 'spring-boot-dependencies', boot), '.pom')
        read((upgrade.BOOT, 'spring-boot-autoconfigure', boot), '.jar')
        counts = starters.check_reports(module, boot)
        digest = check_war(module, packages[phase], boot)
        runs.append({'phase': phase, 'boot': boot, 'counts': counts, 'war_sha256': digest,
                     'passed': not any(counts[k] for k in ('skipped', 'failures', 'errors'))})
    return {'revision': starters.REVISION, 'starters': source.name, 'src_sha256': src_hash, 'runs': runs}


def verify(path):
    recorded = json.loads((path / 'results.json').read_bytes(), object_pairs_hook=provenance.unique_object)
    if not isinstance(recorded, dict) or not isinstance(recorded.get('starters'), str):
        raise ValueError('포털 스타터 실행 식별자가 없습니다.')
    source, packages = trial_inputs(starters.BASE / recorded['starters'])
    evidence = collect(path, source, packages)
    if provenance.encode(recorded) != provenance.encode(evidence):
        raise ValueError('포털 영수증과 재계산 결과 불일치')
    return evidence


def build(args):
    source, packages = trial_inputs(args.starters)
    mvn = args.maven.resolve(strict=True) / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    settings = mvn.parents[1] / 'conf/settings.xml'
    jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
    BASE.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(dir=BASE, prefix='run-'))
    print(work, flush=True)
    failed = False
    for phase, boot in PHASES.items():
        module = work / phase / 'portal'
        shutil.copytree(HERE / 'src', module / 'src')
        shutil.copyfile(HERE / 'pom.xml', module / 'pom.xml')
        (module.parent / 'pom.xml').write_bytes(starters.parent_pom(boot))
        with session(BASE, phase, jdk) as (env, repo):
            env.pop('MAVEN_BASEDIR')
            stage_starters(source / phase, repo)
            cmd = [mvn, '-B', '-ntp', '-V', '-s', settings, '-gs', settings, '-Dstyle.color=never',
                   f'-Dmaven.repo.local={repo}', '-DincludeScope=test', '-Dmdep.outputFile=target/classpath.txt']
            if not args.online:
                cmd.append('-o')
            with (module / 'maven.log').open('xb') as log:
                code = subprocess.run([*cmd, 'clean', 'verify', starters.CLASSPATH], cwd=module, env=env,
                                      stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT).returncode
            (module / 'exit.txt').write_text(f'{code}\n', encoding='ascii')
            print(f'{phase} Boot {boot}: Maven {code} · {module / "maven.log"}', flush=True)
            failed |= code != 0
    if failed:
        return work, None
    result = collect(work, source, packages)
    (work / 'results.json').write_bytes(provenance.encode(result))
    return work, result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--verify', type=Path, help='기존 통합 실행 폴더를 오프라인 재대조')
    mode.add_argument('--maven', type=Path, help='Maven 3.9.16 홈')
    parser.add_argument('--starters', type=Path, help='기준·무수정·이행 스타터 실행 폴더')
    parser.add_argument('--online', action='store_true', help='최초 실행 시 Maven 공개 의존성 조회 허용')
    args = parser.parse_args()
    if args.verify and (args.starters or args.online) or args.maven and not args.starters:
        parser.error('--maven과 --starters를 함께 지정하거나 --verify만 지정하세요.')
    try:
        if args.verify:
            result = verify(args.verify)
        else:
            _, result = build(args)
        if result is None:
            return 1
        for row in result['runs']:
            print(json.dumps(row))
        return int(not all(row['passed'] for row in result['runs']))
    except (ValueError, KeyError, OSError, BadZipFile, ET.ParseError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
