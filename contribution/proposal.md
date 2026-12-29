# [발전 방안 제안(Improvement Plan)]: README에 eGov 자체 빌드의 POM과 소스 JAR 확인 경로 안내

> **검토용 초안 · 미게시** — [발전 방안 제안 양식](https://github.com/eGovFramework/egovframe-runtime/blob/main/.github/ISSUE_TEMPLATE/improvement_plan.yml)에 맞춘 문안입니다. 제출자는 최신 공지와 기존 논의를 다시 확인하고 공개할 내용을 승인한 뒤, [기여 절차](https://github.com/eGovFramework/egovframe-runtime#기여하기)에 따라 먼저 #503에서 범위를 논의합니다. 같은 요청을 새 이슈로 중복 등록하지 않습니다.

### 아이디어명 Idea Name

eGov 자체 빌드의 버전표에서 배포 파일까지 따라가는 예시 추가

### 아이디어 요약 Idea Summary

README의 ‘주요 라이브러리 버전’ 아래에 `v5.1.0-Beta-2`의 `spring-webmvc` 예시 한 건을 추가하면 어떨까요? 루트 POM에서 BOM을 거쳐 센터 Maven 저장소의 모듈 POM과 소스 JAR을 찾는 방법을 안내하고, 조치 내역은 배포 공지와 FAQ에서 따로 확인하도록 제안합니다.

### 제안배경 Suggestion Background

[#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)에서 요청한 저장소 주소와 소스 위치 중 **이미 배포된 파일을 찾는 방법**은 지금도 안내할 수 있습니다. 다만 소스 JAR을 받는 것과 센터가 반영한 변경 커밋을 확인하는 것은 다릅니다. [#505](https://github.com/eGovFramework/egovframe-runtime/issues/505)의 Spring Boot 지원 문의도 별개입니다. [해당 태그의 속성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73-L93)은 Spring Framework `6.2.19-egov.2`와 Spring Boot `3.5.16`을 구분합니다.

**사전 대조 결과(Phase 2, 2026-12-29, 비공식)** — 아래 네 태그의 루트 POM과 가져온 BOM에서 `-egov.1`·`-egov.2` 관리 좌표를 `groupId:artifactId:version`(GAV) 기준으로 중복 제거했습니다. [센터 Maven 저장소](https://maven.egovframe.go.kr/maven/)에서 334개 GAV의 POM을 확인했고, POM 전용 BOM 12개를 제외한 322개 모두에서 바이너리 JAR과 소스 파일이 든 `-sources.jar`를 확인했습니다. 실제 설치 목록이나 동일 소스로 재빌드한 결과는 아닙니다.

**조치 이력 확인 요청** — [2026-11-17 배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)의 추가 조치만 실행환경·CVE별로 세면 각각 74건과 75건입니다. Micrometer `CVE-2026-40984`는 4.3.2에서 양쪽에, 5.1.0-Beta-2에서는 FAQ에만 있습니다. 5.1.0-Beta-2의 공지에는 백포팅 31건과 Jackson 버전 변경 1건, FAQ에는 각각 32건과 1건이 있습니다. 이 계열의 공식 이력을 인용할 때 어느 목록을 기준으로 삼아야 할까요? 이번 문안은 두 원문을 연결할 뿐 조치 여부를 판정하지 않습니다.

### 기대효과 Expectations

사용자는 버전표의 숫자만으로 소스나 조치 내용을 추정하지 않고, 같은 GAV의 파일과 실행환경별 공지를 직접 대조할 수 있습니다. 새 배포나 의존성 변경 없이 README 한 곳에 적용할 수 있습니다.

### 자유기술 Free Writing

다음 사항은 파일 조회만으로 확인되지 않았습니다. 공개된 기준이나 자료가 있다면 위치를 안내해 주실 수 있을까요?

1. **GAV와 소스** — `org.springframework:spring-webmvc:6.2.19-egov.2`의 기준 태그, 센터 수정 커밋 또는 패치 목록, 해당 `sources` 분류자와 배포 바이너리의 대응 관계를 어디에서 확인할 수 있나요?
2. **라이선스** — 이 GAV의 수정 소스나 바이너리를 재배포할 때 적용할 라이선스 원문과 저작권·제3자 `NOTICE`, 변경 표시 요건은 어느 파일을 기준으로 확인하나요?
3. **재현성** — 같은 바이너리를 만드는 데 필요한 JDK·빌드 도구 버전, 고정 의존성, 빌드 명령과 옵션을 공개할 수 있나요? 비교 기준은 서명된 SHA-256인지, 타임스탬프 등 차이를 허용하는 별도 절차인지도 궁금합니다.

### 참고문헌 Reference

- 실행환경 루트 POM: [v4.3.1-Final](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/pom.xml) · [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml) · [v5.1.0-Beta](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml) · [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514)
- 예시 배포 파일: [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom) · [spring-webmvc POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom) · [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar)
