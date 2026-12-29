# 실행환경 5.1 자체 빌드의 소스 조회 안내와 배포 근거 확인

**내부 기술 검토용 · 2026-12-29 · 미승인·미전달.** [센터 문의문](center-letter.md)은 제목부터 맺음말까지 별도 검토할 외부 문안입니다. 이 문서와 내부 기록은 보내지 않습니다. [검토용 ZIP](package.md)의 한·영 요약문이나 별도 PDF를 대신 승인하는 문안도 아닙니다.

## 아이디어명 Idea Name

실행환경 README의 ‘주요 라이브러리 버전’에서 `spring-webmvc` 소스 JAR까지 따라가는 예시 한 건 추가

## 아이디어 요약 Idea Summary

`v5.1.0-Beta-2`의 루트 POM과 Spring Framework BOM에서 관리 버전을 찾고, 센터 Maven 저장소에서 같은 좌표의 모듈 POM과 소스 JAR을 확인하는 방법을 안내합니다. 빌드에 쓰인 소스와 수정 이력은 별도 근거가 있을 때만 인용합니다.

## 제안배경 Suggestion Background

[실행환경 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503)은 자체 빌드별 변경 내역, 수정 소스 위치, Maven 저장소 주소를 요청합니다. [README에는 저장소 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L215)이 있어 세 번째 요청은 실제 파일을 찾는 예시로 보완할 수 있습니다. 첫 두 요청은 파일 조회만으로 해결되지 않습니다. 이슈 본문의 5.1.0 표기와 구분해, 예시는 아래 고정 태그에 한정합니다.

## 기대효과 Expectations

사용자가 관리 버전과 직접 내려받을 파일을 대조하고, 배포 이력을 확인하려면 어떤 근거가 더 필요한지 구분할 수 있습니다. [README 변경안](runtime-readme.patch)은 루트 README 한 곳만 다룹니다. 코드·의존성 변경, 조치 판정, [Boot 지원 문의 #505](https://github.com/eGovFramework/egovframe-runtime/issues/505)는 포함하지 않습니다. PR로 #503 전체를 닫지 않습니다.

## 자유기술 Free Writing — 한 좌표의 확인 절차와 한계

1. **버전 선택** — `v5.1.0-Beta-2`의 [루트 POM 속성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73) `spring.framework.version`은 `6.2.19-egov.2`입니다. [BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514)에서 이 속성을 참조합니다. [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)의 `spring-webmvc` 항목에서 같은 버전을 확인합니다. 개별 앱의 실제 설치 버전은 별도로 확인해야 합니다.
2. **파일 식별** — 그룹·모듈·버전(GAV)은 `org.springframework:spring-webmvc:6.2.19-egov.2`입니다. 기본 JAR에는 분류자가 없고 소스 JAR에는 `sources`가 붙습니다. 아래 SHA-256은 대조한 파일의 식별값이지 센터의 서명이나 빌드 증명이 아닙니다.

| 센터 배포 파일 | SHA-256 | 확인한 내용 |
| --- | --- | --- |
| [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom) | `8d332953b7ab32b6e86079474d1d484bb8dfb70d9120fb0a19152350a51ee209` | SCM URL은 [Spring Framework 원본](https://github.com/spring-projects/spring-framework)이며 `scm/tag`는 없습니다. |
| [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar) | `e183b8fb7f70c0f74bd93e85c30401c7237053503c88d681f1301ecc6fd6d068` | `org/springframework/web/servlet/DispatcherServlet.java`가 있습니다. 매니페스트에는 `Manifest-Version: 1.0`만 있습니다. |
| [바이너리 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.jar) | `9cc5a6646ba8d25bdf2f96c85e21c9c59cc5d7ebe0ac8a52ec912412f98bbc76` | 같은 패키지에 `DispatcherServlet.class`가 있고 매니페스트의 `Implementation-Version`은 `6.2.19-egov.2`입니다. |

3. **근거 구분** — 파일명과 패키지 대응만으로 이 소스를 컴파일해 해당 바이너리를 만들었다고 볼 수 없습니다. [원본 대조 기록](../upstream/origins.csv)에서도 이 좌표는 `insufficient-evidence`입니다. 센터에는 이 한 쌍의 대응 여부와 기준 태그·수정 커밋 또는 패치 목록의 공개 위치를 묻습니다. 답변이 없으면 미확인으로 남기며, 비공개나 미조치로 해석하지 않습니다.
4. **추가 검토 경계** — 재빌드가 필요하면 소스 리비전 외에 JDK·빌드 도구, 의존성, 명령과 비교 기준을 [재현성 기록](../artifacts/reproducibility.md)과 대조합니다. 모듈 POM의 [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) 표기만으로 수정본 재배포를 결정하지 않습니다. 제4조의 원문 제공·변경 표시·저작권 및 적용되는 NOTICE 조건은 [고지 조사](../upstream/notices.md)와 별도로 검토합니다. 이번 문의는 파일 재배포나 빌드 환경 제공을 요청하지 않습니다.

## 참고문헌 Reference — 문의 경로와 처리 기준

- [실행환경 README의 문의 안내](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#문의)는 해당 저장소 Issues와 공식 사이트를 안내합니다. [기여 절차](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#기여하기)에 따라 README 제안은 기존 #503에서 먼저 논의합니다. [발전 방안 제안 양식](https://github.com/eGovFramework/egovframe-runtime/blob/main/.github/ISSUE_TEMPLATE/improvement_plan.yml)은 구성만 참고하며 새 이슈를 중복 등록하지 않습니다.
- 센터의 [적용지원 서비스 안내](https://www.egovframe.go.kr/home/content/contentRead.do?menuNo=67&contentId=25)는 [자주 묻는 질문](https://www.egovframe.go.kr/home/sub.do?menuNo=68)과 [묻고 답하기](https://www.egovframe.go.kr/home/sub.do?menuNo=69)를 1차 기술지원 경로로 안내합니다. 대표문의메일은 같은 안내 하단의 `egovframesupport@gmail.com`입니다. 이는 전용 보안 제보처나 비공개 보장 채널이라는 뜻이 아닙니다. 공공정보화사업 담당 공무원의 요청을 통한 2차 지원은 이 문의에 해당하지 않습니다.
- **경로는 하나만 선택합니다.** 최신 FAQ와 #503 답변을 먼저 읽고 해결됐으면 중단합니다. 공개 논의에는 [#503 의견](issue-503.md)을 사용하고, 별도 센터 문의가 필요한 경우에만 미해결 질문을 추려 [문의문](center-letter.md)을 검토합니다. 같은 문안을 게시판·메일·이슈에 동시 전달하지 않습니다. [최종 승인](approval.md) 전에는 발송·게시하지 않으며 내부 자료나 JAR을 첨부하지 않습니다.
- **다른 문의와 분리합니다.** `5.1.0-Beta-2`의 Micrometer `CVE-2026-40984`가 [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)에는 있고 [배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)의 해당 계열 목록에는 없는 차이는 [이력 대조](../history/reconciliation.md)에서 다룹니다. 어느 목록을 인용할지는 소스 대응 문의나 README 변경의 전제 조건이 아닙니다.
