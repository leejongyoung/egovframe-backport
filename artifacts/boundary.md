# 공식 배포물과 로컬 검증 산출물

**이 저장소에서는 배포하지 않는다.** `egov.3`는 비공식 검토 차수다. 새 버전명이나 배포 예정 표시로 쓰지 않는다. 시험 통과나 PR 병합으로 산출물이 공식 배포물로 바뀌지 않는다.

## 무엇으로 구별하나?

| 구분 | 식별 기준 | 취급 방법 |
| --- | --- | --- |
| 센터 배포 원본 | [실행환경 태그·커밋](releases.csv), [관리 좌표](coordinates.csv)와 [센터 Maven 저장소](https://maven.egovframe.go.kr/maven/)의 원본 URL·파일 종류(POM, JAR, `-sources.jar`) | `-egov.1`·`-egov.2` 접미사만으로 판정하지 않는다. [관측한 SHA-256](integrity.md)이 다르면 원본을 덮지 말고 대조를 보류한다. 공식 조치 여부는 [센터 공지](../history/README.md)로 확인한다. |
| 시험 프로젝트 | Maven 그룹 `org.egovframe.backport`, 버전 `1.0.0`, 모듈 [verification](../verification/pom.xml)·[tomcat-verification](../verification/tomcat/pom.xml)·[sample-verification](../verification/sample/pom.xml). Gradle 프로젝트 `egovframe-verification` | 모두 시험용 식별자다. 원본과 같은 좌표로 로컬 빌드를 설치하거나 `-egov.3`를 붙여 배포하지 않는다. 공식 예제를 직접 빌드한 WAR도 로컬 검증용이다. |
| 검증 기록 | 요약에 **비공식 검증용 · 배포 금지**와 계열(`line43` = `4.3.2`, `line51` = `5.1.0-Beta-2`), JDK·도구, 실행 식별자와 결과를 적는다. | [SBOM](../sbom/README.md)의 `egov:inventory`가 `managed`이면 관리 후보, `verification-resolved`이면 시험 클래스 경로다. 둘 다 공식 배포 명세가 아니다. |

## 어디에 얼마나 보관하나?

- **로컬**: [원본 캐시](../upstream/cache.md)는 `build/phase3/maven/`, [조합별 결과](../verification/README.md)는 `build/verification/run-…/`에 분리한다. 검증 SBOM과 영수증은 같은 실행의 쌍으로 둔다. `build/`·`target/`의 원본, 임시 빌드와 로그는 Git에 넣지 않고 대조가 끝나면 정리한다. 불일치 자료는 원인 확인까지 별도로 보존한다. 로컬 파일은 자동 만료되지 않는다.
- **비공개 GitHub Actions**: 아래 업로드 파일은 별도 표기가 없으면 **14일** 보관한다. 작업 로그·실행 요약이나 내려받은 사본에 이 기한이 적용되는 것은 아니다.

| 작업 | 산출물 이름과 내용 |
| --- | --- |
| [Release evidence](../.github/workflows/evidence.yml) | `release-evidence` — 원본 대응·고지·빌드 정보와 재배포 검토표 CSV, 소스·라이선스 근거 HTML |
| [Upstream observations](../.github/workflows/upstream.yml) | `upstream-observations` — 실행환경 트리·태그 대조, 릴리스·공지 목록, Maven 관측 ID와 영수증, 비교 자료 (30일) |
| [정기 Java 검증](../verification/retention.md) | 성공한 예약 실행의 요약과 검증 SBOM·영수증, 출처와 SHA-256 (90일) |
| [Java verification](../.github/workflows/verification.yml) | `line*-jdk*-*` — JUnit 집계 필드와 의존성 대조용 `parity.json` / `tomcat-line*`, `database-line*`, `sample-line*` — JUnit 집계 필드 / `classpath-line*` — 검증 SBOM·영수증 / `verification-reports` — 요약·비교·[시점 ID](../sbom/history.md) Markdown |
| [웹 예제 검증](../.github/workflows/web-sample.yml) | 임시 DB를 이용한 게시판 시험에 성공한 경우에만 화면을 담은 HTML. WAR·로그·캐시는 제외한다. |
| [Catalog](../.github/workflows/catalog.yml) | `catalog-review` — 대시보드·계열별 검토 대기열·권고별 검토 범위·관리 SBOM·계열 비교. 검토용 ZIP은 대조 후 업로드하지 않는다. |
| [Spring disclosure review](../.github/workflows/advisories.yml) | `spring-disclosure-review` — 검토 대기열 CSV |

## 외부에 무엇을 전달할 수 있나?

[기여 절차](../CONTRIBUTING.md)에 따라 공개 원문 링크·좌표와 검토한 문서 제안, 비공식 시험의 범위·결과·한계만 선별한다. 원본은 다시 첨부하지 않고 제공처로 연결한다. CI 묶음, 원시 XML, 로그, 절대 경로 목록, 캐시, 소스·바이너리와 인증 정보는 전달하지 않는다. 해시 일치나 [고지 확인](../upstream/notices.md)은 재배포 허가가 아니다.

회귀 시험 POM의 `maven.install.skip`·`maven.deploy.skip`은 `true`로 유지한다. [Gradle](../verification/build.gradle)에도 게시 플러그인이나 배포 자격 증명을 추가하지 않는다. [웹 예제 개발본](../verification/web-sample/README.md#개발본-510)의 실행환경 의존성은 센터에서 받은 파일과 로컬에서 만든 파일의 캐시를 분리한다. WAR는 해당 검증 환경의 루프백 Tomcat에서만 실행한다. GitHub Releases·Packages나 공유 Maven 저장소에 올리지 않는다.
