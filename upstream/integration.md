# Spring Integration 공개 소스 대조

2026-12-29 KST 기준, 네 실행환경 태그가 관리하는 `org.springframework.integration` 좌표 160개 중 POM 전용 BOM 4개를 제외한 **156개 모두 센터 Maven에서 소스 JAR을 확인했습니다.** 156은 버전을 구분한 좌표 수이며 모듈 이름은 44종입니다. 센터 수정본을 만든 Git 커밋과 빌드 기록은 이 자료로 확인되지 않습니다.

## 실행환경 태그별 버전과 모듈

첫 열은 [실행환경 커밋](../artifacts/releases.csv)의 루트 POM, 버전은 센터의 `spring-integration-bom` POM입니다. 마지막 열은 같은 버전의 `spring-integration-core` 소스 JAR입니다. 첫 Beta도 Integration은 센터 버전입니다.

| 실행환경 | Integration 버전 | 좌표 | 소스 확인 / 대상 | 모듈 구성 | 소스 예시 |
|---|---|---:|---:|---|---|
| [v4.3.1-Final](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/pom.xml) | [5.5.20-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/5.5.20-egov.1/spring-integration-bom-5.5.20-egov.1.pom) | 38 | 37 / 37 | 공통 + 5.5 전용 | [core](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/5.5.20-egov.1/spring-integration-core-5.5.20-egov.1-sources.jar) |
| [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml) | [5.5.20-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/5.5.20-egov.2/spring-integration-bom-5.5.20-egov.2.pom) | 38 | 37 / 37 | 공통 + 5.5 전용 | [core](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/5.5.20-egov.2/spring-integration-core-5.5.20-egov.2-sources.jar) |
| [v5.1.0-Beta](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml) | [6.5.10-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/6.5.10-egov.1/spring-integration-bom-6.5.10-egov.1.pom) | 42 | 41 / 41 | 공통 + 6.5 전용 | [core](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/6.5.10-egov.1/spring-integration-core-6.5.10-egov.1-sources.jar) |
| [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml) | [6.5.10-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/6.5.10-egov.2/spring-integration-bom-6.5.10-egov.2.pom) | 42 | 41 / 41 | 공통 + 6.5 전용 | [core](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/6.5.10-egov.2/spring-integration-core-6.5.10-egov.2-sources.jar) |

아래 이름 앞에 `spring-integration-`을 붙이면 artifactId입니다. 전용은 위 네 BOM 사이의 차이만 뜻합니다. BOM 등재만으로 애플리케이션에 설치됐다고 판단하지 않습니다.

- **공통 34종**: `amqp`, `core`, `event`, `feed`, `file`, `ftp`, `groovy`, `http`, `ip`, `jdbc`, `jms`, `jmx`, `jpa`, `kafka`, `mail`, `mongodb`, `mqtt`, `r2dbc`, `redis`, `rsocket`, `scripting`, `sftp`, `stomp`, `stream`, `syslog`, `test`, `test-support`, `webflux`, `websocket`, `ws`, `xml`, `xmpp`, `zeromq`, `zookeeper`
- **5.5 전용 3종**: `gemfire`, `rmi`, `security`
- **6.5 전용 7종**: `camel`, `cassandra`, `debezium`, `graphql`, `hazelcast`, `smb`, `zip`

## 공개 원본과 센터 수정본의 경계

[센터 POM 160개](../artifacts/poms.csv)의 SCM은 모두 [Spring Integration](https://github.com/spring-projects/spring-integration)이고 라이선스 선언은 [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0.txt)입니다. 아래는 접미사를 제외한 버전의 **공개 원본 비교 기준**이지 센터가 실제로 분기한 커밋을 뜻하지 않습니다.

| 원본 태그 | 커밋 | 원문 |
|---|---|---|
| [v5.5.20](https://github.com/spring-projects/spring-integration/tree/v5.5.20) | [90f81a979854b07c9fd9535983df20782a3bf236](https://github.com/spring-projects/spring-integration/commit/90f81a979854b07c9fd9535983df20782a3bf236) | [Apache 2.0](https://github.com/spring-projects/spring-integration/blob/90f81a979854b07c9fd9535983df20782a3bf236/LICENSE.txt) |
| [v6.5.10](https://github.com/spring-projects/spring-integration/tree/v6.5.10) | [5624e08f74a436c5709db81888f552a19ed779d1](https://github.com/spring-projects/spring-integration/commit/5624e08f74a436c5709db81888f552a19ed779d1) | [Apache 2.0](https://github.com/spring-projects/spring-integration/blob/5624e08f74a436c5709db81888f552a19ed779d1/LICENSE.txt) |

[출처 단서 156행](origins.csv) 모두 SCM 태그와 POM·소스·바이너리 리비전 값이 없고 소스 JAR에 최상위 빌드 파일과 내장 POM도 없습니다. [소스](sources.csv)와 [바이너리](../artifacts/checksums.csv)의 개별 해시는 두 파일의 대응을 증명하지 않습니다. 센터에 버전별 기준 커밋·수정 이력과 빌드 명령·환경·결과 해시를 연결한 기록을 요청해야 합니다. 소스의 `license_evidence`가 모두 비어 있어도 [제3자 고지와 변경 표시 의무](attribution.md)는 별도로 검토합니다.

## 전수 목록 재현

저장소 루트에서 [관리 좌표](../artifacts/coordinates.csv)를 그룹명으로 거른 뒤 GAV로 소스 원장과 대조합니다. 태그별 전체 URL·SHA-256과 상태별 건수를 출력합니다. 원본 태그 조회에서 `^{}` 행이 있으면 그 값이 태그 객체가 가리키는 커밋입니다.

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
counts = Counter()
for gav, coord in rows('artifacts/coordinates.csv'):
    source = sources.pop(gav)
    status = source['status']
    assert status == ('not-applicable' if gav[1] == 'spring-integration-bom' else 'found')
    for tag in coord['tags'].split(';'):
        counts[tag, gav[2], status] += 1
        print(tag, ':'.join(gav), status, source['url'], source['sha256'])
assert not sources
for key, n in sorted(counts.items()):
    print(*key, n)
PY
git ls-remote https://github.com/spring-projects/spring-integration.git \
  'refs/tags/v5.5.20*' 'refs/tags/v6.5.10*'
```
