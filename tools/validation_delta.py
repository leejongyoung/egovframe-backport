"""고정한 validation 0.9 센터·-g 조립 JAR에서 클래스 파일의 차이 위치를 대조한다."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from struct import iter_unpack
from zipfile import BadZipFile

from . import validation_inputs as inputs
from .phase2 import ROOT

RECOVERY = ROOT / 'verification/runtime/recovery/module-results.json'
DEBUG = {'SourceFile', 'SourceDebugExtension', 'LineNumberTable', 'LocalVariableTable', 'LocalVariableTypeTable'}


class Reader:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def take(self, size):
        start = self.pos
        self.pos += size
        if self.pos > len(self.data):
            raise ValueError('클래스 파일 또는 속성 잘림')
        return self.data[start:self.pos]

    def number(self, size=2):
        return int.from_bytes(self.take(size), 'big')

    def end(self):
        if self.pos != len(self.data):
            raise ValueError('클래스 파일 또는 속성 길이 불일치')


def constant_pool(reader, *, java8=False):
    # JVMS §4.4. 숫자·수정 UTF-8은 변환 없이 태그와 바이트를 보존한다.
    count = reader.number()
    pool = [None] * count
    index = 1
    while index < count:
        tag = reader.number(1)
        if tag == 1:
            value = reader.take(reader.number())
        elif tag in (3, 4, 5, 6):
            value = reader.take(4 if tag < 5 else 8)
        elif tag in (7, 8) or (java8 and tag == 16):
            value = (reader.number(),)
        elif tag in (9, 10, 11, 12) or (java8 and tag == 18):
            value = (reader.number(), reader.number())
        elif java8 and tag == 15:
            value = (reader.number(1), reader.number())
        else:
            raise ValueError(f'지원하지 않는 상수 풀 태그: {tag}')
        pool[index] = (tag, value)
        index += 2 if tag in (5, 6) else 1
    if index != count:
        raise ValueError('상수 풀 슬롯 수 불일치')
    # Class/String/NameAndType → Utf8, 이후 멤버 참조 → Class + NameAndType.
    for tags in ((7, 8, 12, 16), (9, 10, 11)):
        for index, entry in enumerate(pool):
            if entry and entry[0] in tags:
                pool[index] = (entry[0], *(pool[ref] for ref in entry[1]))
    if java8:
        # MethodHandle의 참조 종류와 InvokeDynamic의 BootstrapMethods 번호는 풀 인덱스가 아니다.
        for index, entry in enumerate(pool):
            if entry and entry[0] in (15, 18):
                kind, ref = entry[1]
                pool[index] = (entry[0], kind, pool[ref])
    return pool


# JVMS §6.5. 상수 풀을 읽는 명령만 해당 인덱스를 치환한다. 점프 거리·패딩 등은 그대로 둔다.
POOL_OPS = {0x12, 0x13, 0x14, *range(0xb2, 0xba), 0xbb, 0xbd, 0xc0, 0xc1, 0xc5}
ONE = {0x10, *range(0x15, 0x1a), *range(0x36, 0x3b), 0xa9, 0xbc}
BRANCH = {*range(0x99, 0xa9), 0xc6, 0xc7, 0xc8, 0xc9}
LDC = {0x12, 0x13}


def instructions(code, pool, *, java8=False):
    reader = Reader(code)
    while reader.pos < len(code):
        start = reader.pos
        op = reader.number(1)
        if op in POOL_OPS or (java8 and op == 0xba):
            entry = pool[reader.number(1 if op == 0x12 else 2)]
            # invokeinterface·invokedynamic의 후행 2바이트와 multianewarray의 차원은 그대로 둔다.
            tail = reader.take(2) if op in (0xb9, 0xba) else reader.take(1) if op == 0xc5 else b''
            yield start, op, (entry, tail)
            continue
        if op in ONE:
            reader.take(1)
        elif op in BRANCH:
            reader.take(4 if op >= 0xc8 else 2)
        elif op in (0x11, 0x84):
            reader.take(2)
        elif op == 0xc4:  # wide
            reader.take(4 if reader.number(1) == 0x84 else 2)
        elif op in (0xaa, 0xab):
            reader.take(-reader.pos % 4 + 4)  # padding, default
            if op == 0xaa:
                low = int.from_bytes(reader.take(4), 'big', signed=True)
                high = int.from_bytes(reader.take(4), 'big', signed=True)
                if high < low:
                    raise ValueError('tableswitch 범위 불일치')
                reader.take(4 * (high - low + 1))
            else:
                reader.take(8 * reader.number(4))
        elif op == 0xba or op > 0xc9:
            raise ValueError(f'지원하지 않는 명령: {op:#x}')
        yield start, op, code[start + 1:reader.pos]


def sections(data, *, java8=False, extra_attribute=None):
    reader = Reader(data)
    versions = (52,) if java8 else (47, 49)
    if reader.take(4) != b'\xca\xfe\xba\xbe' or reader.number(4) not in versions:
        raise ValueError('Java 8 클래스 헤더 불일치' if java8 else 'validation 클래스 헤더 불일치')
    pool = constant_pool(reader, java8=java8)
    result = defaultdict(dict)
    result['pool'] = data[8:reader.pos]
    result['pool_entries'] = Counter(entry for entry in pool if entry)

    def attributes(stream, owner):
        order = []
        for _ in range(stream.number()):
            name = pool[stream.number()][1].decode('ascii')
            body = Reader(stream.take(stream.number(4)))
            order.append(name)
            if name == 'Code':
                result['limits'][owner] = body.take(4)
                code = body.take(body.number(4))
                result['code_bytes'][owner] = code
                result['instructions'][owner] = tuple(instructions(code, pool, java8=java8))
                result['handlers'][owner] = tuple((body.number(), body.number(), body.number(), pool[body.number()])
                                                  for _ in range(body.number()))
                attributes(body, (*owner, 'Code'))
            else:
                if name in ('SourceFile', 'ConstantValue', 'Signature'):
                    value = pool[body.number()]
                elif name == 'Exceptions':
                    value = tuple(pool[body.number()] for _ in range(body.number()))
                elif name == 'EnclosingMethod':
                    value = pool[body.number()], pool[body.number()]
                elif name == 'InnerClasses':
                    value = tuple((pool[body.number()], pool[body.number()], pool[body.number()], body.number())
                                  for _ in range(body.number()))
                elif name in ('LocalVariableTable', 'LocalVariableTypeTable'):
                    value = tuple((body.take(4), pool[body.number()], pool[body.number()], body.number())
                                  for _ in range(body.number()))
                elif name == 'LineNumberTable':
                    value = tuple(iter_unpack('>HH', body.take(body.number() * 4)))
                elif extra_attribute is not None:
                    value = extra_attribute(name, body, pool)
                else:
                    value = body.take(len(body.data))
                result['attribute:' + name].setdefault(owner, []).append(value)
            body.end()
        result['attribute_order'][owner] = order

    result['class'] = (data[4:8], reader.number(), pool[reader.number()], pool[reader.number()],
                       tuple(pool[reader.number()] for _ in range(reader.number())))
    for kind in ('fields', 'methods'):
        members = []
        for _ in range(reader.number()):
            flags, name, descriptor = reader.number(), pool[reader.number()], pool[reader.number()]
            members.append((flags, name, descriptor))
            attributes(reader, (kind, name, descriptor))
        result[kind] = members
    attributes(reader, ('class',))
    reader.end()
    return result


def signature(name, descriptor):
    return (name[1] + descriptor[1]).decode('ascii')


def declaration_changes(left, right, changes):
    flags = {}
    if 'class' in changes:
        flags['class'] = [left['class'][1], right['class'][1]]
    for kind in ('fields', 'methods'):
        if kind not in changes:
            continue
        a, b = ({signature(name, desc): access for access, name, desc in side[kind]} for side in (left, right))
        flags[kind] = {key: [a.get(key), b.get(key)] for key in sorted(a.keys() | b.keys())
                       if a.get(key) != b.get(key)}
    return flags


def width_changes(left, right, owner):
    # 폭을 제외한 명령·참조값과 분기·예외 표의 대상 명령이 모두 같을 때만 폭 차이로 좁힌다.
    a, b = left['instructions'][owner], right['instructions'][owner]
    if len(a) != len(b):
        return None
    offsets = {x[0]: y[0] for x, y in zip(a, b)}
    widths = Counter()
    for (pc, op, arg), (new_pc, new_op, new_arg) in zip(a, b):
        if op != new_op:
            if op not in LDC or new_op not in LDC:
                return None
            widths['ldc_w_to_ldc' if op == 0x13 else 'ldc_to_ldc_w'] += 1
        if op in BRANCH:
            target = pc + int.from_bytes(arg, signed=True)
            if offsets.get(target) != new_pc + int.from_bytes(new_arg, signed=True):
                return None
        elif arg != new_arg or op in (0xaa, 0xab):  # switch의 복수 분기 재배치는 판정하지 않는다.
            return None
    offsets[len(left['code_bytes'][owner])] = len(right['code_bytes'][owner])
    mapped = tuple((offsets[start], offsets[end], offsets[target], catch)
                   for start, end, target, catch in left['handlers'][owner])
    if widths and mapped == right['handlers'][owner]:
        return widths
    return None


def joined_strings(a, b):
    # 문자열 본문은 내보내지 않고, 연속한 두 문자열 적재값이 한 값으로 합쳐졌는지만 확인한다.
    old, new = ([arg[0][1][1] for _, op, arg in code if op in LDC and arg[0][0] == 8] for code in (a, b))
    return len(old) == len(new) + 1 and any(
        old[i] + old[i + 1] == value and old[:i] == new[:i] and old[i + 2:] == new[i + 1:]
        for i, value in enumerate(new))


def method_changes(left, right):
    methods = {}
    a, b = left['instructions'], right['instructions']
    for owner in sorted(a.keys() | b.keys()):
        if a.get(owner) == b.get(owner):
            continue
        key = signature(*owner[1:])
        if owner not in a or owner not in b:
            methods[key] = {'kind': 'code_added' if owner in b else 'code_removed'}
            continue
        change = {'bytes': [len(side['code_bytes'][owner]) for side in (left, right)],
                  'handlers_changed': left['handlers'][owner] != right['handlers'][owner]}
        widths = width_changes(left, right, owner)
        if widths:
            change.update(kind='ldc_width', **widths)
        else:
            old, new = (Counter(f'{op:02x}' for _, op, _ in code) for code in (a[owner], b[owner]))
            change.update(kind='string_join' if joined_strings(a[owner], b[owner]) else 'operations',
                          removed=old - new, added=new - old)
        methods[key] = change
    return methods


def debug_changes(left, right, changes):
    tables = {}
    for key in sorted(changes):
        a, b = left.get(key, {}), right.get(key, {})
        owners = {}
        for owner in sorted(a.keys() | b.keys()):
            if a.get(owner) == b.get(owner):
                continue
            name = 'class' if owner == ('class',) else signature(*owner[1:3])
            old, new = (Counter(row for table in side.get(owner, ())
                                for row in (table if key.endswith('Table') else (table,))) for side in (a, b))
            owners[name] = {'removed': (old - new).total(), 'added': (new - old).total()}
        tables[key.removeprefix('attribute:')] = owners
    return tables


def attribution(group, changes, left, right):
    detail = {}
    kind = group
    if 'instructions' in changes:
        methods = method_changes(left, right)
        detail['methods'] = methods
        kind += ':' + '+'.join(sorted({m['kind'] for m in methods.values()}))
    if group == 'declarations':
        flags = declaration_changes(left, right, changes)
        detail['access_flags'] = flags
        kind = group + ':' + '+'.join(flags)
    elif group == 'debug_only':
        tables = debug_changes(left, right, changes)
        detail['tables'] = tables
        kind += ':' + '+'.join(tables)
    elif group == 'metadata':
        kind += ':' + '+'.join(sorted(key[10:] for key in changes
                                     if key.startswith('attribute:') and key[10:] not in DEBUG))
    elif group == 'pool_entries':
        a, b = left['pool_entries'], right['pool_entries']
        for label, entries in (('removed', a - b), ('added', b - a)):
            detail[label] = Counter(str(entry[0]) for entry in entries.elements())
        kind += ':' + '+'.join(sorted(detail['removed'].keys() | detail['added'].keys()))
    return {'kind': kind, **detail}


def pool_cause(left, right):
    removed = left['pool_entries'] - right['pool_entries']
    added = right['pool_entries'] - left['pool_entries']
    # 지역변수 표에서 실제로 참조한 이름·서술자만 연결한다. 나머지는 용도를 추정하지 않는다.
    locals_used = {entry for key in ('attribute:LocalVariableTable', 'attribute:LocalVariableTypeTable')
                   for tables in left.get(key, {}).values() for table in tables
                   for row in table for entry in row[1:3]}
    signals = set()
    for entry in removed:
        if entry in locals_used:
            signals.add('local_utf8_removed')
        elif entry == (1, b''):
            signals.add('empty_utf8_removed')
        else:
            signals.add('other_removed')
    if added:
        paired = all((entry[0] == 7 and added[entry[1]] == count)
                     or (entry[0] == 1 and added[(7, entry)] == count)
                     for entry, count in added.items())
        signals.add('class_utf8_added' if paired else 'other_added')
    return '+'.join(sorted(signals))


def decrement_site(old, new):
    # 첫 opcode 차이 주변만 식별한다. 메서드 전체가 동등하다는 판정은 아니다.
    for i, ((pc, op, _), (new_pc, new_op, arg)) in enumerate(zip(old, new)):
        if op == new_op:
            continue
        if not i or new_op != 0x84 or arg[1] != 0xff or i + 3 >= len(old):
            return None
        slot = arg[0]
        load = (0x15, arg[:1]) if slot > 3 else (0x1a + slot, b'')
        store = (0x36, arg[:1]) if slot > 3 else (0x3b + slot, b'')
        if (old[i - 1][1:] == new[i - 1][1:] == load and old[i + 3][1:] == store
                and [row[1] for row in old[i:i + 3]] == [0x59, 0x04, 0x64]):
            return {'pc': [pc, new_pc], 'slot': slot}
        return None


def review(group, changes, detail, left, right):
    methods = defaultdict(list)
    sites = {}
    for owner in sorted(left['instructions'].keys() | right['instructions'].keys()):
        key = signature(*owner[1:])
        change = detail.get('methods', {}).get(key)
        if change:
            signal = change['kind']
            if signal == 'operations':
                site = decrement_site(left['instructions'][owner], right['instructions'][owner])
                if site:
                    sites[key] = site
                    signal = 'decrement_to_iinc'
            methods[key].append(signal)
        elif left['code_bytes'][owner] != right['code_bytes'][owner]:
            methods[key].append('pool_reindex')
    for key in detail.get('access_flags', {}).get('methods', {}):
        methods[key].append('declaration')
    for key in sorted(changes):
        if not key.startswith('attribute:') and key not in ('handlers', 'limits'):
            continue
        a, b = left.get(key, {}), right.get(key, {})
        for owner in sorted(a.keys() | b.keys()):
            if owner[0] == 'methods' and a.get(owner) != b.get(owner):
                methods[signature(*owner[1:3])].append(key.removeprefix('attribute:'))

    cause = detail['kind']
    if group == 'pool_entries':
        cause = 'pool_entries:' + pool_cause(left, right)
    elif cause == 'metadata:InnerClasses':
        key = 'attribute:InnerClasses'
        a, b = (side.get(key, {}).get(('class',), []) for side in (left, right))
        if len(a) == len(b) == 1 and Counter(a[0]) == Counter(b[0]):
            cause += '_order'
    elif group == 'instructions' and len(sites) == len(detail['methods']):
        cause = 'instructions:decrement_to_iinc'
    result = {'cause': cause, 'methods': dict(methods)}
    if sites:
        result['decrement_sites'] = sites
    return result


def review_summary(reviews):
    counts = Counter()
    classes = Counter()
    methods = 0
    for item in reviews.values():
        methods += len(item['methods'])
        signals = Counter(signal for labels in item['methods'].values() for signal in labels)
        counts.update(signals)
        classes.update(signals.keys())
    return {'causes': Counter(item['cause'] for item in reviews.values()),
            'distinct_methods': methods,
            'signals': {key: {'methods': count, 'classes': classes[key]} for key, count in counts.items()},
            'by_path': reviews}


def difference(center, rebuilt):
    if center == rebuilt:
        return {'group': 'identical', 'changes': []}
    left, right = sections(center), sections(rebuilt)
    changes = {key for key in left.keys() | right.keys() if left.get(key) != right.get(key)}
    # 한 클래스에 차이가 여러 개면 첫 분류만 집계하고 겹치는 근거도 남긴다.
    if changes & {'class', 'methods', 'fields'}:
        group = 'declarations'
    elif 'instructions' in changes:
        group = 'instructions'
    elif changes & {'limits', 'handlers'}:
        group = 'code_structure'
    elif any(k.startswith('attribute:') and k.split(':')[1] not in DEBUG for k in changes):
        group = 'metadata'
    elif 'pool_entries' in changes:
        group = 'pool_entries'
    elif 'pool' in changes:
        group = 'pool_layout'
    elif changes and changes <= {'attribute:' + name for name in DEBUG} and max(left['pool_entries'].values()) == 1:
        group = 'debug_only'
    else:
        group = 'other_layout'
    detail = attribution(group, changes, left, right)
    return {'group': group, 'changes': sorted(changes), 'detail': detail,
            'review': review(group, changes, detail, left, right)}


def check_history(previous, current):
    if previous != current:
        raise ValueError('이전 대조의 JAR 해시·집계 또는 경로별 분류와 불일치')


def report(repository, assembly, baseline=None, previous=None):
    pin = inputs.pins(ROOT)[inputs.BINARY]
    center, _ = inputs.unpack(inputs.checked(repository / inputs.BINARY, pin))
    evidence = json.loads(RECOVERY.read_bytes())['evidence']
    rebuilt_pin, = (entry for entry in evidence if entry['kind'] == 'javac')
    rebuilt = assembly / inputs.BINARY.name
    data = rebuilt.read_bytes()
    if inputs.fingerprint(data)['sha256'] != rebuilt_pin['input_jar_sha256']:
        raise ValueError('고정한 -g 조립 JAR SHA-256 불일치')
    files, _ = inputs.unpack(data)
    paths = {name for name in center if name.endswith('.class')}
    if len(paths) != 418 or paths != {name for name in files if name.endswith('.class')}:
        raise ValueError('센터·조립본 클래스 418개 경로 불일치')
    classes, details, reviews = {}, {}, {}
    for name in sorted(paths):
        item = difference(center[name], files[name])
        if 'detail' in item:
            details[name] = item.pop('detail')
            reviews[name] = item.pop('review')
        classes[name] = item
    groups = Counter(item['group'] for item in classes.values())
    result = {'center_sha256': pin['sha256'], 'assembly_sha256': rebuilt_pin['input_jar_sha256'],
              'classes': len(paths), 'different': len(paths) - groups['identical'], 'groups': groups,
              'changes': Counter(key for item in classes.values() for key in item['changes']), 'paths': classes}
    if baseline:
        data = baseline.read_bytes()
        check_history(json.loads(data), result)
        result['baseline_sha256'] = inputs.fingerprint(data)['sha256']
    result['kinds'] = Counter(item['kind'] for item in details.values())
    result['attribution'] = details
    if previous:
        data = previous.read_bytes()
        check_history(json.loads(data), result)
        result['previous_sha256'] = inputs.fingerprint(data)['sha256']
    result['review'] = review_summary(reviews)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, default=ROOT / 'build/phase7/center')
    parser.add_argument('--assembly', type=Path, required=True, help='고정한 -g 조립 JAR 디렉터리')
    parser.add_argument('--baseline', type=Path, help='해시·집계·경로별 분류를 대조할 11차 delta.json')
    parser.add_argument('--previous', type=Path, help='같은 --baseline 조건에서 생성한 12차 delta.json')
    args = parser.parse_args()
    try:
        result = report(args.repository, args.assembly, args.baseline, args.previous)
    except (OSError, ValueError, KeyError, IndexError, BadZipFile) as exc:
        parser.exit(1, f'validation 클래스 대조 실패: {exc}\n')
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))


if __name__ == '__main__':
    main()
