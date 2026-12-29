# 외부 Tomcat에서 포털 WAR의 참조 타입을 찾을 수 있는가

**보관한 두 WAR가 참조한 Jakarta 타입 13종은 각각 자기 판의 외부 경로에 모두 있었다.** Servlet 6.0과 6.1에서 제공하는 클래스 전체가 같다는 뜻은 아니다. DB 연결의 `javax.sql.DataSource`는 두 판 모두 Tomcat이나 WAR가 아니라 시험 JDK의 `java.sql` 모듈에 있었다.

## 실측 범위

[대조기](jakarta.py)의 `assess`로 `build/phase13/portal/run-8y3z6062`의 WAR와 각 판의 `classpath.txt`를 다시 읽은 값이다. 해시는 SHA-256 앞 12자리다. **쓰기 중지 기능을 추가하기 전 보관본**이며 새 소스와의 통합 대조나 새 서버 기동 결과가 아니다.

| 공개 Boot · 외부 Tomcat | WAR 해시 · 내장 JAR | Servlet | 부모의 `jakarta/` 클래스 파일 | 판독한 클래스 합계 | 구 API 참조 · 미해결 타입 |
| --- | --- | --- | ---: | ---: | ---: |
| 3.5.16 · 10.1.55 | `a0fc3ddd9c25` · 63 | 6.0 | 246 | 356 | 0 · 0 |
| 4.1.4 · 11.0.30 | `9c76e30ae798` · 74 | 6.1 | 256 | 366 | 0 · 0 |

판마다 WAR 안에서는 앱 19개, Access·Crypto·Logging·Security 스타터 65개, Spring 경계 21개, JDBC 드라이버 4개를 읽었다. 부모에서는 `jakarta/` 아래의 클래스 파일 전부와 `ApplicationFilterChain`을 읽었다. 내부 클래스와 `package-info`도 포함하므로 부모의 파일 수는 공개 API 수가 아니다. 부모에서만 참조한 타입은 WAR의 13종에 더하지 않았다.

- **기동·MVC 예외:** `PortalApplication`이 `SpringBootServletInitializer`를 상속한다. `PortalErrors`의 `@ExceptionHandler`가 `ResponseStatusException`과 `HttpRequestMethodNotSupportedException`을 가리킨다. 후자는 `jakarta.servlet.ServletException`을 참조한다. 예외 처리기와 `DispatcherServlet`의 요청·응답 타입도 확인한다.
- **인터셉터·예약 실행:** `EgovAccessInterceptor`와 `HandlerExecutionChain`에서 `HandlerInterceptor`를, `WorkSummarySchedule`에서 `@EnableScheduling`을 확인했다. 보관본의 `@Scheduled` 참조자는 `WorkSummary`다. Spring의 `ScheduledAnnotationBeanPostProcessor`만 해당 애너테이션을 참조하면 앱의 예약 작업으로 인정하지 않는다. 새 WAR의 필터와 집계 작업도 `WEB-INF/classes` 전체에서 읽는다.
- **DB:** `PortalApplication`, `PortalSchema`, `StarterBindings`, `JdbcTemplate` 등 16개 클래스가 `javax.sql.DataSource`를 참조했다. `ExternalWarTest`의 Surefire XML에 기록된 JDK 17의 `jmods/java.sql.jmod`(두 판 모두 `cc92d3f3c06b`)에서 `classes/javax/sql/DataSource.class`의 선언을 확인했다. WAR가 참조한 `java.sql`·`javax.sql` 타입 16종이 이 모듈에 있다. `javax.servlet`과 달리 `javax.sql`을 `jakarta.sql`로 치환하지 않는다. H2·PostgreSQL·MySQL·MariaDB는 `META-INF/services/java.sql.Driver`의 구현 이름을 같은 JAR의 클래스와 대조했다. 이것만으로 DB 접속 성공을 판단하지 않는다.

## 어느 경로의 일치를 인정하는가

[외부 실행기](persistent/WarServer.java)의 `containerParent()`는 플랫폼 로더 위에 Tomcat Core·EL·WebSocket과 Jakarta Annotation 네 JAR만 노출한다. [외부 WAR 시험](src/test/java/org/egovframe/backport/portal/ExternalWarTest.java)은 Servlet 클래스 객체가 Tomcat과 같고 앱과 Boot가 웹앱 로더에서 로드되며 시험 클래스는 보이지 않는지 확인한다.

- WAR가 부모의 Servlet을 참조할 수는 있지만, **부모의 누락 타입을 자식 `WEB-INF/lib`의 동명 클래스로 채울 수는 없다.** 시험 전용 JAR이나 상대 판의 클래스로도 채우지 않는다. `HttpSession.Accessor`는 6.1 쪽에만, `jakarta.annotation.ManagedBean`은 기준판에만 있었다. 두 WAR에서 판독한 클래스는 이 둘을 참조하지 않았다.
- Servlet·EL·WebSocket과 Tomcat 구현, 구 API, Java SQL 클래스의 WAR 내 중복 포장은 문제로 남긴다. Jakarta Annotation은 두 판 모두 WAR에도 들어 있었다. 각 판 안에서 부모와 같은 SHA-256의 JAR(2.1.1 / 3.0.0)이었다. 다른 JAR에 복사한 클래스는 허용하지 않는다.

## 새 WAR 한 쌍으로 다시 대조하기

저장소 루트에서 `RUN`을 [통합 빌드](README.md)가 출력한 실행 폴더로 지정한다. [통합 시험 대조](parity.py)가 먼저 현재 소스·POM, 시험 보고서, WAR와 영수증을 확인한다. 원래 시험 저장소와 XML에 기록한 JDK 17이 필요하다. 빌드나 네트워크 조회는 하지 않는다.

```sh
mise exec python@3.12.16 -- python -B -m verification.transition.portal.jakarta \
  --run "$RUN" --output "build/phase15/47/$(basename "$RUN").json"
```

종료 `0`은 검사 범위에서 문제 없음, `1`은 참조·포장 문제 발견, `2`는 근거 불일치나 입력·출력 오류다. 기존 파일은 덮어쓰지 않는다. `added`·`removed`는 WAR가 참조한 Jakarta 타입 차이이고 `container_added`·`container_removed`는 부모가 제공한 클래스 파일 차이다. `runs`의 각 판에서 `references`는 타입별 참조자, `bindings.war`·`bindings.container`는 참조 방향에 따른 제공 경로(`null`은 미해결), `providers`는 부모 JAR의 좌표·해시·Jakarta 목록, `sql_module`과 `jdbc_drivers`는 플랫폼과 드라이버의 근거다.

JDK 17에서 보이는 클래스의 상수 풀 타입, 서술자, 제네릭 서명, 선언·매개변수 애너테이션을 읽는다. 문자열·주석은 제외한다. `other_javax`는 이전 대상 밖의 참조이며 전부 Java SE라는 뜻은 아니다. 선별한 타입의 정적 대조이지 모든 라이브러리, 리플렉션, 메서드 호환성, 실제 호출이나 JDK 21·25의 동작 보증이 아니다. 4.3.2·5.1.0-Beta-2와 `egov.3`은 모두 **HOLD**다.
