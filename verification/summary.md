# 한 실행의 검증 결과 읽기

> 비공식 검증용 · 배포 금지

[Java 검증 작업](../.github/workflows/verification.yml)의 작업 요약에서 **시험 조합**과 **빌드 영수증**을 따로 확인합니다. 한쪽이라도 빠지거나 불일치하면 전체 판정은 미통과입니다. 실행을 구분할 때는 Actions 실행 번호나 로컬 실행 디렉터리를 사용합니다. 보고서 자체에는 경로를 넣지 않습니다.

[정기 실행 보관 안내](retention.md)에서 보관 기간과 내려받는 방법을 확인합니다. CI에서는 집계에 필요한 JUnit 필드만 선별해 작업 간에 전달하므로 검증 요약은 같아도 원시 XML이나 예외 본문을 복원할 수는 없습니다.

## 로컬에서 다시 집계하기

[검증 환경](README.md)을 준비하고 저장소 루트에서 `python3 -m tools.run_matrix --integrations`를 실행하면 해당 실행 디렉터리에 `summary.md`가 생성됩니다. 이미 결과가 있다면 다시 빌드할 필요가 없습니다. `ROOT`에는 **한 번의 실행**에서 나온 결과만 모으고 그때 사용한 소스와 근거 파일로 집계합니다.

```sh
# ROOT를 해당 실행 디렉터리로 지정한 뒤 실행
python3 -m tools.verification_summary --input "$ROOT" --output "$ROOT/summary.md"
```

| 입력 위치 (`ROOT` 기준) | 대조 대상 |
| --- | --- |
| `line43-jdk8-maven/` 등 [JDK 계획](jdks.csv)의 기준·탐색 디렉터리 | 공통 회귀 시험 7개 조합의 `TEST-*.xml` |
| `tomcat-line43/`, `tomcat-line51/` | 기준 JDK에서 실행한 [Tomcat 시험](tomcat/README.md)의 `TEST-*.xml` |
| `database-line43/`, `database-line51/` | 기준 JDK에서 [H2와 HSQLDB](database/README.md)를 함께 시험한 `TEST-*.xml` |
| `sample-line43/`, `sample-line51/` | 기준 JDK에서 실행한 [공식 예제 일부](sample/README.md)의 `TEST-*.xml` |
| `sbom/verification-resolved-{실행환경}.cdx.json`, `sbom/receipt-{실행환경}.json` | `4.3.2`, `5.1.0-Beta-2` 각각의 기준 Maven 시험 클래스 경로와 [빌드 영수증](../artifacts/integrity.md) |

XML은 각 디렉터리 아래를 재귀적으로 읽습니다. 이전 실행의 파일을 섞으면 중복되거나 다른 실행의 결과를 잘못 대조할 수 있습니다. 파일만으로 동일 실행 여부를 증명하지는 못합니다.

검증 대상은 공통 7개와 두 계열의 Tomcat·DB·렌더러 각 2개로 총 13개 조합입니다. DB 시험 도입 전의 11개 조합 기록은 그때의 코드로만 재집계합니다. Maven과 Gradle의 [의존성 대조](parity.md)는 이 집계와 별도로 통과해야 합니다.

## GitHub 실행에서 다시 확인한 예

[병합 커밋 `5d7e178`의 Java 검증](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739509)에서 만료 전인 산출물 16개의 실행 번호·커밋·ZIP 크기와 SHA-256을 GitHub API 응답과 대조했습니다. 13개 조합의 JUnit 기록과 두 `classpath-line*`의 영수증·SBOM만 입력으로 사용했습니다. 나머지 `verification-reports`는 입력이 아니라 결과 대조용입니다.

- 조합별 폴더는 이름을 유지하고 `classpath-line*`의 파일만 `sbom/`에 모읍니다. 재집계 결과는 **13/13 조합·영수증 2/2 통과**였고, `summary.md`는 호스팅된 파일과 바이트가 같았습니다.
- `python3 -m tools.classpath_parity --input "$ROOT"`도 두 계열의 다섯 JDK 쌍을 모두 통과했습니다. 이 실행은 같은 커밋의 [별도 운영체제 시험](platform.md)이나 로컬 서버 DB 확인과 합산하지 않습니다.

## 미통과일 때

1. **누락·목록 불일치:** 해당 조합의 XML과 같은 시점의 시험 소스를 확인합니다. JUnit 4의 `@Test` 바로 다음에 선언한 `public void` 무인자 메서드 목록과 대조합니다. 공통 시험은 [조합 간 시험 목록](matrix.md)도 비교합니다. 예제는 계열별로 클래스가 다릅니다.
2. **실행환경·JVM:** Maven은 각 XML의 `egov.line`과 `java.version`, Gradle은 `FrameworkTest`의 `EGOV_TEST_RUNTIME` 기록을 확인합니다. 요약에는 JVM 주 버전만 표시합니다. 5.1 계열의 JDK 8은 시험 대상이 아니며 통과로 세지 않습니다.
3. **실패·오류·건너뜀:** 하나라도 있으면 미통과입니다. 클래스·시험 중복이나 XML 집계 불일치도 원본에서 확인합니다. 요약에는 로그, 예외 본문, 호스트 이름, XML에서 읽은 시험 이름을 옮기지 않습니다.
4. **영수증:** SBOM과 저장소의 고정 근거로 영수증을 다시 계산하고 입력 영수증과 바이트 단위로 대조합니다. 범위 밖 구성 요소 수는 배포 JAR과 일치한 수가 아닙니다. SBOM을 다시 저장하면 공백만 바뀌어도 해시가 달라집니다.

미통과 시에도 보고서를 쓴 뒤 종료 코드 `1`을 반환합니다. 시험·영수증이 모두 통과하면 `0`입니다. 이 결과는 예제 전체 빌드, 공식 지원 여부, 운영 환경의 보안 조치 효과나 배포 승인을 의미하지 않습니다.
