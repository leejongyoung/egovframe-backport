# macOS Intel · Beta-2 Boot Logging

**로그 파일 경로나 서버 포트를 추가로 열지 않는다.** [원본 실행 52468091367, 시도 1](../../../contribution/phase10.md)에서 `org.egovframe.boot.starter.logging`은 세 OS 모두 XML 5개·17건이다. macOS Intel은 통과 12·오류 5·실패 및 건너뜀 0, Windows와 Linux는 각각 17건 통과다. 원본 집계에 오류 메서드와 예외가 없어 원인은 미확정이다. [별도 macOS arm64 기본 시험](../line51.md)의 이 모듈 XML은 17/17 통과다. `fdl.logging`은 다른 모듈이다.

## 어떤 자원이 필요한가

[태그 `617153f5` 모듈](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.logging/src)의 시험은 실제 HTTP 요청을 보내거나 로그 파일을 다시 읽지 않는다.

| 시험 | 건수 | 확인 대상 |
| --- | ---: | --- |
| `EgovLoggingConfigurationTest` · `EgovLoggingPropertiesTest` | 4 + 2 | `ApplicationContextRunner`에서 필터 등록 조건·순서, 속성 객체 기본값. 내장 서버를 기동하지 않는다. |
| `EgovLoggingCorrelationEnvironmentPostProcessorTest` | 5 | `MockEnvironment` 속성 주입·우선순위·사용자 지정 키. Mockito를 쓰지 않는다. |
| [EgovRequestLoggingFilterTest](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.logging/src/test/java/org/egovframe/boot/logging/filter/EgovRequestLoggingFilterTest.java#L27-L88) | 4 | Logback `ListAppender`를 붙였다 떼며 모의 서블릿 요청의 경로 제외, 체인 호출, INFO 이벤트 내용과 줄바꿈 치환을 본다. 경과 시간은 접두사만 비교한다. |
| [EgovTraceLoggingFilterTest](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.logging/src/test/java/org/egovframe/boot/logging/filter/EgovTraceLoggingFilterTest.java#L22-L78) | 2 | 추적기가 제공한 ID와 추적기가 없을 때 생성한 ID, 체인 실행 중 MDC와 종료 뒤 정리. 추적 서버를 사용하지 않는다. |

**시험 도구의 쓰기와 통신은 별개다.** Maven·Surefire·JaCoCo는 일회용 `target`을 쓴다. [Mockito 5.24.0 기본 inline 구현](https://github.com/mockito/mockito/blob/v5.24.0/mockito-core/src/main/java/org/mockito/internal/creation/bytebuddy/InlineDelegateByteBuddyMockMaker.java#L132-L153)은 임시 JAR을 쓰고 [시작 시 계측 객체가 없으면 동적 attach를 시도](https://github.com/mockito/mockito/blob/v5.24.0/mockito-core/src/main/java/org/mockito/internal/PremainAttachAccess.java)한다. OpenJDK 17 macOS의 [attach 경로](https://github.com/openjdk/jdk17u/blob/master/src/jdk.attach/macosx/classes/sun/tools/attach/VirtualMachineImpl.java#L40-L120)는 `java.io.tmpdir`와 별개이며 [Unix 도메인 소켓](https://github.com/openjdk/jdk17u/blob/master/src/jdk.attach/macosx/native/libattach/VirtualMachineImpl.c#L60-L95)을 쓴다. TCP 포트가 아니다. 이것만으로 [호스팅 정책](../native/macos.md)이 특정 작업을 차단했다고 판단하지 않는다.

## 사례별 판독과 격리 대조

[호스팅 대조군](../native/README.md)의 검증된 `control-macos-line51-<시도>` 압축 해제 루트에서 다음을 읽는다. 이 대조군은 **파일 처리 시험만** 바꿨다. 아래의 별도 수정안은 들어 있지 않다.

```bash
jq '.projects["org.egovframe.boot.starter.logging"]' "$CONTROL/work/result.json"
jq '.issues[] | select(.module=="org.egovframe.boot.starter.logging") |
    {classname,name,status,line,type,cause}' "$CONTROL/work/cases.json"
```

`mock(...)` 최초 호출은 요청 필터의 `invokesFilterChainForIncludedRequests:54`, `logsMethodUriStatusAndElapsedTime:64`, `sanitizesCrlfInRequestUriToPreventLogInjection:78`, 추적 필터의 `usesTracerSpanWhenAvailable:24`, `fallsBackToGeneratedTraceIdWhenNoTracerIsPresent:62`다. 이 **다섯 행**의 초기화 오류와 요청 필터의 이벤트 단언(70·72·84·86·87행)을 구분한다. 건수만 같거나 `IllegalStateException`만으로 attach 실패를 확정하지 않는다. `cause` 공란은 원인 없음의 증거가 아니다.

[시험용 수정안](macos-logging.patch)은 이 모듈의 Surefire JVM에서만 기존 `mockito-core`를 `-javaagent`로 시작한다. `@{argLine}`으로 JaCoCo를 유지한다. 시험·제품 Java, 의존 버전과 네트워크 정책은 그대로다. [실행기](macos-logging.sh)는 [격리 이미지](../container/README.md)와 `build/phase7/maven51` 읽기 전용 캐시, 태그에서 새로 푼 루트 POM·해당 모듈만 사용한다. 아래는 **독립 명령**이다. 양쪽 모두 Linux arm64에서 `--network none`, Maven `-o`, `-XX:+DisableAttachMechanism`을 적용한다. 원본 옵션의 호스팅 실행과 구분한다.

```bash
bash verification/runtime/controls/macos-logging.sh original
bash verification/runtime/controls/macos-logging.sh premain
```

[macOS 대조군 #52474598740 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)에서 위 다섯 메서드가 `IllegalStateException`으로 끝났다. 요청 필터 스택은 54·64·78행, 추적 필터는 24·61행이다. 메서드 첫 스택 행과 `mock()` 표현식의 행을 구별한다.

별도 Linux arm64 실측: 동적 attach를 금지한 `original`은 종료 1, 12/17이었다. macOS 대조군과 다섯 오류의 메서드·스택 행·예외 형식이 모두 같았다. `premain`은 Maven 3.9.16·Temurin 17.0.20.1, 종료 0, XML 5개에서 원본 메서드 17/17 통과, 실패·오류·건너뜀 0, JaCoCo 실행 자료 생성. 각 실행의 로그·XML은 `build/phase11/14`의 새 폴더에만 둔다.

[추가 진단 #52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)은 같은 macOS Intel 계열과 [격리 정책](../native/macos.py)에서 Boot Logging·Reactive·Excel 세 모듈의 시험 JVM에만 시작 계측을 적용했다. Boot Logging 17/17 통과, 다섯 오류가 관측되지 않았다. 다른 두 모듈도 계측했으므로 단독 효과로 단정하지 않는다. 다른 실행 결과와 합산하지 않으며 **HOLD 유지**다.
