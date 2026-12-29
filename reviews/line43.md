# 4.3.2 공개 권고 검토 자료

**공식 조치:** [센터 공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)의 4.3.2 이력은 이전 `egov.1` 15건, `egov.2` 41건, 의존성 버전 변경 1건이다. [공지·FAQ 대조](../history/reconciliation.md)와 [공식 목록](../history/official.csv)을 기준으로 한다.

**별도 확인:** 아래 31건은 [권고 대조표](../advisories/egov.3.csv)의 4.3.2 후보다. CVE는 Spring 원문, 모듈은 [BOM 관리 좌표](../compatibility/bom.csv)에 연결된다. 구간과 수정판은 공급자의 같은 계열 표기이며 수정판은 모두 `enterprise`다. `이전`은 하한을 특정하지 않은 표기다. 센터의 반영 여부나 설치 환경의 노출을 뜻하지 않는다.

[태그별 좌표](../artifacts/coordinates.csv)의 `v4.3.2-Final`을 기준으로 각 절의 그룹과 버전을 모듈마다 적용한다. 담당자는 배포 의존성 명세에서 선택 버전과 재정의 여부를 확인하고, 질문별로 설정·설계 문서의 위치와 미확인 사항을 구분해 제시한다. 비밀값은 제외한다. [독립 검토와 결정 기록](README.md)은 별도다.

## Spring Framework · 16건

[원본 BOM `org.springframework:spring-framework-bom:5.3.39-egov.2`](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/5.3.39-egov.2/spring-framework-bom-5.3.39-egov.2.pom) · [사용 조건과 확인 자료](framework.csv)

