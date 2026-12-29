# 공급자에게 확인할 사항과 필요한 근거

2026-12-29 기준 내부 검토용입니다. **1순위는 원본 반입·재빌드 전에, 2순위는 조치 이력·지원 범위를 안내하기 전에, 3순위는 배포 감시 범위를 넓히기 전에** 확인할 질문입니다. 위험 등급이나 발송 순서가 아닙니다. [센터 문의 초안](center-letter.md)은 이 중 MVC 한 사례만 다룹니다.

## 1순위 — 어떤 소스로 만들었고 무엇을 다시 배포할 수 있나?

[센터 문의문](center-letter.md)의 MVC는 **센터가 배포한 Spring 모듈 `org.springframework:spring-webmvc:6.2.19-egov.2`**입니다. 실행환경의 `org.egovframe.rte:egovframe-rte-ptl-mvc:5.1.0`과 4.3.2의 검증 모듈은 별도 조사 대상입니다. 아래 질문을 한꺼번에 보내지 않습니다.

| 대상과 관측 근거 | 남은 질문 | 답변과 대조할 자료 |
| --- | --- | --- |
| 4.3.2 `org.egovframe.rte:spring-modules-validation:0.9` | [센터 소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar)에 `FieldChecks.java`가 있고 [기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar)에 `FieldChecks.class`가 있지만 [태그의 모듈](../artifacts/validation-inputs.md)에는 Java 소스가 없습니다. 클래스는 별도 컴파일했나요, 기존 배포물에서 가져왔나요? | [기존 0.9와 클래스 418개가 일치](../artifacts/fieldchecks.md)해도 입력을 확정할 수 없습니다. 기존 배포물이라면 원본 좌표·해시, 컴파일했다면 소스 리비전·의존성·파서 생성 절차가 필요합니다. 어느 쪽이든 Git과 소스 JAR에서 다른 TLD 등 리소스의 선택 순서와 최종 조립 명령을 대조합니다. |
| 5.1.0-Beta-2 [spring-webmvc 6.2.19-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar) · 별도 대조 대상 4.3.2 [spring-webmvc 5.3.39-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/5.3.39-egov.2/spring-webmvc-5.3.39-egov.2-sources.jar) | [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)의 6.2 계열 사례에서 게시한 소스 JAR과 실제 빌드 입력의 관계를 어느 공개 기록에서 확인할 수 있나요? | 배포 좌표별 기준 Spring 커밋, 센터 수정 커밋 또는 순서가 있는 패치 목록과 결과 JAR의 SHA-256을 연결합니다. 재빌드에는 별도로 생성 소스·빌드 스크립트와 [빌드 환경](../artifacts/build-environment.md)이 필요합니다. |
| 실행환경 [MVC 5.1.0 기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0.jar) | [원장](../artifacts/build-inputs.json)의 63,743바이트, SHA-256 `6b7bd0bbfd2a32aea4eba0a1e229873bbb4ac378b41b2e8fac408eb94449f512`인 파일은 어느 커밋에서 어떤 명령으로 만들었나요? 같은 버전을 다시 게시했다면 시점별로 어떤 파일인가요? | 게시일별 태그·전체 커밋, 실제 부모 POM·프로필, JDK·Maven·플러그인 버전, ZIP 시각·권한 설정과 결과 해시를 연결한 빌드 기록이 필요합니다. |
| [Spring Data MongoDB 3.4.18-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-mongodb/3.4.18-egov.1/spring-data-mongodb-3.4.18-egov.1.pom) · [SFTP 5.5.20-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-sftp/5.5.20-egov.1/spring-integration-sftp-5.5.20-egov.1.jar)과 [egov.2](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-sftp/5.5.20-egov.2/spring-integration-sftp-5.5.20-egov.2.jar) | [고지 본문 조사](../upstream/notices.md)에서 MongoDB 양쪽 JAR에 고지 파일을 찾지 못했습니다. 센터 수정분의 조건과 고지 위치는 어디인가요? SFTP의 `JSCH_LICENSE.txt`는 실제 포함한 어느 파일에 적용되나요? | 버전별 포함 파일·권리자와 라이선스 원문, 수정 표시, 소스 보존·제공 조건, 바이너리 동봉 문구와 NOTICE 위치를 [귀속 점검표](../upstream/attribution.md)에 대조합니다. 부모 선언이나 파일명으로 빈칸을 채우지 않습니다. |

**실행환경 MVC의 커밋을 별도로 묻는 이유**

