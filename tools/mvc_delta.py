"""4.3.2 센터 MVC와 대조군의 클래스 차이 및 국소 javac의 FieldChecks 선택을 대조한다."""

import argparse
import json
import os
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import mkdtemp
from zipfile import BadZipFile, ZipFile

from verification.runtime.fieldchecks import check
from verification.runtime.mvc43 import priority, run as mvc43
from verification.runtime.validation.assembly import trace

from . import cache, jar_compare, jdks, reactor43, recovery43, validation_delta as delta, validation_inputs
from .phase2 import ROOT
from .validation_inputs import MVC


def annotation(body, pool):
    def element():
        tag = chr(body.number(1))
        if tag in 'BCDFIJSZsc':
            return tag, pool[body.number()]
        if tag == 'e':
            return tag, pool[body.number()], pool[body.number()]
        if tag == '@':
            return tag, annotation(body, pool)
        if tag == '[':
            return tag, tuple(element() for _ in range(body.number()))
        raise ValueError(f'지원하지 않는 애너테이션 값: {tag}')

    return pool[body.number()], tuple((pool[body.number()], element()) for _ in range(body.number()))


def frames(body, pool):
    # JVMS §4.7.4. same·same_locals_1_stack_item의 단축/확장 표기를 같은 형식으로 읽는다.
    def types(count):
        for _ in range(count):
            tag = body.number(1)
            if tag > 8:
                raise ValueError('검증 타입 태그 오류')
            yield tag, pool[body.number()] if tag == 7 else body.number() if tag == 8 else None

    pc = -1
    for _ in range(body.number()):
        kind = body.number(1)
        if 128 <= kind < 247:
            raise ValueError('예약된 StackMapTable 프레임')
        pc += 1 + (kind % 64 if kind < 128 else body.number())
        if kind < 128:
            kind = 251 if kind < 64 else 247
        locals_ = tuple(types(body.number() if kind == 255 else max(0, kind - 251)))
        stack = tuple(types(body.number() if kind == 255 else int(kind == 247)))
        yield pc, kind, locals_, stack


def extra_attribute(name, body, pool):
    if name == 'StackMapTable':
        return tuple(frames(body, pool))
    if name == 'MethodParameters':
        return tuple((pool[body.number()], body.number()) for _ in range(body.number(1)))
    if name == 'RuntimeVisibleAnnotations':
        return tuple(annotation(body, pool) for _ in range(body.number()))
    if name == 'BootstrapMethods':
        return tuple((pool[body.number()], tuple(pool[body.number()] for _ in range(body.number())))
                     for _ in range(body.number()))
    if name == 'Deprecated':
        return ()
    raise ValueError(f'해석하지 않은 MVC 속성: {name}')


def operation(pc, op, arg, positions, bootstrap):
    # 명령 폭이 바뀌면 switch 패딩·분기 거리도 바뀐다. 키와 실제 대상 명령을 비교한다.
    if op in delta.BRANCH:
        arg = positions[pc + int.from_bytes(arg, signed=True)]
    elif op in (0xaa, 0xab):
        body = delta.Reader(arg)
        body.take(-(pc + 1) % 4)

        def number():
            return int.from_bytes(body.take(4), signed=True)

        default = positions[pc + number()]
        if op == 0xaa:
            cases = tuple((key, positions[pc + number()]) for key in range(number(), number() + 1))
        else:
            cases = tuple((number(), positions[pc + number()]) for _ in range(body.number(4)))
        body.end()
        arg = default, cases
    elif op == 0xba:
        (tag, index, descriptor), tail = arg
        if tag != 18 or tail != b'\0\0':
            raise ValueError('invokedynamic 참조 오류')
        arg = bootstrap[index], descriptor
    return (0x12 if op == 0x13 else op), arg


def relocate(name, table, positions):
    def types(rows):
        return tuple((tag, positions[value] if tag == 8 else value) for tag, value in rows)

    for row in table:
        if name == 'LineNumberTable':
            yield positions[row[0]], row[1]
        elif name == 'StackMapTable':
            yield positions[row[0]], row[1], types(row[2]), types(row[3])
        else:
            start = int.from_bytes(row[0][:2])
            end = start + int.from_bytes(row[0][2:])
            yield positions[start], positions[end], *row[1:]


