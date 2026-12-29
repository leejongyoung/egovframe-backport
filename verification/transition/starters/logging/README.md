# 26 · Logging 스타터 전환 대조

**HOLD.** [공통 실행기](../README.md)에 `--module logging`을 지정한다. [Beta-2 원본](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.logging)의 시험 17건을 수정하지 않는다. 이 모듈의 Surefire JVM에만 각 공개 BOM으로 선택한 `mockito-core`를 시작 계측기로 지정하고 동적 부착은 끈다. [이전 macOS Intel 진단](../../../runtime/controls/premain/README.md)과 별도다.

Boot 4.1.4 JAR에도 기존 `org.springframework.boot.env.EnvironmentPostProcessor`가 남아 있다. `unchanged`는 컴파일만 대조한다. `migrated`에서는 임시 사본의 import와 `META-INF/spring.factories` 등록 키를 함께 `org.springframework.boot.EnvironmentPostProcessor`로 바꾼다. 무수정 기동이 불가능하다는 뜻은 아니다.

추가 시험은 웹 서버 없이 `SpringApplication`을 기동한다. 후처리기나 자동설정 클래스를 직접 지정하지 않고 사용자 지정 MDC 키가 상관관계 패턴에 반영되는지 확인한다. 등록 순서대로 필터를 거친 서블릿이 503을 설정하고 예외를 던지면 같은 요청의 추적 ID가 접근 로그에는 남고 호출 스레드에서는 제거돼야 한다. 외부 추적 서버나 실제 서블릿 컨테이너 연동 시험은 아니다.