| 공급자 원문 | 관리 모듈 | 구간 → 수정판 | 담당자 확인 질문 |
| --- | --- | --- | --- |
| [CVE-2026-123897](https://spring.io/security/cve-2026-123897/) | [`spring-context`](../compatibility/bom.csv#L5) | 5.3.0–5.3.51 → 5.3.52 | 직접 필드 접근을 켠 `@InitBinder`의 허용 필드에 배열·List가 있는가? |
| [CVE-2026-59374](https://spring.io/security/cve-2026-59374/) | [`spring-beans`](../compatibility/bom.csv#L4) | 5.3.0–5.3.50 → 5.3.51 | 중첩 속성·맵 키·인덱스 제한이 정확한 이름에만 의존하는가? 추가 허용·금지 규칙은 무엇인가? |
| [CVE-2026-59496](https://spring.io/security/cve-2026-59496/) | [`spring-core`](../compatibility/bom.csv#L8) | 5.3.0–5.3.51 → 5.3.52 | 공통·개별 바인더의 허용·금지 패턴 중 한 패턴에 별표가 둘 이상인가? |
| [CVE-2026-123889](https://spring.io/security/cve-2026-123889/) | [`spring-webmvc`](../compatibility/bom.csv#L22) | 5.3.0–5.3.51 → 5.3.52 | `AbstractPdfStamperView` 하위 뷰 이름을 고정하는가, 요청 경로로 정하는가? |
| [CVE-2026-123896](https://spring.io/security/cve-2026-123896/) | [`spring-context-support`](../compatibility/bom.csv#L7) | 5.3.0–5.3.51 → 5.3.52 | 외부 입력이 표시 데이터가 아니라 `SpringTemplateLoader`가 찾는 FreeMarker 뷰 이름을 정하는가? |
| [CVE-2026-59389](https://spring.io/security/cve-2026-59389/) | [`spring-web`](../compatibility/bom.csv#L20) | 5.3.0–5.3.50 → 5.3.51 | WebFlux 연계도에서 외부 multipart를 파싱·검사한 뒤 같은 요청을 다른 서비스로 중계하는가? |
| [CVE-2026-59390](https://spring.io/security/cve-2026-59390/) | [`spring-websocket`](../compatibility/bom.csv#L23), [`spring-webflux`](../compatibility/bom.csv#L21) | 5.3.0–5.3.50 → 5.3.51 | `WebSocketHttpRequestHandler`를 직접 등록한 매핑에는 어떤 Origin 검사가 있는가? |
| [CVE-2026-59391](https://spring.io/security/cve-2026-59391/) | [`spring-messaging`](../compatibility/bom.csv#L14) | 5.3.0–5.3.50 → 5.3.51 | 외부 STOMP 릴레이 목적지별 전송·구독 권한은 어느 메시지 인가 규칙에 있는가? |
| [CVE-2026-59392](https://spring.io/security/cve-2026-59392/) | [`spring-messaging`](../compatibility/bom.csv#L14) | 5.3.0–5.3.50 → 5.3.51 | SockJS를 켠 STOMP 엔드포인트에서 사용자별 알림을 보내는가? |
| [CVE-2026-59393](https://spring.io/security/cve-2026-59393/) | [`spring-webflux`](../compatibility/bom.csv#L21) | 5.3.0–5.3.50 → 5.3.51 | WebFlux 요청·응답별로 Aalto XML 디코더를 쓰는가? 각 메모리 한도는 얼마인가? |
| [CVE-2026-59398](https://spring.io/security/cve-2026-59398/) | [`spring-web`](../compatibility/bom.csv#L20), [`spring-webflux`](../compatibility/bom.csv#L21) | 5.3.0–5.3.50 → 5.3.51 | 매개변수로 미디어 유형을 협상하는가? MVC에서는 등록된 확장자로 제한하는가? |
| [CVE-2026-59430](https://spring.io/security/cve-2026-59430/) | [`spring-expression`](../compatibility/bom.csv#L9) | 5.3.0–5.3.50 → 5.3.51 | 외부 SpEL을 평가하는 `SimpleEvaluationContext`에 기본 변환기가 직접 또는 사용자 정의 서비스로 등록되는가? |
| [CVE-2026-59431](https://spring.io/security/cve-2026-59431/) | [`spring-expression`](../compatibility/bom.csv#L9) | 5.3.0–5.3.50 → 5.3.51 | 사용자가 값뿐 아니라 SpEL 식을 편집하는가? 연산 한도 변경 시 유지해야 할 정상 업무식은 무엇인가? |
| [CVE-2026-59451](https://spring.io/security/cve-2026-59451/) | [`spring-webmvc`](../compatibility/bom.csv#L22), [`spring-webflux`](../compatibility/bom.csv#L21) | 5.3.0–5.3.51 → 5.3.52 | 정적 리소스 경로별 `VersionResourceResolver` 전략은 콘텐츠 기반인가, 고정 버전인가? |
| [CVE-2026-59495](https://spring.io/security/cve-2026-59495/) | [`spring-core`](../compatibility/bom.csv#L8), [`spring-web`](../compatibility/bom.csv#L20) | 5.3.0–5.3.51 → 5.3.52 | CORS·WebSocket·SockJS 허용 출처 중 개별 패턴 안에 별표가 둘 이상인가? |
| [CVE-2026-59429](https://spring.io/security/cve-2026-59429/) | [`spring-web`](../compatibility/bom.csv#L20) | 5.3.0–5.3.50 → 5.3.51 | `PathPattern` 경로 변수에 지정한 정규식별로 기존 성능 검토 기록이 있는가? |

## Spring Security · 4건

[원본 BOM `org.springframework.security:spring-security-bom:5.8.16-egov.2`](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/5.8.16-egov.2/spring-security-bom-5.8.16-egov.2.pom) · [사용 조건과 확인 자료](security.csv)

| 공급자 원문 | 관리 모듈 | 구간 → 수정판 | 담당자 확인 질문 |
| --- | --- | --- | --- |
| [CVE-2026-59331](https://spring.io/security/cve-2026-59331/) | [`spring-security-rsocket`](../compatibility/bom.csv#L39) | 5.8.0–5.8.28 → 5.8.29 | RSocket 접속 정책상 허용된 경로에서 `AuthenticationPayloadInterceptor`가 기본 Basic 변환기를 쓰는가? |
| [CVE-2026-59273](https://spring.io/security/cve-2026-59273/) | [`spring-security-web`](../compatibility/bom.csv#L43) | 5.8.0–5.8.28 → 5.8.29 | 외부 바인딩을 허용한 `ELRequestMatcher` 속성의 식을 실제 요청 매칭 규칙에서 평가하는가? |
| [CVE-2026-59400](https://spring.io/security/cve-2026-59400/) | [`spring-security-oauth2-client`](../compatibility/bom.csv#L33) | 5.8.0–5.8.28 → 5.8.29 | 비밀값이 있는 `ClientRegistration`을 식별자 대신 통째로 문자열화하는 로그·예외 서식이 있는가? |
| [CVE-2026-59329](https://spring.io/security/cve-2026-59329/) | [`spring-security-core`](../compatibility/bom.csv#L28) | 5.8.0–5.8.28 → 5.8.29 | 리액티브 로그인 경로의 암호 인증 관리자가 `AbstractUserDetailsReactiveAuthenticationManager` 하위 타입인가? |

## Spring Integration · 11건

[원본 BOM `org.springframework.integration:spring-integration-bom:5.5.20-egov.2`](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/5.5.20-egov.2/spring-integration-bom-5.5.20-egov.2.pom) · [사용 조건과 확인 자료](integration.csv)

| 공급자 원문 | 관리 모듈 | 구간 → 수정판 | 담당자 확인 질문 |
| --- | --- | --- | --- |
| [CVE-2026-123882](https://spring.io/security/cve-2026-123882/) | [`spring-integration-core`](../compatibility/bom.csv#L45) | 이전–5.5.23 → 5.5.24 | JSON 타입 식별자를 누가 지정하며 신뢰 패키지 정책은 배열 원소·제네릭 인수를 어떻게 제한하는가? |
| [CVE-2026-59443](https://spring.io/security/cve-2026-59443/) | [`spring-integration-core`](../compatibility/bom.csv#L45) | 이전–5.5.22 → 5.5.23 | `FluxAggregatorMessageHandler`가 기본 크기를 쓸 때 `correlationId`와 `sequenceSize`를 외부 발신자가 정하는가? |
| [CVE-2026-59494](https://spring.io/security/cve-2026-59494/) | [`spring-integration-core`](../compatibility/bom.csv#L45) | 이전–5.5.23 → 5.5.24 | 외부 수신 채널의 `EmbeddedHeadersJsonMessageMapper`가 기본 신뢰 패키지를 쓰는가? 하위 패키지 정책은 무엇인가? |
| [CVE-2026-59381](https://spring.io/security/cve-2026-59381/) | [`spring-integration-file`](../compatibility/bom.csv#L48) | 5.5.0–5.5.22 → 5.5.23 | FTP·SFTP·SMB의 MGET 로컬 저장 경로 식에서 원격 측의 `#remoteDirectory`를 참조하는가? |
| [CVE-2026-59416](https://spring.io/security/cve-2026-59416/) | [`spring-integration-ftp`](../compatibility/bom.csv#L49) | 이전–5.5.22 → 5.5.23 | FTP·FTPS 송신에 `chmod`를 쓰는 경우 원격 파일명·경로 식의 입력은 누가 정하는가? |
| [CVE-2026-59444](https://spring.io/security/cve-2026-59444/) | [`spring-integration-redis`](../compatibility/bom.csv#L63) | 이전–5.5.22 → 5.5.23 | 기본 Java 직렬화기로 읽는 Redis 요청·응답 목록별로 외부 쓰기 권한이 있는가? |
| [CVE-2026-59363](https://spring.io/security/cve-2026-59363/) | [`spring-integration-mqtt`](../compatibility/bom.csv#L61) | 5.5.5–5.5.22 → 5.5.23 | MQTT v5 기본 매퍼의 `inboundHeaderNames`는 발행자 속성 중 응답·오류 채널 이름도 옮기는가? |
| [CVE-2026-59364](https://spring.io/security/cve-2026-59364/) | [`spring-integration-ftp`](../compatibility/bom.csv#L49) | 이전–5.5.22 → 5.5.23 | `DefaultFtpsSessionFactory`의 인증서 체인 검증용 `TrustManager`와 호스트명 검증 설정은 각각 무엇인가? |
| [CVE-2026-59365](https://spring.io/security/cve-2026-59365/) | [`spring-integration-amqp`](../compatibility/bom.csv#L44) | 이전–5.5.22 → 5.5.23 | AMQP 수신부의 기본 요청 헤더 패턴이 `replyChannel`·`errorChannel`까지 복사하는가? |
| [CVE-2026-59438](https://spring.io/security/cve-2026-59438/) | [`spring-integration-mongodb`](../compatibility/bom.csv#L60) | 이전–5.5.22 → 5.5.23 | `MongoDbMessageStore`의 `ErrorMessage` 허용 규칙은 초기화 전인가, 이후 `addAllowedPatterns()`로 등록하는가? |
| [CVE-2026-59405](https://spring.io/security/cve-2026-59405/) | [`spring-integration-xmpp`](../compatibility/bom.csv#L78) | 이전–5.5.22 → 5.5.23 | `XmppConnectionFactoryBean`에 별도 연결 구성을 주는가? 기본 선택적 STARTTLS와 연계 규격의 요구가 일치하는가? |
