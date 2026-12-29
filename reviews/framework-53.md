# 실행환경 4.3.2의 Spring Framework 5.3 유지보수 범위

2026-12-29 확인. [공개 권고 원장](../advisories/egov.3.csv)의 Spring Framework 19건 중 `decision_43`이 `기존 BOM 백포팅 후보`인 **16건 모두 같은 5.3 계열의 OSS 수정판은 없다.** Spring이 명시한 5.3 수정판은 구독 전용이고, 공개 수정판은 7.x다. 나머지 3건은 [제품별 대조](framework.md)에서 4.3.2의 기준 버전이 권고 범위 밖이다.

기준은 [v4.3.2-Final의 관리 버전](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L81)과 [센터 BOM `org.springframework:spring-framework-bom:5.3.39-egov.2`](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/5.3.39-egov.2/spring-framework-bom-5.3.39-egov.2.pom)이다. [관리 모듈](../compatibility/bom.csv) 22개 중 원장이 가리키는 모듈은 중복을 빼면 10개다. 설치·사용 여부는 [4.3.2 모듈별 질문](line43.md)과 [기능별 조건표](framework.csv)의 `(cve, 4.3.2)`로 따로 확인한다.

## 지원 주체와 종료 시점

| 경로 | 확인한 범위 | 유지보수자가 확인할 사항 |
| --- | --- | --- |
| Spring OSS 5.3.x | [지원표 원자료](https://spring.io/page-data/projects/spring-framework/page-data.json)상 2020-10 최초 공개. [5.3.39 발표](https://spring.io/blog/2024/08/14/spring-framework-6-1-12-6-0-23-and-5-3-39-available-now)는 2024-08-14, [OSS 지원 종료](https://spring.io/blog/2024/03/01/support-timeline-announcement-for-spring-framework-6-0-x-and-5-3-x)는 **2024-08-31**이다. | 원본 `5.3.39`로 바꾸는 것은 센터 수정판을 유지하는 방법이 아니다. [파일·출처 대조](../upstream/framework.md)에서 같은 모듈명의 원본과 센터판을 구분한다. |
| Spring Enterprise 5.3.x | [지원표](https://spring.io/projects/spring-framework#support)상 **2029-06** 종료. [지원 정책](https://spring.io/support-policy/)은 Boot와 연결하며 마지막 마이너인 2.7 같은 계열에 Enterprise 지원 5년을 추가한다. | [구독 저장소](https://enterprise.spring.io/lts-releases/) 접근 자격, 실제 배포 조합과 `-egov.2` 혼용 지원 여부, 재배포 조건을 공급자에게 확인한다. [5.3.51·5.3.52 문서 목록](https://enterprise.spring.io/page-data/projects/spring-framework/page-data.json)의 공개는 바이너리 이용·배포 허가가 아니다. |
| 표준프레임워크센터 4.x | [2026-11-09 공지 1971](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)상 **2029-06** 서비스 종료. 이후 오류 개선·보안패치·백포팅·적용 점검·호환성 확인은 종료하고 기술 문의와 전환 안내는 계속한다. | 종료 월이 같아도 Spring 구독과 별개다. 4.3.2 유지 시 센터의 후속 공지에서 CVE와 대상 버전을 확인하고 배포 태그·BOM·실제 선택 버전을 대조한다. 개별 수정 일정은 이 공지로 알 수 없다. |

## 센터 이력과 권고별 수정판

[2026-11-17 공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972) 2절의 4.3.2 Framework는 [이전 `egov.1` 10건, 추가 `egov.2` 28건](../history/official.csv)이다. [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)의 [추가 28건](../history/faq.csv)은 공지와 일치한다. [두 목록](../history/reconciliation.md) 모두 아래 16건과 같은 CVE는 0건이다. 공지 이후에 공개된 권고이므로 이 대조만으로 센터판의 반영 여부를 판단하지 않는다.

아래 날짜는 **권고 공개일**이다. 11월 19일 10건의 원본 구간은 `5.3.0–5.3.50`, 12월 17일 6건은 `5.3.0–5.3.51`이다. 각 링크의 수정 버전 표에서 5.3은 `Enterprise Support Only`, OSS는 다른 계열의 명시된 버전만 옮겼다. 마지막 열은 변경 전후에 비교할 **정상 업무** 기준이다.

| Spring 권고 | 공개일 | 5.3 구독 | OSS | 호환성 확인 자료 |
| --- | --- | --- | --- | --- |
| [CVE-2026-59374](https://spring.io/security/cve-2026-59374/) | 2026-11-19 | 5.3.51 | 7.0.11 | 중첩 폼의 목록·맵 필드별 저장 결과와 바인딩 오류 |
| [CVE-2026-59389](https://spring.io/security/cve-2026-59389/) | 2026-11-19 | 5.3.51 | 7.0.11 | WebFlux 파일 중계 전후의 파트명·개수·내용 |
| [CVE-2026-59390](https://spring.io/security/cve-2026-59390/) | 2026-11-19 | 5.3.51 | 7.0.11 | 직접 등록한 WebSocket 핸들러의 허용 출처별 연결 결과 |
| [CVE-2026-59391](https://spring.io/security/cve-2026-59391/) | 2026-11-19 | 5.3.51 | 7.0.11 | 외부 STOMP 릴레이의 역할별 허용 목적지 송수신 |
| [CVE-2026-59392](https://spring.io/security/cve-2026-59392/) | 2026-11-19 | 5.3.51 | 7.0.11 | SockJS 개인 알림의 지정 수신자와 전달 건수 |
| [CVE-2026-59393](https://spring.io/security/cve-2026-59393/) | 2026-11-19 | 5.3.51 | 7.0.11 | Aalto를 쓰는 요청·응답별 표준 XML의 디코딩 결과 |
| [CVE-2026-59398](https://spring.io/security/cve-2026-59398/) | 2026-11-19 | 5.3.51 | 7.0.11 | 등록한 포맷 매개변수별 응답 `Content-Type` |
| [CVE-2026-59429](https://spring.io/security/cve-2026-59429/) | 2026-11-19 | 5.3.51 | 7.0.11 | `PathPattern` 제약을 쓰는 업무 URL과 선택된 핸들러 |
| [CVE-2026-59430](https://spring.io/security/cve-2026-59430/) | 2026-11-19 | 5.3.51 | 7.0.11 | `SimpleEvaluationContext`의 업무식별 변환 타입과 값 |
| [CVE-2026-59431](https://spring.io/security/cve-2026-59431/) | 2026-11-19 | 5.3.51 | 7.0.11 | 기존 SpEL 업무식의 `maxOperations` 설정과 평가 완료 여부 |
| [CVE-2026-123897](https://spring.io/security/cve-2026-123897/) | 2026-12-17 | 5.3.52 | 7.0.11 | 직접 필드 접근 폼에서 배열·목록의 길이와 저장값 |
| [CVE-2026-123889](https://spring.io/security/cve-2026-123889/) | 2026-12-17 | 5.3.52 | 7.1.1 / 7.0.12 | PDF 출력 화면의 뷰 선택과 서식별 표시 항목 |
| [CVE-2026-123896](https://spring.io/security/cve-2026-123896/) | 2026-12-17 | 5.3.52 | 7.1.1 / 7.0.12 | FreeMarker 논리 뷰 이름과 실제 템플릿의 대응 |
| [CVE-2026-59451](https://spring.io/security/cve-2026-59451/) | 2026-12-17 | 5.3.52 | 7.1.1 / 7.0.12 | 콘텐츠 버전 전략으로 생성한 정적 리소스 URL과 조회 결과 |
| [CVE-2026-59495](https://spring.io/security/cve-2026-59495/) | 2026-12-17 | 5.3.52 | 7.1.1 / 7.0.12 | 업무 출처별 CORS 응답과 WebSocket·SockJS 연결 결과 |
| [CVE-2026-59496](https://spring.io/security/cve-2026-59496/) | 2026-12-17 | 5.3.52 | 7.1.1 / 7.0.12 | 공통·개별 바인더의 패턴별 편집 가능 필드와 저장값 |

- **SpEL:** [센터의 이전 연산 한도 조치](../history/official.csv#L50)와 이번 연산 집계 변경은 별개다. 59431 원문은 기존 식도 같은 한도를 넘을 수 있다고 설명한다. 설정을 바꾸기 전에 업무식별 결과를 비교한다.
- **공개판 선택:** 12월 직접 필드 접근 권고만 OSS가 [7.0.11](https://github.com/spring-projects/spring-framework/releases/tag/v7.0.11)이다. 나머지 5건의 표기는 [7.0.12](https://github.com/spring-projects/spring-framework/releases/tag/v7.0.12)와 [7.1.1](https://github.com/spring-projects/spring-framework/releases/tag/v7.1.1)이다. 7.0.11 하나를 16건의 공통 수정판으로 읽지 않는다.

## 공개 계열로 전환할 때

[4.3.2의 Java 8·`javax` 기준](../compatibility/runtime.csv)에서 [Framework 7.x의 JDK 17 이상·Jakarta EE 11 기준](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-Versions)으로 옮기는 작업이다. 웹 배포는 Servlet 6.1, 영속성·검증을 쓰면 JPA 3.2·Validation 3.1 기준으로 WAS와 라이브러리의 `jakarta` API 지원을 확인한다. 센터 5.1.0-Beta-2의 [6.2.19-egov.2](line51.md)는 이 OSS 전환과 다르다.

Boot를 쓰면 [4.1.4 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom)의 7.0.12 또는 [4.2.1 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.2.1/spring-boot-dependencies-4.2.1.pom)의 7.1.1은 **원본 조합 예시**다. [지원 일정](../compatibility/support.md)과 [Boot 전환 기준](boot.md)을 따라 Framework만 덮어쓰지 말고 부모 POM·BOM·직접 지정 버전과 WAR의 실제 의존성을 대조한다. 격리 환경에서 컴파일·기동, 위 표의 사용 기능별 회귀, 이전 배포본 복구를 각각 확인한다. [검토 상태](coverage.md)와 배포 판단은 이 비교로 바꾸지 않는다.
