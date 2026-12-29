# 공통 API 회귀 시험

두 실행환경에서 같은 신청서 편집, 작업 위임, 메시지 전달 시나리오를 비교한다. [빌드 방법](README.md)에 따라 `4.3.2`는 JDK 8에서, `5.1.0-Beta-2`는 JDK 17에서 실행한다. 저장소 루트에서 기준 JDK를 각각 선택한 뒤 해당 명령만 실행한다.

```sh
# JDK 8
mvn -f verification/pom.xml -Pline43 clean test
# JDK 17
mvn -f verification/pom.xml -Pline51 clean test
```

다음 표는 **기대 동작**이다. 실행 결과는 다음 `clean` 전에 `verification/target/surefire-reports/`의 클래스별 XML에서 확인한다. Gradle은 `verification/build/test-results/test/`를 사용한다. `FrameworkTest`가 시작할 때 한 번 출력하는 `EGOV_TEST_RUNTIME <실행환경> <java.version>`은 시험 JVM을 구분하는 기록이며 시험 건수에는 포함하지 않는다.

| 클래스 | 비교할 동작 |
| --- | --- |
| [FrameworkTest](src/test/java/org/egovframe/backport/FrameworkTest.java) | 로드된 Framework 모듈 버전과 Servlet 네임스페이스가 선택한 계열과 일치한다. 신청서에서 편집 가능한 날짜와 인원만 반영하고, 공백과 숫자 변환 오류에는 서로 다른 한국어 안내를 표시한다. |
| [SecurityTest](src/test/java/org/egovframe/backport/SecurityTest.java) | Core·Web 버전이 일치한다. 위임 작업에서는 지정한 주체와 권한만 보이고, 작업 종료 후 호출자의 컨텍스트가 복원된다. |
| [IntegrationTest](src/test/java/org/egovframe/backport/IntegrationTest.java) | Integration Core와 Framework Messaging 각각의 버전을 확인한다. 직접 전달에서 순서와 헤더 타입을 유지하며 가득 찬 큐는 기존 메시지를 덮어쓰지 않는다. |

## 상태가 바뀌는 경계

- **신청서 분리:** 공유 초안의 인원을 2명으로 바꾸고 첫 프로토타입을 4명으로 수정해도 다음 프로토타입은 1명으로 시작한다. 초안은 다시 조회해도 같은 객체다.
- **입력 수정:** 기존 인원이 4명일 때 `4명`을 입력하면 화면에는 입력한 문자열을 돌려주되 모델의 숫자는 유지한다. 함께 입력한 윤일 `2028/02/29`는 반영한다. 같은 신청서에 `5`를 다시 입력하면 오류 없이 갱신된다. 필드별 바인딩이지 신청서 전체를 되돌리는 트랜잭션은 아니다.
- **숫자 표시:** 독일 형식 `1.234,50`을 읽어 미국 형식 `1,234.50`과 독일 형식으로 다시 표시한다. JVM 기본 로케일은 바꾸지 않는다.
- **중첩 위임:** 안쪽 작업이 예외로 끝나도 같은 예외가 호출자에게 전달되고 바깥 작업의 쓰기 권한이 복원된다. 바깥 작업도 끝나면 처음처럼 주체가 없다.
- **권한 목록 분리:** 같은 주체에 대해 입력 목록을 읽기에서 쓰기로 바꾸면 새로 만든 객체에만 변경이 반영된다. 기존 객체가 반환한 목록은 직접 비울 수 없다.
- **구독 해제:** 초안을 두 큐로 보낸 뒤 미리보기 구독만 해제한다. 미리보기에는 이미 보낸 초안이 남고 보관 큐에는 초안과 제출본이 순서대로 남는다. 두 큐 모두 마지막 메시지 뒤에는 `receive(0)`이 즉시 `null`을 반환해야 한다.
- **전달용 사본:** 기존 순번을 유지하면서 단계 헤더를 교체하고 메모 헤더를 빼도 원본의 단계와 메모는 바뀌지 않는다.

모든 동작은 메모리에서 동기적으로 비교한다. [메시징·위임 시험](messaging.md)에는 실제 계정이나 자격 증명이 필요 없다. 로그인, 외부 브로커, 데이터베이스, 실제 배포 환경의 설정이나 보안 조치 효과는 판정하지 않는다.
