"""미제출 검토용 ZIP 또는 별도 결정의 적용 범위를 오프라인으로 대조한다."""

import argparse
import csv
import hashlib
import io
import re
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from . import catalog
from .phase2 import rows

ACTIONS = ('send-inquiry', 'adopt-candidate', 'release')
DECISION_FIELDS = ('recorded_at', 'action', 'target', 'path', 'sha256', 'state', 'reviewer', 'reason')

MAX_DRAFT = 64 * 1024
# 초안의 경로와 바이트만 고정하며 검토자 승인을 뜻하지 않는다.
DRAFTS = {
    'contribution/issue-503.md': 'c6074246c759e9a4169313c4eaf91f62b0d87223f057750d76fb532ca1a35d25',
    'contribution/issue-505.md': 'fff59fb932ab35b96f85879202857bdb9d81cf48df5734b4641da16ccb0fe083',
    'contribution/brief.ko.md': '23a9d4fe88c0e5e8eb1b6545d2903f6a67b5e7ea1baaa0cc0db0bc5cdf786b60',
    'contribution/brief.en.md': 'f388b6059bbecd1a232d50848cf619f12977abef43dd8d2dd5d900e5d8c36c32',
    'contribution/runtime-readme.patch': '75789e4a1e243856ee87693ad725f84f2082504df3b49532e62656d11f4e5c9e',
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
    return hashlib.sha256(data).hexdigest()


def verify(path, root=catalog.ROOT):
    if path.suffix != '.zip' or path.is_symlink() or not path.is_file():
        raise ValueError('검증 대상은 .zip 일반 파일이어야 합니다.')
    # 전달받은 ZIP을 열어 풀지 않는다. 추가 항목·주석·후행 데이터까지 전체 바이트로 대조한다.
    expected = package(root)
    with path.open('rb') as stream:
        if stream.read(len(expected) + 1) != expected:
            raise ValueError('검토용 ZIP 불일치: 원문·경로·목록 또는 ZIP 형식이 다릅니다.')
    return hashlib.sha256(expected).hexdigest()


def check_scope(path, action, target, decisions=None):
    """한 결정 이력의 마지막 행만 대조한다. 승인 발급·전달·배포는 하지 않는다."""
    if action not in ACTIONS or not target or target.strip() != target or not target.isprintable():
        raise ValueError('행위 한 건과 대상 한 곳을 지정하세요.')
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise ValueError('결정 대상은 비어 있지 않은 일반 파일이어야 합니다.')
    if action == 'send-inquiry' and path.suffix.lower() not in ('.txt', '.md'):
        raise ValueError('기술 문의는 첨부 없이 최종 문안 한 건만 대조합니다.')
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if decisions is None:
        raise ValueError(f'최종 결정 없음 · SHA-256 {digest}')
    if decisions.is_symlink() or not decisions.is_file():
        raise ValueError('별도 결정 기록 일반 파일이 필요합니다.')
    latest = previous = None
    for row in rows(decisions, DECISION_FIELDS):
        if any(not value or value.strip() != value or not value.isprintable() for value in row.values()):
            raise ValueError('결정 기록에 빈 값, 앞뒤 공백 또는 제어 문자가 있습니다.')
        if (row['action'], row['target'], row['path']) != (action, target, str(path)):
            raise ValueError('결정의 행위·대상·파일 경로가 다릅니다.')
        if row['state'] not in ('approved', 'deferred', 'rejected', 'revoked') or not re.fullmatch(
                '[a-f0-9]{64}', row['sha256']):
            raise ValueError('결정 상태 또는 SHA-256 형식 오류')
        stamp = datetime.strptime(row['recorded_at'], '%Y-%m-%dT%H:%M:%S.%fZ')
        if previous is not None and stamp <= previous:
            raise ValueError('결정 시각 순서 오류')
        previous = stamp
        latest = row
    if not latest or latest['state'] != 'approved' or latest['sha256'] != digest:
        raise ValueError(f'최신 명시 승인 없음 또는 파일 불일치 · SHA-256 {digest}')
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--output', type=Path, help='저장소 build/ 아래의 ZIP 경로')
    mode.add_argument('--verify', type=Path, help='현재 초안과 대조할 ZIP 경로')
    mode.add_argument('--check-scope', type=Path, help='결정과 대조할 실제 최종 문안 또는 패키지')
    parser.add_argument('--action', choices=ACTIONS)
    parser.add_argument('--target', help='수신처·채널·공개 범위 또는 채택·배포 대상 식별자')
    parser.add_argument('--decisions', type=Path, help='한 결정의 비공개 CSV 이력')
    args = parser.parse_args()
    if args.check_scope:
        if not args.action or not args.target:
            parser.error('--check-scope에는 --action과 --target이 필요합니다.')
        try:
            digest = check_scope(args.check_scope, args.action, args.target, args.decisions)
        except (OSError, ValueError, csv.Error) as exc:
            parser.exit(1, f'HOLD · {exc}\n')
        print(f'{args.action} 결정 범위 일치 · SHA-256 {digest} · 진위·다른 요건 미검증 · 미실행')
        return
    if any(value is not None for value in (args.action, args.target, args.decisions)):
        parser.error('결정 대조 인자는 --check-scope에만 사용하세요.')
    try:
        digest = export(args.output) if args.output else verify(args.verify)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'검토용 ZIP 처리 실패: {exc}\n')
    action = '생성' if args.output else '검증'
    print(f'검토용 ZIP {action} 완료 · SHA-256 {digest} · 미제출 초안 {len(DRAFTS)}개 · 공개 전 별도 승인 필요')


if __name__ == '__main__':
    main()