def sections(data):
    result = delta.sections(data, java8=True, extra_attribute=extra_attribute)
    bootstrap, = result.get('attribute:BootstrapMethods', {}).get(('class',), [()])
    for owner, rows in result['instructions'].items():
        positions = {pc: i for i, (pc, _, _) in enumerate(rows)}
        result['operations'][owner] = tuple(operation(*row, positions, bootstrap) for row in rows)
        positions[len(result['code_bytes'][owner])] = len(rows)
        result['handlers'][owner] = tuple((positions[start], positions[end], positions[target], catch)
                                          for start, end, target, catch in result['handlers'][owner])
        for name in ('StackMapTable', 'LineNumberTable', 'LocalVariableTable', 'LocalVariableTypeTable'):
            tables = result.get('attribute:' + name, {})
            key = (*owner, 'Code')
            if key in tables:
                tables[key] = [tuple(relocate(name, table, positions)) for table in tables[key]]
    return result


def label(owner):
    return 'class' if owner == ('class',) else delta.signature(*owner[1:3])


def instruction_pattern(left, old, new, index):
    # 최초 차이 앞뒤의 명령열 전체와 참조 대상을 확인한다. 동작 동등성 판정은 아니다.
    if (0 < index < len(new) and new[index][0] == 0xc0 and new[index] == new[index - 1]
            and old[index:] == new[index + 1:]):
        return {'duplicate_checkcast': new[index][1][0][1][1].decode('ascii')}
    if index < len(old) and old[index][0] == 0xb8:
        ref, _ = old[index][1]
        if ref[1] == left['class'][2]:
            helper = ('methods', *ref[2][1:])
            code = left['operations'].get(helper)
            if (code and helper[2][1].startswith(b'()') and code[-1][0] == 0xb0
                    and new[index:] == code[:-1] + old[index + 1:]):
                return {'expanded_body_except_areturn': label(helper)}
    return {}


def body_delta(left, right):
    changes = defaultdict(dict)
    old, new = left['operations'], right['operations']
    for key in sorted(old.keys() | new.keys()):
        name = label(key)
        if key not in old or key not in new:
            changes['operations'][name] = 'added' if key in new else 'removed'
        elif old[key] != new[key]:
            # 상수 값만 달라도 명령 수·opcode 집계에 묻히지 않도록 최초 차이 위치를 남긴다.
            index = next((i for i, (a, b) in enumerate(zip(old[key], new[key])) if a != b),
                         min(len(old[key]), len(new[key])))
            counts = [Counter(f'{op:02x}' for op, _ in rows) for rows in (old[key], new[key])]
            changes['operations'][name] = {
                'first_index': index, 'removed': counts[0] - counts[1], 'added': counts[1] - counts[0],
                **instruction_pattern(left, old[key], new[key], index)}
        elif left['instructions'][key] != right['instructions'][key]:
            pairs = zip(left['instructions'][key], right['instructions'][key])
            widths = Counter(f'{a[1]:02x}->{b[1]:02x}' for a, b in pairs if a[1] != b[1])
            changes['ldc_width' if widths else 'operand_layout'][name] = widths
        elif left['code_bytes'][key] != right['code_bytes'][key]:
            changes['pool_reindex'][name] = True
    return dict(changes)


def members(side):
    counts = Counter(bodies=len(side['operations']))
    for kind in ('fields', 'methods'):
        counts[kind] = len(side[kind])
        counts['public_protected_' + kind] = sum(1 for flags, _, _ in side[kind] if flags & 5)
    return counts


def method_groups(result):
    # 풀 번호·명령 폭을 정규화한 뒤의 분류다. 선언 삭제와 본문 삭제는 중복 집계한다.
    groups = {}
    for kind in ('debug', 'metadata', 'structure', 'declarations'):
        names = {name for attr, rows in result[kind].items() if attr not in ('class', 'fields')
                 for name in rows if '(' in name}
        groups['signature' if kind == 'declarations' else kind] = names
    groups['instructions'] = set(result['code'].get('operations', {}))
    debug = groups.pop('debug')
    groups['debug_only'] = debug.difference(*groups.values())
    return {key: sorted(names) for key, names in groups.items() if names}


