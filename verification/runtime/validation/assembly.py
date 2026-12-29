"""4.3.2 validation 원본과 파생본의 리소스 → target/classes → JAR을 읽기 전용으로 추적한다."""

import argparse
import json
from pathlib import Path
from zipfile import BadZipFile

from tools import recovery43, validation_inputs as vi
from tools.phase2 import ROOT
from .build import class_paths


def tree(root):
    files = {}
    for path in root.rglob('*'):
        if path.is_symlink():
            raise ValueError(f'검사 경로에 심볼릭 링크: {path}')
        if path.is_file():
            files[path.relative_to(root).as_posix()] = path.read_bytes()
    return files


def check_stage(stage, files, expected):
    if files.keys() != expected.keys():
        missing = sorted(expected.keys() - files.keys())
        extra = sorted(files.keys() - expected.keys())
        raise ValueError(f'{stage} 경로 불일치: 누락 {missing}, 추가 {extra}')
    changed = sorted(name for name, data in expected.items() if files[name] != data)
    if changed:
        raise ValueError(f'{stage} 바이트 불일치: {changed}')


def trace(source, pom, resources, classes, reference):
    module = source / vi.MODULE
    if (module / 'pom.xml').read_bytes() != pom:
        raise ValueError(f'{module}: Git POM 불일치')
    expected = resources | classes
    for path in (module / recovery43.RESOURCES, module / 'target/classes'):
        check_stage(path, tree(path), expected)
    jar = module / 'target' / vi.BINARY.name
    data = jar.read_bytes()
    files, _ = vi.unpack(data)
    if files.get(vi.EMBEDDED) != pom:
        raise ValueError(f'{jar}: 내장 POM 불일치')
    for name in vi.METADATA:
        files.pop(name, None)
    check_stage(jar, files, expected)
    actual = class_paths(files)
    return {**vi.fingerprint(data), 'classes': len(actual), 'resources': len(files) - len(actual),
            'missing': sorted(reference - actual), 'extra': sorted(actual - reference)}


def report(original, reconstructed, repository, assembly):
    pins = vi.pins(ROOT)
    center, _ = vi.unpack(vi.checked(repository / vi.BINARY, pins[vi.BINARY]))
    reference = class_paths(center)
    module = vi.module_files(original / vi.MODULE)
    pom = module.pop('pom.xml')
    git = {name.removeprefix('src/main/resources/'): data for name, data in module.items()}
    if len(reference) != 418 or center.get(vi.EMBEDDED) != pom or vi.resources(center) != git:
        raise ValueError('센터 클래스 수 또는 Git POM·리소스 불일치')
    receipt = (assembly / 'receipt.json').read_bytes()
    classes, evidence = recovery43.check_assembly((assembly / vi.BINARY.name).read_bytes(),
                                                  json.loads(receipt), git, center, pins)
    evidence['receipt_sha256'] = vi.fingerprint(receipt)['sha256']
    return {'assembly': evidence, 'original': trace(original, pom, git, {}, reference),
            'reconstructed': trace(reconstructed, pom, git, classes, reference),
            'original_center_command_verified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, required=True, help='원본 빌드의 source43')
    parser.add_argument('--reconstructed', type=Path, required=True, help='클래스를 보충한 파생 빌드의 source43')
    parser.add_argument('--repository', type=Path, required=True, help='센터 0.9 로컬 저장소')
    parser.add_argument('--assembly', type=Path, required=True, help='조립 JAR과 receipt.json이 있는 폴더')
    args = parser.parse_args()
    try:
        result = report(args.original, args.reconstructed, args.repository, args.assembly)
    except (OSError, ValueError, KeyError, BadZipFile) as exc:
        parser.exit(1, f'validation 조립 경로 대조 실패: {exc}\n')
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
