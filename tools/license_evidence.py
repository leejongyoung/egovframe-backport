"""POM의 SPDX 선언 근거와 JAR별 LICENSE·NOTICE 단서를 분리해 검토표로 내보낸다."""

import argparse
import csv
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from tools import attribution, cache, inventory, phase2, rights

OUTPUT = phase2.ROOT / 'build/phase8/11/license-evidence.csv'
PHASE9 = phase2.ROOT / 'build/phase9/16'
HEADER = (*phase2.GAV, 'declared_spdx', 'parent_spdx', 'binary_apache_text', 'sources_apache_text',
          'review_reasons', 'follow_up', *(key for key in attribution.HEADER if key not in phase2.GAV),
          'parent_check', 'parent_license_url', 'review_routes')


def read_pom(pin, repositories):
    """지정한 캐시에 같은 좌표가 여럿이면 모두 원장과 일치해야 한다."""
    relative = pin.relative
    raw = None
    for repository in repositories:
        try:
            with (repository / relative).open('rb') as stream:
                raw = stream.read(cache.MAX_POM + 1)
        except FileNotFoundError:
            continue
        if len(raw) > cache.MAX_POM or hashlib.sha256(raw).hexdigest() != pin.sha256:
            raise ValueError(f'{relative.name}: POM 크기 또는 SHA-256 불일치')
    if raw is None:
        raise ValueError(f'{relative.name}: 부모 선언 대조에 필요한 POM 누락')
    project = ET.fromstring(raw)
    name, url, _ = inventory.project_declarations(project, pin.gav)
    ns = phase2.NS if project.tag != 'project' else None
    return project, ns, name, url


def single_text(element, field, ns):
    nodes = element.findall(field, ns)
    if len(nodes) != 1:
        raise ValueError(f'부모 POM의 {field} 누락 또는 중복')
    return (nodes[0].text or '').strip()


def verify_parent_chain(row, repository, parent_repositories):
    """XML의 경로를 따르지 않고 고정한 좌표별로 실제 상위 참조와 첫 선언을 대조한다."""
    chain = attribution.PARENTS[row['pom_sha256']]
    if row['pom_evidence'] != 'parent' or row['parent_chain'] != ';'.join(chain):
        raise ValueError(f"{row['artifact']}: 부모 근거 불일치")
    child = cache.Pin(tuple(row[key] for key in phase2.GAV), '.pom', row['pom_sha256'])
    project, ns, _, _ = read_pom(child, (repository,))
    for ref in chain:
        coordinate, digest = ref.split('@')
        gav = tuple(coordinate.split(':'))
        parents = project.findall('parent', ns)
        if (project.find('licenses/license', ns) is not None or len(parents) != 1
                or tuple(single_text(parents[0], key, ns) for key in ('groupId', 'artifactId', 'version')) != gav):
            raise ValueError(f'{coordinate}: 상위 참조 또는 중간 라이선스 선언 불일치')
        project, ns, name, url = read_pom(cache.Pin(gav, '.pom', digest), parent_repositories)
        if single_text(project, 'packaging', ns) != 'pom':
            raise ValueError(f'{coordinate}: 부모 POM 패키징 불일치')
    if (name != row['parent_license'] or name not in rights.APACHE_NAMES or url != rights.APACHE
            or single_text(project, 'licenses/license/name', ns) != name
            or single_text(project, 'licenses/license/url', ns) != url):
        raise ValueError(f'{coordinate}: 부모 라이선스 이름 또는 주소 불일치')
    return url


def apache_text(row, jar):
    status = row[f'{jar}_license']
    if status != 'present':
        return status
    if f'{jar}-license:check-apache-text' in row['evidence_gaps'].split(';'):
        return 'insufficient'
    return 'phrases'