def line_table(side, method):
    owner, = (key for key in side['operations'] if label(key) == method)
    table, = side['attribute:LineNumberTable'][(*owner, 'Code')]
    return table


def line_at(side, method, index):
    return max((start, line) for start, line in line_table(side, method) if start <= index)[1]


def source_trace(source, left, right, operations):
    # 고정된 4.3.2 트리만 대상으로 한다. 추정한 파일명이나 메서드명만으로 연결하지 않는다.
    owner = left['class'][2][1][1].decode('ascii')
    path = Path(owner.split('$')[0] + '.java')
    for side in (left, right):
        if (side['class'][2] != left['class'][2] or
                side['attribute:SourceFile'][('class',)] != [(1, path.name.encode())]):
            raise ValueError('MVC 클래스와 SourceFile 불일치')
    raw = (source / path).read_bytes()
    lines = raw.decode('utf-8').splitlines()

    def declaration(text):
        number, = (i for i, line in enumerate(lines, 1) if line.strip() == text)
        return number

    def location(method, index, sides):
        number, = {line_at(side, method, index) for side in sides}
        if not 1 <= number <= len(lines):
            raise ValueError('MVC 명령의 소스 행 범위 불일치')
        return number

    traces = {}
    if owner.endswith('/SimpleUrlAnnotationHandlerMapping'):
        method = 'remappingUrls([Ljava/lang/String;)[Ljava/lang/String;'
        change = operations[method]
        start = declaration('protected String[] remappingUrls(String[] urlsArray) {')
        line = location(method, change['first_index'], (left, right))
        if (change.get('duplicate_checkcast') != '[Ljava/lang/String;' or line <= start or
                lines[line - 1].strip() != 'return (String[]) remappedUrls.toArray(new String[remappedUrls.size()]);'):
            raise ValueError('MVC 중복 형 변환과 반환식 불일치')
        traces[method] = {'kind': 'source', 'declaration': start, 'line': line, 'statement': lines[line - 1].strip()}
    elif owner.endswith('/EgovSubmitTokenException$Reason'):
        helper = f'$values()[L{owner};'
        init = '<clinit>()V'
        start = declaration('public enum Reason {')
        flags, = (flags for flags, name, desc in left['methods'] if delta.signature(name, desc) == helper)
        if (flags != 0x100a or operations[helper] != 'removed' or
                any(delta.signature(name, desc) == helper for _, name, desc in right['methods']) or
                operations[init].get('expanded_body_except_areturn') != helper or
                location(helper, 0, (left,)) != start or
                location(init, operations[init]['first_index'], (left, right)) != start):
            raise ValueError('MVC 합성 열거 메서드와 초기화 명령 불일치')
        constants = {}
        for side in (left, right):
            if not side['class'][1] & 0x4000:
                raise ValueError('MVC 열거 클래스 플래그 누락')
            fields = [name[1].decode('ascii') for flags, name, _ in side['fields'] if flags & 0x4000]
            table = line_table(side, init)
            rows = dict(zip(fields, (line for _, line in table if line != start), strict=True))
            if (not rows or (constants and constants != rows) or
                    any(not start < line <= len(lines) or not lines[line - 1].strip().startswith(name + '(')
                        for name, line in rows.items())):
                raise ValueError('MVC 열거 상수 선언 불일치')
            constants = rows
        traces[helper] = {'kind': 'synthetic_enum_helper', 'declaration': start, 'official_flags': flags}
        traces[init] = {'kind': 'enum_initializer', 'declaration': start, 'constants': constants}
    if traces.keys() != operations.keys():
        raise ValueError(f'MVC 명령 차이의 소스 대응 누락: {owner}')
    return {'path': str(Path('src/main/java') / path), **validation_inputs.fingerprint(raw), 'methods': traces}


