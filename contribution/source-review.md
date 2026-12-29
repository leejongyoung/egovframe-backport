# 실행환경 #503 소스 위치 대조

2026-12-29 KST · 내부 검토용. [실행환경 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503)은 [조회 당시](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503) 열림, [댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503/comments) 0건입니다. **소스 JAR은 찾을 수 있지만 어느 소스로 배포 JAR을 만들었는지는 확인되지 않았습니다.** 아래 센터 공지는 이슈 답변과 구분합니다.

| 요청 | 확인한 범위 |
| --- | --- |
| 자체 빌드별 변경 내역 | [센터 공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)의 [목록 대조](../history/reconciliation.md)에 따르면 본문의 `CVE-2026-47884`·`CVE-2026-47890`은 모두 `5.1.0-Beta-2`의 Spring Framework `egov.2` 조치 목록에 있습니다. 이 계열별 발표만으로는 각 수정 커밋과 개별 모듈 JAR의 대응을 알 수 없습니다. |
| 포크나 패치 위치 | 소스 JAR에서 파일을 열어 볼 수 있지만, 자체 빌드의 포크·패치 위치나 빌드에 사용한 커밋을 알려 주지는 않습니다. |
| README에 Maven 주소 기재 | [main의 버전 표](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L135-L137)와 [저장소 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L213)에 버전과 주소가 이미 있습니다. 주소를 반복하지 않고 관리 버전에서 소스 JAR까지 찾아가는 예시를 제안합니다. |

## 한 파일로 구분하기: `DispatcherServlet.java`

본문의 `5.1.0`은 실행환경 [루트 POM 버전](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/pom.xml#L7)입니다. 이 POM의 [Spring 버전](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/pom.xml#L73)도 아래 [의견 초안](issue-503.md)의 기준인 [실행환경 v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/tree/v5.1.0-Beta-2)와 같습니다. 실행환경 태그는 Spring 자체 빌드의 소스 태그가 아닙니다.

1. 루트 POM의 [버전 속성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73)과 [BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514)를 따라가면 [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)이 `org.springframework:spring-webmvc:6.2.19-egov.2`를 관리합니다. [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom)의 좌표도 같습니다. SCM 주소는 [Spring 원본 저장소](https://github.com/spring-projects/spring-framework)를 가리킵니다.
2. [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar)에는 `org/springframework/web/servlet/DispatcherServlet.java`가, [바이너리 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.jar)에는 같은 경로의 `DispatcherServlet.class`가 있습니다. 바이너리의 `Implementation-Version`은 `6.2.19-egov.2`이지만 두 JAR의 매니페스트에는 소스 커밋이 없습니다. 파일명과 버전 일치만으로 이 소스에서 해당 바이너리를 빌드했다고 판단하지 않습니다.

3. 비교점으로 Spring의 [v6.2.19 태그](https://api.github.com/repos/spring-projects/spring-framework/git/ref/tags/v6.2.19)가 가리키는 [고정 커밋의 원문](https://raw.githubusercontent.com/spring-projects/spring-framework/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522/spring-webmvc/src/main/java/org/springframework/web/servlet/DispatcherServlet.java)을 골랐습니다. 아래처럼 `.java` 하나만 꺼내 비교하면 두 파일은 줄바꿈 변환 없이 **63,346바이트가 모두 같고** SHA-256은 `9693a9bfa5d4bf8725336553654a227525bcd044ef9ae641dd2fb30c5b43b6b9`입니다. 이는 JAR 전체의 해시가 아닙니다.

```bash
set -eo pipefail
unzip -p spring-webmvc-6.2.19-egov.2-sources.jar \
  org/springframework/web/servlet/DispatcherServlet.java | shasum -a 256
curl -fsSL https://raw.githubusercontent.com/spring-projects/spring-framework/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522/spring-webmvc/src/main/java/org/springframework/web/servlet/DispatcherServlet.java | shasum -a 256
```

한 파일이 같아도 `v6.2.19`에서 빌드했다거나 다른 파일에 변경이 없다는 뜻은 아닙니다. 모듈 POM에는 `scm/tag`가 없고 [리비전 대조](../upstream/origins.csv)도 `insufficient-evidence`입니다. 이 비교로 두 CVE의 반영·미반영을 판정하지 않습니다.

**조회 한계:** 센터 Maven 네 파일은 앞선 HTTPS GET 200 기록이 있으나 이번 재조회에서는 모두 HTTP 400이었습니다. [POM 기록](../artifacts/poms.csv)·[소스 기록](../upstream/sources.csv)·[바이너리 기록](../artifacts/checksums.csv)과 SHA-256이 각각 일치하는 보관본을 사용했습니다. 센터 공지·FAQ도 재조회에서 HTTP 400이어서 위 [공지 목록](../history/official.csv)과 [FAQ 목록](../history/faq.csv)을 근거로 삼았습니다. 이번 응답으로 파일 부재나 최신 게시본과의 일치를 판단하지 않습니다.

## 남은 질문과 중복 방지

- **필요한 답:** `org.springframework:spring-webmvc:6.2.19-egov.2`의 배포 JAR을 만든 기준 Spring 커밋과 센터 수정본(포크 커밋 또는 순서가 있는 패치), 함께 게시된 소스 JAR과의 관계를 확인할 공개 기록은 어디인가요? 두 공지 항목별로 어느 수정이 어느 모듈에 들어갔는지도 구분해야 합니다. [공급자 답변 대조 기준](supplier.md)에 따라 확인된 범위만 기록합니다.
- **한 질문은 한 경로로만:** 게시 전에 #503 댓글·README·센터 공지와 FAQ를 다시 읽고 이미 답이 있는 질문은 제외합니다. 소스 조회 예시가 필요하면 기존 #503에서만 논의하고 새 이슈를 열지 않습니다. [센터 문의](proposal.md)는 별도 확인이 필요한 미해결 항목에 한하며, #503에서 답을 기다리는 질문을 다시 보내지 않습니다. README 예시만으로 #503을 닫지 않습니다.
