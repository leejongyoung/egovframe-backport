# Spring Integration 6.5 유지보수 범위 · 5.1.0-Beta-2

2026-12-29 기준 · **HOLD.** Beta-2에서 Integration에 직접 의존하는 모듈은 `bat.core` 하나다. **15건의 6.5 수정판은 모두 Enterprise 구독 전용**이며 센터의 `6.5.10-egov.2`와 다르다. 센터판은 비교 기준으로 유지한다. 공개판은 Boot 4.1.3·4.1.4에서 Batch까지 함께 바뀌므로 Core JAR만 교체하지 않는다.

## 원본 지원과 센터 배포

- [Integration 지원표](https://spring.io/projects/spring-integration#support)와 [원자료](https://spring.io/page-data/projects/spring-integration/page-data.json)에서 6.5.x는 2025-05 시작, **OSS 2026-06 종료**, **Enterprise 2032-06 종료**다. [Spring 정책](https://spring.io/support-policy/)은 지원 일정을 대응하는 Boot 계열에 맞추며, 메이저의 마지막 Boot 마이너(여기서는 3.5)에만 구독 지원 5년을 추가한다. [6.5.10의 GitHub 릴리스 게시일](https://api.github.com/repos/spring-projects/spring-integration/releases/tags/v6.5.10)은 2026-06-30 UTC다. 지원표가 일자까지 명시한 것은 아니다.
- [Boot 3.5.16 원본 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/3.5.16/spring-boot-dependencies-3.5.16.pom)은 `6.5.10`을 관리한다. Beta-2의 [루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L75-L93)은 `spring.integration.version`, [스타터 부모](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L71-L75)는 `spring-integration.version`으로 `6.5.10-egov.2`를 지정한다. [센터 BOM](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/6.5.10-egov.2/spring-integration-bom-6.5.10-egov.2.pom)의 [관리 모듈 41종](../compatibility/bom.csv) 가운데 아래 권고에 연결된 것은 12종이다.
- [센터 5.x 서비스 종료 공지 1·2절](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)의 종료 월도 2032-06이나 특정 베타판의 유지 기한이나 Spring 구독 자격은 아니다. 종료 뒤에도 기술 문의와 상위 버전 전환 안내는 계속된다.

## Beta-2에서 실제로 선택한 모듈

- [루트가 가져오는 BOM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L507-L542)과 [배치 모듈](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/pom.xml#L123-L187)을 구분한다. `org.egovframe.rte:egovframe-rte-bat-core:5.1.0`은 `spring-batch-integration`과 `spring-integration-core`를 각각 직접 선언한다. 두 경로에서 `spring-messaging`을 제외한 뒤 [직접 추가](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/pom.xml#L230-L237)한다. 셋 모두 기본 `compile` 범위다. 태그의 Java 소스에서 `org.springframework.integration`·`org.springframework.batch.integration` 참조는 찾지 못했다.
- [센터 Batch 연계 POM](https://maven.egovframe.go.kr/maven/org/springframework/batch/spring-batch-integration/5.2.6-egov.2/spring-batch-integration-5.2.6-egov.2.pom)은 Core **6.4.10**과 Messaging **6.2.19**를 요청한다. Integration JMS·JDBC 6.4.10은 `optional`이다. [센터 Core POM](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/6.5.10-egov.2/spring-integration-core-6.5.10-egov.2.pom)도 Messaging 6.2.19를 요청한다. 이 값들은 [Maven 버전 관리](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)를 거친 앱의 최종 버전이 아니다.
- [macOS 원본 기본 시험](../verification/runtime/line51.md)의 `build/phase8/05/source51/*/*/target/surefire-reports/TEST-*.xml` 374개(24개 모듈)에서 `java.class.path`를 대조했다. `bat.core` 48개에만 아래 기준 행의 세 JAR이 함께 있었고, `spring-integration-*`은 Core뿐이었다. `ai.springai`·`fdl.logging` 25개에는 셋 중 Messaging만, 나머지 301개에는 셋 다 없었다. `bat.core` **171/171**은 배치 시험 결과이지 권고 관련 모듈 12종이나 메시지 흐름의 실행 증거가 아니다.
- 별도 [공통 소비자 POM](../verification/pom.xml)은 Messaging과 Integration Core를 `test`로 직접 선언한다. `build/phase7/linux51/target/surefire-reports/TEST-org.egovframe.backport.IntegrationTest.xml`은 기준 행의 두 JAR만 사용했고 Batch 연계 JAR 없이 **7/7** 통과했다. 둘 다 보관한 시험 경로다. 운영 앱은 의존성 트리와 실제 기동한 채널·저장소·어댑터 목록이 있어야 사용 범위를 정할 수 있다.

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

## Boot 4.1로 바꿀 때의 경계

첫 행은 `bat.core` 시험에서 확인한 버전이다. 공개 두 행은 **Boot BOM의 관리값**이다. Batch 연계 POM이 요청한 값과 나란히 적었다. 공개판에서 Beta-2를 빌드하거나 기동한 결과가 아니다.

| 기준 / Boot BOM | `spring-batch-integration` | 연계 POM 요청 Core / Messaging | 기준 또는 관리 Core / Messaging |
| --- | --- | --- | --- |
| Beta-2 · 센터 | 5.2.6-egov.2 | 6.4.10 / 6.2.19 | 6.5.10-egov.2 / 6.2.19-egov.2 |
| [4.1.3](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.3/spring-boot-dependencies-4.1.3.pom) | [6.0.6](https://repo.maven.apache.org/maven2/org/springframework/batch/spring-batch-integration/6.0.6/spring-batch-integration-6.0.6.pom) | 7.0.7 / 7.0.10 | [7.1.3](https://repo.maven.apache.org/maven2/org/springframework/integration/spring-integration-bom/7.1.3/spring-integration-bom-7.1.3.pom) / 7.0.11 |
| [4.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom) | [6.0.7](https://repo.maven.apache.org/maven2/org/springframework/batch/spring-batch-integration/6.0.7/spring-batch-integration-6.0.7.pom) | 7.0.9 / 7.0.12 | [7.1.4](https://repo.maven.apache.org/maven2/org/springframework/integration/spring-integration-bom/7.1.4/spring-integration-bom-7.1.4.pom) / 7.0.12 |

[관리 좌표](../compatibility/upgrade.md)는 두 공개판 모두 기존 41종을 포함하고 `spring-integration-cloudevents`·`spring-integration-grpc`를 추가한다. 위 권고의 OSS 표기와 **정확히 일치**하는 버전은 7.1.3이 11월 12건, 7.1.4가 12월 3건이다. 일치 수는 누적 반영 판정이 아니다. 7.1.3은 12월 3건의 수정판이 아니므로 11월 비교군으로만 쓴다.

- **배치 소비자:** [Batch 6 전환 안내](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-6.0-Migration-Guide)는 Java 17 이상을 유지하지만 Framework 7·Integration 7을 기준으로 한다. [EgovCompositeCursorReader](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/main/java/org/egovframe/rte/bat/core/item/composite/reader/EgovCompositeCursorReader.java#L19-L23)의 `org.springframework.batch.item.ItemStreamReader`는 [6.0.6](https://github.com/spring-projects/spring-batch/blob/v6.0.6/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/ItemStreamReader.java)·[6.0.7](https://github.com/spring-projects/spring-batch/blob/v6.0.7/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/ItemStreamReader.java)에서 `org.springframework.batch.infrastructure.item` 소속이다. 채널 시험만으로 이 소스의 호환성을 판정할 수 없다.
- **Core API:** 세 JAR의 `javap -public`에서 `DirectChannel()`, `QueueChannel(int)`, `subscribe(MessageHandler)`, `send(Message<?>, long)`, `receive(long)`, `RecipientListRouter.addRecipient(MessageChannel, MessageSelector)` 선언은 같았다. 반면 `RequestHandlerRetryAdvice`의 `setRetryTemplate`·`setRetryStateGenerator`는 두 공개판에 없고 `setRetryPolicy(org.springframework.core.retry.RetryPolicy)`·`setStateKeyFunction`이 있다. [7.0 전환 안내](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-6.x-to-7.0-Migration-Guide)에 따라 해당 설정을 쓰는 앱만 상태 키와 재시도 정책을 다시 매핑한다.
- **선택 기능:** 7.1 두 판 모두 `Jackson2JsonObjectMapper(com.fasterxml.jackson.databind.ObjectMapper)`가 남아 있지만 폐기 예정이며 `JacksonJsonObjectMapper(tools.jackson.databind.json.JsonMapper)`가 추가됐다. [7.1.4 Core POM](https://repo.maven.apache.org/maven2/org/springframework/integration/spring-integration-core/7.1.4/spring-integration-core-7.1.4.pom)은 두 Jackson의 databind를 모두 선택 의존성으로 둔다. 실제 매퍼의 날짜·기간 표현을 대조한다. JDBC 메시지 저장소 사용 시 `INT_MESSAGE`·`INT_CHANNEL_MESSAGE`의 `MESSAGE_BYTES` → `MESSAGE_CONTENT` 변경과 기존 메시지 재조회·원복을 별도 사본에서 확인한다. [7.1](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-7.0-to-7.1-Migration-Guide)은 MQTT v5 사용자 변환기의 송수신 방향, 별도 [7.2](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-7.1-to-7.2-Migration-Guide)는 Paho 모듈의 폐기 예정과 JDBC·MongoDB 저장소의 업무 타입 허용 목록도 확인한다.

## 재대조와 기능 판정

저장소 루트에서 보관한 [Maven 캐시](../verification/runtime/line51.md)와 [공개 비교 입력](../compatibility/upgrade.md)을 읽는다. 아래는 BOM·표본 JAR 해시와 공개 선언을 확인할 뿐 앱을 실행하지 않는다.

```bash
(
  set -eu
  for boot in 4.1.3 4.1.4; do
    mise exec python@3.12.16 -- python -m tools.upgrade_compatibility \
      --repository build/phase7/maven51 --repository build/phase10/24 \
      --line 5.1.0-Beta-2 --boot "$boot"
  done
  for jar in build/phase7/maven51/org/springframework/integration/spring-integration-core/6.5.10-egov.2/*.jar \
             build/phase10/24/org/springframework/integration/spring-integration-core/7.1.{3,4}/*.jar; do
    echo "$jar"
    javap -public -classpath "$jar" org.springframework.integration.{channel.DirectChannel,channel.QueueChannel,channel.AbstractMessageChannel,channel.AbstractPollableChannel,channel.AbstractSubscribableChannel,router.RecipientListRouter,handler.advice.RequestHandlerRetryAdvice}
  done
)
```

1. **유지안:** 새 센터 배포나 구독 근거가 있으면 모듈별 수정 이력·빌드 입력·배포 해시와 조합 지원부터 확인한다. [격리한 Maven 소비자](../verification/maven/README.md)에서 `--line line51 --offline`으로 기준을 재현한다. [IntegrationTest](../verification/src/test/java/org/egovframe/backport/IntegrationTest.java)는 Beta-2에서 6.5 계열을 요구하므로 이 검사를 끄거나 7.x 통과 근거로 쓰지 않는다.
2. **공개 전환:** 같은 Java 17 소비자를 조합별로 새로 컴파일·기동하고 실제 Core·Messaging 버전을 각 행과 대조한다. 두 메시지의 순서·정수 헤더, 용량 1 큐의 기존 항목 보존, 구독 해제 뒤 전달 대상, 원본 헤더 불변, 수신자별 순번·상관 ID, 초안 분리와 접수 건의 UTF-8 응답을 비교한다. `bat.core`를 쓰면 별도로 배치 모듈을 다시 빌드하고 같은 입력에서 처리 건수와 재시작 후 누락·중복 여부를 확인한다.
3. **재검토 조건:** 조합별 의존성 트리·실행 JAR 해시·기동 기록·시험 XML·기존 설정과 데이터로 복구한 결과를 분리한다. 실제 앱의 사용 경로가 빠지거나 미실행·건너뜀이 있으면 호환 판정을 보류한다. 정상 업무 시험은 권고별 수정 근거나 구독 권한을 대신하지 않는다.
