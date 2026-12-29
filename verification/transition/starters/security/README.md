# 25 · Security 스타터

[공통 실행](../README.md)에 `--module security`를 붙인다. 원본과 이행 사본 모두 `Globals.Auth=security`로 등록된 자동설정을 읽는다. 별도 시험 POM을 사용하며 센터 배포본의 재빌드·채택 근거는 아니다. **보류(HOLD)**.

- `migrated`에서만 JDBC 자동설정 경로를 바꾸고, Boot 4에서 분리된 기본 보안·사용자·서블릿 설정보다 스타터를 앞에 둔다. 기존 URL 메타데이터 인터페이스에는 [Security Access](../../access/README.md)를 추가한다.
- 기본·ID salt 인증 공급자는 JDBC 사용자 서비스를 생성자로 받는다. 역할 계층은 `fromHierarchy`로 만들며 두 인가 관리자는 `authorize`의 공급자 타입을 옮기고 6.5용 `check` 위임을 제거한다. 원본 위치가 하나라도 맞지 않으면 사본을 변경하지 않는다.
- [공통 시험](src/test/java/org/egovframe/backport/security/SecurityStarterTest.java)은 웹 서버나 외부 DB 없이 사례별 H2 메모리 DB를 쓴다. CSRF를 켜고 MVC 필터 체인을 통해 BCrypt 폼 로그인 → 상속한 열람 권한으로 초안 조회 → DB 정책 재적재 후 **같은 세션**의 `/accessDenied` 전달을 확인한다. 거부는 HTTP 403 단언이 아니다. 별도 사례는 기존 ID salt 방식의 JDBC 인증과 복수 역할 허용·거부를 비교한다. 운영 인증 방식 변경을 권하는 시험이 아니다.
