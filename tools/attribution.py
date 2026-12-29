"""모듈별 POM·소스·바이너리의 고지 근거와 재배포 전 확인할 항목을 모은다."""

import argparse
import csv
import hashlib
from pathlib import Path
from xml.etree.ElementTree import ParseError

from tools import inventory, notices, phase2
from tools.cache import MAX_POM

HEADER = (*phase2.GAV, 'pom_sha256', 'pom_evidence', 'pom_license', 'pom_license_url',
          'parent_chain', 'parent_license',
          'binary_sha256', 'binary_license', 'binary_notice', 'binary_texts',
          'sources_sha256', 'sources_license', 'sources_notice', 'sources_texts',
          'component_hints', 'third_party_terms', 'evidence_gaps', 'review')
APACHE = ('license-copy', 'mark-changes', 'retain-source-notices', 'notice-attribution')

# upstream/notices.md에서 별도로 조사한 부모 근거. 확인한 자식 POM 바이트에만 연결한다.
DATA_27 = ('org.springframework.data.build:spring-data-parent:2.7.18@'
           '8781a0260a7f2d0c8397d1e4f0cfb9306e3e9f1028487372df1e44e5663c93bc')
DATA_35 = ('org.springframework.data.build:spring-data-parent:3.5.13@'
           'b619ae7307fa3addc8507e07b4f744c18763295b7ce912d874968c06af77348a')
PARENTS = {
    '196864a681350fd377139f8f11077225d76d93cb8fcdbd08e26fdb705f7e3397': (DATA_27,),
    '97591b717a90e097bf0573203c52ce7099c1c2440da54d0f08f4d2824ec03af0': (DATA_27,),
    '44e713b35fbde2ff16944568d3ec59cc5cc4968aa6d1e0c379d00fcc161fbefc': (
        'org.springframework.data:spring-data-jpa-parent:3.5.13-egov.2@'
        'c4bb6e2f010f1153e94220f335e32a4d238de7f09eabea1a5647a50976c60bcb', DATA_35),
    '42e93a7c3051bd6360997486e192b421d686d0d49a890c50debe6cac2797abb8': (
        'org.springframework.data:spring-data-mongodb-parent:3.4.18-egov.1@'
        'be5363accb44389c0257954b1f472bc581f024ee6984e0dbaf6c013c9a8779f7', DATA_27),
}

# 본문의 이름·버전 단서이며 실제 포함 여부나 적용 조건의 판정이 아니다.
FRAMEWORK_53 = 'ASM-9.1;CGLIB-3.3;Objenesis-3.2'
MICROMETER = 'io.netty.util.internal.logging;StringUtils.isBlank;JsonUtf8Writer;org.springframework.lang'
COMPONENTS = {
    '015eef58860bff77db9b2bc89440f6f7982e3a573c84aa535bd346a09cdb8d46': FRAMEWORK_53,
    '51c8850c3ea4dfb958613dca626c87c2242253aa8668ded303e7f9c235b8d81e': FRAMEWORK_53,
    '4d5cd9d5541251626a1a27dac0f7c76de47da1f0267476ff6b49b53b19a7d39b': 'ASM-9.9.1;CGLIB-3.3;JavaPoet-1.13.0;Objenesis-3.5',
    'df207ca1a2ea3794caf112d7c1f024c87b4ddfe91d3f243977ad1d3cd085d538': MICROMETER,
    '0e60b530e2150c6b3fdd0c308d9ee57ecfb9a45bf03246d40dc0af6671bc733d': MICROMETER,
    '4afb520a4a6173d207cc6c456c491b6a149a23c0f1e25d7f012e8671b1023bf3': 'JSch',
}
JPA_27_M2_NOTICE = 'fcd558a5cc07c4536c46bb383405ec5d8c9cfd71d6ddbc7e40230bb82ef1c069'


def pom_evidence(path, gav, pin):
    if pin['status'] != 'found':
        return 'unknown', '', '', '', ''
    try:
        with path.open('rb') as stream:
            raw = stream.read(MAX_POM + 1)
    except OSError:
        return 'unknown', '', '', '', ''
    if len(raw) > MAX_POM or hashlib.sha256(raw).hexdigest() != pin['sha256']:
        raise ValueError(f'{path.name}: POM 크기 또는 SHA-256 불일치')
    name, url, _ = inventory.declarations(raw, gav)
    if (name, url) != (pin['license'], pin['license_url']):
        raise ValueError(f'{path.name}: POM 라이선스 원장 불일치')
    if name or url:
        return 'direct', name, url, '', ''
    chain = PARENTS.get(pin['sha256'])
    if chain:
        return 'parent', '', '', ';'.join(chain), 'Apache License, Version 2.0'
    return 'absent', '', '', '', ''


def attribution(gav, pom, archives):
    gaps = []
    if pom[1] in ('absent', 'unknown'):
        gaps.append(f'pom:{pom[1]}')
    fields = []
    components = set()
    terms = set()
    for label, digest, entries in archives:
        states = {}
        texts = []
        apache_text = False
        for kind, status, entry, sha, identifier, _, review in entries:
            if states.get(kind) != 'unknown':
                states[kind] = status
            if entry:
                texts.append(':'.join((kind, entry, sha, identifier or status)))
            if status == 'unknown':
                gaps.append(f'{label}-{kind}:unknown:{review}')
            elif status == 'absent':
                gaps.append(f'{label}-{kind}:absent')
            else:
                clues = set(review.split(';')) if review else set()
                terms.update(clues.difference(APACHE))
                if sha in COMPONENTS:
                    components.update(COMPONENTS[sha].split(';'))
                if sha == JPA_27_M2_NOTICE:
                    gaps.append(f'{label}-notice:check-jpa-2.7-M2')
                if kind == 'license':
                    if identifier == 'unidentified':
                        gaps.append(f'{label}-license:unidentified:{entry}')
                    elif identifier == 'Apache-2.0' and clues.issuperset(APACHE):
                        apache_text = True
        if states['license'] == 'present' and not apache_text:
            gaps.append(f'{label}-license:check-apache-text')
        fields.extend((digest, states['license'], states['notice'], ';'.join(texts)))
    return (*gav, *pom, *fields, ';'.join(sorted(components)), ';'.join(sorted(terms)),
            ';'.join(dict.fromkeys(gaps)), ';'.join((*APACHE, 'third-party', 'manual-review')))


def records(repository):
    tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
    pins = phase2.coordinates(phase2.ROOT / 'artifacts/coordinates.csv', tags)
    poms, binaries, sources = (phase2.evidence(phase2.ROOT, suffix, pins)
                               for suffix in ('.pom', '.jar', '-sources.jar'))
    for gav in sorted(pins):
        if binaries[gav]['status'] == 'not-applicable':
            continue
        pin = poms[gav]
        path = repository / pin['url'].removeprefix(phase2.MAVEN)
        pom = (pin['sha256'], *pom_evidence(path, gav, pin))
        archives = []
        for label, table in (('binary', binaries), ('sources', sources)):
            pin = table[gav]
            path = repository / pin['url'].removeprefix(phase2.MAVEN)
            archives.append((label, pin['sha256'], notices.audit(path, pin)))
        yield attribution(gav, pom, archives)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not args.repository.is_dir():
        parser.error('로컬 Maven 저장소를 지정하세요.')
    try:
        rows = list(records(args.repository))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream, lineterminator='\n')
            writer.writerow(HEADER)
            writer.writerows(rows)
    except (OSError, ValueError, ParseError, csv.Error) as exc:
        parser.exit(1, f'귀속 고지 조사 실패: {exc}\n')


if __name__ == '__main__':
    main()
