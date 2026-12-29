# 공급자에게 확인할 사항과 필요한 근거

2026-12-29 기준 내부 검토용입니다. **1순위는 원본 반입·재빌드 전에, 2순위는 조치 이력·지원 범위를 안내하기 전에, 3순위는 배포 감시 범위를 넓히기 전에** 확인할 질문입니다. 위험 등급이나 발송 순서가 아닙니다. [센터 문의 초안](center-letter.md)은 이 중 MVC 한 사례만 다룹니다.

## 센터 문의문 사전 점검 · 2026-12-29 KST

**보류(HOLD) · 미승인·미발송.** 검토 대상은 [문의문](center-letter.md) 한 건입니다. SHA-256은 `ee09d71d4aa3c33be8f4f6f82c2a80e80c465c3da114055247e5ca9fc518569b`입니다. [#503 의견](issue-503.md)과 겹치므로 별도 문의를 진행하지 않습니다. 이 표와 아래의 다른 질문은 첨부물이 아닙니다.

### 이미 안내된 것과 남은 두 질문

[실행환경 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503)의 [상태](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503)는 열림·잠금 없음, [댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503/comments)은 0건이었습니다. [현재 README](https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/main/README.md)에 [저장소 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L215)이 있으므로 주소를 다시 묻지 않습니다. [공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)는 두 권고에 관한 계열별 발표입니다. 이 자료와 [관련 FAQ 0942](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000942)에서 아래 한 좌표의 빌드 기록이나 문서 제안에 대한 답은 확인하지 못했습니다. 모든 채널을 조사한 결과는 아닙니다.

1. **출처:** 게시 소스가 실제 컴파일 입력에 해당하나요? 기준 태그와 수정 커밋·패치 목록의 공개 주소가 있나요? 없다면 어디까지 인용할 수 있나요? 파일 위치만 안내받으면 출처는 계속 미확인입니다.
2. **문서 제안:** [버전 표](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L127-L154) 아래에 관리 버전에서 소스 JAR까지 찾는 예시만 제안해도 되나요? 제안이 가능해도 [기여 절차](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#기여하기)에 따라 대상 브랜치와 문서 확인 방법부터 논의합니다.

### 문의문 링크 7개와 대조할 파일

문의문의 GitHub 링크는 위 #503, [루트 POM의 BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514), 위 저장소 설정입니다. 세 주소 모두 HTTP 200이었고 행 번호는 고정 커밋의 원문에서 확인했습니다. `v5.1.0-Beta-2`의 [버전 속성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73)은 추가 근거입니다. 아래 네 파일은 `org.springframework:spring-webmvc:6.2.19-egov.2`의 관리 버전과 배포본을 확인하는 순서입니다.

| 문의문 링크 | 파일 전체 SHA-256 |
| --- | --- |
| [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom) | `693bb56729633747ea306f7e14bdd86596257c3dcfd02f018e37b9787b8a8195` |
| [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom) | `8d332953b7ab32b6e86079474d1d484bb8dfb70d9120fb0a19152350a51ee209` |
| [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar) | `e183b8fb7f70c0f74bd93e85c30401c7237053503c88d681f1301ecc6fd6d068` |
| [바이너리 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.jar) | `9cc5a6646ba8d25bdf2f96c85e21c9c59cc5d7ebe0ac8a52ec912412f98bbc76` |

Python `http.client`의 비로그인 HTTPS GET에서 네 파일은 모두 리디렉션 없이 200이었고 위 해시와 일치했습니다. 기본 `curl`에서는 네 주소 모두 400이었습니다. [저장소 루트](https://maven.egovframe.go.kr/maven/)는 전자에서 200이어도 저장소 이름만 표시했고 [이전 대조](packet.md)에서는 403이었습니다. 루트를 목록이나 파일 존재의 근거로 쓰지 않습니다. BOM의 관리 항목, 모듈 POM의 Spring 원본 SCM 주소(`scm/tag` 없음), 두 JAR의 [DispatcherServlet 경로](source-review.md)는 확인했지만 어느 커밋으로 만들었는지는 알 수 없습니다.

### 재검토할 때의 중단 기준

- [ ] **중복:** [공지](https://egovframe.go.kr/home/ntt/nttList.do?menuNo=74&bbsId=6)·[FAQ](https://www.egovframe.go.kr/home/sub.do?menuNo=68)·[묻고 답하기](https://www.egovframe.go.kr/home/sub.do?menuNo=69), #503 답변과 최신 README를 다시 확인합니다. 해결됐거나 이미 답변을 기다리는 질문을 제외합니다. 남은 질문이 없으면 중단하고, 하나만 남아도 기존 두 질문 문안을 사용하지 않습니다.
- [ ] **경로:** [적용지원 안내](https://www.egovframe.go.kr/home/content/contentRead.do?menuNo=67&contentId=25)의 1차 지원은 FAQ와 묻고 답하기입니다. 세 페이지의 제목과 200 응답을 확인했습니다. FAQ는 조회용이고 대표문의메일은 비공개 보장 경로가 아닙니다. [문의 절차](proposal.md)에 따라 기존 #503과 별도 문의 중 한 곳만 검토합니다.
- [ ] **증빙:** `python3 -m tools.letter_review`로 문의문·보고서 원문과 위 표·[제안서](proposal.md)의 파일별 주소·해시를 오프라인 대조합니다. 별도로 일시·조회 환경·최종 주소·응답 상태와 [네 파일의 재조회 결과](source-review.md)를 기록합니다. 링크 오류·해시 변경·답변 범위 불명확 시 중단합니다.
- [ ] **결정:** `python3 -m tools.document_reviews check contribution/center-letter.md --require-approved`로 해당 판본의 [내부 결정](reviews.md)을 확인합니다. 미승인·철회·대상 변경 또는 [최종 승인](approval.md) 부재 시 중단합니다. 수신처·공개 범위와 최종 문안의 경로·해시를 다시 확인하고 PDF·ZIP·JAR·로그는 첨부하지 않습니다. 두 명령 모두 승인하거나 발송하지 않습니다.

## 1순위 — 어떤 소스로 만들었고 무엇을 다시 배포할 수 있나?

### 계열별 센터 확인표 · 두 계열 모두 보류(HOLD)

[센터 문의문](center-letter.md)은 마지막 행의 **Spring MVC 출처와 README 제안**만 다룹니다. 아래는 발송 문안이 아니라 답변에서 빠진 항목을 찾는 내부 표입니다. 한 번에 배포 파일 하나를 기준으로 이미 공개된 기록의 주소부터 확인합니다.

| [비교 태그](../artifacts/releases.csv) · 배포 좌표 | 센터 기본 JAR 전체 SHA-256 | 이 파일에 대해 확인할 내용 |
| --- | --- | --- |
| `v4.3.2-Final` · `org.egovframe.rte:spring-modules-validation:0.9` | `0a777ae009f79810998f9ea98e1cef662c6e3625fc595874a5e6a532c6acac9e` | 클래스의 출처는 무엇이며 리소스와 합친 명령은 무엇인가요? 아래 ①–③으로 구분합니다. |
| `v4.3.2-Final` · `org.egovframe.rte:org.egovframe.rte.ptl.mvc:4.3.2` | `400383d531467c826bf5a411a273fae92d0180e276f5734056952f8d6610882b` | MVC 컴파일 때 실제로 읽은 validation JAR 또는 클래스 디렉터리의 해시와 준비 명령은 무엇인가요? 같은 빌드에서 만든 모듈인지 별도 입력인지 구분합니다. |
| `v4.3.2-Final` · `org.springframework:spring-webmvc:5.3.39-egov.2` | `f912ee2aefef70621b718f01dd6a4cd57251060139dc3d0f16e52ba6985b1298` | [게시 소스](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/5.3.39-egov.2/spring-webmvc-5.3.39-egov.2-sources.jar)와 실제 입력의 차이와 5.3 기준점부터의 수정 이력은 무엇인가요? `-egov.1`을 기준으로 답하면 그 이전 이력도 연결합니다. |
| `v5.1.0-Beta-2` · `org.egovframe.rte:egovframe-rte-ptl-mvc:5.1.0` | `6b7bd0bbfd2a32aea4eba0a1e229873bbb4ac378b41b2e8fac408eb94449f512` | [이 파일](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0.jar)을 만든 커밋과 명령은 무엇인가요? 같은 버전을 재게시했다면 게시 시점별로 구분합니다. |
| `v5.1.0-Beta-2` · `org.springframework:spring-webmvc:6.2.19-egov.2` | `9cc5a6646ba8d25bdf2f96c85e21c9c59cc5d7ebe0ac8a52ec912412f98bbc76` | 위 네 파일과 실제 입력·6.2 수정 이력을 연결하는 기록이 있나요? [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)과 중복 문의하지 않습니다. |

**공통으로 필요한 공개 기록**

1. **소스와 사용 범위:** 실제 사용한 저장소 URL·태그·전체 커밋 또는 소스 묶음의 SHA-256, 게시 소스 JAR에서 빠지거나 교체된 파일과 생성 입력을 확인합니다. 열람·인용만 가능한 자료와 내려받아 수정·빌드할 수 있는 자료를 구분하고 적용 조건과 고지 위치를 묻습니다. 구독 자료는 적법한 접근·사용 권한을 확인하기 전에는 입력에서 제외합니다. 재배포는 [별도 검토](../artifacts/boundary.md)입니다.
2. **수정 이력:** 기준 커밋부터 배포까지 적용 순서대로 커밋 ID 또는 패치 URL·SHA-256, 대상 모듈과 해당 공지 항목을 연결합니다. 수정이 없다면 그 범위를 명시한 답변이 필요합니다. 패치 목록이 없다는 사실을 무수정으로 해석하지 않습니다.
3. **실행 명령:** 시작 디렉터리, 스크립트 판본과 준비·생성·컴파일·포장 순서의 전체 명령행(모듈 선택, 프로필, 속성 포함), 결과에 영향을 주는 환경값을 확인합니다. 실제 JDK·빌드 도구·플러그인 버전, 부모 POM·BOM·해결된 의존성의 해시와 ZIP 시각·권한 설정을 함께 대조합니다. [내부 대조군](../artifacts/build-environment.md)의 명령을 센터 명령으로 채우지 않습니다.

**답변 대조:** 게시일·좌표별로 POM, `-sources.jar`, 기본 JAR의 전체 SHA-256을 각각 대조합니다. 실행환경과 validation은 [원장의 `runtime_comparisons`](../artifacts/build-inputs.json)에서 정확한 파일 URL로, Spring은 [POM](../artifacts/poms.csv)·[소스](../upstream/sources.csv)·[기본 JAR](../artifacts/checksums.csv)에서 같은 `group,artifact,version`의 `found` 행으로 찾습니다. 예를 들어 4.3.2의 Spring MVC 소스는 `65117a20cf6273adfd37909fb029039ed95d567eb9b9545fe33b10140946535d`입니다. 하나라도 다르면 기존 값을 보존하고 다른 게시본인지 확인할 때까지 세 파일을 묶지 않습니다. 해시가 빠지면 해당 파일과의 연결은 미확인입니다.

- **4.3.2:** validation 조립을 확인한 뒤 실제 MVC 입력과 연결해 [원본에서 누락된 MVC](candidate.md)를 다시 만듭니다. 클래스를 임의로 보충한 성공은 원본 재현이 아닙니다.
- **Beta-2:** `5.1.0` 파일을 게시 시점의 전체 커밋에 연결한 뒤 해당 명령으로 다시 만듭니다. 첫 Beta나 같은 트리의 다른 커밋으로 대신하지 않습니다.
- **각 계열 공통:** 세 파일과 입력·수정·명령이 연결돼도 공급자 설명과 독립 재현은 구분합니다. 다시 만든 기본 JAR의 전체 해시까지 같아야 그 파일만 재현으로 기록합니다. Spring 수정 근거는 계열·모듈별로 따로 확인하며, 예시 한 건으로 [전체 후보 판정](candidate-board.md)을 바꾸지 않습니다.

### 별도 고지 확인

| 대상과 관측 근거 | 남은 질문 | 답변과 대조할 자료 |
| --- | --- | --- |
| [Spring Data MongoDB 3.4.18-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-mongodb/3.4.18-egov.1/spring-data-mongodb-3.4.18-egov.1.pom) · [SFTP 5.5.20-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-sftp/5.5.20-egov.1/spring-integration-sftp-5.5.20-egov.1.jar)과 [egov.2](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-sftp/5.5.20-egov.2/spring-integration-sftp-5.5.20-egov.2.jar) | [고지 본문 조사](../upstream/notices.md)에서 MongoDB 양쪽 JAR에 고지 파일을 찾지 못했습니다. 센터 수정분의 조건과 고지 위치는 어디인가요? SFTP의 `JSCH_LICENSE.txt`는 실제 포함한 어느 파일에 적용되나요? | 버전별 포함 파일·권리자와 라이선스 원문, 수정 표시, 소스 보존·제공 조건, 바이너리 동봉 문구와 NOTICE 위치를 [귀속 점검표](../upstream/attribution.md)에 대조합니다. 부모 선언이나 파일명으로 빈칸을 채우지 않습니다. |

### 검증 모듈 0.9 — 어떤 입력을 어떤 순서로 합쳤나?

확인 대상은 [센터 POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.pom)과 함께 게시된 **기본 JAR 475,072바이트, SHA-256 `0a777ae009f79810998f9ea98e1cef662c6e3625fc595874a5e6a532c6acac9e`**입니다. [4.3.2의 MVC 의존성](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L38-L41)을 따라 같은 빌드에서 만든 0.9에는 리소스 10개만 있어 `RteFieldChecks`의 상위 클래스가 없습니다. 센터 JAR을 의존성으로 쓰는 방법이 아니라 **그 JAR을 만드는 절차**가 질문입니다.

- [공개 포크의 `release-0_9`](../artifacts/validation-sources.md)와 센터 소스 JAR의 Java 314개는 줄바꿈을 맞추면 같습니다. [PavLab 보관본](../artifacts/fieldchecks.md)과 센터 기본 JAR은 클래스 418개가 바이트까지 같습니다. 서로 다른 두 비교로 어느 쪽이 실제 입력인지 고를 수 없습니다.
- [재컴파일 실험](../verification/runtime/recovery/README.md)에서 제공된 파서 소스를 쓰고 Git 리소스에 클래스를 보충하면 패키징이 원본 30/31에서 31/31로 바뀝니다. 클래스 경로·major는 418/418, 바이트는 **209/418**만 일치하고 `FieldChecks.class`도 다릅니다. 센터 클래스를 그대로 보충한 418/418은 재컴파일 결과가 아닙니다.

| 먼저 확인할 질문 | 요청할 공개 자료와 대조 방법 |
| --- | --- |
| ① 기존 클래스를 사용했나요? | 사용했다면 원본 저장소 URL·좌표·파일명·SHA-256과 추출 대상, 제외·교체한 경로 목록을 요청합니다. [클래스별 대조](../artifacts/fieldchecks.md)로 추가·삭제·변경을 구분합니다. 일부만 컴파일했다면 그 경로에만 ②를 적용합니다. |
| ② 직접 컴파일한 부분은 어떤 입력인가요? | 원본 전체 커밋 또는 소스 묶음의 해시, 게시 소스 JAR과의 차이, 적용 순서가 있는 수정 목록, 컴파일러·JDK·부트 클래스 경로·의존성 버전과 해시, 소스 묶음별 옵션과 명령을 요청합니다. `ValidWhenParser.g`와 `valang.jj` 각각에 대해 생성했다면 ANTLR·JavaCC 버전과 명령, 생성하지 않았다면 사용한 생성 Java의 위치와 해시를 확인합니다. 클래스 major 47·49와 포장 JDK 표기를 구분합니다. |
| ③ 어느 리소스를 마지막에 넣었나요? | 위 두 경로 모두 작업 시작 디렉터리, 복사·덮어쓰기 순서와 조립 스크립트 판본, 실제 실행 명령, 매니페스트·내장 POM·ZIP 시각과 권한 설정, 게시일과 결과 해시를 요청합니다. [리소스 10개](../artifacts/validation-inputs.md) 전부를 대조합니다. 특히 `META-INF/valang.tld`의 `codebase` 본문 선언은 소스 JAR의 `None`이 아니라 Git·기본 JAR의 `empty`입니다. |

**답변 판독:** 담당자가 해당 해시의 입력과 절차를 연결하면 그 범위만 공급자 설명으로 기록합니다. 원본 URL만 받았거나 조립 단계가 빠지면 남은 항목은 미확인입니다. 별도 작업 공간에서 같은 입력으로 다시 만든 뒤 클래스·리소스의 경로와 비압축 바이트, 포장 정보, 최종 SHA-256을 차례로 대조합니다. 내용만 같으면 내용 일치, 전체 해시까지 같을 때만 해당 파일 재현으로 기록합니다. [문의 경로](packet.md)에서 공개 자료가 없다는 답변을 받으면 공개 가능한 대체 근거와 인용 범위만 확인합니다. 비공개 원본·내부 로그·인증 정보는 요청하지 않습니다.

### 실행환경 MVC의 커밋을 별도로 묻는 이유

- 첫 Beta와 Beta-2의 Maven 버전은 모두 `5.1.0`입니다. 관측한 [루트·MVC POM](../artifacts/build-environment.md)은 첫 Beta와 다르고 Beta-2와 같습니다. [웹 설정 부모 POM](https://maven.egovframe.go.kr/maven/org/egovframe/web/egovframe-web-config-parent/5.1.0/egovframe-web-config-parent-5.1.0.pom)도 [main의 해당 파일](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/Parent/org.egovframe.web.config.parent/pom.xml)과 일치했습니다. 그러나 [Beta-2 `617153f5`와 main `89b47b26`](../upstream/runtime.md)은 커밋이 달라도 파일 트리가 같습니다. 버전이나 POM만으로 배포 커밋을 고르거나 정식 출시로 볼 수 없습니다.
- Beta-2의 [MVC 소스 37개](../artifacts/source-comparison.md)는 센터 소스 JAR과 일치합니다. [Temurin 17·Maven 3.9.12 대조군](../artifacts/jar-comparison.md)에서는 MVC를 포함한 31개 모듈 모두 비압축 파일이 일치해도 ZIP 시각·외부 속성이 달라 JAR 전체 해시가 일치한 것은 0개였습니다. 이 조합이 센터의 실제 빌드 환경이라는 뜻은 아닙니다.

답변의 각 게시 시점에 대해 [센터 POM·소스·기본 JAR](../artifacts/build-inputs.json) 세 파일의 SHA-256과 전체 커밋을 한 줄로 연결합니다. 현재 파일과 일치하는 건만 그 시점의 출처 설명으로 사용합니다. `5.1.0`이라는 답변이나 트리 일치만으로 커밋을 정하지 않고, 현재 파일 확인을 과거 재게시 여부에 대한 답변으로 쓰지 않습니다.

### [#503 사례](source-review.md) 답변을 판독하는 기준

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
