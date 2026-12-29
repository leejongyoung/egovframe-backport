# 29 · 기존 인가 메타데이터를 유지할 때의 의존성

**두 계열 HOLD.** [기존 설정](../../../compatibility/upgrade.md#api-표본에서-확인한-차이)이 `SecurityConfig`·`FilterSecurityInterceptor`를 계속 쓴다면 Boot 4.1.3·4.1.4의 BOM만 가져와서는 부족하다. `spring-security-core`와 `spring-security-web`을 유지하고 [소비자 POM](pom.xml)의 일반 의존성에 다음을 추가한다. `test`·`provided`·`runtime`으로 제한하지 않는다. 버전은 각각 Security 7.1.3·7.1.4로 BOM에 맡긴다.

```xml
<dependency>
  <groupId>org.springframework.security</groupId>
  <artifactId>spring-security-access</artifactId>
</dependency>
```

`access`가 `web`을 대신하지 않는다. 이 표본은 Servlet API를 컨테이너 제공으로 두며 대상은 JDK 17·Jakarta Servlet 6.1이다. [공식 이행 지침](https://docs.spring.io/spring-security/reference/7.1/migration/servlet/authorization.html)의 `AuthorizationManager`로 바꾸는 경로는 별도다.

## Phase 12 · Beta-2 security 스타터에서 추가할 것은 하나

2026-12-29 KST · **HOLD**. [고정 원본](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.security)의 main 소스와 공개 JAR을 대조했다. 아래 기준은 **공개 6.5.11**이며 센터 `6.5.11-egov.2`가 아니다. `spring-security-`를 생략했다.

| 명시 import의 소유 JAR | Boot 3.5.16 · Security 6.5.11 | Boot 4.1.4 · Security 7.1.4 |
| --- | ---: | ---: |
| config | 5 | 5 |
| core | 27 | 25 |
| crypto | 5 | 5 |
| web | 16 | 15 |
| access | — | 3 |

- [기존 starter](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-starter-security/3.5.16/spring-boot-starter-security-3.5.16.pom)는 config·web을, [대상 starter](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-starter-security/4.1.4/spring-boot-starter-security-4.1.4.pom)는 [spring-boot-security](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-security/4.1.4/spring-boot-security-4.1.4.pom)를 통해 config·web을 가져온다. 두 경로 모두 core → crypto가 이어진다. 이 네 JAR을 다시 직접 추가할 필요는 없다.
- 기본 경로에서 사라진 것은 [core](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/6.5.11/)의 `ConfigAttribute`·`SecurityConfig`와 [web](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-web/6.5.11/)의 `FilterInvocationSecurityMetadataSource`다. 각각 서비스 반환형·DAO의 역할 생성·재적재 공급자에 쓰인다. **[access](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-access/7.1.4/)만 추가**하면 명시 import 53종의 소유 JAR이 각각 하나다. `authentication.*`는 별도 기록하며 이 수에 넣지 않았다.
- `AccessDeniedException`은 패키지 이름과 달리 계속 core에 있다. `AuthorizationManager`·`AuthorizationResult`도 core, `RequestAuthorizationContext`는 web이다. 이 API만 사용하는 소비자에 access를 일괄 추가하지 않는다. 원본 `EgovDatabaseAuthorizationManager`는 이미 `AuthorizationManager`를 구현하지만 `ConfigAttribute`도 읽는다. access를 빼려면 해당 메타데이터 계약과 사용처까지 바꾸고 다시 시험해야 한다.

[대조기](owners.py)는 공개 POM의 해당 compile 경로와 고정한 JAR SHA-256, 클래스 항목, import 파일·행을 연결한다. 기존 캐시 및 `build/phase12/29/repository`에서 읽으며, 양쪽 공개판을 준비한 [스타터 실행](../starters/) 캐시 하나로도 재현할 수 있다. 원본 Java의 타입 위치를 조사하며 메서드 호환성이나 배포 승인을 판정하지 않는다.

```sh
mkdir -p build/phase12/29
mise exec python@3.12.16 -- python -m verification.transition.access.owners > build/phase12/29/owners.json
mise exec python@3.12.16 -- python -m unittest discover -s tests -p test_access_transition.py
```

실제 실행 근거를 대조하려면 첫 Python 명령에 `--run "$RUN"`을 추가한다. `$RUN`은 `baseline`·`migrated`를 모두 포함한 스타터 실행 루트다. 두 security POM의 직접 compile 선언과 Maven `target/classpath.txt`의 Security JAR 이름·해시를 대조한다. 생략 시 `maven_test_classpath_checked`는 `false`이며 정적 조사만 수행한다. 정상 종료 0, 누락·중복·불일치 2다.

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