def difference(center, control, source=None):
    left, right = sections(center), sections(control)
    changes = {k for k in left.keys() | right.keys() if left.get(k) != right.get(k)}
    declarations = delta.declaration_changes(left, right, changes)
    result = {'code': body_delta(left, right), 'declarations': {k: v for k, v in declarations.items() if v},
              'debug': {}, 'metadata': {}, 'structure': {}, 'layout': [],
              'members': {'official': members(left), 'control': members(right)}}
    for key in sorted(changes):
        if key in ('fields', 'methods', 'attribute_order', 'pool'):
            if not declarations.get(key):
                result['layout'].append(key)
        elif key == 'pool_entries':
            a, b = left[key], right[key]
            result['pool_tags'] = {name: Counter(str(e[0]) for e in diff.elements())
                                   for name, diff in (('removed', a - b), ('added', b - a))}
        elif key.startswith('attribute:') or key in ('limits', 'handlers'):
            name = key.removeprefix('attribute:')
            a, b = left.get(key, {}), right.get(key, {})
            if (name == 'InnerClasses' and a and b
                    and Counter(a[('class',)][0]) == Counter(b[('class',)][0])):
                result['layout'].append('InnerClasses_order')
                continue
            group = 'metadata'
            if name in delta.DEBUG:
                group = 'debug'
            elif name in ('limits', 'handlers', 'StackMapTable'):
                group = 'structure'
            elif name in ('Signature', 'Exceptions', 'ConstantValue'):
                group = 'declarations'
            result[group][name] = sorted(label(k) for k in a.keys() | b.keys() if a.get(k) != b.get(k))
    result['method_groups'] = method_groups(result)
    if source and 'operations' in result['code']:
        result['source'] = source_trace(source, left, right, result['code']['operations'])
    return result


def read_run(work, official, arms, receipt=None):
    if receipt is None:
        receipt = json.loads((work / 'result.json').read_bytes())
    original = receipt['runs']['original']
    if (receipt['commit'] != recovery43.COMMIT or receipt['mvc_main_sha256'] != mvc43.MAIN_SHA256
            or receipt['decision'] != 'HOLD' or original['exit'] != 1 or original['build'] != 'FAILURE'
            or original['mvc'] is not None or original['validation']['kind'] != 'git'
            or original['validation']['classes'] != 0 or original['selection'] != ['-pl', ':' + MVC, '-am']
            or (work / 'original/source43' / mvc43.MODULE / 'target' / mvc43.JAR).exists()):
        raise ValueError('원본 MVC 실패 기록 불일치')
    for arm, kind in arms.items():
        run = receipt['runs'][arm]
        source = work / arm / 'source43'
        jar = jar_compare.inventory(source / mvc43.MODULE / 'target' / mvc43.JAR)
        comparison = run['mvc']
        diff = jar_compare.differences(official.files['classes'], jar.files['classes'])
        if (run['exit'] != 0 or run['build'] != 'SUCCESS' or run['validation']['kind'] != kind
                or official.summary != comparison['official'] or jar.summary != comparison['rebuilt']
                or diff != comparison['differences']['classes'] or diff['official_only'] or diff['rebuilt_only']):
            raise ValueError(f'{arm} MVC JAR·클래스와 빌드 기록 불일치')
        yield arm, source, jar


def read_repeat(work):
    receipt = json.loads((work / 'result.json').read_bytes())
    row, = (row for row in receipt['jars'] if row['gav'] == f'org.egovframe.rte:{MVC}:4.3.2')
    if (receipt['comparison'] != 'derived-validation-builds' or receipt['passed'] is not True
            or receipt['source']['commit'] != recovery43.COMMIT or row['status'] != 'identical'
            or row['left'] != row['right'] or [build['exit'] for build in receipt['builds']] != [0, 0]):
        raise ValueError('MVC 반복 빌드 기록 불일치')
    for arm in ('a', 'b'):
        source = work / arm / 'source'
        jar = jar_compare.inventory(source / mvc43.MODULE / 'target' / mvc43.JAR)
        if jar.summary != row['left']:
            raise ValueError(f'MVC 반복 빌드 {arm} JAR 불일치')
        yield 'repeat_' + arm, source, jar


