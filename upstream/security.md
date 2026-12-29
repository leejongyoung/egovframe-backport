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

GitHub의 두 `refs/tags/…`는 모두 태그 객체를 거치지 않고 커밋을 직접 가리킵니다(`object.type=commit`). 각 커밋의 `gradle.properties` 버전과 래퍼가 지정한 Gradle 배포본을 대조했습니다.

| 공개 참조 | 커밋 | 버전 / Gradle | 해당 커밋의 고지 |
|---|---|---|---|
| [refs/tags/5.8.16](https://api.github.com/repos/spring-projects/spring-security/git/ref/tags/5.8.16) | [`506e5b7f11fe10e6bf6405bfcf3b2a1a447354cc`](https://github.com/spring-projects/spring-security/commit/506e5b7f11fe10e6bf6405bfcf3b2a1a447354cc) | [5.8.16](https://github.com/spring-projects/spring-security/blob/506e5b7f11fe10e6bf6405bfcf3b2a1a447354cc/gradle.properties#L2) / [7.5.1](https://github.com/spring-projects/spring-security/blob/506e5b7f11fe10e6bf6405bfcf3b2a1a447354cc/gradle/wrapper/gradle-wrapper.properties#L3) | [LICENSE.txt](https://github.com/spring-projects/spring-security/blob/506e5b7f11fe10e6bf6405bfcf3b2a1a447354cc/LICENSE.txt) · [notice.txt](https://github.com/spring-projects/spring-security/blob/506e5b7f11fe10e6bf6405bfcf3b2a1a447354cc/notice.txt) |
| [refs/tags/6.5.11](https://api.github.com/repos/spring-projects/spring-security/git/ref/tags/6.5.11) | [`73b077790fcb04ac3712033d3e939daf42264545`](https://github.com/spring-projects/spring-security/commit/73b077790fcb04ac3712033d3e939daf42264545) | [6.5.11](https://github.com/spring-projects/spring-security/blob/73b077790fcb04ac3712033d3e939daf42264545/gradle.properties#L17) / [8.14.5](https://github.com/spring-projects/spring-security/blob/73b077790fcb04ac3712033d3e939daf42264545/gradle/wrapper/gradle-wrapper.properties#L4) | [LICENSE.txt](https://github.com/spring-projects/spring-security/blob/73b077790fcb04ac3712033d3e939daf42264545/LICENSE.txt) · [notice.txt](https://github.com/spring-projects/spring-security/blob/73b077790fcb04ac3712033d3e939daf42264545/notice.txt) |

[출처 목록](origins.csv)의 76개 모두 [바이너리](../artifacts/checksums.csv) 버전은 관리 버전과 일치하지만 POM의 SCM 태그와 소스 JAR의 버전 선언이 없습니다. POM·소스·바이너리에서 대조 가능한 리비전도, 소스 JAR 최상위 빌드 파일도 없어 모두 `insufficient-evidence`입니다. 소스와 바이너리를 연결하려면 센터 수정 커밋과 빌드 기록이 필요합니다([출처 판독 기준](origins.md)). [파일명 조사](README.md)에서 0건이어도 고지 의무가 없다는 뜻은 아닙니다. 재배포 전에는 [본문](notices.md)과 [귀속·변경 표시 조건](attribution.md)을 별도로 확인합니다.

## 센터 Gradle 메타데이터와 배포 원장 대조

2026-12-29에 네 태그의 **관리 좌표 80개 모두** 센터에서 `.module`을 직접 HTTPS GET으로 받았습니다(HTTP 200, 합계 468,716바이트). `formatVersion`은 모두 `1.1`이고 `component`의 그룹·모듈·버전이 관리 좌표와 일치했습니다. 링크는 각 버전의 BOM 메타데이터입니다.

| 버전 | `.module` (모듈 + BOM) | 변형 수 | 기본 / 소스 JAR SHA-256 일치 | BOM 변형당 제약 수 | Gradle / 모듈 JVM 속성 |
|---|---:|---:|---:|---:|---|
| [5.8.16-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/5.8.16-egov.1/spring-security-bom-5.8.16-egov.1.module) | 20 + 1 | 82 | 20 / 20 | 20 | 7.5.1 / 8 |
| [5.8.16-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/5.8.16-egov.2/spring-security-bom-5.8.16-egov.2.module) | 20 + 1 | 82 | 20 / 20 | 20 | 7.5.1 / 8 |
| [6.5.11-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/6.5.11-egov.1/spring-security-bom-6.5.11-egov.1.module) | 18 + 1 | 76 | 18 / 18 | 18 | 8.14.5 / 17 |
| [6.5.11-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/6.5.11-egov.2/spring-security-bom-6.5.11-egov.2.module) | 18 + 1 | 76 | 18 / 18 | 18 | 8.14.5 / 17 |

- `apiElements`와 `runtimeElements`가 가리키는 **같은 기본 JAR**의 파일명·상대 URL·크기·SHA-256을 [바이너리 원장](../artifacts/checksums.csv)과 대조했습니다. `sourcesElements`는 파일명·상대 URL·SHA-256을 [소스 원장](sources.csv)과 대조했습니다. 두 `6.5.11-egov.*` 버전의 `config`와 `core`는 각각 같은 소스 파일을 두 번 선언합니다. 중복 항목 전체가 같은지 확인하고 한 번만 세어 **76 + 76 = 152개**입니다. JAR을 다시 내려받은 결과가 아닙니다.
- 변형 316개에는 `javadocElements` 76개와 `6.5.11-egov.*`의 `crypto`에만 있는 `testFixturesApiElements`·`testFixturesRuntimeElements` 4개도 포함됩니다. 이 파일들은 기본·소스 원장의 해시 대조 대상이 아닙니다. BOM은 파일 없이 두 `platform` 변형의 `dependencyConstraints`에서 각각 `group`, `module`, `version.requires` 집합이 해당 버전의 전체 모듈과 일치했습니다.
- `createdBy.gradle.version`은 위 공개 태그의 래퍼와 같습니다. `org.gradle.jvm.version`은 라이브러리 변형의 호환성 속성입니다. 어느 값도 센터의 실제 컴파일 JDK나 수정 커밋, 이 소스로 이 바이너리를 만들었다는 사실을 입증하지 않습니다.

저장소 루트에서 [대조 도구](../tools/gradle_metadata.py)를 실행합니다. `--fetch`는 `build/` 아래 새 디렉터리에 원문만 저장합니다(요청당 소켓 제한 시간 8초, 파일당 최대 256 KiB, 리디렉션 미수행). `--input`은 네트워크 없이 같은 원장과 다시 대조합니다. 누락·충돌·HTTP 오류가 있으면 실패하며 원장은 쓰지 않습니다.

```sh
mkdir -p build/phase9/14
run=$(mktemp -d build/phase9/14/run.XXXXXX)
python3 -m tools.gradle_metadata --fetch "$run/metadata" > "$run/report.json" &&
python3 -m tools.gradle_metadata --input "$run/metadata" > "$run/replay.json" &&
cmp "$run/report.json" "$run/replay.json" &&
shasum -a 256 "$run/report.json"
```

보고서에는 원장 잠금 해시와 좌표별 URL, `.module` 원문 크기·SHA-256, 변형 이름과 대조값이 남습니다. 이번 관측의 `report.json` SHA-256은 `cbb298ab1949f259e82e97ca3cc3578892517921bfe0a1a5f525759857a18ff4`입니다. 원문이나 [잠긴 원장](../artifacts/evidence-lock.json)이 바뀌면 보고서 해시도 달라집니다.

## 두 현행 계열의 `spring-security-core` 대조

Maven Central과 센터의 POM 네 개 모두 `scm`의 `connection`, `developerConnection`, `url`은 같은 Spring Security 저장소를 가리키며 `tag`는 없습니다. **센터의 모듈 POM과 실행환경의 의존성 관리는 구분해야 합니다.**

| 실행환경 | Maven Central → 센터 POM | `spring-security-crypto` 선언 | 양쪽 POM에 공통인 `compile` 의존성 |
|---|---|---|---|
| [4.3.2 BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L339-L352) | [5.8.16](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/5.8.16/spring-security-core-5.8.16.pom) → [5.8.16-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-core/5.8.16-egov.2/spring-security-core-5.8.16-egov.2.pom) | `5.8.16` → `5.8.16-egov.2` | Framework 5개 `5.3.39` |
| [5.1.0-Beta-2 BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L521) | [6.5.11](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/6.5.11/spring-security-core-6.5.11.pom) → [6.5.11-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-core/6.5.11-egov.2/spring-security-core-6.5.11-egov.2.pom) | `6.5.11` → `6.5.11-egov.2` | Framework 5개 `6.2.19`, `micrometer-observation:1.15.12` |

Framework 5개는 `spring-aop`, `spring-beans`, `spring-context`, `spring-core`, `spring-expression`입니다. 이들과 위 Micrometer 모듈은 [실행환경 관리 목록](../artifacts/coordinates.csv)에서는 `-egov.2`입니다. 어느 쪽 선언도 센터가 Security를 컴파일할 때 실제로 선택한 파일을 증명하지 않습니다.

### 배포 파일별 SHA-256

파일 전체를 정규화 없이 계산했습니다. Central의 기본·소스 JAR은 각각 [5.8.16](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/5.8.16/spring-security-core-5.8.16.module)·[6.5.11](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/6.5.11/spring-security-core-6.5.11.module) Gradle 모듈 메타데이터의 `files[].sha256`과 일치합니다. 센터 캐시의 여섯 파일은 같은 GAV의 [POM](../artifacts/poms.csv), [소스 JAR](sources.csv), [기본 JAR](../artifacts/checksums.csv) 기록과 일치합니다.

| 기본 버전 · 파일 | Maven Central | 센터 `-egov.2` |
|---|---|---|
| 5.8.16 POM | `1191a7aa021f74fcbb52748d5b40c9add9e51dbb9acaff772dd4302d77388570` | `224a67081f71c4d55f729b8804d62dd432e4bf7e547be5433e7888d7725452c6` |
| 5.8.16 소스 JAR | `f0fccf4fedcd76e98811e9806e31e59c7007367f0a2d6f56597c1226509caf61` | `e8a2174c8105cdc56a453316471fe661d24d274913697a04cdb351d62b3700aa` |
| 5.8.16 기본 JAR | `3be7d217048f5ea76fd6d0eddaa3169ad3bee0bba9c456e27670ec37ca33c3fd` | `6605a55ae51ee3f69965ead0ec2f88e97b70c93af4c869e06f6d1d974397cec0` |
| 6.5.11 POM | `0574e823b5f84ca6c111dd6e0abd9941a3da2193590256f37b39a8095cd52a7a` | `78727607a6e67804af760836f37bad85c0f7b8dd85748e15ba74fed5c972ae30` |
| 6.5.11 소스 JAR | `6bcb7f675b2ad35211e7708f114537fb3c0f55e240e7541f8c2314855ce75f31` | `7a174b673787c8ab7c2fbd2a02f7e4eae1d5db23cd181c5752278229f668414e` |
| 6.5.11 기본 JAR | `26ac26527cc015c5c71f3832add705a2410129a8f8de847054f2bc3b1d2e4465` | `9c66f3731a506317dcc1fc2b4b97fdb366a8c9bdc428b9594106e1c081fe5b2e` |

여섯 쌍 모두 바이트가 다릅니다. 소스 JAR도 ZIP 시각·압축 등에 따라 해시가 달라지므로 파일 내용의 변경 범위나 특정 조치의 반영 여부는 판정하지 않습니다.

### 센터 빌드에 필요한 추가 근거

Central의 `createdBy.gradle.version`도 위 래퍼 버전과 같습니다. 센터 `core` POM 두 개에는 `published-with-gradle-metadata` 표시가 있습니다([5.8.16-egov.2 메타데이터](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-core/5.8.16-egov.2/spring-security-core-5.8.16-egov.2.module) · [6.5.11-egov.2 메타데이터](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-core/6.5.11-egov.2/spring-security-core-6.5.11-egov.2.module)). 센터 기본 JAR의 `Created-By`는 차례로 Oracle `17.0.13`, `17.0.20.1`이며 컴파일러나 대상 Java를 특정하지 않습니다.

[소스 위치 문의 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503)와 [빌드 환경 명세](../artifacts/build-environment.md)를 대조할 때는 버전마다 다음 기록이 필요합니다.

1. `-egov.2`를 만든 저장소·수정 커밋과 미커밋 변경을 포함한 트리 해시, `core`와 `crypto` 및 BOM을 함께 구성한 루트 빌드 설정.
2. 실제 빌드 도구·플러그인·JDK의 버전과 해시, 컴파일 옵션과 작업 순서, Framework·Micrometer 등 해석된 의존성의 좌표와 해시.
3. POM·BOM 생성 규칙, 소스·기본 JAR의 포함 파일과 패키징 설정, 위 입력에서 배포 파일별 SHA-256까지 연결하는 빌드 기록.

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
