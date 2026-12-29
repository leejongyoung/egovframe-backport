"""현재 작업 트리의 사본에서 Catalog를 실행하거나 보관된 로컬 CI 결과를 재검증한다."""

import argparse
import csv
import hashlib
import io
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

if __name__ == '__main__':
    # -B는 쓰기만 막는다. 실행기의 프로젝트 모듈도 기존 캐시에서 읽지 않는다.
    sys.pycache_prefix = os.devnull

from . import catalog, module_manifest, provenance, report, review_coverage, review_queue, sbom, sbom_diff, submission
from .catalog import ROOT
from .phase2 import CURRENT

BUILD = ROOT / 'build/phase15/49'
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


def source_names(entries):
    # ls-files -t: '?'만 미추적 파일이다. 추적 중인 .github 등은 그대로 검사한다.
    for entry in entries:
        raw = entry[2:]
        parts = raw.split(b'/')
        if any(part.lower() == b'__pycache__' for part in parts):
            continue
        if raw.lower().endswith((b'.pyc', b'.pyo')):
            raise ValueError(f'독립 Python 바이트코드는 입력할 수 없습니다: {os.fsdecode(raw)}')
        if entry.startswith(b'? ') and any(part.startswith(b'.') for part in parts):
            raise ValueError(f'숨김 미추적 파일은 입력할 수 없습니다: {os.fsdecode(raw)}')
        yield raw


def inputs():
    names = subprocess.check_output(['git', '--no-optional-locks', 'ls-files', '-t', '-z', '--cached', '--others',
                                     '--exclude-standard', '--', '.', ':(exclude)build'], cwd=ROOT)
    return source_names(names.removesuffix(b'\0').split(b'\0'))


def retained_inputs(work, *, integrations=False):
    def fail(error):
        raise error

    outputs = {work / 'build'}
    if integrations:
        from .run_matrix import INTEGRATIONS

        project = work / 'verification'
        outputs.update((project / 'build', project / '.gradle'))
        outputs.update(project / name / 'target' for name in ('', *INTEGRATIONS))
    for folder, dirs, files in work.walk(on_error=fail):
        # 실행 중 생길 수 있는 실제 출력 경로만 제외한다. 다른 위치의 동명 폴더는 입력이다.
        dirs[:] = [name for name in dirs if folder / name not in outputs]
        if any(name.casefold() == '__pycache__' for name in dirs):
            raise ValueError(f'보관 사본의 Python 캐시: {folder.relative_to(work)}')
        for name in files:
            if folder != work or name != 'catalog.md':
                yield os.fsencode((folder / name).relative_to(work).as_posix())


def input_digest(root, names, *, copy_to=None):
    digest = hashlib.sha256()
    for raw in sorted(names):
        name = Path(os.fsdecode(raw))
        source = root / name
        if source.resolve() != source or not source.is_file():
            raise ValueError(f'작업 트리의 일반 파일이 아닙니다: {name}')
        data = source.read_bytes()
        digest.update(raw + b'\0' + hashlib.sha256(data).digest())
        if copy_to is not None:
            target = copy_to / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(data)
    return digest.hexdigest()


def python_environment():
    # run_matrix 등이 시작하는 하위 Python에도 같은 캐시 정책을 적용한다.
    env = {key: value for key, value in os.environ.items() if not key.startswith('PYTHON')}
    env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONPYCACHEPREFIX=os.devnull, PYTHONNOUSERSITE='1')
    return env


def java_environment(work):
    for name in ('JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS', 'MAVEN_ARGS', 'MAVEN_OPTS', 'GRADLE_OPTS'):
        if os.environ.get(name):
            raise ValueError(f'{name} 설정이 없는 별도 빌드 환경이 필요합니다.')
    home = work.parent / 'home'
    home.mkdir()
    env = python_environment()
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
    env = python_environment()
    python = [sys.executable, '-E', '-S', '-B', '-X', 'utf8', '-X', f'pycache_prefix={os.devnull}']
    records.extend({'command': step.command, 'status': 'not_run'} for step in steps)
    for step, row in zip(steps, records, strict=True):
        print(f'\n== python {step.command} ==', flush=True)
        start = time.monotonic()
        row['status'] = 'failed'
        try:
            tests = step.command.startswith('-m unittest ')
            result = subprocess.run([*python, *step.command.split()],
                                    cwd=work, env=java_environment(work) if step == JAVA else env,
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


def read_summary(path):
    if path.name != 'summary.json' or path.resolve() != path or not path.is_file():
        raise ValueError('실행 폴더의 summary.json 일반 파일을 지정하세요.')
    data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=provenance.unique_object)
    fields = {'started_utc', 'python', 'system', 'machine', 'integrations', 'status', 'steps',
              'inputs_sha256', 'catalog_parity'}
    if not isinstance(data, dict) or data.get('status') != 'passed' or data.keys() != fields:
        raise ValueError('로컬 CI 통과 요약이 아니거나 필드가 다릅니다.')
    if (not all(isinstance(data[key], str) and data[key].strip()
                for key in ('started_utc', 'system', 'machine', 'python', 'inputs_sha256'))
            or not re.fullmatch(r'3\.12\.[0-9]+', data['python'])
            or not re.fullmatch(r'[0-9a-f]{64}', data['inputs_sha256'])
            or not isinstance(data['integrations'], bool)):
        raise ValueError('실행 환경 또는 입력 지문 형식 오류')
    started = datetime.fromisoformat(data['started_utc'])
    if started.tzinfo != UTC or started.isoformat() != data['started_utc'] or started > datetime.now(UTC):
        raise ValueError('실행 시작 시각 오류')
    parity = catalog_parity((ROOT / WORKFLOW).read_text(encoding='utf-8'), CATALOG)
    if data['catalog_parity'] != parity or type(data['catalog_parity']['commands']) is not int:
        raise ValueError('현재 Catalog와 요약의 대조 기록이 다릅니다.')
    return data


