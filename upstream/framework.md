# Spring Framework 소스는 어디까지 확인됐나

2026-12-29 KST 기준, 네 실행환경 태그 중 세 태그가 센터 버전을 지정합니다. **센터 Maven에는 대상 모듈 67개 모두 소스 JAR이 있습니다.** 다만 이 파일들을 만든 수정 저장소·태그와 배포 바이너리에 대응하는 빌드 기록은 확인하지 못했습니다. 첫 Beta는 접미사 없는 공개 OSS를 지정하므로 별도로 셉니다.

## 실행환경 태그별 배포 좌표

첫 열은 [실행환경 커밋](../artifacts/releases.csv)의 루트 POM, 버전은 `org.springframework:spring-framework-bom`의 POM, 마지막 열은 같은 버전의 `spring-core` 소스 JAR입니다. 좌표 수에는 BOM을 포함하고 소스 수에서는 제외합니다.

| 실행환경 | Framework 버전 | 좌표 | 소스 확인 / 대상 | 소스 예시 |
|---|---|---:|---:|---|
| [v4.3.1-Final](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/pom.xml) | [5.3.39-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/5.3.39-egov.1/spring-framework-bom-5.3.39-egov.1.pom) | 23 | 22 / 22 | [센터](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/5.3.39-egov.1/spring-core-5.3.39-egov.1-sources.jar) |
| [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml) | [5.3.39-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/5.3.39-egov.2/spring-framework-bom-5.3.39-egov.2.pom) | 23 | 22 / 22 | [센터](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/5.3.39-egov.2/spring-core-5.3.39-egov.2-sources.jar) |
| [v5.1.0-Beta](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml) | [6.2.19](https://repo.maven.apache.org/maven2/org/springframework/spring-framework-bom/6.2.19/spring-framework-bom-6.2.19.pom) | 24 | 23 / 23 | [Maven Central](https://repo.maven.apache.org/maven2/org/springframework/spring-core/6.2.19/spring-core-6.2.19-sources.jar) |
| [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml) | [6.2.19-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom) | 24 | 23 / 23 | [센터](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/6.2.19-egov.2/spring-core-6.2.19-egov.2-sources.jar) |

6.2.19 두 BOM에는 5.3.39 계열보다 `spring-core-test`가 하나 더 있습니다. 첫 Beta는 [BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml#L393-L397)를 따라 Maven Central에서 각 모듈의 `6.2.19` 소스 JAR을 읽고 ZIP 목록에 비어 있지 않은 `.java`, `.kt` 또는 `.aj` 파일이 있는지 확인했습니다. 이 23개는 센터 원장의 고정 해시 대상이 아닙니다. BOM 등재는 애플리케이션의 설치 기록이 아닙니다.

## 원본과 센터 수정본 구분

- **공개 OSS**: [Spring Framework](https://github.com/spring-projects/spring-framework)의 [v5.3.39](https://github.com/spring-projects/spring-framework/tree/v5.3.39) ([빌드 정의](https://github.com/spring-projects/spring-framework/blob/f1b128b88d734670b4e1842e9ecf41f5252c778d/build.gradle) · [라이선스](https://github.com/spring-projects/spring-framework/blob/f1b128b88d734670b4e1842e9ecf41f5252c778d/LICENSE.txt))와 [v6.2.19](https://github.com/spring-projects/spring-framework/tree/v6.2.19) ([빌드 정의](https://github.com/spring-projects/spring-framework/blob/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522/build.gradle) · [라이선스](https://github.com/spring-projects/spring-framework/blob/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522/LICENSE.txt))는 버전 번호로 찾은 비교 기준입니다. 센터가 분기한 커밋이나 센터 빌드 절차로 간주하지 않습니다.
- **센터 포크**: [공개 조직 저장소 목록](https://api.github.com/orgs/eGovFramework/repos?per_page=100), [소스 문의 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503), [센터 POM 70개](../artifacts/poms.csv)에서 수정본의 공개 Git 주소·고정 리비전·빌드 실행 링크를 특정하지 못했습니다. POM의 SCM은 모두 Spring 원본이며 라이선스 선언은 [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)입니다. 실행환경 태그는 의존성을 선택한 쪽의 태그입니다.
- **업로드된 소스**: [출처 단서 67행](origins.csv) 모두 SCM 태그와 세 리비전 값이 없고 소스 JAR 최상위 빌드 파일과 내장 POM도 없습니다. [소스](sources.csv)와 [바이너리](../artifacts/checksums.csv)의 개별 SHA-256만으로 대응을 입증할 수 없습니다. 센터에 버전별 기준 커밋·수정 이력, 빌드 환경과 명령, 결과 해시를 연결하는 기록을 요청할 항목입니다. 소스 67개의 `license_evidence`가 모두 비어 있어도 바이너리의 [제3자 고지와 변경 표시 조건](attribution.md)은 별도로 확인합니다.

## 센터 좌표 전수 추출

저장소 루트에서 실행합니다. [관리 좌표](../artifacts/coordinates.csv)의 그룹명을 정확히 일치시켜 Boot·Security 등 하위 그룹을 제외합니다. 태그·버전별 상태 수와 각 GAV의 URL·해시를 출력합니다. 첫 Beta의 Framework 행이 없는 것은 소스 조회 실패가 아닙니다.

```sh
python3 - <<'PY'
import csv
from collections import Counter

def rows(path):
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            if r['group'] == 'org.springframework':
                yield (r['group'], r['artifact'], r['version']), r

sources = dict(rows('upstream/sources.csv'))
counts = Counter()
for gav, coord in rows('artifacts/coordinates.csv'):
    source = sources.pop(gav)
    status = source['status']
    assert status == ('not-applicable' if gav[1] == 'spring-framework-bom' else 'found')
    for tag in coord['tags'].split(';'):
        counts[tag, gav[2], status] += 1
        print(tag, ':'.join(gav), status, source['url'], source['sha256'])
assert not sources
for key, n in sorted(counts.items()):
    print(*key, n)
PY
```
