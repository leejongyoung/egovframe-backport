"""공개 포크의 0.9 태그, 센터 소스와 PavLab 클래스의 대응을 대조한다."""

import argparse
import json
from collections import Counter
from http.client import HTTPException
from io import BytesIO
from urllib.request import Request, build_opener
from zipfile import BadZipFile, ZipFile

from . import validation_inputs as vi
from .phase2 import MAVEN, ROOT
from .sync import NoRedirect

COMMIT = '035f50e8dc4b817c1305953032858caa4a43d0cc'
MODULE = f'spring-modules-{COMMIT}/projects/validation/'
ROOTS = ('src/java/', 'tiger/src/java/', 'src/etc/resources/', 'tiger/src/etc/resources/')
HANDLER = 'org/springmodules/validation/bean/conf/namespace/ValidatorNamespaceHandler.java'
WORK = ROOT / 'build/phase9/01'


def acquire(name, url, pin, fetch):
    path = WORK / name
    if not fetch or path.exists():
        return vi.checked(path, pin)
    request = Request(url, headers={'User-Agent': 'egovframe-backport/1.0 (release evidence cache)'})
    with build_opener(NoRedirect).open(request, timeout=30) as response:
        data = response.read(pin['bytes'] + 1)
        if response.status != 200 or vi.fingerprint(data) != pin:
            raise ValueError(f'{name}: HTTP 상태, 크기 또는 SHA-256 불일치')
    WORK.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(data)
    return data


def release_files(data):
    files, roots = {}, {}
    with ZipFile(BytesIO(data)) as archive:
        for entry in archive.infolist():
            if entry.is_dir() or not entry.filename.startswith(MODULE):
                continue
            relative = entry.filename[len(MODULE):]
            for root in ROOTS:
                if relative.startswith(root):
                    name = relative[len(root):]
                    if name in files:
                        raise ValueError(f'소스 루트 간 경로 중복: {name}')
                    files[name] = archive.read(entry)
                    roots[name] = root
                    break
    return files, roots


def compare(tag, sources, binary):
    files, roots = release_files(tag)
    center, _ = vi.unpack(sources)
    center.pop('META-INF/MANIFEST.MF')
    pavlab, _ = vi.unpack(binary)
    status = vi.compare_resources(files, center)
    java = Counter(value for name, value in status.items() if name.endswith('.java'))
    resources = Counter(value for name, value in status.items() if not name.endswith('.java'))
    if mismatch := [p for p, value in status.items() if value not in ('identical', 'crlf-only')]:
        raise ValueError(f'센터 소스 불일치: {mismatch[0]} ({status[mismatch[0]]})')
    if vi.resources(files) != vi.resources(pavlab):
        raise ValueError('태그와 PavLab 리소스 불일치')

    # 내부 클래스는 최상위 형식 이름에 연결한다. SourceFile 속성이나 빌드 이력의 증명은 아니다.
    counts = Counter()
    matched = set()
    for name, data in pavlab.items():
        if not name.endswith('.class'):
            continue
        source = name[:-6].partition('$')[0] + '.java'
        root = roots.get(source)
        major = int.from_bytes(data[6:8], 'big')
        expected = 49 if root == 'tiger/src/java/' and source != HANDLER else 47
        if root is None or major != expected:
            raise ValueError(f'PavLab 클래스 경로 또는 버전 불일치: {name} ({major})')
        counts[f'{root} major {major}'] += 1
        matched.add(source)
    if missing := [p for p in files if p.endswith('.java') and p not in matched]:
        raise ValueError(f'대응 클래스 누락: {missing[0]}')
    inventories = {label: vi.inventory(tree, False) for label, tree in [('tag', files), ('center', center)]}
    return {'commit': COMMIT, 'roots': Counter(roots.values()), 'java': java, 'resources': resources,
            'pavlab_classes': counts, 'java_sha256': {k: v['tree_sha256']['java'] for k, v in inventories.items()},
            'field_sha256': {k: v['field_checks'][vi.FIELD + '.java']['sha256'] for k, v in inventories.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='build/phase9/01 아래 없는 파일만 내려받기')
    args = parser.parse_args()
    try:
        sources = acquire(vi.SOURCES.name, MAVEN + vi.SOURCES.as_posix(), vi.pins(ROOT)[vi.SOURCES], args.fetch)
        tag = acquire('tag.zip', f'https://codeload.github.com/astubbs/spring-modules/zip/{COMMIT}',
                      {'bytes': 5501024, 'sha256': '259975de2856240a6dd76016811b46c21e05c382f600922a4f60d8814d9a1ee8'}, args.fetch)
        binary = acquire(vi.BINARY.name, 'https://maven2.pavlab.msl.ubc.ca/org/springmodules/'
                         f'{vi.NAME}/0.9/{vi.BINARY.name}',
                         {'bytes': 475758, 'sha256': '511e5ec7e05eb615592bbc9fb6ef64167c50b6e790fa8fd82de9fa40d0db4040'}, args.fetch)
        print(json.dumps(compare(tag, sources, binary), indent=2, sort_keys=True))
    except (OSError, HTTPException, BadZipFile, ValueError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