def assess(row, repository=None, parent_repositories=()):
    declared = parent = 'NOASSERTION'
    reasons = []
    routes = []
    follow_up = []
    parent_check = parent_url = ''
    if parent_repositories and row['pom_sha256'] in attribution.PARENTS:
        parent_url = verify_parent_chain(row, repository, parent_repositories)
        parent_check = 'verified'
    texts = {jar: apache_text(row, jar) for jar in ('binary', 'sources')}
    if row['pom_evidence'] == 'unknown' or any(
            texts[jar] == 'unknown' or row[f'{jar}_notice'] == 'unknown' for jar in texts):
        routes.append('recover-cache')
    if rights.apache_declared(row):
        if row['pom_evidence'] == 'direct':
            declared = 'Apache-2.0'
        else:
            parent = 'Apache-2.0'
            reasons.append('parent-only')
            if not parent_check:
                parent_check = 'recorded'
                routes.append('parent-chain')
                follow_up.append('부모 POM 원문·해시와 선언 경로 재대조')
            routes.append('parent-scope')
    else:
        reasons.append('unresolved-declaration')
        routes.append('declaration')
        follow_up.append('해당 버전의 선언 원문·주소와 적용 범위 확인')
    if row['evidence_gaps']:
        reasons.append('evidence-gaps')
    for jar, status in texts.items():
        if status in ('absent', 'insufficient'):
            routes.append(f'{jar}-copy')
    if any(row[f'{jar}_notice'] == 'absent' for jar in texts) or 'check-jpa-2.7-M2' in row['evidence_gaps']:
        routes.append('supplier-notice')
    if '-license:unidentified:' in row['evidence_gaps']:
        routes.append('unidentified-license')
    if row['component_hints'] or row['third_party_terms']:
        reasons.append('third-party-clues')
        routes.append('third-party')
    follow_up.extend(rights.follow_up(row))
    for term in row['third_party_terms'].split(';'):
        if term:
            follow_up.append(f'제3자 조건 대조: {rights.TERMS[term]}')
    return dict(row, declared_spdx=declared, parent_spdx=parent,
                binary_apache_text=texts['binary'], sources_apache_text=texts['sources'],
                review_reasons=';'.join((*reasons, 'manual-review')), follow_up=';'.join(follow_up),
                parent_check=parent_check, parent_license_url=parent_url, review_routes=';'.join(routes))


def export(repository, output, parent_repositories=()):
    repository = repository.resolve()
    parent_repositories = tuple(path.resolve() for path in parent_repositories)
    inputs = (repository, *parent_repositories)
    target = output.resolve()
    if not all(path.is_dir() for path in inputs):
        raise ValueError('기존 로컬 Maven 저장소를 지정하세요.')
    if (output.is_symlink() or not any(target.is_relative_to(root) for root in (OUTPUT.parent, PHASE9))
            or target.suffix != '.csv' or any(target.is_relative_to(path) for path in inputs)):
        raise ValueError('캐시와 분리된 build/phase8/11/ 또는 build/phase9/16/ 아래의 CSV를 지정하세요.')
    target.parent.mkdir(parents=True, exist_ok=True)
    total = declared = parents = verified = gaps = 0
    with TemporaryDirectory(dir=target.parent) as tmp:
        pending = Path(tmp) / target.name
        with pending.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, HEADER, lineterminator='\n')
            writer.writeheader()
            for evidence in attribution.records(repository):
                row = assess(dict(zip(attribution.HEADER, evidence, strict=True)), repository, parent_repositories)
                writer.writerow(row)
                total += 1
                declared += row['declared_spdx'] != 'NOASSERTION'
                parents += row['parent_spdx'] != 'NOASSERTION'
                verified += row['parent_check'] == 'verified'
                gaps += bool(row['evidence_gaps'])
        if not total:
            raise ValueError('조사 대상 없음')
        pending.replace(target)
    summary = f'total={total} direct={declared} parent_only={parents} with_gaps={gaps} manual_review={total}'
    if parent_repositories:
        summary += f' parent_verified={verified}'
    print(summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--parent-repository', type=Path, action='append', default=[],
                        help='부모 선언을 재대조할 로컬 Maven 저장소 (여러 번 지정 가능)')
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        export(args.repository, args.output, args.parent_repository)
    except (OSError, ValueError, RuntimeError, ET.ParseError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
