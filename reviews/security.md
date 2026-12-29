# Spring Security 공개 권고 대조

[신규 권고 원장](../advisories/egov.3.csv)에서 `project`가 `Spring Security`인 권고는 **14건**이다. 2026-11-19 공개분 6건 중 4건이 두 실행환경에 공통인 기존 BOM 백포팅 후보이고, 나머지 2건과 2026-12-17 공개분 8건은 두 기준선 모두 권고 버전 범위 밖이다. [사용 조건과 확인 사항](security.csv)은 후보 4건을 실행환경별로 나눈 8행이다.

## 두 계열에서 먼저 확인할 사항

[관리 모듈 목록](../compatibility/bom.csv)에는 두 계열 모두 RSocket·Web·OAuth2 Client·Core가 있다. 먼저 배포 의존성 명세에서 해당 모듈의 실제 버전과 포함 여부를 확인한다. 그다음 사용하는 기능을 아래처럼 구분한다.

- **인증 방식**: [CVE-2026-59331](https://spring.io/security/cve-2026-59331/)의 Basic 인증은 HTTP가 아니라 RSocket의 기본 인증 변환기에 관한 것이다. `RSocketSecurity#basicAuthentication`은 그 변환기를 쓰는 설정의 한 예다. [CVE-2026-59329](https://spring.io/security/cve-2026-59329/)는 리액티브 인증 관리자에 관한 것으로, 동기식 `DaoAuthenticationProvider`나 폼 로그인이라는 이름만으로는 조건이 성립하지 않는다. 두 경우 모두 접속 허용 범위는 서비스 구성도와 접근 정책으로 확인한다.
- **객체와 데이터의 흐름**: [CVE-2026-59273](https://spring.io/security/cve-2026-59273/)은 고정된 요청 규칙과 외부 입력에서 바인딩한 매처를 구분해야 한다. 원문은 11월 23일 설명과 점수를 갱신했다. [CVE-2026-59400](https://spring.io/security/cve-2026-59400/)은 OAuth2·OIDC 클라이언트 등록 객체의 출력에 관한 것이다. 명시적인 문자열 변환 외에 로그 인자나 문자열 연결도 서식 명세에서 확인한다. 실제 로그나 비밀값은 수집하지 않는다.

네 권고의 해당 계열 버전 범위와 수정판은 같다. **4.3.2**의 [5.8.16-egov.2 BOM](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/5.8.16-egov.2/spring-security-bom-5.8.16-egov.2.pom)은 5.8.0–5.8.28과, **5.1.0-Beta-2**의 [6.5.11-egov.2 BOM](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/6.5.11-egov.2/spring-security-bom-6.5.11-egov.2.pom)은 6.5.0–6.5.12와 기본 버전 숫자를 대조했다. 각각의 수정판 **5.8.29와 6.5.13은 상용 지원 전용**이다. 원문의 공개 OSS 수정판 7.0.9와 7.1.3은 다른 계열이다. 이 번호로 직접 교체하거나 센터 빌드의 반영 여부를 추정하지 않는다. 해당 계열의 지원 경로와 백포팅 내역은 공급자 자료로 별도 확인한다.

## 두 기준선에서 제외한 10건

다음 권고가 열거한 Spring Security 버전은 모두 7.x로, 위 두 BOM의 5.8·6.5 계열을 포함하지 않는다. 원장의 `권고 버전 범위 밖`은 이 비교에만 해당한다.

- **11월 19일**: [CVE-2026-59330](https://spring.io/security/cve-2026-59330/)은 WebAuthn의 `Webauthn4JRelyingPartyOperations` 서명 카운터 확인에 관한 것으로 7.0.0–7.0.8과 7.1.0–7.1.2를 명시한다. IPv4·IPv6 주소와 CIDR 기반 접근 규칙을 다룬 [CVE-2026-59333](https://spring.io/security/cve-2026-59333/)은 **7.1.0–7.1.2만** 명시한다.
- **12월 17일**: 8건 모두 7.0.0–7.0.9, 7.1.0–7.1.3, 7.2.0을 명시한다. 실제로 다른 버전을 관리하는 경우에는 아래 역할과 설정에 맞는 원문을 다시 대조한다.
  - **인가 서버의 발급·등록 정책**: [인가 코드 교환(CVE-2026-59402)](https://spring.io/security/cve-2026-59402/), [갱신 토큰 회전(CVE-2026-59421)](https://spring.io/security/cve-2026-59421/), [기기 인가 코드 교환(CVE-2026-59423)](https://spring.io/security/cve-2026-59423/), [동적 클라이언트 등록용 최초 접근 토큰(CVE-2026-59448)](https://spring.io/security/cve-2026-59448/)은 각각 일회 사용 정책의 대상이 다르다.
  - **인가 서버의 클라이언트 설정**: [`client_secret_jwt`의 비밀값 만료 설정(CVE-2026-59459)](https://spring.io/security/cve-2026-59459/)과 [서버 가동 중 JWT 클라이언트 인증 정보 교체(CVE-2026-59480)](https://spring.io/security/cve-2026-59480/)를 구분한다. [CVE-2026-59467](https://spring.io/security/cve-2026-59467/)은 공개 클라이언트의 토큰 갱신에서 DPoP 키 바인딩을 사용하는 비기본 설정에 관한 것이다.
  - **리소스 서버**: [CVE-2026-59458](https://spring.io/security/cve-2026-59458/)은 `BearerTokenAuthenticationFilter`의 권한 처리에 관한 것으로 세션 인증과 Bearer 토큰 인증을 함께 쓰는지가 기준이다. 인가 서버의 토큰 발급 설정과 구분한다.

**별도 제품에 제외 판정을 옮기지 않는다.** 예를 들어 같은 인가 코드 흐름이라도 [CVE-2026-59420](https://spring.io/security/cve-2026-59420/)은 별도 제품 `Spring Authorization Server`의 권고다. 원장은 이 제품의 7건을 4.3.2에서는 `기준선 미선정`, 5.1.0-Beta-2에서는 1.5.8 기준 `선택 모듈·의존성 확인`으로 분류한다. Maven 모듈 이름이 같아도 이 7건은 위 14건에 합산하지 않는다.

## 이전 조치와 재검토

[센터의 2026-11-17 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)를 옮긴 [공식 이력](../history/official.csv)에서 Spring Security는 4.3.2에 **6건**(`egov.1` 2건·`egov.2` 4건), 5.1.0-Beta-2에 **5건**(각각 3건·2건)이다. 두 계열에 공통인 CVE-2026-47842와 CVE-2026-59276을 한 번씩만 세면 고유 권고는 9건이다.

[이전 권고 표본](../advisories/prior.csv)의 Spring Security 5건은 4.3.2에서 모두 반영 여부를 확인할 대상이다. 5.1.0-Beta-2에서는 [내장 UnboundID LDAP 관련 CVE-2026-59270](https://spring.io/security/cve-2026-59270/)만 `egov.1` 공식 목록에 있고, 나머지 SAML 3건과 X.509 1건은 권고 버전 범위 밖이다. 표본은 과거 권고 전체가 아니며 공지에 없다는 사실만으로 미조치로 보지 않는다.

Spring 원문 정정, 관리 버전 변경 또는 센터 후속 공지가 있으면 해당 계열의 범위와 사용 조건을 다시 대조하고 [검토 상태](README.md)를 별도로 갱신한다. 이 자료는 문서 검토용이며 개별 배포의 기능 활성화, 실제 영향이나 조치 완료를 판정하지 않는다.
