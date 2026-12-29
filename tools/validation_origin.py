"""4.3.2 Validation의 원본 모듈과 배포 클래스별 SourceFile·공개 소스를 대조한다."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from verification.runtime.validation import recipe
from . import notice_audit, phase2, provenance, recovery43, validation_inputs as vi, validation_sources as release

# 보관본의 클래스 → SourceFile → 공개 트리 대응. 같은 건수로 경로가 바뀌어도 실패한다.
MAPPING_SHA256 = '5d2d4b79e7934fb1f76fa652275392d9f076129f273b2c3800cc59d33c34c2d5'


def link_classes(binary, java):
    """패키지와 클래스 속성으로만 연결한다. '$'나 파일명으로 누락을 메우지 않는다."""
    classes = {path: {} for path in java}
    for name, data in binary.items():
        if not name.endswith('.class'):
            continue
        source = notice_audit.source_file(data)
        if source is None:
            raise ValueError(f'{name}: SourceFile 누락')
        folder, sep, _ = name.rpartition('/')
        path = folder + sep + source
        if path not in classes:
            raise ValueError(f'{name}: 대응 소스 누락: {path}')
        classes[path][name] = {'sha256': hashlib.sha256(data).hexdigest(), 'major': int.from_bytes(data[6:8], 'big')}
    for path, linked in classes.items():
        if not linked:
            raise ValueError(f'{path}: 참조 클래스 누락')
    return classes


def source_map(binary, sources, tag, roots):
    differences = vi.compare_resources(tag, sources)
    for path, status in differences.items():
        if status not in ('identical', 'crlf-only'):
            raise ValueError(f'{path}: 공개 트리와 센터 소스 불일치 ({status})')
    inventory = vi.inventory(sources, True)
    headers = inventory['generated_headers']
    java = (path for path in sources if path.endswith('.java'))
    result = {}
    for path, classes in link_classes(binary, java).items():
        entry = {'sha256': inventory['entries'][path]['sha256'], 'tag_path': roots[path] + path,
                 'tag_sha256': hashlib.sha256(tag[path]).hexdigest(), 'comparison': differences[path],
                 'classes': classes}
        if path in headers:
            entry['generated_header'] = headers[path]
        result[path] = entry
    return result


def report(source, repository, historical):
    lock, _, _ = provenance.check(phase2.ROOT)
    tag = phase2.CURRENT['4.3.2']
    revision = lock['releases'][tag]
    pins = vi.pins(phase2.ROOT)
    root_pin = pins[vi.GIT_POMS[Path('pom.xml')]]
    if revision['commit'] != recovery43.COMMIT or any(revision[k] != v for k, v in root_pin.items()):
        raise ValueError(f'{tag}: 릴리스와 실행환경 원장 불일치')
    git_poms = {path.as_posix(): pins[key] for path, key in vi.GIT_POMS.items()}
    for path, pin in git_poms.items():
        vi.checked(source / path, pin)
    consumer = vi.fingerprint((source / vi.CONSUMER).read_bytes())
    if consumer['sha256'] != vi.CONSUMER_SHA256:
        raise ValueError('MVC RteFieldChecks.java SHA-256 불일치')
    module = vi.module_files(source / vi.MODULE)
    pom = vi.checked(repository / vi.POM, pins[vi.POM])
    binary, _ = vi.unpack(vi.checked(repository / vi.BINARY, pins[vi.BINARY]))
    sources, _ = vi.unpack(vi.checked(repository / vi.SOURCES, pins[vi.SOURCES]))
    sources.pop('META-INF/MANIFEST.MF')
    tree, roots = release.release_files(vi.checked(historical / 'tag.zip', recipe.TAG))
    pavlab, _ = vi.unpack(vi.checked(historical / vi.BINARY.name, recipe.PAVLAB))
    center = recipe.center_inputs(module, pom, binary, pavlab)
    if vi.resources(tree) != vi.resources(pavlab):
        raise ValueError('포크와 PavLab 리소스 불일치')
    mapping = source_map(binary, sources, tree, roots)
    digest = hashlib.sha256(provenance.encode(mapping)).hexdigest()
    if digest != MAPPING_SHA256:
        raise ValueError('센터 클래스·소스·공개 트리 대응 SHA-256 불일치')
    git = vi.inventory({p: data for p, data in module.items() if p != 'pom.xml'}, True)
    resources = vi.resources(binary)
    headers = Counter('ANTLR' if row['generated_header'].startswith('// $ANTLR ') else 'JavaCC'
                      for row in mapping.values() if 'generated_header' in row)
    return {'decision': 'HOLD', 'original_center_command_verified': False,
            'git': {'tag': tag, 'commit': revision['commit'], 'module_sha256': vi.MODULE_SHA256,
                    'poms': git_poms, 'consumer': {vi.CONSUMER.as_posix(): consumer},
                    'java': git['java'], 'classes': git['classes'], 'resources': git['entries']},
            'center': {**center, 'inputs': {p.as_posix(): pins[p] for p in (vi.POM, vi.BINARY, vi.SOURCES)},
                       'sources_vs_git_resources': vi.compare_resources(resources, vi.resources(sources))},
            'historical': {'commit': release.COMMIT, 'zip': recipe.TAG, 'pavlab': recipe.PAVLAB},
            'java': len(mapping), 'classes': sum(len(row['classes']) for row in mapping.values()),
            'generated_headers': headers, 'grammars': sorted(p for p in resources if p.endswith(('.g', '.jj'))),
            'mapping_sha256': digest, 'mapping': mapping}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='v4.3.2-Final 원본 루트')
    parser.add_argument('--repository', type=Path, required=True, help='센터 Maven 로컬 사본')
    parser.add_argument('--historical', type=Path, default=release.WORK, help='태그 ZIP과 PavLab JAR 폴더')
    args = parser.parse_args()
    try:
        result = report(**vars(args))
    except (OSError, ValueError, KeyError, BadZipFile, ParseError) as exc:
        parser.exit(1, f'Validation 원본 대조 실패: {exc}\n')
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