- 첫 Beta와 Beta-2의 Maven 버전은 모두 `5.1.0`입니다. 관측한 [루트·MVC POM](../artifacts/build-environment.md)은 첫 Beta와 다르고 Beta-2와 같습니다. [웹 설정 부모 POM](https://maven.egovframe.go.kr/maven/org/egovframe/web/egovframe-web-config-parent/5.1.0/egovframe-web-config-parent-5.1.0.pom)도 [main의 해당 파일](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/Parent/org.egovframe.web.config.parent/pom.xml)과 일치했습니다. 그러나 [Beta-2 `617153f5`와 main `89b47b26`](../upstream/runtime.md)은 커밋이 달라도 파일 트리가 같습니다. 버전이나 POM만으로 배포 커밋을 고르거나 정식 출시로 볼 수 없습니다.
- Beta-2의 [MVC 소스 37개](../artifacts/source-comparison.md)는 센터 소스 JAR과 일치합니다. [Temurin 17·Maven 3.9.12 대조군](../artifacts/jar-comparison.md)에서는 MVC를 포함한 31개 모듈 모두 비압축 파일이 일치해도 ZIP 시각·외부 속성이 달라 JAR 전체 해시가 일치한 것은 0개였습니다. 이 조합이 센터의 실제 빌드 환경이라는 뜻은 아닙니다.

**[#503 사례](source-review.md) 답변을 판독하는 기준**

- Maven 경로나 `DispatcherServlet.java` 일치만 확인되면 **소스 조회**에만 사용합니다. [Spring 원본 태그](../upstream/framework.md)는 비교 기준이지 센터가 사용한 기준 태그라는 증거가 아닙니다. `6.2.19-egov.2`의 [소스 JAR](../upstream/sources.csv)과 [배포 JAR](../artifacts/checksums.csv)은 [각각의 SHA-256](proposal.md)으로 식별합니다. 공개 이력이 없다면 답변에서 허용한 인용 범위만 기록하고 생성 파일·추가 입력과 재배포 권한은 별도로 확인합니다.
- **README 제안**은 위 출처 질문과 따로 처리합니다. 조회 예시를 제안해도 된다는 답변은 빌드 근거도 PR 제출 승인도 아닙니다. [대상 브랜치와 문서 확인 방법](readme-change.md)은 #503에서 먼저 협의합니다.
- 계열별 조치 목록은 **센터 발표**로 기록합니다. 본문의 `CVE-2026-47884`와 `CVE-2026-47890` 각각에 대해 수정 커밋 또는 패치 → 대상 모듈 → 배포 버전이 연결돼야 해당 모듈의 변경 내역으로 인용합니다. 두 수정이 모두 `spring-webmvc`에 있다는 전제로 묻지 않습니다.
- #503·센터 공지·FAQ에서 답한 항목은 문의 대상에서 뺍니다. **같은 질문을 #503과 센터에 중복 발송하지 않습니다.** 답변 대기 중인 항목은 [별도 문의](center-letter.md)로 옮기지 않습니다.

MVC 답변을 다른 모듈에 일괄 적용하지 않습니다. 다음 대조 대상은 [관리 좌표](../artifacts/coordinates.csv)의 `spring-security-web`(5.8.16 / 6.5.11), `spring-integration-core`(5.5.20 / 6.5.10) 각 `-egov.2`입니다. 같은 빌드 기록을 쓰려면 대상 모듈과 결과 해시가 각각 명시돼야 합니다. [출처 단서](../upstream/origins.md)의 리비전 일치나 [세 파일 대조](../upstream/pairing.md)는 이 기록을 대신하지 않습니다.

## 2순위 — 어느 계열에 무엇을 안내할 수 있나?

- **Micrometer `CVE-2026-40984`** — [공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944) 양쪽에 있는 4.3.2와 달리, 5.1.0-Beta-2는 FAQ에만 있습니다. 이 행의 적용 계열·차수와 실제 대상 모듈은 무엇인가요? 계열과 CVE를 명시한 센터 정정 공지로 [74행과 75행의 차이](../history/reconciliation.md)를 다시 대조합니다. [micrometer-core 1.15.12-egov.2](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-core/1.15.12-egov.2/micrometer-core-1.15.12-egov.2.pom)의 관리 사실과 수정 반영은 별개입니다. 후자는 해당 수정과 배포 파일을 연결한 근거가 필요합니다. 정정 전에는 공지 기준을 유지하며 미조치로도 세지 않습니다.
- **Boot 3.5.16** — [#505](https://github.com/eGovFramework/egovframe-runtime/issues/505)의 [CVE-2026-59411](https://spring.io/security/cve-2026-59411/)과 [CVE-2026-59414](https://spring.io/security/cve-2026-59414/) 각각에 대해 센터 스타터의 적용 조건·대응 지침·반영 버전은 무엇인가요? [스타터 부모 대조](boot-review.md)와 별도로 권고별 센터 안내와 배포 좌표가 필요합니다. 4.x 전환은 실행환경·스타터·Boot·외부 WAS 지원 조합이 명시된 호환표로 확인합니다. 한 권고의 임시 대응이나 계획 일정을 다른 권고의 조치 근거로 쓰지 않습니다.

## 3순위 — 새 배포와 같은 좌표의 교체를 어떻게 구분하나?

[변경 감시 기록](../artifacts/changes.md)에서 [Framework](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/maven-metadata.xml)·[Security](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/maven-metadata.xml)·[Integration](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/maven-metadata.xml)·[Batch](https://maven.egovframe.go.kr/maven/org/springframework/batch/spring-batch-bom/maven-metadata.xml) BOM과 [spring-core](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/maven-metadata.xml)의 버전 목록은 404였지만 고정 POM 7개와 JAR 2개는 일치했습니다. **공식 버전 목록의 대체 주소와 동일 버전 재게시 정책은 무엇인가요?** 좌표·게시일이 있는 공식 목록과 파일별 공급자 체크섬 또는 서명, 교체 시 이전·이후 해시와 사유가 명시된 공지를 대조합니다. 목록 404는 개별 파일 부재나 신규 버전 없음의 근거가 아닙니다.

## 답변이 없거나 일부만 확인될 때

공개 답변의 날짜·영구 링크와 정확한 계열·좌표를 해당 [원본 근거](../artifacts/provenance.md) 또는 [권고별 검토](../reviews/README.md)에 연결합니다. 파일별 404·410과 조회 오류·캐시 누락은 [조회 기준](../artifacts/README.md)에 따라 구분하고 해시가 다르면 [기존 값](../artifacts/integrity.md)을 보존합니다. 원본이나 권리가 불명확하면 [반입과 재배포](../artifacts/boundary.md)를 보류합니다. 답변이 다루지 않은 범위는 미확인으로 남기며 이 문서에서 별도 판정이나 승인을 기록하지 않습니다.
