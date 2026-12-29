"""고정한 validation 0.9 센터·-g 조립 JAR에서 클래스 파일의 차이 위치를 대조한다."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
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


def constant_pool(reader):
    # JVMS §4.4, major 47·49 전용. 숫자·수정 UTF-8은 변환 없이 태그와 바이트를 보존한다.
    count = reader.number()
    pool = [None] * count
    index = 1
    while index < count:
        tag = reader.number(1)
        if tag == 1:
            value = reader.take(reader.number())
        elif tag in (3, 4, 5, 6):
            value = reader.take(4 if tag < 5 else 8)
        elif tag in (7, 8):
            value = (reader.number(),)
        elif tag in (9, 10, 11, 12):
            value = (reader.number(), reader.number())
        else:
            raise ValueError(f'지원하지 않는 상수 풀 태그: {tag}')
        pool[index] = (tag, value)
        index += 2 if tag in (5, 6) else 1
    if index != count:
        raise ValueError('상수 풀 슬롯 수 불일치')
    # Class/String/NameAndType → Utf8, 이후 멤버 참조 → Class + NameAndType.
    for tags in ((7, 8, 12), (9, 10, 11)):
        for index, entry in enumerate(pool):
            if entry and entry[0] in tags:
                pool[index] = (entry[0], *(pool[ref] for ref in entry[1]))
    return pool


# JVMS §6.5. 상수 풀을 읽는 명령만 해당 인덱스를 치환한다. 점프 거리·패딩 등은 그대로 둔다.
POOL_OPS = {0x12, 0x13, 0x14, *range(0xb2, 0xba), 0xbb, 0xbd, 0xc0, 0xc1, 0xc5}
ONE = {0x10, *range(0x15, 0x1a), *range(0x36, 0x3b), 0xa9, 0xbc}
TWO = {0x11, 0x84, *range(0x99, 0xa9), 0xc6, 0xc7}


def instructions(code, pool):
    reader = Reader(code)
    start = 0
    while reader.pos < len(code):
        op = reader.number(1)
        if op in POOL_OPS:
            yield code[start:reader.pos], pool[reader.number(1 if op == 0x12 else 2)]
            start = reader.pos
            if op in (0xb9, 0xc5):  # invokeinterface의 count·0, multianewarray의 차원
                reader.take(2 if op == 0xb9 else 1)
        elif op in ONE:
            reader.take(1)
        elif op in TWO:
            reader.take(2)
        elif op in (0xc8, 0xc9):
            reader.take(4)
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
    yield code[start:], None


def sections(data):
    reader = Reader(data)
    if reader.take(4) != b'\xca\xfe\xba\xbe' or reader.number(4) not in (47, 49):
        raise ValueError('validation 클래스 헤더 불일치')
    pool = constant_pool(reader)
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
                result['instructions'][owner] = tuple(instructions(code, pool))
                result['handlers'][owner] = tuple((body.take(6), pool[body.number()]) for _ in range(body.number()))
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
                else:  # LineNumberTable 및 해석하지 않은 속성은 본문 전체를 비교한다.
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
    return {'group': group, 'changes': sorted(changes)}


def report(repository, assembly):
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
    classes = {name: difference(center[name], files[name]) for name in sorted(paths)}
    groups = Counter(item['group'] for item in classes.values())
    return {'center_sha256': pin['sha256'], 'assembly_sha256': rebuilt_pin['input_jar_sha256'],
            'classes': len(paths), 'different': len(paths) - groups['identical'], 'groups': groups,
            'changes': Counter(key for item in classes.values() for key in item['changes']), 'paths': classes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, default=ROOT / 'build/phase7/center')
    parser.add_argument('--assembly', type=Path, required=True, help='고정한 -g 조립 JAR 디렉터리')
    args = parser.parse_args()
    try:
        result = report(args.repository, args.assembly)
    except (OSError, ValueError, KeyError, IndexError, BadZipFile) as exc:
        parser.exit(1, f'validation 클래스 대조 실패: {exc}\n')
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))


if __name__ == '__main__':
    main()
