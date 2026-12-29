# 5.1.0-Beta-2 문서 대조표

[권고 원장](../advisories/egov.3.csv)의 `decision_51`이 기존 BOM 백포팅 후보인 38건이다. **단독**은 두 실행환경 중 이 계열만 후보인 7건이다. 공통 31건도 4.3.2의 판단을 옮기지 않는다. [Boot 지원 경로](boot.md)는 별도다.

- 각 절의 태그 POM에서 관리 버전을 찾고, 센터 BOM에서 표의 `artifactId`를 [좌표표](../compatibility/bom.csv)와 대조한다. 여러 모듈은 각각 확인한다. BOM에 있어도 배포·사용 여부는 알 수 없다.
- CVE 링크는 Spring 원문이다. **범위 → 수정판**은 `-egov.2`를 제외한 숫자 버전과 대조한 같은 계열의 공개 범위(양 끝 포함)와 Spring **enterprise** 수정판이다. 센터판의 반영 여부나 교체 권고가 아니다.
- 질문에 답할 때는 배포 의존성 명세와 표에 지정한 문서의 절을 구분해 [검토 PR](README.md#한-건을-맡고-승인하기)에 남긴다. 자료가 없으면 미확인으로 구분한다. 이 표는 노출 판정이나 [상태 기록](decisions.csv)이 아니다.

**기존 발표와 구분:** [센터 2026-11-17 공지 1절](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)의 이 계열 40건은 `egov.1` 8건, `egov.2` 31건, Jackson 버전 변경 1건이다. 예컨대 CVE-2026-59270은 `egov.1` 발표 항목으로 아래 Security 4건에 더하지 않는다. [공지와 FAQ의 차이](../history/README.md)는 별도 관리하며, 공지에 없다는 이유로 미조치로 분류하지 않는다.

## Spring Framework · 19건

[태그 POM 73행](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/pom.xml#L73) · [6.2.19-egov.2 BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom) · `org.springframework` · [구성 담당자용 조건표](framework.csv)

| Spring 원문 | BOM 모듈 | 범위 → 수정판 | 확인 질문 |
| --- | --- | --- | --- |
| [CVE-2026-123897](https://spring.io/security/cve-2026-123897/) | [`spring-context`](../compatibility/bom.csv#L84) | 6.2.0~6.2.21 → 6.2.22 | `initDirectFieldAccess`를 쓰는 바인더의 외부 입력 허용 필드에 배열이나 List가 있는가? |
| [CVE-2026-59374](https://spring.io/security/cve-2026-59374/) | [`spring-beans`](../compatibility/bom.csv#L83) | 6.2.0~6.2.20 → 6.2.21 | 중첩 속성·맵 키·목록 인덱스를 정확 일치 금지나 제한적 허용으로만 제외하는가? 와일드카드 금지나 더 엄격한 허용 규칙도 있는가? |
| [CVE-2026-59496](https://spring.io/security/cve-2026-59496/) | [`spring-core`](../compatibility/bom.csv#L87) | 6.2.0~6.2.21 → 6.2.22 | MVC·WebFlux의 요청 객체별 공통·개별 바인더에서 허용 또는 금지 패턴 하나에 별표가 둘 이상인가? |
| [CVE-2026-123889](https://spring.io/security/cve-2026-123889/) | [`spring-webmvc`](../compatibility/bom.csv#L102) | 6.2.0~6.2.21 → 6.2.22 | MVC 뷰 등록표의 `AbstractPdfStamperView` 하위 뷰 이름이 고정값인가, 요청 경로로 결정되는가? |
| [CVE-2026-123896](https://spring.io/security/cve-2026-123896/) | [`spring-context-support`](../compatibility/bom.csv#L86) | 6.2.0~6.2.21 → 6.2.22 | 외부 입력이 표시 데이터가 아니라 뷰 이름을 정하며 FreeMarker가 `SpringTemplateLoader`로 이를 찾는가? |
| [CVE-2026-59389](https://spring.io/security/cve-2026-59389/) | [`spring-web`](../compatibility/bom.csv#L100) | 6.2.0~6.2.20 → 6.2.21 | 파일 연계도에서 WebFlux가 외부 multipart 요청을 파싱·검사한 뒤 하위 서비스로 중계하는가? |
| [CVE-2026-59390](https://spring.io/security/cve-2026-59390/) | [`spring-websocket`](../compatibility/bom.csv#L103), [`spring-webflux`](../compatibility/bom.csv#L101) | 6.2.0~6.2.20 → 6.2.21 | 레지스트리 없이 `WebSocketHttpRequestHandler`를 직접 등록한 매핑에 별도 Origin 검사가 있는가? |
| [CVE-2026-59391](https://spring.io/security/cve-2026-59391/) | [`spring-messaging`](../compatibility/bom.csv#L94) | 6.2.0~6.2.20 → 6.2.21 | 외부 STOMP 브로커 릴레이의 목적지별 전송·구독 권한을 Spring Security 메시지 규칙으로 제한하는가? |
| [CVE-2026-59392](https://spring.io/security/cve-2026-59392/) | [`spring-messaging`](../compatibility/bom.csv#L94) | 6.2.0~6.2.20 → 6.2.21 | SockJS를 켠 STOMP 엔드포인트에서 `convertAndSendToUser` 등 개인 대상 알림을 보내는가? |
| [CVE-2026-59393](https://spring.io/security/cve-2026-59393/) | [`spring-webflux`](../compatibility/bom.csv#L101) | 6.2.0~6.2.20 → 6.2.21 | WebFlux 서버 요청·클라이언트 응답별 XML 디코더가 Aalto를 쓰는가? 각 `maxInMemorySize`는 얼마인가? |
| [CVE-2026-59394](https://spring.io/security/cve-2026-59394/) 단독 | [`spring-webmvc`](../compatibility/bom.csv#L102), [`spring-webflux`](../compatibility/bom.csv#L101) | 6.2.0~6.2.20 → 6.2.21 | `UrlHandlerFilter`가 끝 슬래시를 제거하는 경로에서 내부 래핑 대신 리다이렉트를 쓰는가? |
| [CVE-2026-59398](https://spring.io/security/cve-2026-59398/) | [`spring-web`](../compatibility/bom.csv#L100), [`spring-webflux`](../compatibility/bom.csv#L101) | 6.2.0~6.2.20 → 6.2.21 | 콘텐츠 협상에 쿼리 매개변수를 쓰는가? MVC는 `useRegisteredExtensionsOnly`로 등록 확장자에 한정하는가? |
| [CVE-2026-59418](https://spring.io/security/cve-2026-59418/) 단독 | [`spring-core`](../compatibility/bom.csv#L87) | 6.2.0~6.2.20 → 6.2.21 | WebFlux가 요청을 줄 단위 문자열 스트림으로 읽을 때 코덱 `maxInMemorySize`가 프로토콜별 Reactor Netty 서버 버퍼보다 작은가? |
| [CVE-2026-59419](https://spring.io/security/cve-2026-59419/) 단독 | [`spring-web`](../compatibility/bom.csv#L100), [`spring-webflux`](../compatibility/bom.csv#L101) | 6.2.0~6.2.20 → 6.2.21 | 외부 지정 비표준 HTTP 메서드를 허용하는 클라이언트가 `ObservationRegistry`·Micrometer 지표와 기본 `ClientRequestObservationConvention`을 함께 쓰는가? |
| [CVE-2026-59430](https://spring.io/security/cve-2026-59430/) | [`spring-expression`](../compatibility/bom.csv#L89) | 6.2.0~6.2.20 → 6.2.21 | 사용자 SpEL을 평가하는 `SimpleEvaluationContext`에 기본 타입 변환기나 `DefaultConversionService`의 기본 변환기가 포함되는가? |
| [CVE-2026-59431](https://spring.io/security/cve-2026-59431/) | [`spring-expression`](../compatibility/bom.csv#L89) | 6.2.0~6.2.20 → 6.2.21 | 업무 규칙 편집자가 값뿐 아니라 SpEL 식 자체를 정하는가? 연산 한도와 기존 식의 호환 기준은 무엇인가? |
| [CVE-2026-59451](https://spring.io/security/cve-2026-59451/) | [`spring-webmvc`](../compatibility/bom.csv#L102), [`spring-webflux`](../compatibility/bom.csv#L101) | 6.2.0~6.2.21 → 6.2.22 | 정적 리소스 경로별 `VersionResourceResolver`가 고정 버전 대신 콘텐츠 기반 전략이나 그 하위 구현을 쓰는가? |
| [CVE-2026-59495](https://spring.io/security/cve-2026-59495/) | [`spring-core`](../compatibility/bom.csv#L87), [`spring-web`](../compatibility/bom.csv#L100) | 6.2.0~6.2.21 → 6.2.22 | 전역 CORS·`@CrossOrigin`·WebSocket·SockJS의 개별 허용 출처 패턴 안에 별표가 둘 이상인가? |
| [CVE-2026-59429](https://spring.io/security/cve-2026-59429/) | [`spring-web`](../compatibility/bom.csv#L100) | 6.2.0~6.2.20 → 6.2.21 | MVC·WebFlux 또는 직접 등록한 `PathPatternParser`의 경로 변수 정규식에 과도한 역추적 관련 성능 검토 기록이 있는가? |

## Spring Security · 4건

[태그 POM 74행](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/pom.xml#L74) · [6.5.11-egov.2 BOM](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/6.5.11-egov.2/spring-security-bom-6.5.11-egov.2.pom) · `org.springframework.security` · [인증·인가 담당자용 조건표](security.csv)

| Spring 원문 | BOM 모듈 | 범위 → 수정판 | 확인 질문 |
| --- | --- | --- | --- |
| [CVE-2026-59331](https://spring.io/security/cve-2026-59331/) | [`spring-security-rsocket`](../compatibility/bom.csv#L117) | 6.5.0~6.5.12 → 6.5.13 | 접속을 허용한 RSocket 서비스의 `AuthenticationPayloadInterceptor`가 기본 `BasicAuthenticationPayloadExchangeConverter`를 그대로 쓰는가? |
| [CVE-2026-59273](https://spring.io/security/cve-2026-59273/) | [`spring-security-web`](../compatibility/bom.csv#L121) | 6.5.0~6.5.12 → 6.5.13 | 외부 입력 허용 필드에 `ELRequestMatcher` 타입 속성이 있고 요청 매칭 규칙이 그 SpEL 식을 평가하는가? |
| [CVE-2026-59400](https://spring.io/security/cve-2026-59400/) | [`spring-security-oauth2-client`](../compatibility/bom.csv#L113) | 6.5.0~6.5.12 → 6.5.13 | 비밀값을 설정한 OAuth2·OIDC 등록의 로그·예외 서식에서 식별자 대신 `ClientRegistration` 전체를 문자열로 바꾸는가? |
| [CVE-2026-59329](https://spring.io/security/cve-2026-59329/) | [`spring-security-core`](../compatibility/bom.csv#L108) | 6.5.0~6.5.12 → 6.5.13 | 접근 정책상 허용된 로그인 경로의 이름·암호 인증에 `AbstractUserDetailsReactiveAuthenticationManager` 하위 타입이 연결되는가? |

## Spring Integration · 15건

[태그 POM 79행](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/pom.xml#L79) · [6.5.10-egov.2 BOM](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/6.5.10-egov.2/spring-integration-bom-6.5.10-egov.2.pom) · `org.springframework.integration` · [메시지 연계 담당자용 조건표](integration.csv)

| Spring 원문 | BOM 모듈 | 범위 → 수정판 | 확인 질문 |
| --- | --- | --- | --- |
| [CVE-2026-123882](https://spring.io/security/cve-2026-123882/) | [`spring-integration-core`](../compatibility/bom.csv#L125) | 6.5.0~6.5.12 → 6.5.13 | 입력 타입 식별자로 객체를 복원하는 JSON 매퍼의 신뢰 패키지 정책은 배열 원소·제네릭 인수에 어떤 형식을 허용하는가? |
| [CVE-2026-59443](https://spring.io/security/cve-2026-59443/) | [`spring-integration-core`](../compatibility/bom.csv#L125) | 6.5.0~6.5.11 → 6.5.12 | 기본 집계 크기의 `FluxAggregatorMessageHandler`에서 외부 발신자가 `correlationId`와 `sequenceSize`를 모두 정하는가? |
| [CVE-2026-59494](https://spring.io/security/cve-2026-59494/) | [`spring-integration-core`](../compatibility/bom.csv#L125) | 6.5.0~6.5.12 → 6.5.13 | 외부 수신 채널의 `EmbeddedHeadersJsonMessageMapper`가 기본 신뢰 패키지를 쓰는가? 하위 패키지 허용 범위는 어디까지인가? |
| [CVE-2026-59381](https://spring.io/security/cve-2026-59381/) | [`spring-integration-file`](../compatibility/bom.csv#L129) | 6.5.0~6.5.11 → 6.5.12 | FTP·SFTP·SMB MGET의 `local-directory-expression`이 원격 측에서 관리하는 `#remoteDirectory`를 참조하는가? |
| [CVE-2026-59383](https://spring.io/security/cve-2026-59383/) 단독 | [`spring-integration-jdbc`](../compatibility/bom.csv#L136) | 6.5.0~6.5.11 → 6.5.12 | 외부 쓰기가 가능한 테이블의 `JdbcMessageStore` 빈에서 `addAllowedPatterns()`와 클래스 로더 설정 순서는 어떠한가? 별도 역직렬화기가 있는가? |
| [CVE-2026-59416](https://spring.io/security/cve-2026-59416/) | [`spring-integration-ftp`](../compatibility/bom.csv#L130) | 6.5.0~6.5.11 → 6.5.12 | `chmod`를 쓰는 FTP·FTPS 송신부의 파일명 생성기나 원격 디렉터리 식이 외부 메시지 필드를 참조하는가? |
| [CVE-2026-59444](https://spring.io/security/cve-2026-59444/) | [`spring-integration-redis`](../compatibility/bom.csv#L145) | 6.5.0~6.5.11 → 6.5.12 | Redis 큐 수신부나 게이트웨이 응답부가 외부 쓰기를 허용한 목록을 기본 Java 직렬화기로 읽는가? |
| [CVE-2026-59497](https://spring.io/security/cve-2026-59497/) 단독 | [`spring-integration-http`](../compatibility/bom.csv#L134), [`spring-integration-core`](../compatibility/bom.csv#L125) | 6.5.0~6.5.12 → 6.5.13 | `@EnableControlBusController`로 연 REST 명령을 누가 호출할 수 있으며 요청에 지정된 타입으로 인수를 변환하는가? |
| [CVE-2026-59362](https://spring.io/security/cve-2026-59362/) 단독 | [`spring-integration-sftp`](../compatibility/bom.csv#L148) | 6.5.0~6.5.11 → 6.5.12 | `setKnownHostsResource()`로 지정한 자료의 폐기 절차상 `@revoked`와 같은 키의 기존 일반 항목이 함께 남는가? |
| [CVE-2026-59363](https://spring.io/security/cve-2026-59363/) | [`spring-integration-mqtt`](../compatibility/bom.csv#L143) | 6.5.0~6.5.11 → 6.5.12 | MQTT v5 기본 `MqttHeaderMapper`의 `inboundHeaderNames`가 응답·오류 채널 이름을 포함한 발행자 속성 전체를 옮기는가? |
| [CVE-2026-59364](https://spring.io/security/cve-2026-59364/) | [`spring-integration-ftp`](../compatibility/bom.csv#L130) | 6.5.0~6.5.11 → 6.5.12 | `DefaultFtpsSessionFactory`에 체인 검증용 `TrustManager`를 따로 지정했는가? 호스트명 검증은 어떻게 구성했는가? |
| [CVE-2026-59365](https://spring.io/security/cve-2026-59365/) | [`spring-integration-amqp`](../compatibility/bom.csv#L122) | 6.5.0~6.5.11 → 6.5.12 | AMQP 수신 매퍼의 기본 요청 패턴이 `replyChannel`·`errorChannel`을 포함한 발행자 애플리케이션 헤더 전체를 복사하는가? |
| [CVE-2026-59382](https://spring.io/security/cve-2026-59382/) 단독 | [`spring-integration-zip`](../compatibility/bom.csv#L161) | 6.5.0~6.5.11 → 6.5.12 | ZIP 변환기에 `workDirectory` 지정이 없다면 JVM 임시 영역에 시작 전 기본 작업 디렉터리를 만들 권한은 누구에게 있는가? |
| [CVE-2026-59438](https://spring.io/security/cve-2026-59438/) | [`spring-integration-mongodb`](../compatibility/bom.csv#L142) | 6.5.0~6.5.11 → 6.5.12 | `MongoDbMessageStore` 초기화 뒤 `addAllowedPatterns()`로 `ErrorMessage` 본문 허용 형식을 등록하는가? 컬렉션 쓰기 권한은 누구에게 있는가? |
| [CVE-2026-59405](https://spring.io/security/cve-2026-59405/) | [`spring-integration-xmpp`](../compatibility/bom.csv#L159) | 6.5.0~6.5.11 → 6.5.12 | `XmppConnectionFactoryBean`이 별도 연결 구성 없이 Smack의 기본 선택적 STARTTLS를 쓰는가? 연계 규격은 TLS를 필수로 정하는가? |
