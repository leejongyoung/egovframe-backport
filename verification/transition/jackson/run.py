"""Beta-2의 실제 MVC 처리기와 같은 소비자 시험을 Jackson 2·3에서 오프라인으로 대조한다."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import mkdtemp
import xml.etree.ElementTree as ET

from verification.maven.run import check_versions, session
from verification.transition.starters.run import REVISION, check_reports, parent_pom

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2] / 'build/phase12/32'
PACKAGE = Path('org/egovframe/rte')
SOURCES = {
    'Foundation/org.egovframe.rte.fdl.cmmn': [
        PACKAGE / 'fdl/cmmn/exception' / f'{name}.java'
        for name in ('BaseException', 'EgovBizException', 'EgovErrorMessage', 'FdlException')
    ],
    'Presentation/org.egovframe.rte.ptl.mvc': [PACKAGE / 'ptl/mvc/bind/exception/EgovRestExceptionHandler.java'],
}


def sources(objects):
    env = dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='')
    files = {}
    for module, paths in SOURCES.items():
        for path in paths:
            blob = f'{REVISION}:{module}/src/main/java/{path.as_posix()}'
            files[path] = subprocess.check_output(
                ['git', '--no-replace-objects', '--git-dir', objects, 'cat-file', 'blob', blob], env=env)
    return files


def prepare(work, boot, files, phase):
    module = work / phase / 'jackson'
    java = module / 'src/test/java'
    shutil.copytree(HERE / 'src/test/java', java)
    shutil.copyfile(HERE / 'pom.xml', module / 'pom.xml')
    (module.parent / 'pom.xml').write_bytes(parent_pom(boot))
    for path, data in files.items():
        dest = java / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as stream:
            stream.write(data)
    # 기준 사본에서만 ObjectMapper의 패키지를 바꾼다. 처리기와 시험 단언은 두 판이 같다.
    if boot == '3.5.16':
        test = java / 'org/egovframe/backport/jackson/JacksonContractTest.java'
        text = test.read_text(encoding='utf-8')
        current = 'import tools.jackson.databind.ObjectMapper;'
        if text.count(current) != 1:
            raise ValueError('Jackson 3 ObjectMapper import가 달라졌습니다.')
        test.write_text(text.replace(current, 'import com.fasterxml.jackson.databind.ObjectMapper;'), encoding='utf-8')
    return module


def run(args):
    mvn = args.maven.resolve(strict=True) / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    settings = mvn.parents[1] / 'conf/settings.xml'
    jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
    tail = [path.resolve(strict=True) for path in args.repository]
    if any(not path.is_dir() or ',' in str(path) for path in tail):
        raise ValueError('쉼표가 없는 로컬 저장소 디렉터리를 지정하세요.')
    files = sources(args.objects.resolve(strict=True))
    BASE.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(dir=BASE, prefix='run-'))
    print(work, flush=True)
    rows = []
    with session(work, 'public', jdk) as (env, repo):
        env.pop('MAVEN_BASEDIR')
        command = [mvn, '-o', '-B', '-ntp', '-V', '-s', settings, '-gs', settings, '-Dstyle.color=never',
                   f'-Dmaven.repo.local={repo}', '-Dmaven.repo.local.tail=' + ','.join(map(str, tail))]
        for phase, boot in (('baseline', '3.5.16'), ('default', '4.1.4'), ('explicit-type', '4.1.4')):
            module = prepare(work, boot, files, phase)
            explicit = str(phase == 'explicit-type').lower()
            log = module.parent / 'maven.log'
            with log.open('xb') as stream:
                code = subprocess.run([*command, f'-Dtrial.explicit-type={explicit}', 'clean', 'test'],
                                      cwd=module, env=env, stdin=subprocess.DEVNULL,
                                      stdout=stream, stderr=subprocess.STDOUT).returncode
            with log.open(encoding='utf-8', errors='replace') as stream:
                check_versions(stream.read(2048), 'line51')
            reports = module / 'target/surefire-reports'
            counts = check_reports(module, boot) if reports.exists() else None
            for xml in reports.glob('TEST-*.xml'):
                flag = ET.parse(xml).find("properties/property[@name='trial.explicit-type']")
                if flag is None or flag.get('value') != explicit:
                    raise ValueError(f'{phase}: 오류 응답 설정과 실제 시험 JVM이 다릅니다.')
            passed = code == 0 and counts is not None and not any(counts[k] for k in ('failures', 'errors', 'skipped'))
            row = {'boot': boot, 'phase': phase, 'exit': code, 'counts': counts, 'passed': passed}
            rows.append(row)
            print(json.dumps(row), flush=True)
    (work / 'results.json').write_text(json.dumps({'revision': REVISION, 'runs': rows}, indent=2) + '\n', encoding='utf-8')
    return int(not all(row['passed'] for row in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--maven', type=Path, required=True, help='Maven 3.9.16 홈')
    parser.add_argument('--objects', type=Path, required=True, help='Beta-2 커밋이 있는 로컬 Git 객체 저장소')
    parser.add_argument('--repository', type=Path, required=True, action='append', help='읽기 전용 Maven 캐시(반복 가능)')
    args = parser.parse_args()
    try:
        return run(args)
    except (OSError, KeyError, ValueError, ET.ParseError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
