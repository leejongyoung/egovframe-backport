# 관리 버전과 검증 의존성 구분하기

두 목록 모두 **비공식 검토용 [CycloneDX 1.6 JSON](https://cyclonedx.org/docs/1.6/json/)**이다. 관리 버전은 빌드에서 선택할 수 있는 후보이고, 검증 의존성은 시험용 클래스 경로에서 읽은 JAR이다. 어느 쪽도 운영 설치 목록이나 공식 배포본 명세가 아니다. 운영 필수 의존성으로 해석하지 않도록 두 목록의 구성 요소에 `scope: excluded`를 명시한다. 의존 관계나 실제 호출 여부를 추정하지 않는다.

## 1. 관리 버전 목록 (기본)

저장소 루트에서 Python 3.12 이상으로 실행한다. 외부 패키지, 네트워크, Maven 캐시가 필요 없다.

```sh
python3 -m tools.sbom --output build/sbom
```

| `build/sbom/` 출력 | 선택 태그 | 모듈 | 제외한 BOM |
| --- | --- | ---: | ---: |
| `managed-4.3.2.cdx.json` | `v4.3.2-Final` | 84 | 3 |
| `managed-5.1.0-Beta-2.cdx.json` | `v5.1.0-Beta-2` | 99 | 4 |

[관리 좌표](../artifacts/coordinates.csv)의 `tags`를 `;`로 나눠 **태그가 정확히 일치**하는 행만 읽는다. 이전 차수에서 유지한 `-egov.1`도 포함하고 `-bom`으로 끝나는 POM 전용 항목은 제외한다. `metadata`에는 `pre-build`, `egov:inventory=managed`, 계열과 태그, [루트 POM의 커밋과 SHA-256](../artifacts/releases.csv), 사용한 CSV별 SHA-256을 남긴다. 태그와 관리 좌표의 관계는 [원본 대조 절차](../artifacts/provenance.md)로 검증한다.

- `group`, `name`, `version`으로 Maven PURL을 만들며 같은 값을 `bom-ref`로 쓴다. 모든 증거는 세 값이 일치할 때만 연결한다.
- [JAR 조사](../artifacts/checksums.md)의 `found`에만 구성 요소 `hashes`에 JAR SHA-256을 넣고 `distribution` URL과 `egov:jar:bytes`를 기록한다. 공급자 서명이나 공급자가 고시한 해시가 아니다.
- [POM 조사](../artifacts/README.md)의 해시는 `externalReferences` 중 `build-meta`에만 넣는다. 라이선스는 원문 이름과 링크를 `declared`로 표시하며 누락된 선언이나 재배포 권한을 추론하지 않는다. `egov:pom:scm`도 POM의 원문이지 수정 소스의 위치를 입증하지 않는다.
- `egov:jar:status`, `egov:pom:status`가 `missing` 또는 `unknown`이면 조회 URL만 남기고 해당 해시는 생략한다. 증거 CSV 자체가 아직 없으면 관련 필드를 넣지 않는다. 파일이 있으면 전체 관리 좌표와 대조하므로 잘못된 헤더·중복·누락은 오류다.

## 2. 검증 빌드가 해석한 JAR (명시적 입력)

[검증 프로젝트](../verification/README.md)의 Maven 시험과 [클래스 경로 내보내기](https://maven.apache.org/plugins/maven-dependency-plugin/build-classpath-mojo.html)를 먼저 실행한다. Maven은 캐시에 없는 의존성을 내려받을 수 있다. 아래는 저장소 루트에서 기본 Maven 로컬 저장소를 사용하는 예다. 별도 캐시를 사용했다면 `--repository`에 **그 캐시의 루트**를 지정한다.

```sh
(cd verification && mvn -B -ntp -Pline43 clean test dependency:build-classpath) &&
python3 -m tools.sbom --output build/sbom --line 4.3.2 \
  --repository "$HOME/.m2/repository" --resolved verification/target/test-classpath.txt

(cd verification && mvn -B -ntp -Pline51 clean test dependency:build-classpath) &&
python3 -m tools.sbom --output build/sbom --line 5.1.0-Beta-2 \
  --repository "$HOME/.m2/repository" --resolved verification/target/test-classpath.txt
```

각 명령 쌍은 `verification-resolved-4.3.2.cdx.json` 또는 `verification-resolved-5.1.0-Beta-2.cdx.json`만 생성한다. `--line`은 사용자가 지정한 계열 표시다. 다음 `clean`이 경로 파일을 지우므로 프로필을 바꾸기 전에 해당 JSON을 만든다.

- 입력은 UTF-8 절대 경로 목록이다. 운영체제 경로 구분자(Unix `:`, Windows `;`)나 줄바꿈으로 구분한다. `group/경로/artifact/version/artifact-version[-classifier].jar` 형태의 Maven 저장소만 지원한다. Gradle 전용 해시 캐시 경로는 지원하지 않는다.
- `build`, `egov:inventory=verification-resolved`에는 **목록에 있는 파일만** 한 번씩 넣는다. 전이 의존성도 포함하고 classifier는 PURL에서 구별한다. 로컬 파일에서 SHA-256을 직접 계산하며 관리 목록의 해시·선언으로 대체하지 않는다. 빈 목록, 저장소 밖 경로, 잘못된 파일은 오류다.
- `--line`에 해당하는 관리 모듈과 `-egov.` 버전은 [JAR 관측값](../artifacts/checksums.csv)에 있는 계열별 버전과 SHA-256이 모두 맞아야 한다. 다른 계열의 JAR이나 변경된 파일이면 생성을 중단한다. 관리 대상이 아닌 외부 의존성은 읽은 해시만 기록한다. 전체 지역 캐시에 모든 버전이 있을 필요는 없다.
- 두 모드 모두 시간과 임의 ID를 넣지 않고 순서를 고정한다. JSON에 로컬 경로를 남기지 않는다. 경로 파일·캐시·JAR은 공유하지 않는다. 생성기는 로컬 파일만 쓰며, [검증 CI](../.github/workflows/verification.yml)는 검증 SBOM과 [빌드 영수증](../artifacts/integrity.md), JUnit XML, 조합 보고서와 [계열 비교](comparison.md)를 비공개 작업 산출물로 14일 보관한다.
- [정기 검증 보관본](../verification/retention.md)은 예외다. 원시 XML 없이 검증 요약과 두 계열의 SBOM·영수증을 따로 보관해 [시점별 비교](history.md#브라우저에서-시점-비교)에 사용한다.

## 이전 결과와 비교하기

검증 프로젝트의 의존성이 바뀌면 같은 실행환경에서도 JAR 수가 달라진다. [이력 보관과 변경 추적](history.md)으로 빌드별 목록을 구분한다. [계열 비교](comparison.md)의 예시는 과거 기록이지 새 빌드의 승인 기준이 아니다.

## 형식 확인

오프라인 단위 시험은 `python3 -m unittest discover -s tests -p 'test_sbom.py'`로 실행한다. 선택적으로 [공개 JSON 스키마](https://cyclonedx.org/schema/bom-1.6.schema.json)와 [SPDX 스키마](https://cyclonedx.org/schema/spdx.schema.json)를 각각 `build/schema/bom-1.6.schema.json`, `build/schema/spdx.schema.json`으로 내려받고 `jsonschema` 4.26이 있는 별도 환경에서 다음을 실행한다. 생성 도구 자체에는 설치할 필요가 없다.

```sh
python3 - <<'PY'
import json
from pathlib import Path
from jsonschema import Draft7Validator
from referencing import Registry, Resource

schema = Path('build/schema')
bom = json.loads((schema / 'bom-1.6.schema.json').read_bytes())
spdx = json.loads((schema / 'spdx.schema.json').read_bytes())
registry = Registry().with_resource(spdx['$id'], Resource.from_contents(spdx))
validator = Draft7Validator(bom, registry=registry)
for path in sorted(Path('build/sbom').glob('*.cdx.json')):
    validator.validate(json.loads(path.read_bytes()))
    print(path.name)
PY
```

스키마 통과는 JSON 형식 검사다. 클래스 경로의 완전성이나 JAR 출처를 인증하지 않는다.
