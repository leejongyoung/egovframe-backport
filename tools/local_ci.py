"""현재 작업 트리의 사본에서 Catalog를 검사하고 선택적으로 Java 통합 시험을 실행한다."""

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from .catalog import ROOT
from .phase2 import CURRENT

BUILD = ROOT / 'build/phase13/02'
WORKFLOW = Path('.github/workflows/catalog.yml')
# 워크플로 변경 시 실행 목록과 필수 산출물을 함께 검토한다. YAML은 실행 입력이 아니다.
WORKFLOW_SHA256 = '19f06347ae1e2318412ab0ea8474059757c5a2aa761a097d9fdaa16f03ead707'


class Step(NamedTuple):
    command: str
    outputs: tuple[str, ...] = ()
    summary: bool = False


CATALOG = (
    Step('tools/catalog.py check'),
    Step('-m tools.phase2 check'),
    Step('-m tools.provenance check'),
    Step('-m tools.module_manifest --output build/phase8/10/modules.json', ('build/phase8/10/modules.json',)),
    Step('-m tools.reconcile --check'),
    Step('-m tools.reviews check'),
    Step('-m tools.platform_results check'),
    Step('-m tools.review_queue --output build/phase4/review-queue.csv --scope-output build/phase6/review-scope.csv',
         ('build/phase4/review-queue.csv', 'build/phase6/review-scope.csv')),
    Step('-m tools.review_coverage --output build/phase7/coverage.csv', ('build/phase7/coverage.csv',)),
    Step('-m tools.letter_review'),
    Step('-m tools.briefs'),
    Step('-m tools.document_reviews check'),
    Step('-m tools.submission --output build/phase5/submission.zip', ('build/phase5/submission.zip',)),
    Step('-m tools.publication --verify build/phase5/submission.zip'),
    Step('-m unittest discover -s tests'),
    Step('-m unittest verification.runtime.validation.test_build verification.runtime.validation.test_recipe '
         'verification.runtime.validation.test_options verification.runtime.fieldchecks.test_check '
         'verification.runtime.repro51.test_run verification.runtime.jpa-batch.test_replay '
         'verification.runtime.container.test_run verification.maven.test_maven'),
    Step('tools/catalog.py summary'),
    Step('-m tools.sbom --output build/sbom',
         ('build/sbom/managed-4.3.2.cdx.json', 'build/sbom/managed-5.1.0-Beta-2.cdx.json')),
    Step('-m tools.sbom_diff build/sbom/managed-4.3.2.cdx.json build/sbom/managed-5.1.0-Beta-2.cdx.json '
         '--output build/sbom/lines.md', ('build/sbom/lines.md',)),
    Step('-m tools.report --output build/reports/index.html --summary',
         ('build/reports/index.html', 'catalog.md'), summary=True),
)
JAVA = Step('-m tools.run_matrix --integrations', ('build/verification/run-*/summary.md',))


def catalog_parity(workflow, steps):
    # 고정한 Catalog의 단일 행, | 블록, 셸 줄 이음만 읽는다. 셸이나 YAML을 실행하지 않는다.
    text = workflow.replace('\r\n', '\n')
    joined = re.sub(r' \\\n +', ' ', text)
    commands = []
    for match in re.finditer(r'^(?:      - |        )run: (.*)$', joined, re.MULTILINE):
        value = match[1]
        if value == '|':
            block = re.match(r'(?:\n          [^\n]+)+', joined[match.end():])
            if not block:
                raise ValueError('Catalog run 블록 형식 오류')
            commands.extend(line.strip() for line in block[0].splitlines()[1:])
        else:
            commands.append(value)
    if len(commands) != len(steps):
        raise ValueError(f'Catalog 명령 수 불일치: Actions {len(commands)}, 로컬 {len(steps)}')

    uploads = []
    for index, (command, step) in enumerate(zip(commands, steps, strict=True), 1):
        redirect = ' >> "$GITHUB_STEP_SUMMARY"' if step.summary else ''
        if command != f'python3 {step.command}{redirect}':
            raise ValueError(f'Catalog 명령 불일치 ({index}): Actions {command}, 로컬 {step.command}{redirect}')
        args = command.split()
        outputs = [args[i + 1] for i, arg in enumerate(args[:-1]) if arg in ('--output', '--scope-output')]
        if args[1:3] == ['-m', 'tools.sbom']:
            directory, = outputs
            uploads.append(f'{directory}/managed-*.cdx.json')
            outputs = [f'{directory}/managed-{line}.cdx.json' for line in CURRENT]
        elif args[1:3] != ['-m', 'tools.submission']:  # 미제출 ZIP은 업로드하지 않는다.
            uploads.extend(outputs)
        if step.summary:
            outputs.append('catalog.md')
        if tuple(outputs) != step.outputs:
            raise ValueError(f'Catalog 산출물 불일치 ({index}): Actions 대응 {outputs}, 로컬 {step.outputs}')

    paths = re.findall(r'^          path: \|\n((?:            [^\n]+\n?)+)', text, re.MULTILINE)
    if len(paths) != 1 or sorted(paths[0].split()) != sorted(uploads):
        raise ValueError(f'Catalog 업로드 경로 불일치: 로컬 대응 {sorted(uploads)}')
    digest = hashlib.sha256(text.encode()).hexdigest()
    if digest != WORKFLOW_SHA256:
        raise ValueError('Catalog 변경: 실행 환경·권한·보관 정책을 다시 대조하세요.')
    return {'workflow_sha256': digest, 'commands': len(commands), 'upload_patterns': paths[0].split()}


