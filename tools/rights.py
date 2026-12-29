"""검증 캐시의 모듈별 라이선스 근거와 재배포 전 확인 조건을 한국어 CSV로 정리한다."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError

from tools import attribution, checksums, phase2

OUTPUT = phase2.ROOT / 'build/phase6/rights.csv'
HEADER = (*phase2.GAV, 'policy', 'pom_evidence', 'pom_license', 'pom_license_url', 'parent_license',
          'parent_chain', 'binary_license', 'binary_notice', 'sources_license', 'sources_notice',
          'component_hints', 'third_party_terms', 'follow_up', 'redistribution', 'license_url',
          'pom_url', 'pom_sha256', 'binary_url', 'binary_sha256', 'binary_texts',
          'sources_url', 'sources_sha256', 'sources_texts', 'evidence_gaps')
POM = {'direct': '모듈 직접 선언', 'parent': '부모 선언(상속 근거)',
       'absent': '직접 선언·부모 근거 미발견', 'unknown': '미확인'}
FILE = {'present': '본문 확인', 'absent': '미발견', 'unknown': '미확인'}
TERMS = {
    'components': '하위 구성 요소의 별도 조건',
    'conditional-source': 'EPL 등 해당 시 소스·수정분 제공',
    'retain-source-terms': '소스에 저작권·조건·면책 유지',
    'reproduce-binary-terms': '바이너리 동봉 자료에 저작권·조건·면책 재현',
    'no-endorsement': '사전 허가 없는 추천·홍보 제한',
}
APACHE = 'https://www.apache.org/licenses/LICENSE-2.0'
APACHE_NAMES = {'Apache 2.0', 'Apache License, Version 2.0', 'The Apache Software License, Version 2.0'}
APACHE_CHECKS = ('Apache 2.0 적용 시 수령자에게 사본 제공;수정한 각 파일에 변경 사실 명시;'
                 '파생 소스에 관련 저작권·특허·상표·귀속 고지 유지;'
                 '원본에 NOTICE가 있으면 파생물에 관련 귀속 고지를 읽을 수 있게 제공')


def apache_declared(row):
    if row['pom_evidence'] == 'parent':
        return row['parent_license'] in APACHE_NAMES
    url = row['pom_license_url'].replace('http://', 'https://', 1).removesuffix('.txt')
    return row['pom_evidence'] == 'direct' and row['pom_license'] in APACHE_NAMES and url == APACHE


def follow_up(row):
    if row['pom_evidence'] == 'parent':
        yield '부모 선언의 해당 모듈 적용 여부 대조'
    if row['pom_evidence'] == 'unknown' or any(row[f'{jar}_{kind}'] == 'unknown'
                                               for jar in ('binary', 'sources') for kind in ('license', 'notice')):
        yield '캐시·원장과 읽지 못한 자료 재확인'
    gaps = row['evidence_gaps']
    for jar, label in (('binary', '바이너리'), ('sources', '소스')):
        missing = [kind.upper() for kind in ('license', 'notice') if row[f'{jar}_{kind}'] == 'absent']
        if missing:
            yield f"{label} {'·'.join(missing)} 원문 제공 위치 확인"
        if f'{jar}-license:unidentified:' in gaps:
            yield f'{label} 미식별 LICENSE의 적용 대상·버전 대조'
        if f'{jar}-license:check-apache-text' in gaps:
            yield f'{label} 주 라이선스 사본 별도 확인'
    if 'check-jpa-2.7-M2' in gaps:
        yield 'NOTICE 제목이 Spring Data JPA 2.7 M2이므로 해당 버전 원문 요청'
    yield '실제 포함한 제3자 코드·버전별 원문 대조 및 수정분의 권리·변경 표시 확인'


def review(row):
    gav = tuple(row[key] for key in phase2.GAV)
    base = phase2.MAVEN + checksums.jar_path(*gav).as_posix().removesuffix('.jar')
    apache = apache_declared(row)
    try:
        terms = ';'.join(TERMS[t] for t in row['third_party_terms'].split(';') if t)
    except KeyError as exc:
        raise ValueError(f'{gav}: 알 수 없는 제3자 고지 분류') from exc
    return (*gav, '담당자 검토 필수 · 확인 전 반입·재배포 보류', POM[row['pom_evidence']],
            row['pom_license'], row['pom_license_url'], row['parent_license'], row['parent_chain'],
            FILE[row['binary_license']], FILE[row['binary_notice']],
            FILE[row['sources_license']], FILE[row['sources_notice']],
            row['component_hints'], terms, ';'.join(follow_up(row)),
            APACHE_CHECKS if apache else '적용 라이선스와 수정·재배포 조건 원문 확인 필요',
            APACHE + '#redistribution' if apache else '', base + '.pom', row['pom_sha256'],
            base + '.jar', row['binary_sha256'], row['binary_texts'],
            base + '-sources.jar', row['sources_sha256'], row['sources_texts'], row['evidence_gaps'])


def write_table(rows, output):
    target = output.resolve()
    if not target.is_relative_to(OUTPUT.parent) or target.suffix != '.csv' or output.is_symlink():
        raise ValueError('출력은 저장소 build/phase6/ 아래의 .csv 파일이어야 합니다.')
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / target.name
        with pending.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream, lineterminator='\n')
            writer.writerow(HEADER)
            count = 0
            for row in rows:
                writer.writerow(review(row))
                count += 1
        pending.replace(target)
    return count


def export(repository, output):
    if not repository.is_dir():
        raise ValueError('로컬 Maven 저장소를 지정하세요.')
    rows = (dict(zip(attribution.HEADER, values, strict=True)) for values in attribution.records(repository))
    return write_table(rows, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True, help='기존 로컬 Maven 캐시')
    parser.add_argument('--output', type=Path, default=OUTPUT, help='build/phase6/ 아래의 CSV 경로')
    args = parser.parse_args()
    try:
        count = export(args.repository, args.output)
    except (OSError, ValueError, ParseError, csv.Error) as exc:
        parser.exit(1, f'재배포 검토표 생성 실패: {exc}\n')
    print(f'재배포 검토 대상 {count}개 · {args.output}')


if __name__ == '__main__':
    main()