def maven_inputs(run, receipt, archives):
    # Maven 일반 로그는 모듈 선택·컴파일·패키징 근거이지 javac의 클래스 로드 기록이 아니다.
    original = run / 'original/source43'
    mvc43.check_mvc_inputs(original, validation_inputs.pins(ROOT))
    recovery43.clean_cache(run / 'original/maven')
    pom, resources = mvc43.validation_inputs(original)
    packaged = trace(original, pom, resources, {}, {priority.MEMBER})
    target = original / mvc43.MODULE / 'target'
    if packaged['missing'] != [priority.MEMBER] or (target / 'classes' / recovery43.CONSUMER_CLASS).exists():
        raise ValueError('원본에서 validation 클래스 또는 MVC 산출물 발견')
    for arm in ('original', 'center', 'subset'):
        root = run / arm
        row = receipt['runs'][arm]
        text = validation_inputs.checked(root / 'maven.log', row['log']).decode()
        if (json.loads((root / 'result.json').read_bytes()) != row or
                mvc43.COMPILE not in text.partition(f'Building {MVC} 4.3.2')[2]):
            raise ValueError(f'{arm} MVC 부분 빌드 기록 불일치')
        supplied = row['validation']
        if arm == 'original':
            expected = mvc43.original_failure(text, row['exit'])
            mvc43.validation_copy(text, len(resources))
            if (any(supplied[k] != packaged[k] for k in ('bytes', 'sha256', 'classes', 'resources'))
                    or f'[ERROR] {original / validation_inputs.CONSUMER}:[21,44]' not in text):
                raise ValueError('원본 validation JAR·선택·MVC 오류 경로 불일치')
        else:
            expected = reactor43.verify(text, mvc43.PROJECTS, control=True)
            selection = ','.join(':' + name for name in mvc43.PROJECTS if name != validation_inputs.NAME)
            jar = root / 'source43' / mvc43.MODULE / 'target' / mvc43.JAR
            if (row['selection'] != ['-pl', selection] or f'[INFO] Building jar: {jar}\n' not in text
                    or (root / 'source43' / validation_inputs.MODULE / 'target').exists()
                    or (root / 'maven' / validation_inputs.POM).read_bytes() != pom
                    or any(supplied[k] != archives[arm][k] for k in ('bytes', 'sha256'))):
                raise ValueError(f'{arm} validation 캐시와 Maven 대조군 불일치')
        if any(row[k] != value for k, value in expected.items()):
            raise ValueError(f'{arm} Maven 로그와 판정 불일치')
    return {'path': str(original / validation_inputs.MODULE / 'target' / validation_inputs.BINARY.name),
            **packaged, 'class': None}


def trial_trace(text, options, outputs, *, git_first=False):
    # 같은 두 클래스가 생성되므로 로그를 서로 바꿔도 출력 해시만으로는 알 수 없다.
    lines = text.splitlines()
    dest = options.index('-d') + 1
    paths = options[options.index('-classpath') + 1].split(os.pathsep)
    search = [line for line in lines if line.startswith('[search path for class files: ')]
    if len(search) != 1 or not search[0].endswith(',' + ','.join(paths) + ']'):
        raise ValueError('javac의 실제 검색 경로와 지정한 클래스 경로 불일치')
    for action, files in (('parsing started', options[dest + 1:]),
                          ('wrote', [Path(options[dest]) / name for name in outputs])):
        actual = [line for line in lines if line.startswith(f'[{action} ')]
        if sorted(actual) != sorted(f'[{action} RegularFileObject[{path}]]' for path in files):
            raise ValueError(f'javac {action} 경로 불일치')
    # 빈 Git JAR까지 검색 순서에 있는지 확인한 뒤 실제로 읽은 다음 JAR을 대조한다.
    if git_first and outputs:
        return priority.loaded(text, paths[1:])
    if not outputs and priority.MEMBER in text:
        raise ValueError('누락 대조에서 FieldChecks 로드 기록 발견')


