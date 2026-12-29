# Spring Framework 6.2 유지보수 범위 · 5.1.0-Beta-2

2026-12-29 확인. **이 실행환경의 Framework 후보 19건 모두 Spring이 명시한 6.2 수정판은 유료 구독 전용이고, OSS 수정판은 7.x에 있다.** 센터판을 유지하려면 같은 CVE에 대한 센터의 반영 내역이 필요하다. Spring 버전 번호만으로 `-egov.2`의 반영 여부나 업무 시스템의 영향을 판단하지 않는다.

## 같은 종료 월, 다른 지원 대상

- **Spring 원본** — [Framework 지원표](https://spring.io/projects/spring-framework#support)와 [표의 원자료](https://spring.io/page-data/projects/spring-framework/page-data.json)에서 6.2.x는 2024-11 시작, **OSS 2026-06 종료**, **Enterprise 2032-06 종료**다. [Spring 정책](https://spring.io/support-policy/)은 프로젝트 일정을 대응하는 Boot 계열에 맞추고, 메이저의 마지막 Boot 마이너(여기서는 3.5)에만 구독 지원 5년을 추가한다. [6.2.19 발표](https://spring.io/blog/2026/06/08/spring-framework-7-0-8-and-6-2-19-available-now)는 마지막 OSS 릴리스일 *가능성*을 언급했다. 발표일 2026-06-08을 지원 종료일로 쓰지 않는다.
- **센터 배포** — [Beta-2 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73-L93)은 Boot 3.5.16과 Framework `6.2.19-egov.2`를 지정한다. [Boot 원본 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/3.5.16/spring-boot-dependencies-3.5.16.pom)의 `6.2.19`와 [센터 BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)의 23개 관리 모듈은 버전이 다르다. [센터 5.x 서비스 종료 월](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)도 2032-06이지만 특정 베타판의 유지 기한이나 Spring 구독 자격은 아니다. 종료 뒤에도 기술 문의와 전환 안내는 계속된다.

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
3. **OSS 전환:** [Boot 4.0.x 종료 안내](https://spring.io/blog/2026/12/17/spring-boot-4-0-11-available-now)에 따라 비교할 원본 BOM은 [4.1.4 → Framework 7.0.12](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom), [4.2.1 → 7.1.1](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.2.1/spring-boot-dependencies-4.2.1.pom)이다. [Framework OSS 종료 월](../compatibility/support.md)은 각각 2027-07, 2027-12다. 두 조합 모두 센터판의 단순 교체안이 아니다. [세대별 요구 사항](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-Versions)상 Java 17·`jakarta`가 같아도 6.2의 EE 9~10에서 7의 EE 11 기준으로 바뀐다. [7.0 변경 내역](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-7.0-Release-Notes)에 따라 WAS의 Servlet 6.1·WebSocket 2.2 지원, PDF 뷰의 폐기 예정 API, Jackson 매퍼와 직렬화 결과를 확인한다. [Boot 전환 검토](boot.md)와 함께 부모 POM·스타터·실제 의존성 트리, 기동과 위 업무 회귀 결과, 원복 방법을 별도로 남긴다.
