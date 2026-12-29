"""미제출 초안과 README 패치만 담은 검토용 ZIP을 오프라인으로 생성하거나 대조한다."""

import argparse
import hashlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from . import catalog

MAX_DRAFT = 64 * 1024
# 초안의 경로와 바이트만 고정하며 검토자 승인을 뜻하지 않는다.
DRAFTS = {
    'contribution/issue-503.md': '6f2183b92d8737a4f57da458f82707108adbd36888c1ce2be521c66154ac5ba4',
    'contribution/issue-505.md': 'd0ad947a1ee21fe3c2f8c237c97f7884d0448e9ab0429abe3dad166de3a959ce',
    'contribution/brief.ko.md': '54c67e0c5c4ad89e12898c1e4c3b50d19685fdb55f19cfd3d6e60921dc2cc91a',
    'contribution/brief.en.md': '39916b1640604ac7556c6d7d6697f206193e2edaf6d9d7c1b4ae3c806242f414',
    'contribution/runtime-readme.patch': 'f56158b1d232520d9a21caa26a6c1f385b890afb44c6dda8088e53e8853e90ac',
}


def member(name):
    # ZipInfo의 고정 시각과 무압축 형식을 사용하고 로컬 권한·소유자 정보는 복사하지 않는다.
    info = ZipInfo(name)
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    return info


def package(root):
    if (root / 'contribution').is_symlink():
        raise ValueError('contribution/ 링크는 허용하지 않습니다.')
    buffer = io.BytesIO()
    manifest = []
    with ZipFile(buffer, 'w') as archive:
        for name, expected in DRAFTS.items():
            source = root / name
            if source.is_symlink() or not source.is_file():
                raise ValueError(f'{name}: 일반 파일이 필요합니다.')
            with source.open('rb') as stream:
                data = stream.read(MAX_DRAFT + 1)
            if len(data) > MAX_DRAFT:
                raise ValueError(f'{name}: 초안 크기 제한을 초과했습니다.')
            digest = hashlib.sha256(data).hexdigest()
            if digest != expected:
                raise ValueError(f'{name}: 초안 SHA-256 불일치. 공개 범위를 다시 검토하세요.')
            archive.writestr(member(name), data)
            manifest.append(f'{digest}  {name}\n')
        archive.writestr(member('SHA256SUMS'), ''.join(manifest))
    return buffer.getvalue()


def export(output, root=catalog.ROOT):
    target = output.resolve()
    if not target.is_relative_to(root.resolve() / 'build') or target.suffix != '.zip' or output.is_symlink():
        raise ValueError('출력은 저장소 build/ 아래의 .zip 일반 파일이어야 합니다.')
    data = package(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / target.name
        pending.write_bytes(data)
        pending.replace(target)


def verify(path, root=catalog.ROOT):
    if path.suffix != '.zip' or path.is_symlink() or not path.is_file():
        raise ValueError('검증 대상은 .zip 일반 파일이어야 합니다.')
    # 전달받은 ZIP을 열어 풀지 않는다. 추가 항목·주석·후행 데이터까지 전체 바이트로 대조한다.
    expected = package(root)
    with path.open('rb') as stream:
        if stream.read(len(expected) + 1) != expected:
            raise ValueError('검토용 ZIP 불일치: 원문·경로·목록 또는 ZIP 형식이 다릅니다.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--output', type=Path, help='저장소 build/ 아래의 ZIP 경로')
    mode.add_argument('--verify', type=Path, help='현재 초안과 대조할 ZIP 경로')
    args = parser.parse_args()
    try:
        if args.output:
            export(args.output)
        else:
            verify(args.verify)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'검토용 ZIP 처리 실패: {exc}\n')
    action = '생성' if args.output else '검증'
    print(f'검토용 ZIP {action} 완료 · 미제출 초안 {len(DRAFTS)}개 · 공개 전 별도 승인 필요')


if __name__ == '__main__':
    main()
