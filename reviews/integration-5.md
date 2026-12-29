# 실행환경 4.3.2의 Spring Integration 5.5 공식 수정 이력

2026-12-29 확인. [공개 권고 원장](../advisories/egov.3.csv)의 Spring Integration 15건 중 4.3.2의 기존 BOM 후보 **11건 모두 5.5 수정판은 구독 전용이고 OSS 수정판은 7.x에 있다.** 나머지 4건은 [제품별 대조](integration.md)에서 4.3.2의 기준 버전이 권고 범위 밖이다. 이 비교는 [검토 상태](coverage.md)나 배포 보류(HOLD)를 바꾸지 않는다.

## 유지보수 주체와 제공 경로

- **Spring OSS:** [지원표](https://spring.io/projects/spring-integration#support)의 [5.5.x 원자료](https://spring.io/page-data/projects/spring-integration/page-data.json)는 최초 공개 **2021-05**, OSS 종료 **2023-06**이다. 그보다 늦은 [2023-11-22 발표](https://spring.io/blog/2023/11/22/spring-integration-6-2-goes-ga)는 `5.5.20`을 마지막 OSS 릴리스라고 명시한다. 발표일을 지원 종료일로 바꾸지 않는다.
- **Spring Enterprise:** 같은 표의 5.5.x 종료 월은 **2029-06**이다. [지원 정책](https://spring.io/support-policy/)은 Boot와 지원 일정을 연결하며 2.7처럼 메이저의 마지막 마이너에 Enterprise 5년을 추가한다. [5.5.23·5.5.24 문서 목록](https://enterprise.spring.io/page-data/projects/spring-integration/page-data.json)은 [구독 저장소](https://enterprise.spring.io/lts-releases/) 접근이나 재배포 허가가 아니다. 실제 배포 좌표와 센터판 혼용 시 지원 범위를 공급자에게 확인한다.
- **표준프레임워크센터:** [공지 1971](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)과 [2026-11-13 사무국 재게시](https://open.egovframe.org/oc/support/noticeItem.do?nttId=21217)에서 4.x 서비스 종료도 **2029-06**이다. 이후 오류 개선·보안패치·백포팅·적용 점검·호환성 확인은 종료한다. Spring 구독과 별개이며, 개별 수정 일정은 센터 후속 공지와 배포본에서 확인한다.

## 4.3.2의 권고별 수정판과 업무 확인표

[v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L83-L84)이 가져오는 [센터 BOM `org.springframework.integration:spring-integration-bom:5.5.20-egov.2`](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/5.5.20-egov.2/spring-integration-bom-5.5.20-egov.2.pom)이 기준이다. [관리 모듈](../compatibility/bom.csv) 37개 중 아래 8종은 `spring-integration-`을 생략했다. [모듈별 질문](line43.md)과 [조건표](integration.csv)의 `(cve, 4.3.2)`로 실제 사용하는 기능을 먼저 가린다.

날짜는 **권고 공개일**이다. 각 Spring 원문의 `Availability`에서 5.5는 `Enterprise Support Only`, 공개판은 `OSS`만 옮겼다. 원본 구간의 상한은 11월 9건이 `5.5.22`, 12월 2건이 `5.5.23`이다. 하한은 MGET `5.5.0`, MQTT `5.5.5`만 명시됐다. 이 구간은 센터 수정본에 대한 판정이 아니다.

| Spring 권고 | 공개일 | 모듈 | 5.5 구독 | OSS | 변경 전후 비교할 정상 업무 결과 |
| --- | --- | --- | --- | --- | --- |
| [CVE-2026-59443](https://spring.io/security/cve-2026-59443/) | 2026-11-19 | `core` | 5.5.23 | 7.1.3 / 7.0.8 | 리액티브 집계의 업무 그룹별 건수와 완료 시점 |
| [CVE-2026-59381](https://spring.io/security/cve-2026-59381/) | 2026-11-19 | `file` | 5.5.23 | 7.1.3 / 7.0.8 | MGET 파일 목록과 지정 루트 아래의 실제 저장 위치 |
| [CVE-2026-59416](https://spring.io/security/cve-2026-59416/) | 2026-11-19 | `ftp` | 5.5.23 | 7.1.3 / 7.0.8 | FTP·FTPS 송신 파일명과 전송 후 권한 |
| [CVE-2026-59444](https://spring.io/security/cve-2026-59444/) | 2026-11-19 | `redis` | 5.5.23 | 7.1.3 / 7.0.8 | Redis 큐의 기존 요청·응답 직렬화 형식과 복원 값 |
| [CVE-2026-59363](https://spring.io/security/cve-2026-59363/) | 2026-11-19 | `mqtt` | 5.5.23 | 7.1.3 / 7.0.8 | MQTT v5 구독별 업무 속성과 수신 헤더의 대응 |
| [CVE-2026-59364](https://spring.io/security/cve-2026-59364/) | 2026-11-19 | `ftp` | 5.5.23 | 7.1.3 / 7.0.8 | FTPS 연계처별 인증서 신뢰 체인·호스트명 확인과 정상 접속 |
| [CVE-2026-59365](https://spring.io/security/cve-2026-59365/) | 2026-11-19 | `amqp` | 5.5.23 | 7.1.3 / 7.0.8 | AMQP 요청 헤더와 내부 응답·오류 채널 연결 |
| [CVE-2026-59438](https://spring.io/security/cve-2026-59438/) | 2026-11-19 | `mongodb` | 5.5.23 | 7.1.3 / 7.0.8 | MongoDB 저장소 초기화 후 등록한 업무 형식의 메시지 복원 |
| [CVE-2026-59405](https://spring.io/security/cve-2026-59405/) | 2026-11-19 | `xmpp` | 5.5.23 | 7.1.3 / 7.0.8 | XMPP의 TLS 필수 설정과 정상 로그인·송수신 |
| [CVE-2026-123882](https://spring.io/security/cve-2026-123882/) | 2026-12-17 | `core` | 5.5.24 | 7.2.1 / 7.1.4 / 7.0.9 | JSON 업무 배열·제네릭 컬렉션의 원소 타입과 값 |
| [CVE-2026-59494](https://spring.io/security/cve-2026-59494/) | 2026-12-17 | `core` | 5.5.24 | 7.2.1 / 7.1.4 / 7.0.9 | 내장 헤더의 허용 패키지별 업무 타입 복원 |

## 센터 조치와 이전 권고를 구분하는 기준

[2026-11-17 공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972) 2절의 [4.3.2 Integration 이력](../history/official.csv)은 아래 **4건**이다. [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)의 [추가 3건](../history/faq.csv)은 `egov.2`와 일치한다. [보관 원문 대조](../history/reconciliation.md)에서 위 11건과 같은 번호는 없다. 아래 번호는 모두 `CVE-2026-` 뒤의 숫자다.

- `egov.1`: [59324](https://spring.io/security/cve-2026-59324/)는 `fluxTransform` 이력으로, 이번 리액티브 집계와 다른 단계다.
- `egov.2`: [47856](https://spring.io/security/cve-2026-47856/) JSON 변환, [59322](https://spring.io/security/cve-2026-59322/) 내장 헤더 매퍼, [59292](https://spring.io/security/cve-2026-59292/) 메타데이터 파일이다. 앞의 두 기능이 12월 권고와 겹쳐도 이전 이력으로 새 권고의 반영을 판단하지 않는다.

네 권고의 Spring 공개일은 2026-08-20, 수정판은 5.5.22(구독), 7.1.1·7.0.6(OSS)이다. **같은 수정판에 실린 권고 전체가 센터 조치 목록인 것은 아니다.** [이전 권고 원장](../advisories/prior.csv)의 4.3.2 반영 여부 확인 6건 중 [Syslog](https://spring.io/security/cve-2026-47859/)·[UDP](https://spring.io/security/cve-2026-47861/)·[HTTP](https://spring.io/security/cve-2026-47864/)·[JMS](https://spring.io/security/cve-2026-47880/)·[스크립트](https://spring.io/security/cve-2026-59321/) 5건도 같은 공개일·수정판이다. 나머지 [파일 동기화](https://spring.io/security/cve-2026-40987/)는 2026-06-10 공개, 5.5.21(구독), 7.0.5·6.5.9(OSS)로 이번 MGET과 구분한다. 공지에 없다는 이유로 미조치로 세지 않는다.

## 4.3.2에서 실제로 선택된 모듈

**Batch 시험에 들어온 Integration JAR은 `core` 한 종이다.** [루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L353-L386)은 Integration BOM을 가져오고 Batch 버전을 관리한다. [bat.core](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Batch/org.egovframe.rte.bat.core/pom.xml#L162-L235)는 `spring-batch-integration`과 `spring-integration-core`를 **둘 다 직접** 선언한다. 두 경로에서 `spring-messaging`을 제외하고 다시 직접 선언한다. 따라서 [Boot 2.7.18](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/2.7.18/spring-boot-dependencies-2.7.18.pom)이나 Batch가 지정한 원본 `5.5.20`만으로 실행 버전을 결정할 수 없다.

[원본](../verification/runtime/tests43.md)과 [시험 수정·서버 대조군](../contribution/phase10.md)의 Surefire `TEST-*.xml`에서 `java.class.path`를 비교했다. 원본 156개 중 13개, 대조군 180개 중 13개에 `spring-integration-*`가 있었고 모두 `bat.core` 보고서였다. 두 실행에서 아래 버전은 같았다. **보고서 수는 메시지 흐름 실행 건수가 아니다.** 다른 업무 앱의 어댑터 사용 여부도 이 자료로 판단하지 않는다.

| 경로 | 의존 모듈의 POM 선언 | 시험 클래스 경로 |
| --- | --- | --- |
| [Batch Integration 4.3.10](https://repo.maven.apache.org/maven2/org/springframework/batch/spring-batch-integration/4.3.10/spring-batch-integration-4.3.10.pom) → Integration Core | 5.5.20 | [5.5.20-egov.2](../artifacts/checksums.csv#L109) |
| [센터 Core](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-core/5.5.20-egov.2/spring-integration-core-5.5.20-egov.2.pom) → Messaging · Retry · Reactor Core | 5.3.31 · 1.3.4 · 3.4.34 | 5.3.39-egov.2 · 1.3.4 · 3.4.41-egov.2 |
| [bat.core 직접 선언](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Batch/org.egovframe.rte.bat.core/pom.xml#L324-L341) → Jackson Databind | 루트 관리 | 2.18.12 |

## 공개 전환안: Batch 선언과 Boot 관리값의 차이

[두 공개 조합](../compatibility/upgrade.md)은 **관리값과 발행 POM** 대조다. 아래 셋째 열은 Batch가 요청한 값, 넷째 열은 소비자가 Boot BOM을 적용할 때의 기준이다. 4.3.2를 이 조합으로 빌드한 결과가 아니다.

| Boot | Batch BOM | `spring-batch-integration` → Core / Messaging | Boot 관리 Core / Messaging | 해당 Core의 Reactor Core 의존성 |
| --- | --- | --- | --- | --- |
| [4.1.3](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.3/spring-boot-dependencies-4.1.3.pom) | [6.0.6](https://repo.maven.apache.org/maven2/org/springframework/batch/spring-batch-bom/6.0.6/spring-batch-bom-6.0.6.pom) | [7.0.7 / 7.0.10](https://repo.maven.apache.org/maven2/org/springframework/batch/spring-batch-integration/6.0.6/spring-batch-integration-6.0.6.pom) | [7.1.3 / 7.0.11](https://repo.maven.apache.org/maven2/org/springframework/integration/spring-integration-core/7.1.3/spring-integration-core-7.1.3.pom) | 3.8.9 |
| [4.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom) | [6.0.7](https://repo.maven.apache.org/maven2/org/springframework/batch/spring-batch-bom/6.0.7/spring-batch-bom-6.0.7.pom) | [7.0.9 / 7.0.12](https://repo.maven.apache.org/maven2/org/springframework/batch/spring-batch-integration/6.0.7/spring-batch-integration-6.0.7.pom) | [7.1.4 / 7.0.12](https://repo.maven.apache.org/maven2/org/springframework/integration/spring-integration-core/7.1.4/spring-integration-core-7.1.4.pom) | 3.8.10 |

두 Batch POM에서 Integration JMS·JDBC는 선택 의존성이다. 7.1.3은 11월 9건, 7.1.4는 12월 2건의 표기와 일치한다. 앞선 수정의 포함 여부는 별도 근거가 필요하다. [지원표](../compatibility/support.md)상 Integration 7.0.x의 OSS 종료 월은 2026-12, 7.1.x는 2027-07이다. [Boot 4.2.1](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.2.1/spring-boot-dependencies-4.2.1.pom)의 7.2.1은 이번 두 조합 밖이다.

### 단일 JAR 교체를 막는 차이

[센터와 공개 Core JAR](../compatibility/upgrade.md)의 `channel.DirectChannel`·`channel.QueueChannel`·`router.RecipientListRouter` 경로는 같지만 클래스 주 버전은 **52 → 61**이다. Java 8에서는 읽을 수 없다. 양쪽 공개 BOM의 관리 모듈 43종 중 34종만 기존과 공통이다. 기존에만 있던 세 모듈은 다음과 같이 공식 전환 안내에서도 제거를 명시한다.

- [6.0](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-5.x-to-6.0-Migration-Guide): `rmi`는 REST 등으로 호출 계약을 다시 정한다. `gemfire`는 소스가 Extensions로 옮겨졌으며 대상 BOM이 대체 모듈을 제공하지 않는다.
- [6.3](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-6.2-to-6.3-Migration-Guide): `security` 대신 `org.springframework.security:spring-security-messaging`의 컨텍스트 전달 인터셉터를 검토한다. 채널 인가 규칙은 별도로 `AuthorizationChannelInterceptor`에 대응시킨다.

두 대상 Core JAR 모두 `dsl.IntegrationFlows`와 `handler.advice.RetryStateGenerator`가 없었다. `handler.GenericHandler`와 `transformer.GenericTransformer`는 `core` 패키지에 있다. 실제 사용하는 코드와 설정에서만 다음 변경을 적용한다.

| 공식 안내 | 소비자 변경과 비교 항목 |
| --- | --- |
| [6.0](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-5.x-to-6.0-Migration-Guide) | Java 17 이상과 관련 `javax` → `jakarta` 전환. `IntegrationFlows.from` → `IntegrationFlow.from`. SFTP 목록 `ChannelSftp.LsEntry` → `SftpClient.DirEntry`, XMPP 매퍼 `Message` → `MessageBuilder`. 집계 결과가 개별 메시지인지 단일 컬렉션인지 확인한다. |
| [7.0](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-6.x-to-7.0-Migration-Guide) | `RequestHandlerRetryAdvice`에 Spring Core `RetryPolicy`를 쓰고 상태 키는 `stateKeyFunction`으로 지정한다. 재시도 횟수와 최종 오류 채널을 대조한다. Jackson 3 전환 시 날짜·기간 형식과 기존 메시지 복원을 확인한다. |
| [7.1](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-7.0-to-7.1-Migration-Guide) | MQTT v5 사용자 변환기는 수신 `fromMessage`, 송신 `toMessage`로 맞추고 양방향 본문·헤더를 대조한다. |

## 유지안과 재검토 조건 · HOLD

1. **센터판 유지:** `5.5.20-egov.2`를 비교 기준으로 보존한다. [원본과 Core 소스가 달라](../upstream/integration.md) `5.5.20` 복귀는 수정안이 아니다. 후속 공지의 대상 번호를 태그·BOM·수정 커밋·빌드 입력·배포 JAR SHA-256과 연결할 때 다시 검토한다.
2. **5.5 구독 유지:** `5.5.23`은 12월 두 건의 원문 범위에 든다. `5.5.24`의 이전 수정 포함 내역, 센터판·Batch 혼용 지원과 취득·사용 권한을 공급자가 확인해야 비교한다. 구독판은 입수·실행하지 않았다.
3. **공개 전환:** [Boot 전환 기준](boot.md)에 따라 같은 소비자의 유효 POM·해결 트리·배포 JAR에서 Core·Messaging·Batch와 실제 어댑터를 대조한다. 격리 환경에서 변경 전후 컴파일·기동, [기본 메시지 시험](../verification/src/test/java/org/egovframe/backport/IntegrationTest.java)의 순서·헤더·라우팅·응답 및 위 업무별 결과를 비교한다. JDBC 저장소 사용 시 `INT_MESSAGE_GROUP.GROUP_CONDITION`과 `INT_MESSAGE`·`INT_CHANNEL_MESSAGE`의 `MESSAGE_CONTENT` 이행, 기존 데이터 재조회와 구버전 복구까지 확인한다. 자료가 빠지거나 결과가 다르면 후보로 넘기지 않는다.
