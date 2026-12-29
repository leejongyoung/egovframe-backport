# 소스·바이너리 JAR과 POM 대조

**같은 배포 좌표에 관측된 세 파일이 서로 모순되지 않는지** 확인한다. 소스 JAR로 해당 바이너리를 빌드했다는 증명은 아니다. [관리 좌표](../artifacts/coordinates.csv)의 `group:artifact:version`(GAV) 334개 중 POM 전용 BOM 12개를 제외한 **322쌍**이 대상이다. `-egov.1`과 `-egov.2`는 다른 버전이며 여러 실행환경 태그에서 같은 GAV를 관리해도 한 행만 쓴다.

## 로컬에서 대조하기

저장소 루트에서 Python 3.12 이상으로 실행한다. `build/phase3/maven`은 공식 파일을 Maven 상대 경로 그대로 둔 캐시다. 도구는 다운로드·Maven 실행·캐시 수정을 하지 않는다.

```sh
python3 -m tools.pairs --repository build/phase3/maven --output build/phase3/pairs.csv
```

결과는 GAV 순의 UTF-8 CSV(LF)다. 표준 출력에 상태별 건수를 표시한다. 모두 `match`면 종료 코드 `0`, 다른 상태가 하나라도 있으면 CSV를 남기고 `1`로 종료한다. 잘못된 인자·근거 목록 형식 오류·출력 실패는 `2`다.

| `status` (위에서부터 우선) | 해석 |
| --- | --- |
| `mismatch` | 해시·바이트 수·POM 좌표·SCM·고지 파일명·선언 버전 중 차이가 있거나 두 JAR의 40자리 `Full-Change`가 다름 |
| `missing` | 비교 기준이 있는 파일 중 하나 이상이 **로컬 캐시**에 없음. 공식 URL의 404·410 판정이 아님 |
| `unknown` | 비교 기준이 없거나 읽기·형식·필수 ZIP 항목 확인에 실패함 |
| `match` | 세 파일이 각 기준과 일치하고 검사한 메타데이터에 모순이 없음. 선택 선언이 없어도 가능 |

## 한 행을 읽는 순서

1. `tags`는 [실행환경 릴리스](../artifacts/releases.csv)가 이 좌표를 관리한 태그 목록(`;` 구분)이다. 모듈 자체의 소스 태그가 아니다. 원본 루트 POM·BOM과의 연결은 [별도 재현 절차](../artifacts/provenance.md)로 확인한다.
2. `pom_sha256`, `binary_sha256`, `source_sha256`은 각각 로컬 파일 전체의 SHA-256이다. [POM](../artifacts/poms.csv), [기본 JAR](../artifacts/checksums.csv), [소스 JAR](sources.csv)의 **같은 GAV, 같은 파일 종류**와 비교한다. 해시가 어긋나도 계산한 값은 남기고 그 파일의 선언은 옮기지 않는다. 두 JAR의 해시가 상대편 기준과 각각 같으면 위치가 뒤바뀐 경우를 확인한다. 다른 해시로 기존 기록을 덮어쓰지 않는다.
3. `pom`, `binary`, `source`는 파일별 결과다. `match` 외에는 `sha256-mismatch`, `size-mismatch`(기본 JAR 크기), `gav-mismatch`, `scm-mismatch`, `notice-mismatch`(소스 고지 경로 목록), `version-mismatch` 등 첫 차이를 표시한다. `local-missing`은 로컬 누락, `reference-missing`·`reference-unknown`은 기존 원격 조사에 비교 기준이 없다는 뜻이다. `unreadable`, `invalid-pom`, `invalid-jar`, `invalid-source`, `no-class`는 각각 읽기 불가, POM 해석 실패, ZIP·매니페스트 확인 실패, 소스 JAR 확인 실패, 크기가 양수인 `.class` 항목 부재다.
4. POM의 직접 선언을 읽고 `groupId`·`version` 생략 시 같은 파일의 `parent`만 참조한다. `scm=match`는 `scm/url`, `connection`, `developerConnection` 순으로 선택한 값이 POM 목록과 같다는 뜻이다. 실제 주소는 그 목록에서 찾는다. `scm_tag`는 직접 지정한 `scm/tag`를 `HEAD` 또는 `declared`로 표시한다. 미선언은 `not-declared`이며 부모 조회, 속성 치환, 원격 커밋 확인은 하지 않는다.
5. `binary_version`, `source_version`에는 매니페스트 주 섹션의 `Implementation-Version`이 GAV 전체 버전과 정확히 같을 때만 그 버전을 쓴다. 접미사 없는 원 프로젝트 버전도 `mismatch`다. `Manifest-Version`은 파일 형식이고 `Bundle-Version`은 별도 표기이므로 대신 쓰지 않는다. `binary_revision`, `source_revision`은 같은 섹션의 `Full-Change`가 40자리 16진수일 때 그 값, 다른 형식이면 `unrecognized`다. 둘 다 40자리일 때만 비교하므로 각 파일이 `match`여도 두 값이 다르면 행은 `mismatch`다. 이 열들의 `not-declared`는 속성 미선언, `no-manifest`는 매니페스트 부재다. **빈칸은 검사 값을 얻지 못한 것**으로 미선언과 다르다.

현재 322개 좌표의 POM 중 SCM 주소가 없는 것은 [Spring Data 4개](../artifacts/README.md)이며 직접 지정한 `scm/tag`는 없다. `Implementation-Version` 선언은 바이너리 322개, 소스 8개에서 보인다. 나머지 소스 314개의 버전은 매니페스트로 독립 확인할 수 없다. 두 JAR 모두 `Full-Change`가 있는 8쌍은 같은 값을 선언하지만, 해당 커밋을 조회하거나 빌드 입력으로 확인한 결과가 아니다.

## 확인 범위

ZIP 중앙 디렉터리와 로컬 헤더를 확인한다. 소스에는 [기존 소스 검사](README.md)의 확장자·크기 및 고지 파일명 기준을 적용한다. 내용은 매니페스트(최대 1 MiB)만 읽고 소스·클래스를 추출하거나 디컴파일하지 않는다. 소스와 클래스의 일대일 대응, 모든 항목의 CRC, 센터의 수정 커밋·서명, 동일 빌드·재현 가능성, 패치 효과나 재배포 권한은 확인하지 못한다. 해시는 수집 당시의 관측값이지 공급자 인증이 아니다.
