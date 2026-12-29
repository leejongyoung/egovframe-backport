"""POM의 SPDX 선언 근거와 JAR별 LICENSE·NOTICE 단서를 분리해 검토표로 내보낸다."""

import argparse
import csv
import hashlib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from tools import attribution, cache, inventory, phase2, rights

OUTPUT = phase2.ROOT / 'build/phase10/29/license-evidence.csv'
OUTPUT_ROOTS = (OUTPUT.parent, phase2.ROOT / 'build/phase8/11', phase2.ROOT / 'build/phase9/16')
HEADER = (*phase2.GAV, 'declared_spdx', 'parent_spdx', 'binary_apache_text', 'sources_apache_text',
          'review_reasons', 'follow_up', *(key for key in attribution.HEADER if key not in phase2.GAV),
          'parent_check', 'parent_license_url', 'review_routes', 'tags', 'declaration_issue',
          'license_pair', 'notice_pair', 'triage')
ROLES = ('binary_license', 'binary_notice', 'sources_license', 'sources_notice')
INDEX_HEADER = ('text_sha256', 'identifier', 'modules', 'occurrences', *ROLES,
                'example_gav', 'example_jar', 'example_jar_sha256', 'example_entry')


@dataclass
class TextEvidence:
    identifier: str
    example: tuple
    modules: int = 0
    counts: Counter = field(default_factory=Counter)


def compare_texts(row, index):
    """본문 단위로만 중복을 제거한다. 같은 내용도 JAR·경로별 출현 횟수는 유지한다."""
    digests = {role: set() for role in ROLES}
    for jar in ('binary', 'sources'):
        for text in row[f'{jar}_texts'].split(';'):
            if not text:
                continue
            kind, entry, digest, identifier = text.split(':')
            if identifier == 'unknown':
                continue
            role = f'{jar}_{kind}'
            digests[role].add(digest)
            if index is not None:
                if digest not in index:
                    gav = ':'.join(row[key] for key in phase2.GAV)
                    index[digest] = TextEvidence(identifier, (gav, jar, row[f'{jar}_sha256'], entry))
                index[digest].counts[role] += 1
    if index is not None:
        for digest in set.union(*digests.values()):
            index[digest].modules += 1

    def compare(kind):
        binary, sources = f'binary_{kind}', f'sources_{kind}'
        if 'unknown' in (row[binary], row[sources]):
            return 'unknown'
        left, right = digests[binary], digests[sources]
        if not left:
            return 'sources-only' if right else 'both-missing'
        if not right:
            return 'binary-only'
        if left == right:
            return 'same'
        return 'different' if left.isdisjoint(right) else 'overlap'

    return compare('license'), compare('notice')


def declaration_issue(row):
    if row['pom_evidence'] in ('absent', 'unknown'):
        return row['pom_evidence']
    if row['pom_evidence'] == 'parent':
        return 'unrecognized'
    name, url = row['pom_license'], row['pom_license_url']
    if ';' in name or ';' in url:
        return 'multiple'
    if not name or not url:
        return 'incomplete'
    if name in rights.APACHE_NAMES or url.replace('http://', 'https://', 1).removesuffix('.txt') == rights.APACHE:
        return 'name-url-mismatch'
    return 'unrecognized'


def triage(routes, issue, gaps):
    """우선 요청 한 건을 고른다. 병행할 요청은 review_routes에 모두 남긴다."""
    if 'recover-cache' in routes:
        return 'recover-cache'
    if issue == 'name-url-mismatch' or 'check-jpa-2.7-M2' in gaps:
        return 'conflict'
    if issue or 'parent-chain' in routes:
        return 'declaration'
    if 'compare-texts' in routes:
        return 'compare-texts'
    if 'binary-copy' in routes and 'sources-copy' in routes:
        return 'both-copies'
    if 'binary-copy' in routes or 'sources-copy' in routes:
        return 'one-copy'
    if 'supplier-notice' in routes:
        return 'supplier-notice'
    return 'manual-review'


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


