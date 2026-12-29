# 29 · 기존 인가 메타데이터를 유지할 때의 의존성

**두 계열 HOLD.** [기존 설정](../../../compatibility/upgrade.md#api-표본에서-확인한-차이)이 `SecurityConfig`·`FilterSecurityInterceptor`를 계속 쓴다면 Boot 4.1.3·4.1.4의 BOM만 가져와서는 부족하다. `spring-security-core`와 `spring-security-web`을 유지하고 [소비자 POM](pom.xml)의 일반 의존성에 다음을 추가한다. `test`·`provided`·`runtime`으로 제한하지 않는다. 버전은 각각 Security 7.1.3·7.1.4로 BOM에 맡긴다.

```xml
<dependency>
  <groupId>org.springframework.security</groupId>
  <artifactId>spring-security-access</artifactId>
</dependency>
```

`access`가 `web`을 대신하지 않는다. 이 표본은 Servlet API를 컨테이너 제공으로 두며 대상은 JDK 17·Jakarta Servlet 6.1이다. [공식 이행 지침](https://docs.spring.io/spring-security/reference/7.1/migration/servlet/authorization.html)의 `AuthorizationManager`로 바꾸는 경로는 별도다.

## 판정 기준

[같은 소스](src/main/java/org/egovframe/backport/AccessConsumer.java)를 다시 컴파일한다. 각 클래스의 실제 `CodeSource` JAR 이름·버전과 클래스 리소스가 하나뿐인지 확인한다. 아래에서 `spring-security-`는 생략했다.

| 클래스 | 센터 5.8.16-egov.2 · 6.5.11-egov.2 | 공개 7.1.3 · 7.1.4 |
| --- | --- | --- |
| `ConfigAttribute`, `SecurityConfig`, `AccessDecisionManager` | core | access |
| `FilterInvocationSecurityMetadataSource`, `DefaultFilterInvocationSecurityMetadataSource`, `FilterSecurityInterceptor` | web | access |
| `Authentication` | core | core |
| `FilterInvocation`, `RequestMatcher` | web | web |

- 기존·대상 모두 두 역할 속성을 등록하고 필터의 메타데이터 공급자, 지원 객체 `FilterInvocation`, 회수한 속성 집합을 대조한다. 요청을 보내거나 필터 체인·인증·인가 결정을 실행하지 않는다.
- [대상 음성 대조](src/test/java/org/egovframe/backport/AccessTest.java)는 시험 의존 JAR 중 실제 `access`만 뺀 별도 컴파일 경로에서 기존 `core`·`web` 표본은 남고 이동한 6개가 없는지 확인한다. 같은 소스의 `javac`는 **컴파일 실패**해야 하며 두 대표 형식의 이름 해석 오류를 요구한다. 이 대조가 맞아도 모듈 없는 조합이 호환되는 것은 아니다.

## 재현

저장소 루트에서 [기준 Maven 실행의 클래스 경로·검증 SBOM](../../jdk-vendors.md#전체-빌드-없이-재현하기), JDK 8·17 및 [Maven 3.9.16](../../maven/README.md)을 사용한다.

```sh
mise exec python@3.12.16 -- python -m verification.transition.access.baseline --parity build/verification/run-yp_e9vyw
export JAVA_HOME="$(mise exec python@3.12.16 -- python -m tools.jdks --home 17)"
mise exec python@3.12.16 -- python -m verification.transition.run --maven build/phase10/27/maven --consumer access --boot 4.1.3 4.1.4
```

기준은 `build/phase11/29/run-*/`의 계열별 로그에서 컴파일·실행 종료와 JAR·속성을 확인한다. 대상은 전용 캐시가 없을 때만 마지막 명령에 `--online`을 붙여 준비한 뒤 오프라인으로 실행한다. 출력된 작업 경로의 `results.json`, 각 버전의 `access/target/surefire-reports/`에서 3개 시험과 음성 대조 진단을 확인한다. 실행환경 전체 소스·앱 기동·배포 호환성의 판정은 아니다.
