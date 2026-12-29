# 두 SBOM의 구성 차이 확인하기

[이 저장소에서 만든 CycloneDX 1.6 JSON](README.md) 두 개를 오프라인에서 비교한다. **관리 목록은 선택 가능한 버전, 검증 목록은 Maven 시험 클래스 경로**다. 어느 쪽도 운영 환경의 설치 목록이나 공식 배포 명세가 아니다. 버전 차이는 업그레이드 권고나 보안 조치의 근거가 아니다.

## 실행

저장소 루트에서 Python 3.12 이상으로 실행한다. 비교에는 별도 패키지나 Maven 캐시가 필요 없다. 같은 계열의 두 시점을 비교하려면 다시 생성하기 전에 기준 JSON을 다른 이름으로 보관한다.

```sh
python3 -m tools.sbom --output build/sbom
python3 -m tools.sbom_diff build/sbom/managed-4.3.2.cdx.json \
  build/sbom/managed-5.1.0-Beta-2.cdx.json --output build/phase3/sbom-diff.md
```

[검증 의존성 목록](README.md#2-검증-빌드가-해석한-jar-명시적-입력)을 두 계열 모두 생성했다면 다음처럼 따로 대조한다.

```sh
python3 -m tools.sbom_diff build/sbom/verification-resolved-4.3.2.cdx.json \
  build/sbom/verification-resolved-5.1.0-Beta-2.cdx.json --output build/phase3/resolved-diff.md
```

첫 입력이 **기준**, 둘째가 **비교**다. `--output`은 디렉터리가 아니라 Markdown 파일 경로다. 보고서는 입력 경로와 생성 시각을 넣지 않는다.

- 기본값은 차이가 있어도 보고서를 작성하고 종료 코드 `0`을 반환한다. `--strict`는 좌표 추가·제거, 공통 좌표의 해시 값·기재 여부, 라이선스 선언 또는 `scope` 중 하나라도 다르면 **보고서를 작성한 뒤 `1`**을 반환한다. 같은 목록을 재생성해 대조할 때 유용하다. 계열 표시만 바뀐 경우는 차이로 세지 않는다.
- 입력 오류나 쓰기 실패는 `2`다. `managed`와 `verification-resolved`를 섞으면 기본적으로 거부한다. 수집 범위의 차이 자체를 확인할 때만 `--allow-mixed`를 사용한다. 이 경우 관리 목록에만 있는 모듈을 누락으로, 검증 목록에만 있는 모듈을 새 배포 대상으로 단정하지 않는다.

## 예시 결과 읽기

MVC·JDBC 회귀 시험을 추가하기 전 **Phase 3**의 [기준 자료](history.md)로 두 계열을 대조한 예다. 현재 빌드의 결과는 새로 생성한 검증 목록으로 확인한다. 모듈은 `group:artifact[:classifier]`, 좌표는 여기에 버전까지 포함한 값이다.

| 목록 | 기준 좌표 | 비교 좌표 | 공통 모듈 | 제거 좌표 | 공통 좌표 | 추가 좌표 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 관리 | 84 | 99 | 77 | 84 | 0 | 99 |
| Maven 검증 | 20 | 22 | 19 | 17 | 3 | 19 |

관리 목록의 공통 모듈 77개는 양쪽의 버전이 모두 다르다. **공통 좌표가 없으므로 같은 버전의 JAR 해시는 비교할 수 없다.** 검증 목록에서는 `junit:junit@4.13.2`, `org.hamcrest:hamcrest-core@1.3`, `org.reactivestreams:reactive-streams@1.0.4` 세 좌표가 공통이고 기록된 SHA-256이 각각 일치한다. 검증 클래스 경로가 바뀌면 이 수치도 달라질 수 있다.

## 대조 기준과 한계

1. `metadata.properties`의 `egov:inventory`와 `egov:line`으로 입력을 식별한다. 최상위 `components`의 Maven 라이브러리를 읽고 PURL을 `group`, `name`, `version`과 대조한다. 한 모듈의 여러 버전은 모두 보존하고 `classifier`가 다르면 별개 모듈로 구분한다. 버전은 문자열로 정렬하며 서로 짝짓거나 선후를 판단하지 않는다. 같은 좌표 중복, 구성 요소 `bom-ref` 중복, 한 좌표의 같은 해시 알고리즘 중복, JSON 키 중복은 오류다. 중첩 구성 요소나 `classifier` 이외의 PURL 한정자를 쓰는 다른 형식은 지원하지 않는다. 전체 JSON 스키마 검사는 [별도 절차](README.md#형식-확인)를 따른다.
2. 공통 좌표의 `hashes`에서 양쪽에 같은 알고리즘이 있을 때만 값을 비교한다. 대소문자는 구별하지 않는다. 한쪽에만 있는 해시는 **기재 차이**이며, 양쪽 모두 없으면 일치로 세지 않는다. POM 등 `externalReferences`의 해시는 대체 근거가 아니다. 값이 다르면 두 입력을 보관하고 [JAR 조사 기록](../artifacts/checksums.md)과 생성 출처부터 확인한다. 이 도구는 실제 파일을 다시 해싱하거나 진위를 인증하지 않는다.
3. `licenses`의 이름 또는 SPDX ID, URL, `acknowledgement`, SPDX 표현식을 순서와 무관하게 비교한다. 라이선스 본문과 재배포 권리는 판단하지 않는다. `scope`는 명시한 값과 미기재를 구분한다. 제거와 추가가 모두 있는 모듈에서 이들 버전의 선언이 서로 다르면 버전별로 나란히 표시한다. 검증 목록에 라이선스가 기재되지 않았다고 해서 라이선스가 없다는 뜻은 아니다.

오프라인 단위 시험: `python3 -m unittest discover -s tests -p 'test_sbom_diff.py'`
