# Security·Integration 검증 범위

[빌드 방법](README.md)에 따라 실행환경을 하나씩 선택한다. 두 테스트는 로드된 클래스의 패키지 `Implementation-Version`을 빌드가 전달한 전체 버전과 대조한다. Security Core·Web은 `egov.security`, Integration Core는 `egov.integration`, Messaging은 **Spring Framework** 소속이므로 `egov.framework`가 기준이다. 버전 정보가 없거나 다르면 실패한다.

| 테스트 | 통과 시 확인한 동작 |
| --- | --- |
| `SecurityTest` | 같은 스레드에서 위임한 작업은 지정한 주체와 읽기 권한만 본다. 작업이 끝나면 호출자 컨텍스트가 복원되고, 컨텍스트를 지우면 인증 정보가 남지 않는다. |
| `IntegrationTest` | `DirectChannel`에서 `QueueChannel`로 보낸 두 메시지의 순서·내용과 정수 헤더가 유지된다. 헤더를 문자열로 읽으면 예외가 발생한다. 가득 찬 큐는 대기 없이 새 전송을 거절하며, 기존 메시지를 꺼내면 다시 전송할 수 있다. |

[공통 회귀 시험](regression.md)에는 사전 인증된 주체의 조회·편집 권한 구분과 제출 상태에 따른 메시지 분기·변환도 포함된다. 인증 정보는 자격 증명 없이 메모리에서 구성한다. 로그인, 웹 필터 동작, 외부 브로커, 비동기 스레드 간 전달은 검사하지 않는다. 통과 결과는 해당 테스트 클래스패스의 동작에 한정되며 실제 배포물의 구성이나 보안 조치의 효과를 입증하지 않는다.
