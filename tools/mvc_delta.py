"""4.3.2 센터 MVC와 validation 공급 대조군의 Java 8 클래스 차이를 읽기 전용으로 분석한다."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from . import cache, jar_compare, validation_delta as delta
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


def difference(center, control):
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
    return result


def read_run(work, official, arms):
    receipt = json.loads((work / 'result.json').read_bytes())
    original = receipt['runs']['original']
    if (receipt['decision'] != 'HOLD' or original['exit'] != 1 or original['build'] != 'FAILURE'
            or original['mvc'] is not None):
        raise ValueError('원본 MVC 실패 기록 불일치')
    for arm, kind in arms.items():
        run = receipt['runs'][arm]
        path = work / arm / 'source43/Presentation' / MVC / 'target' / f'{MVC}-4.3.2.jar'
        jar = jar_compare.inventory(path)
        comparison = run['mvc']
        diff = jar_compare.differences(official.files['classes'], jar.files['classes'])
        if (run['exit'] != 0 or run['build'] != 'SUCCESS' or run['validation']['kind'] != kind
                or official.summary != comparison['official'] or jar.summary != comparison['rebuilt']
                or diff != comparison['differences']['classes'] or diff['official_only'] or diff['rebuilt_only']):
            raise ValueError(f'{arm} MVC JAR·클래스와 빌드 기록 불일치')
        yield arm, path, jar


def report(repository, run, reconstructed=None):
    pin, = (p for p in cache.runtime_pins(ROOT) if p.relative.name == f'{MVC}-4.3.2.jar')
    path = repository / pin.relative
    official = jar_compare.inventory(path)
    if official.summary['sha256'] != pin.sha256 or official.summary['classes'] != 29:
        raise ValueError('센터 MVC 원장 해시·클래스 수 불일치')
    sources = {'official': official.summary}
    arms = {'center': 'center', 'subset': 'local-fieldchecks-subset'}
    jars = list(read_run(run, official, arms))
    if reconstructed:
        jars.extend(read_run(reconstructed, official, {'reconstructed': 'overlay'}))
    _, control_path, control = jars[0]
    for name, _, jar in jars:
        if control.files['classes'] != jar.files['classes']:
            raise ValueError(f'{name} MVC 클래스가 센터 의존성 대조군과 다름')
        sources[name] = jar.summary
    paths = {}
    methods = Counter()
    classes = Counter()
    totals = defaultdict(Counter)
    with ZipFile(path) as a, ZipFile(control_path) as b:
        for name in sorted(official.files['classes']):
            item = difference(a.read(name), b.read(name))
            item['sha256'] = [jar.files['classes'][name] for jar in (official, control)]
            paths[name] = item
            for key, rows in item['code'].items():
                methods[key] += len(rows)
            classes.update(item['code'].keys())
            classes.update(k for k in ('declarations', 'debug', 'metadata', 'structure', 'layout', 'pool_tags')
                           if item.get(k))
            for side, counts in item['members'].items():
                totals[side].update(counts)
    return {'decision': 'HOLD', 'archives': sources, 'classes': len(paths), 'controls_bytecode_match': True,
            'different': sum(v['sha256'][0] != v['sha256'][1] for v in paths.values()),
            'members': totals, 'changed_classes': classes, 'changed_methods': methods, 'paths': paths}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, default=ROOT / 'build/phase7/center')
    parser.add_argument('--run', type=Path, required=True, help='13차 MVC 부분 빌드 실행 디렉터리')
    parser.add_argument('--reconstructed', type=Path, help='14차 조립본 리액터 실행 디렉터리')
    args = parser.parse_args()
    try:
        result = report(args.repository, args.run, args.reconstructed)
    except (OSError, ValueError, KeyError, IndexError, TypeError, BadZipFile) as exc:
        parser.exit(1, f'MVC 클래스 대조 실패: {exc}\n')
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))


if __name__ == '__main__':
    main()
