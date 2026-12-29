"""보관한 MVC 대조군의 두 Validation JAR 순서만 바꿔 javac 8의 FieldChecks 로드를 추적한다."""

import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
from tempfile import mkdtemp
from zipfile import BadZipFile, ZipFile

from tools import jdks, recovery43, validation_inputs as inputs
from tools.phase2 import ROOT
from verification.runtime.fieldchecks import assemble, check
from verification.runtime.mvc43.run import BUILD, check_mvc_inputs

MEMBER = inputs.FIELD + '.class'
ORDERS = {'center': ('center',), 'subset': ('subset',),
          'center-first': ('center', 'subset'), 'subset-first': ('subset', 'center'), 'missing': ()}


def loaded(text, paths):
    # JDK 기본 경로 뒤에 지정한 의존성이 같은 순서로 있어야 한다.
    lines = text.splitlines()
    prefix = '[search path for class files: '
    search = [line[len(prefix):-1].split(',') for line in lines if line.startswith(prefix) and line.endswith(']')]
    if len(search) != 1 or search[0][-len(paths):] != paths:
        raise ValueError('javac 클래스 검색 순서 불일치')
    # javac 8은 일반 파일과 달리 ZIP 항목을 archive(member)로 출력한다.
    rows = [line for line in lines if line.startswith('[loading ') and MEMBER in line]
    entry = f'{paths[0]}({MEMBER})'
    allowed = {f'[loading {entry}]', f'[loading ZipFileIndexFileObject[{entry}]]',
               f'[loading ZipFileObject[{entry}]]'}
    if len(rows) != 1 or rows[0] not in allowed:
        raise ValueError(f'javac FieldChecks 로드 출처 불일치: {rows}')
    return rows[0]


def providers(run, pins):
    result = {}
    for name, pin in (('center', pins[inputs.BINARY]), ('subset', assemble.SUBSET)):
        path = run / name / 'maven' / inputs.BINARY
        with ZipFile(BytesIO(inputs.checked(path, pin))) as jar:
            field = inputs.fingerprint(jar.read(MEMBER))
        result[name] = {'path': str(path), **pin, 'member': MEMBER, 'class': field}
    if result['center']['class'] == result['subset']['class']:
        raise ValueError('서로 다른 FieldChecks 클래스 필요')
    return result


def diagnose(run, work, javac):
    pins = inputs.pins(ROOT)
    source = run / 'center/source43'
    check_mvc_inputs(source, pins)
    archives = providers(run, pins)
    deps = [check.prepare(run / 'center/maven', pin, False) for pin in (*check.dependencies(), check.MVC_LOG)]
    sources = [source / relative for relative in check.MVC]
    expected = {relative.relative_to(recovery43.MVC_SOURCE).with_suffix('.class').as_posix()
                for relative in check.MVC}
    empty = work / 'empty'
    if javac:
        empty.mkdir()
    if any(empty.iterdir()):
        raise ValueError('격리용 빈 디렉터리 필요')
    results = {}
    for label, order in ORDERS.items():
        directory = work / label
        out = directory / 'classes'
        paths = [archives[name]['path'] for name in order] + list(map(str, deps))
        classpath = os.pathsep.join(paths)
        options = ['-J-Duser.language=en', '-J-Duser.country=US', '-verbose' if order else '-XDrawDiagnostics',
                   '-encoding', 'UTF-8', '-proc:none', '-sourcepath', empty, '-extdirs', empty,
                   '-endorseddirs', empty, '-classpath', classpath, '-d', out, *sources]
        log = directory / 'javac.log'
        status = directory / 'exit.txt'
        if javac:
            out.mkdir(parents=True)
            with log.open('xb') as stream:
                code = subprocess.run([javac, *options], cwd=work, env={'JAVA_HOME': str(javac.parent.parent)},
                                      stdout=stream, stderr=subprocess.STDOUT).returncode
            status.write_text(f'{code}\n')
        code = int(status.read_text())
        raw = log.read_bytes()
        text = raw.decode()
        files = {p.relative_to(out).as_posix(): inputs.fingerprint(p.read_bytes()) for p in out.rglob('*.class')}
        row = {'exit': code, 'options': list(map(str, options)), 'log': inputs.fingerprint(raw), 'outputs': files}
        if order:
            if code or files.keys() != expected:
                raise ValueError(f'MVC 두 클래스 컴파일 실패: {log}')
            first = archives[order[0]]
            row.update(loaded=loaded(text, paths), provider=order[0],
                       archive_sha256=first['sha256'], class_sha256=first['class']['sha256'])
            if results and files != results['center']['outputs']:
                raise ValueError(f'MVC 출력 바이트 불일치: {label}')
        else:
            check.require_missing_parent(code, text)
            if files:
                raise ValueError('Validation 제외 대조에서 MVC 클래스 생성')
        results[label] = row
    if javac:
        check_mvc_inputs(source, pins)
        providers(run, pins)
    return {'decision': 'HOLD', 'javac': check.JAVAC, 'archives': archives, 'runs': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True, help='center·subset을 보관한 MVC 대조 디렉터리')
    parser.add_argument('--verify', type=Path, help='재컴파일 없이 진단 디렉터리 대조')
    args = parser.parse_args()
    try:
        run = args.run.resolve(strict=True)
        if os.pathsep in str(run):
            raise ValueError('입력 경로에 클래스 경로 구분자 포함')
        if args.verify:
            work = args.verify.resolve(strict=True)
            javac = None
        else:
            javac = Path(os.environ.get('JAVA_HOME', '')).resolve() / 'bin/javac'
            if jdks.version(javac, jdks.JAVAC) != check.JAVAC:
                raise ValueError(f'JAVA_HOME에 JDK {check.JAVAC} 필요')
            base = BUILD / 'phase15/09'
            base.mkdir(parents=True, exist_ok=True)
            work = Path(mkdtemp(dir=base, prefix='run-'))
        print(work, flush=True)
        report = diagnose(run, work, javac)
        receipt = work / 'result.json'
        if args.verify:
            if json.loads(receipt.read_bytes()) != report:
                raise ValueError('MVC 로드 진단 영수증 불일치')
        else:
            receipt.write_text(json.dumps(report, indent=2) + '\n')
        for name, archive in report['archives'].items():
            print(name, archive['class']['sha256'])
        print('FieldChecks 순서 대조·제외 대조 일치 · HOLD')
    except (OSError, ValueError, BadZipFile) as exc:
        parser.exit(1, f'MVC 로드 진단 실패: {exc}\n')


if __name__ == '__main__':
    main()