def fallback_trials(work, javac, git, trials):
    empty = work / 'empty'
    if javac:
        empty.mkdir()
    if any(empty.iterdir()):
        raise ValueError('javac 격리 디렉터리가 비어 있지 않음')
    rows = {}
    for label in ('missing', 'center', 'subset'):
        # 영수증의 명령을 실행하지 않는다. diagnose가 고정 입력에서 재구성한 옵션만 사용한다.
        baseline = trials[label]
        options = baseline['options'].copy()
        root = work / label
        out = root / 'classes'
        for flag in ('-sourcepath', '-extdirs', '-endorseddirs'):
            options[options.index(flag) + 1] = str(empty)
        options[options.index('-d') + 1] = str(out)
        cp = options.index('-classpath') + 1
        options[cp] = git['path'] + os.pathsep + options[cp]
        if label == 'missing':
            options.insert(options.index('-XDrawDiagnostics'), '-verbose')
        log, status = root / 'javac.log', root / 'exit.txt'
        if javac:
            out.mkdir(parents=True)
            with log.open('xb') as stream:
                code = subprocess.run([javac, *options], cwd=work, env={'JAVA_HOME': str(javac.parent.parent)},
                                      stdout=stream, stderr=subprocess.STDOUT).returncode
            status.write_text(f'{code}\n')
        raw = log.read_bytes()
        text = raw.decode()
        code = int(status.read_text())
        files = {p.relative_to(out).as_posix(): validation_inputs.fingerprint(p.read_bytes())
                 for p in out.rglob('*.class')}
        if code != baseline['exit'] or files != baseline['outputs']:
            raise ValueError(f'원본 JAR 선행 시 {label} 종료 코드·MVC 출력 불일치: {log}')
        loaded = trial_trace(text, options, files, git_first=True)
        row = {'options': options, 'log': validation_inputs.fingerprint(raw), 'exit': code, 'outputs': files}
        if label == 'missing':
            check.require_missing_parent(code, text)
            row.update(provider=None)
        else:
            row.update(provider=label, loaded=loaded,
                       archive_sha256=baseline['archive_sha256'], class_sha256=baseline['class_sha256'])
        rows[label] = row
    return rows


def fieldchecks(run, receipt, diagnostic, fallback, record):
    run, diagnostic = run.resolve(strict=True), diagnostic.resolve(strict=True)
    if os.pathsep in str(run) or ',' in str(run):
        raise ValueError('javac 검색 경로 구분자가 포함된 입력 경로')
    evidence = priority.diagnose(run, diagnostic, None)
    if json.loads((diagnostic / 'result.json').read_bytes()) != evidence:
        raise ValueError('FieldChecks 선택 진단과 원본 로그·출력 불일치')
    git = maven_inputs(run, receipt, evidence['archives'])
    for name, trial in evidence['runs'].items():
        if trial['exit'] == 0:
            text = (diagnostic / name / 'javac.log').read_text()
            trial_trace(text, trial['options'], trial['outputs'])
        elif priority.MEMBER in (diagnostic / name / 'javac.log').read_text():
            raise ValueError('누락 대조와 일치하지 않는 FieldChecks 로드 기록')
    result = {'decision': 'HOLD', 'original_restored': False, 'original_center_command_verified': False,
              'maven': {'original': {'validation': git, 'mvc': None, 'exit': 1},
                        'control_inputs': evidence['archives'], 'compiler_load_verified': False},
              'standalone_javac': {'version': evidence['javac'], 'runs': evidence['runs']}}
    if not record and fallback is None:
        return result
    javac = None
    if record:
        javac = Path(os.environ['JAVA_HOME']).resolve() / 'bin/javac'
        if jdks.version(javac, jdks.JAVAC) != check.JAVAC:
            raise ValueError(f'JAVA_HOME에 javac {check.JAVAC} 필요')
        base = ROOT / 'build/phase16/03'
        base.mkdir(parents=True, exist_ok=True)
        fallback = Path(mkdtemp(dir=base, prefix='run-'))
    work = fallback.resolve(strict=True)
    rows = fallback_trials(work, javac, git, evidence['runs'])
    result['fallback'] = {'directory': str(work), 'runs': rows}
    path = work / 'result.json'
    if record:
        path.write_text(json.dumps(result, indent=2) + '\n')
    elif json.loads(path.read_bytes()) != result:
        raise ValueError('FieldChecks 후순위 선택 진단 영수증 불일치')
    return result