def verify_steps(work, steps, records):
    if not isinstance(records, list) or len(records) != len(steps):
        raise ValueError('실행 단계 수 불일치')
    for step, row in zip(steps, records, strict=True):
        fields = {'command', 'status', 'exit', 'elapsed_ms', 'outputs'}
        if step.command.startswith('-m unittest '):
            fields.add('tests')
        if (not isinstance(row, dict) or row.keys() != fields or row['command'] != step.command
                or row['status'] != 'passed' or type(row['exit']) is not int or row['exit'] != 0
                or type(row['elapsed_ms']) is not int or row['elapsed_ms'] < 0
                or ('tests' in fields and (type(row['tests']) is not int or row['tests'] <= 0))):
            raise ValueError(f'실행 순서·통과 기록 오류: {step.command}')
        if row['outputs'] != [artifact(work, pattern) for pattern in step.outputs]:
            raise ValueError(f'필수 산출물 경로 불일치: {step.command}')


def csv_bytes(fields, rows):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(fields)
    writer.writerows(rows)
    return stream.getvalue().encode()


def catalog_products(work):
    # 보관한 명령이나 코드를 실행하지 않고 현재 생성기로 기대 바이트를 계산한다.
    yield 'build/phase8/10/modules.json', provenance.encode(module_manifest.manifest())
    data = report.load_data()
    current, _, notes, decisions = data
    candidates = sorted(catalog.select(current, 'core'),
                        key=lambda r: (r['project'], catalog.SEVERITIES.index(r['severity']), r['cve']))
    yield 'build/phase4/review-queue.csv', csv_bytes(
        review_queue.FIELDS, review_queue.review_rows(candidates, notes, decisions))
    yield 'build/phase6/review-scope.csv', csv_bytes(
        review_queue.SCOPE_FIELDS, review_queue.scope_rows(candidates, notes, decisions))
    counts = {line: Counter() for line in catalog.LINES}
    yield 'build/phase7/coverage.csv', csv_bytes(
        review_coverage.FIELDS, review_coverage.coverage_rows(ROOT, counts, detailed=True))
    yield 'build/phase5/submission.zip', submission.package(ROOT)
    for line, bom in sbom.managed(ROOT):
        yield f'build/sbom/managed-{line}.cdx.json', (json.dumps(bom, ensure_ascii=False, indent=2) + '\n').encode()
    inventories = (sbom_diff.load(work / f'build/sbom/managed-{line}.cdx.json') for line in CURRENT)
    yield 'build/sbom/lines.md', sbom_diff.report(*inventories)[0].encode()
    yield 'build/reports/index.html', ('\n'.join(report.dashboard(*data)) + '\n').encode()
    yield 'catalog.md', ('\n'.join(report.markdown(*data)) + '\n').replace('\n', os.linesep).encode()


def verify_products(work):
    expected = {name for step in CATALOG for name in step.outputs}
    for name, content in catalog_products(work):
        if name not in expected or (work / name).read_bytes() != content:
            raise ValueError(f'현재 입력과 산출물 내용 불일치: {name}')
        expected.remove(name)
    if expected or len(list(work.glob('build/sbom/managed-*.cdx.json'))) != len(CURRENT):
        raise ValueError('Catalog 산출물 목록 불일치')


def verify_results(work, summary):
    steps = CATALOG + ((JAVA,) if summary['integrations'] else ())
    verify_steps(work, steps, summary['steps'])
    digest = summary['inputs_sha256']
    retained = retained_inputs(work, integrations=summary['integrations'])
    if digest != input_digest(ROOT, inputs()) or digest != input_digest(work, retained):
        raise ValueError('현재 작업 트리·보관 사본·요약의 입력 지문 불일치')
    verify_products(work)
    if summary['integrations']:
        from . import classpath_parity, verification_summary

        output = work / summary['steps'][-1]['outputs'][0]
        text, passed = verification_summary.report(output.parent)
        if not passed or output.read_bytes() != text.encode():
            raise ValueError('Java 시험 결과·영수증·보고서 불일치')
        if not classpath_parity.report(output.parent, classpath_parity.plan())[1]:
            raise ValueError('Java 클래스 경로 대조 실패')


def verify(path):
    path = path.absolute()
    summary = read_summary(path)
    verify_results(path.parent / 'work', summary)
    print(f'로컬 CI 재검증 통과: {len(summary["steps"])}단계 · 배포 판단은 별도')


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
        summary['inputs_sha256'] = input_digest(ROOT, inputs(), copy_to=work)
        summary['catalog_parity'] = catalog_parity((work / WORKFLOW).read_text(encoding='utf-8'), CATALOG)
        execute(work, CATALOG + ((JAVA,) if integrations else ()), summary['steps'])
        verify_results(work, summary)
        summary['status'] = 'passed'
    except (OSError, ValueError, csv.Error, RuntimeError, subprocess.CalledProcessError) as exc:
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
    mode.add_argument('--verify', type=Path, metavar='SUMMARY', help='재실행 없이 기존 summary.json과 필수 산출물 대조')
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        parser.error('Catalog와 같은 Python 3.12가 필요합니다.')
    try:
        if args.check_parity:
            print(json.dumps(catalog_parity((ROOT / WORKFLOW).read_text(encoding='utf-8'), CATALOG), indent=2))
        elif args.verify is not None:
            verify(args.verify)
        else:
            run(args.integrations)
    except (OSError, ValueError, csv.Error, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'로컬 CI 실패: {exc}\n')


if __name__ == '__main__':
    main()