def snapshot(work):
    names = subprocess.check_output(['git', '--no-optional-locks', 'ls-files', '-z', '--cached', '--others',
                                     '--exclude-standard', '--deduplicate', '--', '.', ':(exclude)build'], cwd=ROOT)
    digest = hashlib.sha256()
    for raw in sorted(names.split(b'\0')):
        if not raw:
            continue
        name = Path(os.fsdecode(raw))
        source = ROOT / name
        if source.resolve() != source or not source.is_file():
            raise ValueError(f'작업 트리의 일반 파일이 아닙니다: {name}')
        data = source.read_bytes()
        digest.update(raw + b'\0' + hashlib.sha256(data).digest())
        target = work / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(data)
    return digest.hexdigest()


def java_environment(work):
    for name in ('JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS', 'MAVEN_ARGS', 'MAVEN_OPTS', 'GRADLE_OPTS'):
        if os.environ.get(name):
            raise ValueError(f'{name} 설정이 없는 별도 빌드 환경이 필요합니다.')
    home = work.parent / 'home'
    home.mkdir()
    env = os.environ.copy()
    data = Path(env.get('XDG_DATA_HOME', Path.home() / '.local/share'))
    env.setdefault('MISE_DATA_DIR', str(data / 'mise'))
    # run_matrix는 Path.home()과 Maven 기본 저장소가 일치해야 한다.
    env.update(HOME=str(home), USERPROFILE=str(home), JAVA_TOOL_OPTIONS=f'-Duser.home="{home}"')
    return env


def artifact(work, pattern):
    files = list(work.glob(pattern))
    if (len(files) != 1 or files[0].resolve() != files[0] or not files[0].is_file()
            or not files[0].stat().st_size):
        raise ValueError(f'산출물 누락·중복·형식 오류: {pattern}')
    return files[0].relative_to(work).as_posix()


def execute(work, steps, records):
    records.extend({'command': step.command, 'status': 'not_run'} for step in steps)
    for step, row in zip(steps, records, strict=True):
        print(f'\n== python {step.command} ==', flush=True)
        start = time.monotonic()
        row['status'] = 'failed'
        try:
            tests = step.command.startswith('-m unittest ')
            result = subprocess.run([sys.executable, '-E', '-S', '-B', '-X', 'utf8', *step.command.split()],
                                    cwd=work, env=java_environment(work) if step == JAVA else None,
                                    stdout=subprocess.PIPE if step.summary else None,
                                    stderr=subprocess.PIPE if tests else None)
            row['exit'] = result.returncode
            if tests:
                text = result.stderr.decode('utf-8', errors='replace')
                print(text, file=sys.stderr, end='')
                match = re.search(r'^Ran (\d+) tests? in ', text, re.MULTILINE)
                row['tests'] = int(match[1]) if match else 0
            result.check_returncode()
            if tests and not row['tests']:
                raise ValueError('실행된 Python 시험이 없습니다.')
            if step.summary:
                with (work / 'catalog.md').open('xb') as stream:
                    stream.write(result.stdout)
            row['outputs'] = [artifact(work, pattern) for pattern in step.outputs]
            row['status'] = 'passed'
        finally:
            row['elapsed_ms'] = round((time.monotonic() - start) * 1000)


def run(integrations):
    if BUILD.resolve() != BUILD:
        raise ValueError('출력 경로에 링크를 사용할 수 없습니다.')
    BUILD.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix='run-', dir=BUILD))
    print(f'로컬 CI: {output.relative_to(ROOT)}', flush=True)
    summary = {'started_utc': datetime.now(UTC).isoformat(), 'python': platform.python_version(),
               'system': platform.system(), 'machine': platform.machine(), 'integrations': integrations,
               'status': 'failed', 'steps': []}
    work = output / 'work'
    try:
        summary['inputs_sha256'] = snapshot(work)
        summary['catalog_parity'] = catalog_parity((work / WORKFLOW).read_text(encoding='utf-8'), CATALOG)
        execute(work, CATALOG + ((JAVA,) if integrations else ()), summary['steps'])
        summary['status'] = 'passed'
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        summary['error'] = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        raise
    finally:
        with (output / 'summary.json').open('x', encoding='utf-8') as stream:
            json.dump(summary, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
    print(f'로컬 검사 통과: {(output / "summary.json").relative_to(ROOT)} · 배포 판단은 별도')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--integrations', action='store_true', help='Catalog 통과 후 Java 조합·통합 시험 추가')
    mode.add_argument('--check-parity', action='store_true', help='실행 없이 Catalog 명령·산출물 대응만 대조')
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        parser.error('Catalog와 같은 Python 3.12가 필요합니다.')
    try:
        if args.check_parity:
            print(json.dumps(catalog_parity((ROOT / WORKFLOW).read_text(encoding='utf-8'), CATALOG), indent=2))
        else:
            run(args.integrations)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'로컬 CI 실패: {exc}\n')


if __name__ == '__main__':
    main()
