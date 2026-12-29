# 두 포털 WAR의 Jakarta API 대조

두 판 모두 이미 `jakarta.servlet`을 사용한다. **Boot 4 이행 때 외부 Servlet 규격은 6.0에서 6.1로 바뀌었지만, 검사한 WAR 쪽 Jakarta 참조 타입은 같은 13종**이다. 영속 DB 연결의 `javax.sql.DataSource`는 Java SE 타입이므로 `jakarta`로 바꾸지 않는다.

## Phase 14 · 39 실측

세 DB에서 전환과 복귀를 확인한 `run-8y3z6062`의 통합 시험과 WAR를 대조한 결과다. 해시는 WAR SHA-256의 앞 12자리이며 전체 값은 JSON의 `runs`에서 확인할 수 있다.

| 공개 Boot | 외부 Tomcat / Servlet | WAR 해시 | 내장 JAR | Jakarta Annotation | 구 API 참조 / 포장 문제 |
| --- | --- | --- | ---: | --- | ---: |
| 3.5.16 | 10.1.55 / 6.0 | `a0fc3ddd9c25` | 63 | 2.1.1 | 0 / 0 |
| 4.1.4 | 11.0.30 / 6.1 | `9c76e30ae798` | 74 | 3.0.0 | 0 / 0 |

- 판마다 포털 클래스 19개, Access·Crypto·Logging·Security 스타터 65개와 Spring의 `SpringBootServletInitializer`, `DispatcherServlet`, `OncePerRequestFilter`, `FilterChainProxy`를 읽었다. 이 88개에서 Servlet 11종과 `PostConstruct`·`PreDestroy`를 참조했다. 포털 자체에서는 이 중 `PreDestroy`와 요청·응답·필터 관련 7종을 참조했다.
- [외부 WAR 실행](persistent/war.md)과 같은 부모 경로에서 `Servlet`, `HttpServletRequest`, `ApplicationFilterChain`, `ELContext`, `Endpoint`, `Resource`도 읽었다. 총 **94개**이며 부모의 내부 참조는 WAR 쪽 13종에 더하지 않았다. 두 판 모두 선별한 Jakarta 타입이 부모 경로에 존재했다. `HttpSession.Accessor`는 6.1 쪽에만 있었다.
- 모든 내장 JAR과 `WEB-INF/classes`의 클래스 경로에서 Servlet·EL·WebSocket API와 Tomcat 구현의 중복 포장을 검사했다. Tomcat은 `provided`지만 **Jakarta Annotation은 두 판 모두 WAR에도 있다.** 각 판 안에서 부모 JAR과 SHA-256이 같았다. 다른 JAR에 섞인 Annotation 클래스는 허용하지 않는다.

## 다시 대조하기

저장소 루트에서 `RUN`을 [통합 빌드](README.md)가 출력한 **한 쌍의 실행 폴더**로 지정한다. 현재 소스·POM과 다른 과거 실행은 대신 쓸 수 없다. 빌드나 저장소 조회 없이 [통합 시험 대조](parity.py)를 먼저 수행한다.

```sh
mise exec python@3.12.16 -- python -B -m verification.transition.portal.jakarta \
  --run "$RUN" --output "build/phase14/39/$(basename "$RUN").json"
```

종료 `0`은 검사 범위에서 문제 없음, `1`은 구 Java EE 참조·제공 타입 누락·포장 충돌 등 발견, `2`는 근거 불일치나 입력·출력 오류다. 기존 파일은 덮어쓰지 않는다. `added`·`removed`는 WAR 쪽 참조 타입 차이이고, 판별 `references`는 타입별 참조 클래스, `providers`는 부모의 좌표·해시다. `other_javax`는 구 API 판정 대상 밖의 참조이며 모두 Java SE라는 뜻은 아니다.

JDK 17에서 보이는 클래스의 상수 풀 타입, 필드·메서드 서술자, 제네릭 서명, 선언·매개변수 애너테이션을 읽는다. 문자열 리터럴이나 소스 주석은 세지 않는다. `javax.servlet`, `javax.el`, `javax.websocket`, `javax.validation`, `javax.persistence` 등 [지정한 이전 대상](jakarta.py)과 `javax.transaction.xa` 같은 유지 대상을 구분한다. 모든 라이브러리의 호출, 리플렉션, 메서드 단위 바이너리 호환성이나 다른 컨테이너에서의 동작까지 보증하지 않는다. 4.3.2·5.1.0-Beta-2와 `egov.3`은 모두 **HOLD**다.
