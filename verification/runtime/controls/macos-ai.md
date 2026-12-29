# macOS Intel · Beta-2 AI core의 실패 구분

[원본 실행 52468091367, 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367)의 `line51`에서 `org.egovframe.rte.ai.core`는 세 OS 모두 XML 22개·134건이다. macOS Intel만 통과 133·실패 1·오류 0·건너뜀 0이다. Linux와 Windows는 각각 134건 통과다. **원본에는 실패 메서드·예외·시간이 없어 원인은 미확정**이다. macOS의 `ai.langchain4j`와 `ai.springai`는 `ai.core`에 의존하며 프로젝트 자체가 `SKIPPED`다. 두 모듈의 시험 실패나 외부 AI 호출 실패로 세지 않는다.

[대조군 #52474598740 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)에서는 Intel에서도 AI core가 **134/134**로 집계되고 연동 모듈 두 개가 각각 57/57·60/60 통과했다. AI 코드와 제한 시간은 바꾸지 않았다. 같은 실패가 재현되지 않았으므로 시간 초과나 URL 교체의 효과라고 결론 내리지 않는다. 다른 모듈 오류로 전체 Maven은 실패했다.

[추가 진단 #52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)은 **133/134**였다. `EgovMarkdownTextExtractorTest.linkPatternsAreLinear` 55행에서 `AssertionFailedError` → `AssertTimeoutPreemptively$ExecutionTimeoutException`이 확인됐다. 이 실행의 단일 호출 제한은 3초다. 연동 두 프로젝트는 미실행이다. 최초 원본의 실패 ID는 여전히 알 수 없다. 다른 세 모듈의 시험 계측을 바꾼 실행이므로 머신 부하나 특정 구현을 원인으로 단정하지 않으며 제한 시간도 연장하지 않는다.

## 시간을 재는 네 메서드

[Beta-2 원본](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1/AI/org.egovframe.rte.ai.core/src/test/java/org/egovframe/rte/ai/core)에서 `assertTimeoutPreemptively`를 쓰는 곳이다. 마지막 열은 [8단계 기본 시험](../line51.md)의 별도 macOS **aarch64** JDK 17.0.21.1 XML에 남은 메서드 전체 시간이다. 모두 통과했으며 Intel 측정치가 아니다.

| 사례 | 제한 호출 행 | 제한 범위 | 별도 기록(초) |
| --- | ---: | --- | ---: |
| `EgovMarkdownTextExtractorTest#linkPatternsAreLinear` | 55 | 3초, 임시 파일을 쓴 뒤 `extract(file)`만 측정. 읽기 포함 | 0.496 |
| `EgovIndexPiiMaskerTest#secretPatternIsLinear` | 106 | 2초, 문자열을 만든 뒤 `mask`만 측정 | 0.086 |
| `EgovKoreanSentencesTest#longSingleLineIsLinear` | 32 | 2초, 문장 구간 수가 1,000 초과인지도 검사(33행) | 0.028 |
| `EgovSentenceChunkerTest#terminatesWithTinyLimit` | 105 | 한도 1·2·3별 **각각** 5초, 빈 결과·부분 문자열·문자 쌍 검사 포함(107·109·110행) | 0.004 |

[JUnit 5.12.2 구현](https://github.com/junit-team/junit-framework/blob/r5.12.2/junit-jupiter-api/src/main/java/org/junit/jupiter/api/AssertTimeoutPreemptively.java)은 별도 스레드의 결과를 `Future.get`으로 기다린다. CPU 사용 시간만 재지 않으므로 스케줄링·JVM 준비·파일 읽기 등도 영향을 줄 수 있다. 실행 중 발생한 단언 실패는 그대로 전파한다. 따라서 `AssertionFailedError`나 메서드 시간만으로 시간 초과라고 판단할 수 없다.

- [판독기](macos_ai.py)는 위 네 메서드의 `failure`에서 `org.opentest4j.AssertionFailedError`와 `org.junit.jupiter.api.AssertTimeoutPreemptively$ExecutionTimeoutException` 원인이 함께 있고, 시험 행이 있다면 제한 호출 행과 일치할 때만 `junit_timeout_signal=true`로 표시한다. 스레드 시작 전이거나 원인이 기록되지 않으면 `false`도 시간 초과를 배제하지 못한다. 시간 초과가 확인돼도 장비 부하와 코드 성능은 구분되지 않는다.
- 다른 메서드도 누락하지 않는다. 예컨대 `EgovDocxTextExtractorTest:46`, `EgovHwpTextExtractorTest:100·103`, `EgovHwpxTextExtractorTest:98`, `EgovMarkdownTextExtractorTest:34·37`은 한글 파일명에서 얻은 ID·메타데이터 비교다. 이 행이라면 `Path.getFileName()`에서 온 문자열과 `EgovDocumentIds`의 공백·확장자 처리부터 구분한다. 해당 구현에 유니코드 정규화는 없지만 이것만으로 파일 시스템 문제라고 볼 수 없다.

## 12단계 18 · 로컬 원본 반복

2026-12-29, macOS 27.3 arm64·Apple M5 Pro(논리 CPU 15개)·Java와 javac 17.0.21.1(`release 17`)·Maven 3.9.16에서 AI core만 원본 그대로 세 번 직렬 실행했다. 아래 네 열은 위 표 순서대로 **메서드 전체 시간**(초)이다. Maven 시간은 컴파일을 포함한 경과 시간이다.

| 회차 | 통과 | JUnit 시간 초과 신호 | Maven(초) | 링크 | 마스킹 | 문장 | 청크 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 134/134 | 0 | 6.144 | 0.550 | 0.064 | 0.039 | 0.001 |
| 2 | 134/134 | 0 | 4.783 | 0.518 | 0.061 | 0.039 | 0.001 |
| 3 | 134/134 | 0 | 4.536 | 0.479 | 0.068 | 0.038 | 0.001 |

링크 메서드는 최소 0.479초·중앙 0.518초·최대 0.550초였다. 호스트 부하와 OS 캐시는 통제하지 않았다. 이 표본으로 Intel 호스팅 실패의 원인이나 재발률을 추정하지 않는다. 별도 준비 시도(Maven 3.9.12)는 오프라인 캐시에 resources 플러그인 3.3.1이 없어 시험 전에 중단됐다. **HOLD**다.

저장소 루트에서 `MVN`을 Maven 3.9.16의 `bin/mvn` 경로로 지정한다. [실행기](ai-timing/run.py)는 `build/phase5/runtime/objects.git`에서 고정 커밋의 부모 POM·모듈 POM·소스를 매회 새로 풀고 원본 시험 해시를 대조한다. `build/phase7/maven51`은 읽기 전용이며 매회 별도 홈·임시 폴더·JVM에서 [macOS 통신·쓰기 제한](../native/macos.md)과 Maven `-o`를 적용한다.

```bash
MVN="${MVN:?}" mise exec python@3.12.16 -- python -m verification.runtime.controls.ai-timing.run --runs 3
```

2–5회 중 미리 정한 횟수만 실행한다. 실패한 시험을 재시도하거나 통과로 덮지 않는다. `build/phase12/18` 아래 새 디렉터리의 `summary.json`에 회차별 결과와 네 메서드의 최소·중앙·최대를 남긴다. 원시 로그와 XML은 공개하지 않는다. 종료 0은 전부 통과, 1은 미통과 또는 Maven 실패, 2는 인자 오류·수집 불완전·회차당 프로세스 120초 초과다. 불완전하거나 프로세스 제한에 걸리면 중단하며 JUnit 시간 초과로 세지 않는다.

## 보존 자료 판독

저장소 루트에서 기존 자료만 읽는다. 새 Maven 실행·모델 호출·서비스 기동은 없다. 두 번째 명령의 `CONTROL`은 [호스팅 대조군](../native/README.md)의 검증된 `control-macos-line51-<시도>` 압축 해제 디렉터리다.

```bash
mise exec python@3.12.16 -- python -m verification.runtime.controls.macos_ai \
  --source build/phase8/05/source51 --reference
mise exec python@3.12.16 -- python -m verification.runtime.controls.macos_ai \
  --source build/phase7/source51 --control "${CONTROL:?}"
```

원본 시험 파일의 상대 경로와 바이트를 SHA-256으로 확인하고 134개 메서드를 식별한다. `--reference`는 보존된 22개 XML의 전체 사례와 JVM을 대조한다. `--control`은 `revision.json`, `work/result.json`, `work/cases.json`에서 원본 커밋·Intel·[파일 처리 패치](beta-offline-io.md) 해시·집계와 미통과 목록을 대조한다. 대조군에는 통과 메서드별 시간은 없다. 종료 2는 판독 불가, 1은 AI 미통과 또는 전체 Maven 실패, 0은 선택 자료의 대조 성공이다. 대조군의 실패 식별자를 과거 원본에 소급하지 않는다. 제한 완화·생략·재시도 없이 **HOLD**를 유지한다.
