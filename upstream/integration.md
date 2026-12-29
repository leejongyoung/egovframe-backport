# Spring Integration 공개 소스 대조

2026-12-29 KST 기준, 네 실행환경 태그가 관리하는 `org.springframework.integration` 좌표 160개 중 POM 전용 BOM 4개를 제외한 **156개 모두 센터 Maven에서 소스 JAR과 기본 JAR을 확인했습니다.** 156은 버전을 구분한 좌표 수이며 모듈 이름은 44종입니다. 센터 수정본을 만든 Git 커밋과 빌드 기록은 이 자료로 확인되지 않습니다.

## 실행환경 태그별 버전과 모듈

네 [실행환경 커밋](../artifacts/releases.csv) 모두 루트 POM의 `spring.integration.version`으로 `spring-integration-bom`을 `dependencyManagement`에 가져옵니다(`type=pom`, `scope=import`). 첫 Beta도 Integration은 센터 버전입니다.

| 실행환경 · 버전 속성 | 루트 선언 | 센터 BOM | 좌표 | 소스·기본 JAR 쌍 |
|---|---|---|---:|---:|
| [v4.3.1-Final](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/pom.xml#L84) | [import](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/pom.xml#L349-L356) | [5.5.20-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/5.5.20-egov.1/spring-integration-bom-5.5.20-egov.1.pom) | 38 | 37 |
| [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L83-L84) | [import](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L353-L360) | [5.5.20-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/5.5.20-egov.2/spring-integration-bom-5.5.20-egov.2.pom) | 38 | 37 |
| [v5.1.0-Beta](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml#L77) | [import](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml#L420-L426) | [6.5.10-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/6.5.10-egov.1/spring-integration-bom-6.5.10-egov.1.pom) | 42 | 41 |
| [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L75-L79) | [import](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L536-L542) | [6.5.10-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/6.5.10-egov.2/spring-integration-bom-6.5.10-egov.2.pom) | 42 | 41 |

아래 이름 앞에 `spring-integration-`을 붙이면 artifactId입니다. 전용은 위 네 BOM 사이의 차이만 뜻합니다. BOM 등재만으로 애플리케이션에 설치됐다고 판단하지 않습니다.

- **공통 34종**: `amqp`, `core`, `event`, `feed`, `file`, `ftp`, `groovy`, `http`, `ip`, `jdbc`, `jms`, `jmx`, `jpa`, `kafka`, `mail`, `mongodb`, `mqtt`, `r2dbc`, `redis`, `rsocket`, `scripting`, `sftp`, `stomp`, `stream`, `syslog`, `test`, `test-support`, `webflux`, `websocket`, `ws`, `xml`, `xmpp`, `zeromq`, `zookeeper`
- **5.5 전용 3종**: `gemfire`, `rmi`, `security`
- **6.5 전용 7종**: `camel`, `cassandra`, `debezium`, `graphql`, `hazelcast`, `smb`, `zip`

## Batch 모듈의 개별 의존성과 BOM 관리

실행환경의 `org.egovframe.rte.bat.core`는 `spring-batch-integration`과 `spring-integration-core`를 모두 버전 없이 직접 선언합니다. **Core를 개별 의존성으로 선언해도 버전은 위 Integration BOM에서 받습니다.** 아래 가운데 열은 Batch가 요청한 전이 버전이지 실행환경의 관리 버전이 아닙니다.

| 실행환경 · Batch 모듈 POM | `spring-batch-integration` 관리 방식 | 해당 POM이 요청한 Core | Integration BOM의 Core |
|---|---|---|---|
| [4.3.2](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Batch/org.egovframe.rte.bat.core/pom.xml#L162-L205) | [루트에서 개별 관리](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L382-L386) | [4.3.10 POM](https://repo.maven.apache.org/maven2/org/springframework/batch/spring-batch-integration/4.3.10/spring-batch-integration-4.3.10.pom) → `5.5.20` | `5.5.20-egov.2` |
| [5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/pom.xml#L123-L161) | [루트가 가져온](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L522-L528) [Batch BOM](https://maven.egovframe.go.kr/maven/org/springframework/batch/spring-batch-bom/5.2.6-egov.2/spring-batch-bom-5.2.6-egov.2.pom) | [5.2.6-egov.2 POM](https://maven.egovframe.go.kr/maven/org/springframework/batch/spring-batch-integration/5.2.6-egov.2/spring-batch-integration-5.2.6-egov.2.pom) → `6.4.10` | `6.5.10-egov.2` |

5.1의 별도 Boot 스타터 부모는 [Boot 3.5.16의 `spring-integration.version`](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/3.5.16/spring-boot-dependencies-3.5.16.pom)을 [Beta](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/Parent/org.egovframe.boot.starter.parent/pom.xml#L73-L79)와 [Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L71-L75) 각각의 센터 버전으로 재정의합니다. 실행환경 루트 속성과 이름이 다릅니다. 소비자 프로젝트의 최종 선택은 그 프로젝트의 의존성 트리에서 확인해야 합니다.

## 공개 배포판과 센터판의 빌드 단서

비교 기준은 Maven Central의 [5.5.20 BOM](https://repo.maven.apache.org/maven2/org/springframework/integration/spring-integration-bom/5.5.20/spring-integration-bom-5.5.20.pom)과 [6.5.10 BOM](https://repo.maven.apache.org/maven2/org/springframework/integration/spring-integration-bom/6.5.10/spring-integration-bom-6.5.10.pom) 및 각 BOM이 관리하는 소스·기본 JAR입니다. 그룹·모듈 목록은 계열별로 센터의 두 BOM과 같고, 각 BOM 안의 관리 버전은 모두 해당 BOM 버전과 같습니다. **공개판과 비교한 센터 모듈 156개 중 150개는 소스 코드가 일치했지만, 클래스까지 일치한 것은 90개입니다.** 소스 JAR과 기본 JAR의 파일 전체 SHA-256은 각각 0/156개가 일치했습니다.

모듈 일치는 해당 종류의 모든 경로와 비압축 SHA-256이 같다는 뜻입니다. 소스 코드는 `.java`·`.kt`·`.groovy`, 클래스는 `.class`를 셌습니다. 줄바꿈은 바꾸지 않았고 리소스·매니페스트·ZIP 기록은 이 두 종류의 일치 판정에서 제외했습니다. 아래 파일 수는 **같은 경로에서 내용이 다른 것**이며 한쪽에만 있는 경로는 별도로 셌습니다.

| 공개판 → 센터판 | 소스 일치 모듈 | 클래스 일치 모듈 | 소스 차이 | 클래스 차이 | 공개판에만 있는 클래스 |
|---|---:|---:|---:|---:|---:|
| `5.5.20` → `-egov.1` | 36/37 | 21/37 | 2/1,910 | 37/2,114 | 2 |
| `5.5.20` → `-egov.2` | 36/37 | 21/37 | 5/1,910 | 40/2,114 | 2 |
| `6.5.10` → `-egov.1` | 39/41 | 9/41 | 3/2,067 | 313/2,290 | 1 |
| `6.5.10` → `-egov.2` | 39/41 | 39/41 | 6/2,067 | 7/2,290 | 1 |

- 한쪽에만 있는 소스나 센터에만 있는 클래스는 없었습니다. 소스 차이는 5.5에서 `core`, 6.5에서 `core`와 `jdbc`에만 있었습니다. 6.5의 `jdbc` 차이는 두 센터판 모두 한 파일입니다.
- **센터판끼리** `-egov.1` → `-egov.2`를 비교하면 두 계열 모두 `core`의 소스 세 파일만 달랐습니다. 클래스는 5.5에서 3개(1개 모듈), 6.5에서 312개(32개 모듈)가 달랐습니다. 6.5의 31개 모듈은 같은 소스 코드에 다른 클래스가 들어 있었습니다. 두 계열 모두 추가·삭제된 소스·클래스 경로는 없었습니다.
- 기본 JAR 234개의 `Implementation-Version`은 각 배포 버전과 일치했습니다. `Created-By`는 모두 Oracle Corporation의 JDK로, 공개판 → 센터 1차 → 2차 순으로 5.5는 `14.0.2` → `17.0.6` → `17.0.13`, 6.5는 `17.0.19` → `17.0.13` → `17.0.20.1`이었습니다. 반면 클래스 헤더의 주 버전은 5.5 전체가 `52`(Java 8), 6.5 전체가 `61`(Java 17)입니다. 이 차이만으로 실제 컴파일러나 클래스 차이의 원인을 특정할 수 없습니다.

따라서 센터에 빌드 기록을 요청할 때는 소스 변경 이력과 함께 **같은 소스의 클래스가 달라진 모듈**에 대한 컴파일러·옵션·클래스패스·생성 코드 입력도 확인해야 합니다. 특히 6.5의 두 센터판은 `core` 외 모듈도 비교 대상입니다. 이 결과는 공개 배포 파일끼리의 비교이며, Git 태그를 빌드하거나 센터 수정본의 기준 커밋을 확인한 결과가 아닙니다.

### 대조 재현

저장소 루트에서 Python 3.12로 실행합니다. `--repository`는 [센터 캐시](pairing.md)입니다. [대조 도구](../tools/integration_origins.py)는 센터의 BOM 4개와 JAR 312개를 [잠금 원장](../artifacts/evidence-lock.json)의 근거로 확인합니다. 공개판은 BOM 2개와 JAR 156개를 사용합니다. 공개 버전별로 Maven 상대 경로를 정렬하고 `SHA-256 두칸공백 경로` 형식의 각 행을 LF로 끝낸 목록의 SHA-256을 도구의 `PUBLIC`과 비교합니다. 이는 관측 파일을 다시 식별하기 위한 값이지 공급자 서명이 아닙니다.

```sh
# 새 공개판 캐시를 만들 때만 --fetch-central 사용. 기존 캐시에서는 이 옵션을 빼고 오프라인 대조.
python3 -m tools.integration_origins --repository build/phase3/maven \
  --central build/phase9/15/central --fetch-central \
  --output build/phase9/15/integration.json

# 6.5 센터판 사이에서 소스는 같고 클래스가 다른 모듈
jq '.comparisons[] | select(.reference == "6.5.10-egov.1") |
    .same_sources_different_classes' build/phase9/15/integration.json
```

`releases`에는 버전별 입력 URL·SHA-256, `created_by`별 기본 JAR 수와 `class_major`별 클래스 수가 있습니다. `comparisons`의 `reference`가 기준, `center`가 대조 대상입니다. `sources`·`classes`의 `equal`·`changed`는 공통 경로의 파일 수, `reference_only`·`center_only`는 한쪽에만 있는 파일 수, `equal_module`·`equal_jar`는 각각 내용 일치 모듈 수와 JAR 전체 일치 수입니다. `modules`에서 모듈별로 같은 항목을 확인할 수 있습니다. 입력 누락이나 해시 불일치는 오류로 끝나지만, 서로 다른 배포판의 내용 차이는 정상적인 관측 결과입니다.

## 대표 파일: `spring-integration-core`

버전은 센터 POM으로, SHA-256은 해당 파일로 연결됩니다. 센터 배포 파일의 로컬 사본을 [POM](../artifacts/poms.csv)·[소스](sources.csv)·[기본 JAR](../artifacts/checksums.csv) 원장과 대조한 결과 네 버전의 12개 해시가 일치했습니다.

| 버전 | 소스 JAR SHA-256 | 기본 JAR SHA-256 | 기본 JAR `Created-By`의 JDK |
|---|---|---|---|
| [5.5.20-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/5.5.20-egov.1/spring-integration-core-5.5.20-egov.1.pom) | [`98bb7138303b081a5a40232b8f21d737180f304ebb1a9bf230235b40db243092`](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/5.5.20-egov.1/spring-integration-core-5.5.20-egov.1-sources.jar) | [`2552f303bb99aa98ec958720adaee9a985c4d85f7d3cb3eeaed1bca18975471b`](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/5.5.20-egov.1/spring-integration-core-5.5.20-egov.1.jar) | `17.0.6` |
| [5.5.20-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/5.5.20-egov.2/spring-integration-core-5.5.20-egov.2.pom) | [`0b01defd4dee4a5eb90e3ec2ae88609d6ed4b24fcddcea063cbddb5c5cbca0dd`](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/5.5.20-egov.2/spring-integration-core-5.5.20-egov.2-sources.jar) | [`c6c596c15a58f2553f784b3061fd09ab11b4d2865ad566c49888e4339930454b`](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/5.5.20-egov.2/spring-integration-core-5.5.20-egov.2.jar) | `17.0.13` |
| [6.5.10-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/6.5.10-egov.1/spring-integration-core-6.5.10-egov.1.pom) | [`921ece431443983b05df66f7599c8edde54d5b5fdda729c47c552a75c2ab37f7`](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/6.5.10-egov.1/spring-integration-core-6.5.10-egov.1-sources.jar) | [`515edff1d8ee98d28368de78e6a20866c04286b2df3b23a9bc48babcebd8a1b9`](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/6.5.10-egov.1/spring-integration-core-6.5.10-egov.1.jar) | `17.0.13` |
| [6.5.10-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/6.5.10-egov.2/spring-integration-core-6.5.10-egov.2.pom) | [`cbc33cb38290c48a5e416ac6e6310aad13369aa82fb3eb331812bbc0d78083d1`](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/6.5.10-egov.2/spring-integration-core-6.5.10-egov.2-sources.jar) | [`01a588728626e4b3455972143db5635f1ab49bb5aeaf066f418d48f24c0c0989`](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/6.5.10-egov.2/spring-integration-core-6.5.10-egov.2.jar) | `17.0.20.1` |

네 기본 JAR의 `META-INF/MANIFEST.MF`에서 `Implementation-Version`은 각 좌표의 버전과 같고 `Created-By`의 공급사는 `Oracle Corporation`입니다. 네 소스 JAR에는 두 필드가 없습니다. `Created-By`는 컴파일 대상 Java 버전이나 센터의 전체 [빌드 환경](../artifacts/build-environment.md)을 증명하지 않습니다.

## 공개 원본과 센터 수정본의 경계

[센터 POM 160개](../artifacts/poms.csv)의 SCM은 모두 [Spring Integration](https://github.com/spring-projects/spring-integration)이고 라이선스 선언은 [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0.txt)입니다. 아래는 접미사를 제외한 버전의 **공개 원본 비교 기준**이지 센터가 실제로 분기한 커밋을 뜻하지 않습니다.

| 원본 태그 | 커밋 | 원문 |
|---|---|---|
| [v5.5.20](https://github.com/spring-projects/spring-integration/tree/v5.5.20) | [90f81a979854b07c9fd9535983df20782a3bf236](https://github.com/spring-projects/spring-integration/commit/90f81a979854b07c9fd9535983df20782a3bf236) | [Apache 2.0](https://github.com/spring-projects/spring-integration/blob/90f81a979854b07c9fd9535983df20782a3bf236/LICENSE.txt) |
| [v6.5.10](https://github.com/spring-projects/spring-integration/tree/v6.5.10) | [5624e08f74a436c5709db81888f552a19ed779d1](https://github.com/spring-projects/spring-integration/commit/5624e08f74a436c5709db81888f552a19ed779d1) | [Apache 2.0](https://github.com/spring-projects/spring-integration/blob/5624e08f74a436c5709db81888f552a19ed779d1/LICENSE.txt) |

[출처 단서 156행](origins.csv) 모두 SCM 태그와 POM·소스·바이너리 리비전 값이 없고 소스 JAR에 최상위 빌드 파일과 내장 POM도 없습니다. 같은 좌표와 개별 해시만으로는 해당 소스로 기본 JAR을 만들었는지 확인할 수 없습니다. [실행환경 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503)은 공개 요청입니다. 재현에는 센터의 버전별 기준 커밋·수정 이력·최종 소스 트리와 빌드 명령·도구·의존성·결과 해시를 연결한 기록이 필요합니다. 소스의 `license_evidence`가 모두 비어 있어도 [제3자 고지와 변경 표시 의무](attribution.md)는 별도로 검토합니다.

## 전수 목록 재현

저장소 루트에서 [관리 좌표](../artifacts/coordinates.csv)를 그룹명으로 거른 뒤 GAV로 소스·기본 JAR 원장과 대조합니다. 태그별 두 파일의 URL·SHA-256과 상태별 건수를 출력합니다. 원본 태그 조회에서 `^{}` 행이 있으면 그 값이 태그 객체가 가리키는 커밋입니다.

```sh
python3 - <<'PY'
import csv
from collections import Counter

def rows(path):
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            if r['group'] == 'org.springframework.integration':
                yield (r['group'], r['artifact'], r['version']), r

sources = dict(rows('upstream/sources.csv'))
binaries = dict(rows('artifacts/checksums.csv'))
counts = Counter()
for gav, coord in rows('artifacts/coordinates.csv'):
    source, binary = sources.pop(gav), binaries.pop(gav)
    status = 'not-applicable' if gav[1] == 'spring-integration-bom' else 'found'
    assert source['status'] == binary['status'] == status
    for tag in coord['tags'].split(';'):
        counts[tag, gav[2], status] += 1
        print(tag, ':'.join(gav), status, source['url'], source['sha256'],
              binary['url'], binary['sha256'])
assert not sources and not binaries
for key, n in sorted(counts.items()):
    print(*key, n)
PY
git ls-remote https://github.com/spring-projects/spring-integration.git \
  'refs/tags/v5.5.20*' 'refs/tags/v6.5.10*'
```
