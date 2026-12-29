# Spring Framework 6.2 유지보수 범위 · 5.1.0-Beta-2

2026-12-29 KST · **5.1.0-Beta-2의 6.2 유지안은 보류(HOLD)**다. 19건에 대해 Spring이 명시한 6.2 수정판은 구독 전용이고 OSS 수정판은 7.x에 있다. 센터판은 같은 건에 대한 반영 내역과 빌드 출처, 구독판은 사용 권한과 센터 모듈 조합의 지원 근거가 부족하다. Spring 버전 번호만으로 `-egov.2`의 반영 여부나 업무 시스템의 영향을 판단하지 않는다.

## 같은 종료 월, 다른 지원 대상

- **Spring 원본** — [Framework 지원표](https://spring.io/projects/spring-framework#support)와 [표의 원자료](https://spring.io/page-data/projects/spring-framework/page-data.json)에서 6.2.x는 2024-11 시작, **OSS 2026-06 종료**, **Enterprise 2032-06 종료**다. [Spring 정책](https://spring.io/support-policy/)은 프로젝트 일정을 대응하는 Boot 계열에 맞추고, 메이저의 마지막 Boot 마이너(여기서는 3.5)에만 구독 지원 5년을 추가한다. [6.2.19 발표](https://spring.io/blog/2026/06/08/spring-framework-7-0-8-and-6-2-19-available-now)는 마지막 OSS 릴리스일 *가능성*을 언급했다. 발표일 2026-06-08을 지원 종료일로 쓰지 않는다.
- **센터 배포** — [Beta-2 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73-L93)은 Boot 3.5.16과 Framework `6.2.19-egov.2`를 지정한다. [Boot 원본 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/3.5.16/spring-boot-dependencies-3.5.16.pom)의 `6.2.19`와 [센터 BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)의 23개 관리 모듈은 버전이 다르다. [센터 5.x 서비스 종료 월](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)도 2032-06이지만 특정 베타판의 유지 기한이나 Spring 구독 자격은 아니다. 종료 뒤에도 기술 문의와 전환 안내는 계속된다.

## 유지 기준을 재현할 때 구분할 POM

| Beta-2 태그 안의 입력 | 고정값과 확인할 차이 |
| --- | --- |
| [실행환경 루트](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L507-L514) | Java 17, `spring.framework.version`으로 `org.springframework:spring-framework-bom:6.2.19-egov.2` 직접 import. [Servlet API 관리값](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L101-L105)은 6.0.0이다. |
| [Boot 앱 부모](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L20-L75) | `spring-boot-starter-parent:3.5.16` 상속, `spring-framework.version`을 센터판으로 재정의하고 [실행환경 루트 5.1.0도 import](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L203-L210)한다. [내장 Tomcat 관리값](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L104-L105)은 10.1.61이다. |
| [외부 WAS용 웹 부모](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.web.config.parent/pom.xml#L21-L34) | [실행환경 루트 5.1.0 import와 별도로](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.web.config.parent/pom.xml#L195-L216) Servlet 5.0.0·JSP 3.0.0을 `provided`로 관리한다. 컴파일 경로와 실제 WAS 제공 버전을 따로 기록한다. |

루트와 Boot 앱 부모의 속성명은 점과 하이픈이 다르다. 한 속성만 바꾼 결과를 채택하지 않는다. 실제 앱의 유효 POM에서 부모·직접 관리·import 순서를 확인하고, 런타임 의존성 트리와 배포 JAR 또는 WAR의 버전·해시를 대조한다. [관리 23개](../compatibility/bom.csv#L81-L103)는 설치 수가 아니다.

[센터 BOM POM](../artifacts/poms.csv)의 SHA-256은 `693bb56729633747ea306f7e14bdd86596257c3dcfd02f018e37b9787b8a8195`다. [23개 모듈의 소스·바이너리 및 SCM 대조](../upstream/framework.md)에서 센터 POM은 원본 저장소를 가리키지만 `scm/tag`가 없다. [Spring v6.2.19 `6214eae8`](https://github.com/spring-projects/spring-framework/commit/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522)은 공개 비교점이지 센터 수정 커밋이 아니다. 센터의 기준 커밋·변경분·빌드 JDK와 명령을 같은 배포 좌표의 소스 및 바이너리 SHA-256과 연결해야 한다.

## 권고별 수정판과 정상 동작 대조

[공개 원장](../advisories/egov.3.csv)의 `decision_51`이 `기존 BOM 백포팅 후보`인 Framework 행만 모았다. 모듈은 [5.1 계열 대조표](line51.md#spring-framework--19건), 사용 조건은 [Framework 조건표](framework.csv)의 같은 `(cve, line)`에서 찾는다. 아래 버전은 각 Spring 원문 `Mitigation` 표의 **6.2 Enterprise Support Only**와 **OSS** 열만 옮겼다. 마지막 열은 해당 기능을 쓸 때 변경 전후에 비교할 정상 업무 예시다.

### 2026-11-19 공개 · 6.2.0~6.2.20 · 13건

| Spring 원문 | 6.2 유료 | OSS | 호환성 확인 자료 |
| --- | --- | --- | --- |
| [CVE-2026-59374](https://spring.io/security/cve-2026-59374/) | 6.2.21 | 7.0.11 | 중첩 폼의 허용 필드 목록과 저장된 값 |
| [CVE-2026-59389](https://spring.io/security/cve-2026-59389/) | 6.2.21 | 7.0.11 | WebFlux 중계 전후 multipart 파트명·파일 내용 |
| [CVE-2026-59390](https://spring.io/security/cve-2026-59390/) | 6.2.21 | 7.0.11 | 직접 등록한 WebSocket 핸들러의 허용 출처 연결 결과 |
| [CVE-2026-59391](https://spring.io/security/cve-2026-59391/) | 6.2.21 | 7.0.11 | STOMP 릴레이의 역할별 정상 전송·구독 목적지 |
| [CVE-2026-59392](https://spring.io/security/cve-2026-59392/) | 6.2.21 | 7.0.11 | SockJS 개인 알림의 지정 수신자와 수신 횟수 |
| [CVE-2026-59393](https://spring.io/security/cve-2026-59393/) | 6.2.21 | 7.0.11 | Aalto 사용 시 서버 요청·클라이언트 응답별 XML 변환 결과 |
| [CVE-2026-59394](https://spring.io/security/cve-2026-59394/) | 6.2.21 | 7.0.11 | 끝 슬래시 처리 경로의 응답 상태와 `Location` |
| [CVE-2026-59398](https://spring.io/security/cve-2026-59398/) | 6.2.21 | 7.0.11 | 등록한 형식 매개변수별 응답 `Content-Type` |
| [CVE-2026-59418](https://spring.io/security/cve-2026-59418/) | 6.2.21 | 7.0.11 | Reactor Netty 프로토콜별 정상 문자열 스트림의 행 수·순서 |
| [CVE-2026-59419](https://spring.io/security/cve-2026-59419/) | 6.2.21 | 7.0.11 | HTTP 클라이언트별 Micrometer 메서드 태그와 대시보드 집계 |
| [CVE-2026-59429](https://spring.io/security/cve-2026-59429/) | 6.2.21 | 7.0.11 | `PathPattern` 경로 변수 제약이 있는 매핑의 시작·핸들러 선택 결과 |
| [CVE-2026-59430](https://spring.io/security/cve-2026-59430/) | 6.2.21 | 7.0.11 | `SimpleEvaluationContext`의 업무식별 변환 타입·결과값 |
| [CVE-2026-59431](https://spring.io/security/cve-2026-59431/) | 6.2.21 | 7.0.11 | 연산 집계 변경 후 기존 SpEL 업무식이 같은 `maxOperations`에서 완료되는지 확인 |

### 2026-12-17 공개 · 6.2.0~6.2.21 · 6건

| Spring 원문 | 6.2 유료 | OSS | 호환성 확인 자료 |
| --- | --- | --- | --- |
| [CVE-2026-123897](https://spring.io/security/cve-2026-123897/) | 6.2.22 | 7.0.11 | 직접 필드 바인딩을 쓰는 배열·목록 폼의 정상 편집 결과 |
| [CVE-2026-123889](https://spring.io/security/cve-2026-123889/) | 6.2.22 | 7.1.1 / 7.0.12 | `AbstractPdfStamperView`의 서식 선택과 PDF 출력값 |
| [CVE-2026-123896](https://spring.io/security/cve-2026-123896/) | 6.2.22 | 7.1.1 / 7.0.12 | FreeMarker 로더가 뷰 이름별로 선택한 템플릿 |
| [CVE-2026-59451](https://spring.io/security/cve-2026-59451/) | 6.2.22 | 7.1.1 / 7.0.12 | 콘텐츠 버전이 붙은 정적 파일 URL과 캐시 갱신 |
| [CVE-2026-59495](https://spring.io/security/cve-2026-59495/) | 6.2.22 | 7.1.1 / 7.0.12 | 허용 출처별 CORS 응답 헤더와 WebSocket·SockJS 연결 결과 |
| [CVE-2026-59496](https://spring.io/security/cve-2026-59496/) | 6.2.22 | 7.1.1 / 7.0.12 | 공통·개별 바인더의 패턴별 요청 객체 필드 매핑 |

12월 첫 행의 OSS 표기는 11월과 같은 [7.0.11](https://github.com/spring-projects/spring-framework/releases/tag/v7.0.11)이다. 나머지 5건의 [7.0.12](https://github.com/spring-projects/spring-framework/releases/tag/v7.0.12)와 [7.1.1](https://github.com/spring-projects/spring-framework/releases/tag/v7.1.1)을 공개일만으로 첫 행에도 기입하지 않는다.

## 유지보수 경로별로 필요한 근거

1. **센터판 유지:** [2026-11-17 공지 1절](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)과 [FAQ](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)의 이 계열 Framework 조치는 `egov.2` 17건이며 위 19건과 같은 번호는 없다. XML과 끝 슬래시의 선행 건은 각각 CVE-2026-47891, CVE-2026-47883이다. [이전 조치](../history/official.csv)와 [FAQ 대조](../history/reconciliation.md)를 참고하되 후속 건에 선행 기록을 적용하지 않는다. 새 공지에서 같은 CVE와 대상 태그를 찾고 [배포 좌표](../compatibility/bom.csv)·[소스 출처](../upstream/framework.md)를 대조한다. 공지에 없는 건은 미조치로 단정하지 않는다.
2. **6.2 구독 유지:** [Enterprise 공개 문서 목록](https://enterprise.spring.io/page-data/projects/spring-framework/page-data.json)의 6.2.21·6.2.22 표기는 다운로드 권한이나 센터판 지원을 보장하지 않는다. 공급자에게 구독 대상, 센터 모듈과의 조합 및 이전 수정 포함 내역을 확인한다. 6.2.21은 12월 6건의 원문 범위에 포함된다.
3. **OSS 전환:** 6.2 유지 근거로 쓰지 않는다. [Boot 4.0.x 종료 안내](https://spring.io/blog/2026/12/17/spring-boot-4-0-11-available-now)와 [지원표](../compatibility/support.md)를 참고하되, 아래 대조는 4.1 두 시점으로 한정한다. [4.2.1 → 7.1.1](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.2.1/spring-boot-dependencies-4.2.1.pom)은 별도 조합이다.

## 공개 전환안과의 차이 · 재검토 조건

| Boot 원본 BOM | Framework | Security / Integration | Servlet API |
| --- | --- | --- | --- |
| [4.1.3](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.3/spring-boot-dependencies-4.1.3.pom) | [7.0.11](https://repo.maven.apache.org/maven2/org/springframework/spring-framework-bom/7.0.11/spring-framework-bom-7.0.11.pom) | 7.1.3 / 7.1.3 | 6.1.0 |
| [4.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom) | [7.0.12](https://repo.maven.apache.org/maven2/org/springframework/spring-framework-bom/7.0.12/spring-framework-bom-7.0.12.pom) | 7.1.4 / 7.1.4 | 6.1.0 |

- **컨테이너와 로깅:** [세대별 요구 사항](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-Versions)상 Java 17·`jakarta`가 같아도 EE 9~10에서 EE 11 기준으로 바뀐다. 내장·외부 WAS 각각 Servlet 6.1과 사용 시 WebSocket 2.2를 확인한다. [관리 모듈 대조](../compatibility/upgrade.md)에서 공통 22개, 기존에만 `spring-jcl`이 있다. [7.0 변경 내역](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-7.0-Release-Notes)에 따라 Apache Commons Logging으로 바뀐 경로에서 기존 브리지 중복과 기동 로그를 확인한다.
- **웹 API:** `HttpHeaders`를 `MultiValueMap`으로 넘기는 앱 코드와 PDF 뷰의 폐기 예정 API를 확인한다. Jackson 3 기본 선택 시 [Beta-2 MVC 바인딩 처리](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/bind/exception/EgovRestExceptionHandler.java#L168-L181)의 [응답 계약](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/bind/exception/EgovRestExceptionHandler.java#L356-L361)을 같은 폼으로 대조한다. 정상 저장값과 필수값 누락 시 HTTP 400·`Validation Failed`·`errors` 필드 및 메시지를 나눠 기록한다. WebFlux 코덱과 SpEL 업무식은 MVC 결과로 대신하지 않는다.
- **재검토:** 새 센터 공지·배포 해시 또는 구독 지원 근거가 들어오면 해당 유지안만 다시 대조한다. 공개 전환은 아래 명령으로 조합별 관리값과 API 표본을 확인한 뒤 [Boot 전환 검토](boot.md)에 따라 동일 앱의 변경 전후 컴파일·기동·업무 회귀와 원복 결과를 별도로 남긴다. 출처·지원 조합·실제 앱 결과 중 하나라도 미확인이면 보류를 유지한다.

```sh
mise exec python@3.12.16 -- python -m tools.upgrade_compatibility --online --line 5.1.0-Beta-2 --boot 4.1.3
mise exec python@3.12.16 -- python -m tools.upgrade_compatibility --online --line 5.1.0-Beta-2 --boot 4.1.4
```

종료 0은 입력 대조 완료다. 구독판이나 실제 앱의 실행 결과가 아니다.
