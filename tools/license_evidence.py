"""POM의 SPDX 선언 근거와 JAR별 LICENSE·NOTICE 단서를 분리해 검토표로 내보낸다."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError

from tools import attribution, phase2, rights

OUTPUT = phase2.ROOT / 'build/phase8/11/license-evidence.csv'
HEADER = (*phase2.GAV, 'declared_spdx', 'parent_spdx', 'binary_apache_text', 'sources_apache_text',
          'review_reasons', 'follow_up', *(key for key in attribution.HEADER if key not in phase2.GAV))


def apache_text(row, jar):
    status = row[f'{jar}_license']
    if status != 'present':
        return status
    if f'{jar}-license:check-apache-text' in row['evidence_gaps'].split(';'):
        return 'insufficient'
    return 'phrases'


def assess(row):
    declared = parent = 'NOASSERTION'
    reasons = []
    follow_up = []
    if rights.apache_declared(row):
        if row['pom_evidence'] == 'direct':
            declared = 'Apache-2.0'
        else:
            parent = 'Apache-2.0'
            reasons.append('parent-only')
    else:
        reasons.append('unresolved-declaration')
        follow_up.append('해당 버전의 선언 원문·주소와 적용 범위 확인')
    if row['evidence_gaps']:
        reasons.append('evidence-gaps')
    if row['component_hints'] or row['third_party_terms']:
        reasons.append('third-party-clues')
    follow_up.extend(rights.follow_up(row))
    return dict(row, declared_spdx=declared, parent_spdx=parent,
                binary_apache_text=apache_text(row, 'binary'), sources_apache_text=apache_text(row, 'sources'),
                review_reasons=';'.join((*reasons, 'manual-review')), follow_up=';'.join(follow_up))


def export(repository, output):
    repository = repository.resolve()
    target = output.resolve()
    if not repository.is_dir():
        raise ValueError('기존 로컬 Maven 저장소를 지정하세요.')
    if (output.is_symlink() or not target.is_relative_to(OUTPUT.parent) or target.suffix != '.csv'
            or target.is_relative_to(repository)):
        raise ValueError('캐시와 분리된 build/phase8/11/ 아래의 CSV를 지정하세요.')
    target.parent.mkdir(parents=True, exist_ok=True)
    total = declared = parents = gaps = 0
    with TemporaryDirectory(dir=target.parent) as tmp:
        pending = Path(tmp) / target.name
        with pending.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, HEADER, lineterminator='\n')
            writer.writeheader()
            for evidence in attribution.records(repository):
                row = assess(dict(zip(attribution.HEADER, evidence, strict=True)))
                writer.writerow(row)
                total += 1
                declared += row['declared_spdx'] != 'NOASSERTION'
                parents += row['parent_spdx'] != 'NOASSERTION'
                gaps += bool(row['evidence_gaps'])
        if not total:
            raise ValueError('조사 대상 없음')
        pending.replace(target)
    print(f'total={total} direct={declared} parent_only={parents} with_gaps={gaps} manual_review={total}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        export(args.repository, args.output)
    except (OSError, ValueError, RuntimeError, ParseError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