def report(repository, run, reconstructed=None, repeat=None, *, diagnostic=None, fallback=None, record=False):
    pin, = (p for p in cache.runtime_pins(ROOT) if p.relative.name == f'{MVC}-4.3.2.jar')
    path = repository / pin.relative
    official = jar_compare.inventory(path)
    if official.summary['sha256'] != pin.sha256 or official.summary['classes'] != 29:
        raise ValueError('센터 MVC 원장 해시·클래스 수 불일치')
    sources = {'official': official.summary}
    arms = {'center': 'center', 'subset': 'local-fieldchecks-subset'}
    receipt = json.loads((run / 'result.json').read_bytes())
    jars = list(read_run(run, official, arms, receipt))
    if reconstructed:
        jars.extend(read_run(reconstructed, official, {'reconstructed': 'overlay'}))
    if repeat:
        jars.extend(read_repeat(repeat))
    _, control_root, control = jars[-1]
    pins = validation_inputs.pins(ROOT)
    for name, root, jar in jars:
        mvc43.check_mvc_inputs(root, pins)
        if control.files['classes'] != jar.files['classes']:
            raise ValueError(f'{name} MVC 클래스가 {jars[-1][0]} 대조군과 다름')
        sources[name] = jar.summary
    source = control_root / mvc43.MODULE / 'src/main/java'
    control_path = control_root / mvc43.MODULE / 'target' / mvc43.JAR
    paths = {}
    methods = Counter()
    groups = Counter()
    classes = Counter()
    totals = defaultdict(Counter)
    with ZipFile(path) as a, ZipFile(control_path) as b:
        for name in sorted(official.files['classes']):
            item = difference(a.read(name), b.read(name), source)
            groups.update({kind: len(names) for kind, names in item['method_groups'].items()})
            item['sha256'] = [jar.files['classes'][name] for jar in (official, control)]
            paths[name] = item
            for key, rows in item['code'].items():
                methods[key] += len(rows)
            classes.update(item['code'].keys())
            classes.update(k for k in ('declarations', 'debug', 'metadata', 'structure', 'layout', 'pool_tags')
                           if item.get(k))
            for side, counts in item['members'].items():
                totals[side].update(counts)
    result = {'decision': 'HOLD', 'archives': sources, 'classes': len(paths), 'controls_bytecode_match': True,
              'different': sum(v['sha256'][0] != v['sha256'][1] for v in paths.values()),
              'source': {'commit': recovery43.COMMIT, 'mvc_main_sha256': mvc43.MAIN_SHA256},
              'members': totals, 'changed_classes': classes, 'changed_methods': methods,
              'method_groups': groups, 'paths': paths}
    if diagnostic:
        result['fieldchecks'] = fieldchecks(run, receipt, diagnostic, fallback, record)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, default=ROOT / 'build/phase7/center')
    parser.add_argument('--run', type=Path, required=True, help='13차 MVC 부분 빌드 실행 디렉터리')
    parser.add_argument('--reconstructed', type=Path, help='14차 조립본 리액터 실행 디렉터리')
    parser.add_argument('--repeat', type=Path, help='14차 전체 반복 빌드의 overlay 디렉터리')
    parser.add_argument('--priority', type=Path, help='15차 javac 순서·제외 진단 디렉터리')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--record-fallback', action='store_true', help='원본 JAR을 앞세워 국소 javac 3회 실행')
    mode.add_argument('--fallback', type=Path, help='보관한 후순위 선택 진단을 재컴파일 없이 대조')
    args = parser.parse_args()
    if (args.record_fallback or args.fallback) and not args.priority:
        parser.error('후순위 선택 대조에는 --priority 필요')
    try:
        result = report(args.repository, args.run, args.reconstructed, args.repeat,
                        diagnostic=args.priority, fallback=args.fallback, record=args.record_fallback)
    except (OSError, ValueError, KeyError, IndexError, TypeError, BadZipFile) as exc:
        parser.exit(1, f'MVC 클래스 대조 실패: {exc}\n')
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))


if __name__ == '__main__':
    main()
