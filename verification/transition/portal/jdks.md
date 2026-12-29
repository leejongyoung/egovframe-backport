# 포털 두 판의 실행 JVM 교체

[포털 빌드](README.md)에서 **JDK 17로 함께 만든** 기준판(Boot 3.5.16)과 이행판(Boot 4.1.4)을 그대로 둔다. JDK 17은 기준, 21·25는 [상위 JVM 탐색](../../jdks.md)이다. **같은 판끼리** 클래스·설정·실행 순서가 반영된 의존성 해시를 비교한다. 서로 다른 판은 각각 자기 시험 경로와 스타터를 사용해야 한다.

저장소 루트에서 `RUN`을 이번 포털 빌드가 출력한 `build/phase13/portal/run-…` 폴더로 지정한다. 이전 소스로 만든 기록은 쓰지 않는다. [로컬 JDK 탐색](../../jdks.md#로컬-jdk-확인) 순서에서 주 버전별 첫 설치를 사용한다. 각 설치에 `java`와 `javac`가 모두 필요하다.

```sh
python3 -B -m tools.jdks --require 17 21 25
python3 -B -m verification.transition.portal.jdks --run "$RUN" --output build/phase14/38/jdks.json
```

- [두 판의 시험·WAR 대조](parity.py)를 먼저 수행한다. 각 JDK의 실제 설치 경로와 JVM 속성을 확인한 뒤 그 설치의 `java`로 두 판을 따로 기동한다. 경로·비밀번호·세션은 결과에 남기지 않는다.
- [기동·로그인 절차](rollback.py)는 매번 새 JVM, 메모리 H2, 127.0.0.1의 임시 포트와 일회성 비밀번호를 쓴다. 로그인 전 이동, CSRF 로그인, `/api/me`의 `editor`·`EDITOR`와 해당 판의 Boot 버전을 확인한다.
- 여섯 조합이 모두 맞으면 종료 0이다. 새 JSON의 `runs`에서 `runtime`(공급자·버전), `phase`, `me`, `sha256`을 읽고 `war_sha256`으로 입력 빌드를 구분한다. JDK 누락, 근거·응답 불일치, 기동 실패, 기존 출력 파일은 종료 2다. 재실행에는 다른 출력명을 사용한다.

이 검사는 WAR와 대조한 클래스와 시험 경로로 포털을 실행한다. JDK별 재컴파일·전체 시험 재실행, 외부 Tomcat에 WAR 배치, 영속 DB 복원은 포함하지 않는다. 통과해도 지원 범위가 바뀌지 않으며 두 계열과 `egov.3`은 계속 **HOLD**다.
