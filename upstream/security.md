# Spring Security 공개 소스 출처

2026-12-29 기준, 네 실행환경 태그가 관리하는 `org.springframework.security`의 **모듈 20종, 버전별 고유 좌표 76개**에서 센터 소스 JAR을 확인했습니다. 별도 4개는 POM 전용 BOM입니다. 센터가 어느 커밋에서 무엇을 바꿔 바이너리를 빌드했는지는 이 자료로 확인되지 않습니다.

## 실행환경 태그에서 소스 JAR 찾기

태그 링크는 [고정 커밋](../artifacts/releases.csv)의 루트 POM `spring.security.version`입니다. 버전 링크는 그 속성으로 가져오는 센터 `spring-security-bom` POM이고, 소스 링크는 각 버전의 `spring-security-core` 예시입니다. 전체 모듈의 URL과 SHA-256은 [소스 목록](sources.csv)에서 찾습니다.

| 실행환경 태그 | Spring Security 버전 | BOM 제외 모듈 | 소스 JAR 확인 | 그중 `META-INF/LICENSE.txt` 파일명 확인 |
|---|---|---:|---:|---:|
| [v4.3.1-Final](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/pom.xml#L82) | [5.8.16-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/5.8.16-egov.1/spring-security-bom-5.8.16-egov.1.pom) | 20 | 20 · [core 소스](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-core/5.8.16-egov.1/spring-security-core-5.8.16-egov.1-sources.jar) | 0 |
| [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L82) | [5.8.16-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/5.8.16-egov.2/spring-security-bom-5.8.16-egov.2.pom) | 20 | 20 · [core 소스](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-core/5.8.16-egov.2/spring-security-core-5.8.16-egov.2-sources.jar) | 0 |
| [v5.1.0-Beta](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml#L74) | [6.5.11-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/6.5.11-egov.1/spring-security-bom-6.5.11-egov.1.pom) | 18 | 18 · [core 소스](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-core/6.5.11-egov.1/spring-security-core-6.5.11-egov.1-sources.jar) | 18 |
| [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L74) | [6.5.11-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/6.5.11-egov.2/spring-security-bom-6.5.11-egov.2.pom) | 18 | 18 · [core 소스](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-core/6.5.11-egov.2/spring-security-core-6.5.11-egov.2-sources.jar) | 18 |

[관리 좌표](../artifacts/coordinates.csv)에서 `spring-security-`를 생략하면 네 태그 공통 18종은 `acl`, `aspects`, `cas`, `config`, `core`, `crypto`, `data`, `ldap`, `messaging`, `oauth2-client`, `oauth2-core`, `oauth2-jose`, `oauth2-resource-server`, `rsocket`, `saml2-service-provider`, `taglibs`, `test`, `web`입니다. `openid`, `remoting`은 두 4.3 계열 태그에만 있습니다. 관리 목록은 실제 설치 목록이 아닙니다.

## 공개 원본과 센터 수정본의 구분

[BOM 포함 POM 80개](../artifacts/poms.csv)의 SCM 선언은 모두 [spring-projects/spring-security](https://github.com/spring-projects/spring-security), 라이선스 선언은 [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)입니다. 아래는 `-egov.1`·`-egov.2` 앞 버전과 이름이 같은 **비교용 공개 태그**입니다. 센터 수정본의 분기점으로 확정한 커밋이 아닙니다.

| 공개 태그 | 조회한 커밋 | 해당 커밋의 원문 |
|---|---|---|
| [5.8.16](https://github.com/spring-projects/spring-security/tree/5.8.16) | [`506e5b7f11fe10e6bf6405bfcf3b2a1a447354cc`](https://github.com/spring-projects/spring-security/commit/506e5b7f11fe10e6bf6405bfcf3b2a1a447354cc) | [LICENSE.txt](https://github.com/spring-projects/spring-security/blob/506e5b7f11fe10e6bf6405bfcf3b2a1a447354cc/LICENSE.txt) · [notice.txt](https://github.com/spring-projects/spring-security/blob/506e5b7f11fe10e6bf6405bfcf3b2a1a447354cc/notice.txt) |
| [6.5.11](https://github.com/spring-projects/spring-security/tree/6.5.11) | [`73b077790fcb04ac3712033d3e939daf42264545`](https://github.com/spring-projects/spring-security/commit/73b077790fcb04ac3712033d3e939daf42264545) | [LICENSE.txt](https://github.com/spring-projects/spring-security/blob/73b077790fcb04ac3712033d3e939daf42264545/LICENSE.txt) · [notice.txt](https://github.com/spring-projects/spring-security/blob/73b077790fcb04ac3712033d3e939daf42264545/notice.txt) |

[출처 목록](origins.csv)의 76개 모두 [바이너리](../artifacts/checksums.csv) 버전은 관리 버전과 일치하지만 POM의 SCM 태그와 소스 JAR의 버전 선언이 없습니다. POM·소스·바이너리에서 대조 가능한 리비전도, 소스 JAR 최상위 빌드 파일도 없어 모두 `insufficient-evidence`입니다. 소스와 바이너리를 연결하려면 센터 수정 커밋과 빌드 기록이 필요합니다([출처 판독 기준](origins.md)). [파일명 조사](README.md)에서 0건이어도 고지 의무가 없다는 뜻은 아닙니다. 재배포 전에는 [본문](notices.md)과 [귀속·변경 표시 조건](attribution.md)을 별도로 확인합니다.

## 같은 기준으로 세기

저장소 루트에서 실행합니다. `group`을 정확히 한정하고 `group,artifact,version`(GAV)으로 결합합니다. 태그별로는 `tags`를 나누되 전체는 태그 합계 대신 GAV 집합으로 셉니다. 이 그룹에서는 태그 간에 겹치는 GAV가 없습니다.

```sh
python3 - <<'PY'
import csv
from collections import defaultdict

def rows(path):
    with open(path, encoding='utf-8', newline='') as f:
        return {(r['group'], r['artifact'], r['version']): r
                for r in csv.DictReader(f) if r['group'] == 'org.springframework.security'}

coords = rows('artifacts/coordinates.csv')
sources = rows('upstream/sources.csv')
origins = rows('upstream/origins.csv')
boms = {k for k in coords if k[1] == 'spring-security-bom'}
modules = coords.keys() - boms
assert coords.keys() == sources.keys() and modules == origins.keys()
assert all(sources[k]['status'] == 'not-applicable' for k in boms)
print('모듈 종류, 모듈 GAV, BOM GAV:', len({k[1] for k in modules}), len(modules), len(boms))
by_tag = defaultdict(set)
for k in modules:
    for tag in coords[k]['tags'].split(';'):
        by_tag[tag, k[2]].add(k)
for (tag, version), keys in sorted(by_tag.items()):
    found = [sources[k] for k in keys if sources[k]['status'] == 'found']
    print(tag, version, len(keys), len(found),
          sum('META-INF/LICENSE.txt' in r['license_evidence'].split(';') for r in found))
PY
```

공개 태그의 현재 참조는 별도로 조회합니다. `^{}` 행이 있으면 태그 객체가 아닌 그 행의 커밋을 대조합니다.

```sh
git ls-remote https://github.com/spring-projects/spring-security.git \
  'refs/tags/5.8.16' 'refs/tags/5.8.16^{}' 'refs/tags/6.5.11' 'refs/tags/6.5.11^{}'
```