def assess(row, repository=None, parent_repositories=(), *, index=None):
    declared = parent = 'NOASSERTION'
    issue = ''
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
        issue = declaration_issue(row)
        reasons.append('unresolved-declaration')
        routes.append('declaration')
        follow_up.append('해당 버전의 선언 원문·주소와 적용 범위 확인')
    if row['evidence_gaps']:
        reasons.append('evidence-gaps')
    license_pair, notice_pair = compare_texts(row, index)
    if any(pair in ('overlap', 'different') for pair in (license_pair, notice_pair)):
        routes.append('compare-texts')
        reasons.append('text-difference')
        follow_up.append('바이너리·소스의 서로 다른 본문별 적용 대상과 제공 위치 대조')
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
                parent_check=parent_check, parent_license_url=parent_url, review_routes=';'.join(routes),
                declaration_issue=issue, license_pair=license_pair, notice_pair=notice_pair,
                triage=triage(routes, issue, row['evidence_gaps']))


def write_index(index, path):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(INDEX_HEADER)
        for digest, text in sorted(index.items()):
            writer.writerow((digest, text.identifier, text.modules, text.counts.total(),
                             *(text.counts[role] for role in ROLES), *text.example))


def export(repository, output, parent_repositories=(), text_index=None):
    repository = repository.resolve()
    parent_repositories = tuple(dict.fromkeys(path.resolve() for path in parent_repositories))
    inputs = (repository, *parent_repositories)
    target = output.resolve()
    if not all(path.is_dir() for path in inputs):
        raise ValueError('기존 로컬 Maven 저장소를 지정하세요.')
    if (output.is_symlink() or target.is_dir() or not any(target.is_relative_to(root) for root in OUTPUT_ROOTS)
            or target.suffix != '.csv' or any(target.is_relative_to(path) for path in inputs)):
        raise ValueError('캐시와 분리된 build/phase10/29/, build/phase9/16/ 또는 build/phase8/11/ 아래의 CSV를 지정하세요.')
    if text_index is not None:
        destination = text_index.resolve()
        if (text_index.is_symlink() or destination.parent != target.parent or destination.suffix != '.csv'
                or destination.name.casefold() == target.name.casefold() or destination.is_dir()):
            raise ValueError('본문 색인은 검토표와 같은 디렉터리의 별도 CSV를 지정하세요.')
    tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
    coordinates = phase2.coordinates(phase2.ROOT / 'artifacts/coordinates.csv', tags)
    index = {}
    priorities = Counter()
    target.parent.mkdir(parents=True, exist_ok=True)
    total = declared = parents = verified = gaps = 0
    with TemporaryDirectory(dir=target.parent) as tmp:
        pending = Path(tmp) / target.name
        with pending.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, HEADER, lineterminator='\n')
            writer.writeheader()
            for evidence in attribution.records(repository):
                row = assess(dict(zip(attribution.HEADER, evidence, strict=True)), repository, parent_repositories,
                             index=index)
                gav = tuple(row[key] for key in phase2.GAV)
                row['tags'] = ';'.join(sorted(coordinates[gav]))
                priorities[row['triage']] += 1
                writer.writerow(row)
                total += 1
                declared += row['declared_spdx'] != 'NOASSERTION'
                parents += row['parent_spdx'] != 'NOASSERTION'
                verified += row['parent_check'] == 'verified'
                gaps += bool(row['evidence_gaps'])
        if not total:
            raise ValueError('조사 대상 없음')
        if text_index is not None:
            pending_index = Path(tmp) / destination.name
            write_index(index, pending_index)
            pending_index.replace(destination)
        pending.replace(target)
    summary = f'total={total} direct={declared} parent_only={parents} with_gaps={gaps} manual_review={total}'
    if parent_repositories:
        summary += f' parent_verified={verified}'
    occurrences = sum(text.counts.total() for text in index.values())
    print(f'{summary} texts={occurrences} unique_texts={len(index)}')
    print('triage:', ' '.join(f'{key}={count}' for key, count in sorted(priorities.items())))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--parent-repository', type=Path, action='append', default=[],
                        help='부모 선언을 재대조할 로컬 Maven 저장소 (여러 번 지정 가능)')
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--text-index', type=Path, help='검토표와 같은 디렉터리에 본문 SHA-256별 색인 저장')
    args = parser.parse_args()
    try:
        export(args.repository, args.output, args.parent_repository, args.text_index)
    except (OSError, ValueError, RuntimeError, ET.ParseError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
