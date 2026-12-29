# Spring Integration 6.5 유지보수 범위 · 5.1.0-Beta-2

2026-12-29 기준. **이 실행환경의 후보 15건에서 Spring이 명시한 6.5 수정판은 모두 Enterprise 구독 전용이다. OSS 수정판은 7.x에 있다.** 센터의 `6.5.10-egov.2`는 별도 배포판이다. 관리 버전만으로 실제 사용 여부나 수정 반영 여부를 판단하지 않는다.

## 원본 지원과 센터 배포

- [Integration 지원표](https://spring.io/projects/spring-integration#support)와 [원자료](https://spring.io/page-data/projects/spring-integration/page-data.json)에서 6.5.x는 2025-05 시작, **OSS 2026-06 종료**, **Enterprise 2032-06 종료**다. [Spring 정책](https://spring.io/support-policy/)은 지원 일정을 대응하는 Boot 계열에 맞추며, 메이저의 마지막 Boot 마이너(여기서는 3.5)에만 구독 지원 5년을 추가한다. [6.5.10의 GitHub 릴리스 게시일](https://api.github.com/repos/spring-projects/spring-integration/releases/tags/v6.5.10)은 2026-06-30 UTC다. 지원표가 일자까지 명시한 것은 아니다.
- [Boot 3.5.16 원본 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/3.5.16/spring-boot-dependencies-3.5.16.pom)은 `6.5.10`을 관리한다. Beta-2의 [루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L75-L93)은 `spring.integration.version`, [스타터 부모](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L71-L75)는 `spring-integration.version`으로 `6.5.10-egov.2`를 지정한다. [센터 BOM](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/6.5.10-egov.2/spring-integration-bom-6.5.10-egov.2.pom)의 [관리 모듈 41종](../compatibility/bom.csv) 가운데 아래 권고에 연결된 것은 12종이다.
- [센터 5.x 서비스 종료 공지 1·2절](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)의 종료 월도 2032-06이나 특정 베타판의 유지 기한이나 Spring 구독 자격은 아니다. 종료 뒤에도 기술 문의와 상위 버전 전환 안내는 계속된다.

## 권고별 수정판과 정상 동작 대조

[공개 원장](../advisories/egov.3.csv)의 Spring Integration 중 `decision_51`이 `기존 BOM 백포팅 후보`인 행을 [5.1 계열 대조표](line51.md#spring-integration--15건) 및 [사용 조건표](integration.csv)의 같은 `(cve, line)`과 연결했다. 수정판은 각 Spring 원문 `Mitigation` 표에서 **6.5 Enterprise Support Only**와 **OSS**만 옮겼다. 모듈명은 `spring-integration-`을 생략했다. 마지막 열은 해당 기능을 사용할 때 변경 전후에 비교할 자료다.

### 2026-11-19 공개 · 6.5.0~6.5.11 · 12건

OSS 릴리스: [7.1.3](https://github.com/spring-projects/spring-integration/releases/tag/v7.1.3) · [7.0.8](https://github.com/spring-projects/spring-integration/releases/tag/v7.0.8)

| Spring 원문 | 모듈 | 6.5 유료 | OSS | 정상 업무에서 비교할 항목 |
| --- | --- | --- | --- | --- |
| [CVE-2026-59443](https://spring.io/security/cve-2026-59443/) | core | 6.5.12 | 7.1.3 / 7.0.8 | 리액티브 집계의 그룹별 메시지 수와 완료 시점 |
| [CVE-2026-59381](https://spring.io/security/cve-2026-59381/) | file | 6.5.12 | 7.1.3 / 7.0.8 | MGET 일괄 수신의 하위 디렉터리 구조와 저장 파일 목록 |
| [CVE-2026-59383](https://spring.io/security/cve-2026-59383/) | jdbc | 6.5.12 | 7.1.3 / 7.0.8 | 빈 초기화 후 허용한 업무형 메시지의 저장·재조회 결과 |
| [CVE-2026-59416](https://spring.io/security/cve-2026-59416/) | ftp | 6.5.12 | 7.1.3 / 7.0.8 | FTP·FTPS 송신 파일의 최종 이름과 지정 권한 |
| [CVE-2026-59444](https://spring.io/security/cve-2026-59444/) | redis | 6.5.12 | 7.1.3 / 7.0.8 | 큐 요청·응답별 직렬화 형식과 기존 대기 메시지의 복원값 |
| [CVE-2026-59362](https://spring.io/security/cve-2026-59362/) | sftp | 6.5.12 | 7.1.3 / 7.0.8 | 호스트 키 교체 후 유효한 등록 키로 연결한 기록 |
| [CVE-2026-59363](https://spring.io/security/cve-2026-59363/) | mqtt | 6.5.12 | 7.1.3 / 7.0.8 | MQTT v5 수신 시 명세상 허용한 사용자 속성과 업무 헤더의 대응 |
| [CVE-2026-59364](https://spring.io/security/cve-2026-59364/) | ftp | 6.5.12 | 7.1.3 / 7.0.8 | FTPS 신뢰 저장소·인증서 체인과 등록 호스트명으로 연결한 결과 |
| [CVE-2026-59365](https://spring.io/security/cve-2026-59365/) | amqp | 6.5.12 | 7.1.3 / 7.0.8 | AMQP 요청의 업무 헤더와 게이트웨이 응답 목적지 |
| [CVE-2026-59382](https://spring.io/security/cve-2026-59382/) | zip | 6.5.12 | 7.1.3 / 7.0.8 | ZIP 변환 작업 경로·권한과 완료 후 임시 파일 정리 결과 |
| [CVE-2026-59438](https://spring.io/security/cve-2026-59438/) | mongodb | 6.5.12 | 7.1.3 / 7.0.8 | 초기화 뒤 허용한 업무 예외를 담은 `ErrorMessage`의 재조회 결과 |
| [CVE-2026-59405](https://spring.io/security/cve-2026-59405/) | xmpp | 6.5.12 | 7.1.3 / 7.0.8 | XMPP TLS 협상 결과와 재연결 후 메시지 전달 기록 |

### 2026-12-17 공개 · 6.5.0~6.5.12 · 3건

OSS 릴리스: [7.2.1](https://github.com/spring-projects/spring-integration/releases/tag/v7.2.1) · [7.1.4](https://github.com/spring-projects/spring-integration/releases/tag/v7.1.4) · [7.0.9](https://github.com/spring-projects/spring-integration/releases/tag/v7.0.9)

| Spring 원문 | 모듈 | 6.5 유료 | OSS | 정상 업무에서 비교할 항목 |
| --- | --- | --- | --- | --- |
| [CVE-2026-123882](https://spring.io/security/cve-2026-123882/) | core | 6.5.13 | 7.2.1 / 7.1.4 / 7.0.9 | JSON 배열·제네릭 목록의 허용된 원소 타입과 복원값 |
| [CVE-2026-59494](https://spring.io/security/cve-2026-59494/) | core | 6.5.13 | 7.2.1 / 7.1.4 / 7.0.9 | 내장 헤더 매퍼에 등록한 업무 패키지별 헤더 타입·값 |
| [CVE-2026-59497](https://spring.io/security/cve-2026-59497/) | http, core | 6.5.13 | 7.2.1 / 7.1.4 / 7.0.9 | REST Control Bus 등록 명령의 인수 변환과 정상 응답 형식 |

## 유지보수 경로별 확인 사항

1. **센터판 유지** — [2026-11-17 공지 1절](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)의 [이전 조치](../history/official.csv)는 `egov.1` [CVE-2026-59307](https://spring.io/security/cve-2026-59307/)·[CVE-2026-59324](https://spring.io/security/cve-2026-59324/), `egov.2` [CVE-2026-47856](https://spring.io/security/cve-2026-47856/)·[CVE-2026-59322](https://spring.io/security/cve-2026-59322/)·[CVE-2026-59292](https://spring.io/security/cve-2026-59292/)다. [FAQ 대조](../history/reconciliation.md)에서도 추가 3건이 일치한다. 이 5건의 Spring 원문은 8월 20일 공개, 6.5.11 유료·7.1.1/7.0.6 OSS다. **위 15건과 같은 번호는 없다.** 특히 JDBC의 11월 권고는 8월 59307의 후속 건이다. [이전 권고 원장](../advisories/prior.csv)의 반영 여부 확인 9건도 별도다. 공지에 없다고 미조치로 단정하지 말고, 같은 CVE·대상 태그와 [배포 파일·소스 이력](../upstream/integration.md)을 센터에 확인한다.
2. **6.5 구독 유지** — [Enterprise 문서 목록](https://enterprise.spring.io/page-data/projects/spring-integration/page-data.json)에 6.5.12와 6.5.13이 모두 있지만 6.5.12는 12월 3건의 원문 범위에 든다. 공급자에게 이전 수정 포함 내역, 센터 모듈과의 혼용 지원, 입수·재배포 권한을 따로 확인한다.
3. **OSS 전환** — [지원 일정](../compatibility/support.md)상 7.0.x는 2026-12가 OSS 종료 월이다. [Boot 4.0.x 종료 안내](https://spring.io/blog/2026/12/17/spring-boot-4-0-11-available-now)에 따라 비교할 원본 BOM은 [4.1.4 → Integration 7.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom)(Integration OSS 2027-07 종료), [4.2.1 → 7.2.1](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.2.1/spring-boot-dependencies-4.2.1.pom)(2027-12 종료)이다. 센터판에서 Integration만 교체하는 조합이 아니다. [Boot 전환 기준](boot.md)과 함께 소비자 의존성 트리에서 [Batch 모듈](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/pom.xml#L123-L161)의 `spring-batch-integration`과 `spring-integration-core` 최종 버전을 대조한다.

두 OSS 경로 모두 [7.0 전환 안내](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-6.x-to-7.0-Migration-Guide)의 Jackson 3 매퍼 설정과 JDBC 메시지 저장소 두 테이블(`INT_MESSAGE`, `INT_CHANNEL_MESSAGE`)의 `MESSAGE_BYTES` → `MESSAGE_CONTENT` 열 변경을 확인한다. 기존 메시지 재조회와 이전 스키마 복구 절차를 함께 검토한다. [7.1](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-7.0-to-7.1-Migration-Guide)에서는 MQTT v5 사용자 변환기의 송수신 방향, [7.2](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-7.1-to-7.2-Migration-Guide)까지 갈 때는 Paho 모듈의 폐기 예정과 JDBC·MongoDB 저장소의 업무 타입 허용 목록 변경도 대조한다.
