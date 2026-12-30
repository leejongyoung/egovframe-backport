# macOS Intel · Beta-2 AI core의 실패 구분

[원본 실행 52468091367, 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367)의 `line51`에서 `org.egovframe.rte.ai.core`는 세 OS 모두 XML 22개·134건이다. macOS Intel만 통과 133·실패 1·오류 0·건너뜀 0이다. Linux와 Windows는 각각 134건 통과다. **원본에는 실패 메서드·예외·시간이 없어 원인은 미확정**이다. macOS의 `ai.langchain4j`와 `ai.springai`는 `ai.core`에 의존하며 프로젝트 자체가 `SKIPPED`다. 두 모듈의 시험 실패나 외부 AI 호출 실패로 세지 않는다.

[대조군 #52474598740 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)에서는 Intel에서도 AI core가 **134/134**로 집계되고 연동 모듈 두 개가 각각 57/57·60/60 통과했다. AI 코드와 제한 시간은 바꾸지 않았다. 같은 실패가 재현되지 않았으므로 시간 초과나 URL 교체의 효과라고 결론 내리지 않는다. 다른 모듈 오류로 전체 Maven은 실패했다.

**2026-12-30 재실행.** BILLING 정정 후 대조군 진단 실행 52712635527(커밋 `60e0aec`)의 `line51` macOS Intel은 **전체 통과**(통과 3,099/3,104·오류 0·Maven 종료 0)였다. 과거 진단(통과 2,981·실패 1·오류 1·종료 1)과 다르고 과거 대조군(전체 통과)과 같은 방향이다. AI 코드는 바꾸지 않았으므로 시간 초과나 URL 교체의 효과로 결론 내리지 않는다. 원본 실행 52710166389(커밋 `b2c6606`)의 `line51`은 과거 원본과 같은 통과 2,697/2,710·실패 1·오류 7·종료 1이다. 근거 `build/phase16/16`·원장 행 추가.

[추가 진단 #52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)은 **133/134**였다. `EgovMarkdownTextExtractorTest.linkPatternsAreLinear` 55행에서 `AssertionFailedError` → `AssertTimeoutPreemptively$ExecutionTimeoutException`이 확인됐다. 이 실행의 단일 호출 제한은 3초다. 연동 두 프로젝트는 미실행이다. 최초 원본의 실패 ID는 여전히 알 수 없다. 다른 세 모듈의 시험 계측을 바꾼 실행이므로 머신 부하나 특정 구현을 원인으로 단정하지 않으며 제한 시간도 연장하지 않는다.

## 15단계 22 · 메서드 시간과 제한 초과 판정

**신규 Intel 실행 0회, HOLD.** 현재 arm64 장비에서 [Intel 전용 명령](ai-timing/intel.py)의 사전 확인은 시험 시작 전에 종료 2로 거부됐다. 로컬 결과를 Intel 대조군에 넣지 않았다.

| 다시 읽은 자료 | AI core | 링크 제한 3초 | 연동 모듈 |
| --- | --- | --- | --- |
| Intel 원본 | 133/134 | 실패 메서드 미상 | 두 프로젝트 미실행 |
| Intel 파일 처리 대조군 | 134/134 | 미통과 기록 없음 | 57/57·60/60 |
| Intel 시작 계측 진단 | 133/134 | 55행의 JUnit 시간 초과 신호 | 두 프로젝트 미실행 |
| 13단계 arm64 원본 | 세 번 모두 134/134 | 신호 없음, 메서드 중앙값 0.496초 | 시험 범위 밖 |

Intel은 세 시도 모두 전체 Maven 종료 1이다. 원본과 진단의 통과 수가 같아도 같은 실패라는 근거는 없다. 12·13단계 arm64의 같은 환경에서 각 3회분 XML을 대조한 결과, 링크 메서드의 중앙값 차이는 −0.022초였다. **Intel에는 비교할 메서드 시간이 없으며** 이 차이로 Intel의 성능이나 실패 원인을 추정할 수 없다.

- `replay.baseline.outcome_comparison`은 같은 환경의 두 묶음을 메서드와 회차 번호로 맞춘다. 네 메서드 × 3회에서 결과 변경 `changed` 0건, 짝이 없는 `missing_pairs` 0건이다. 회차 수가 다르면 남는 회차는 변경이 아니라 누락이다.
- `deadlines`의 각 메서드 아래 `samples`에서 `local_method_seconds`는 XML 전체 시간이다. 링크는 0.496·0.501·0.481초였다. `local_method_at_or_above_call_limit`은 전체 시간이 호출 제한 이상인 회차로, **제한 초과 판정이 아니다**. `local_deadline_signals`는 아래 JUnit 예외 기준을 적용한다. 링크의 실제 제한은 55행 `extract(file)` 한 번에 3초이며 두 목록 모두 비었다.
- `versus_archived`는 Intel 한 실행에 기록된 메서드 결과를 로컬 각 회차와 비교한다. 링크 진단 1건과 arm64 3회의 결과는 3쌍 모두 달랐다. Intel 실패가 3건이라는 뜻은 아니다. 원본은 실패 ID가 없고 대조군에도 개별 통과 ID가 없어 각각 `compared` 0쌍, `missing_outcomes` 3쌍이다. 다른 세 메서드도 진단에 개별 기록이 없다. Intel 세 실행 모두 메서드 시간이 없어 결과 비교 가능 여부와 별개로 각각 `missing_timing_pairs` 3쌍이다.

저장소 루트에서 아래 함수를 정의한다. `--replay`는 보관한 묶음의 이름과 회차 번호를 유지한 폴더를 받는다. `--baseline`은 같은 환경의 다른 묶음과 비교할 때만 쓴다. 첫 명령은 보관본 판독만, 둘째는 이 장비의 실행 조건 확인까지 한다.

```bash
ai_intel() {
  mise exec python@3.12.16 -- python -B -m verification.runtime.controls.ai-timing.intel \
    --original build/phase10/hosted-M3p5dBem/52468091367 \
    --control build/phase11/hosted-NO5kPZz7/52474598740 \
    --diagnostic build/phase11/hosted-NO5kPZz7/52477356831 "$@"
}
ai_intel --replay build/phase13/17/tmp3jqywh9m --baseline build/phase12/18/tmpr5c48a02
ai_intel --replay build/phase13/17/tmp3jqywh9m --preflight
```

**로컬 macOS 15 Intel 실기에서만** 다음 명령을 실행한다. Intel용 Temurin 17.0.21.1+2의 `JAVA_HOME`과 Maven 3.9.16의 `MVN`(`bin/mvn`)을 절대 경로로 내보낸다. 보관 ZIP 외에 `--source`(기본 `build/phase7/source51`), `--repo`(기본 `build/phase7/maven51`), 새 회차를 풀 `build/phase5/runtime/objects.git`이 필요하다.

```bash
ai_intel --preflight
ai_intel --runs 3
```

- `--runs`도 [Intel 사전 확인](premain/intel.py)을 수행한다. arm64·Rosetta·호스팅 러너는 허용하지 않는다. JDK·Maven 버전 확인도 격리하며 시험 제공자와 JaCoCo를 확인한다. AI core에 Mockito 시작 계측이나 다른 시험 패치를 넣지 않는다.
- 루트와 모듈의 POM·`src` 전체를 원본 해시와 대조한다. [기존 반복 방식](#13단계-17--같은-환경의-회차끼리-비교)대로 원본 134건을 **사전에 정한 2–5회** 직렬 실행한다. 제한 완화·생략·재시도는 없다. 시험 JVM, JDK 경로, 회차별 작업·홈·임시 경로와 XML을 대조한다. 새 `summary.json`은 `build/phase15/22` 아래 별도 폴더에 남긴다.
- `deadlines`의 `archived.original: null`은 사례 정보가 없다는 뜻이다. `matching_intel_runs`에는 사전 확인을 거친 Intel 묶음이 완전하고 진단에서 신호가 있던 사례에 한해 **같은 메서드·실패 유형·원인·행**이 관측된 회차 번호가 나온다. `[]`는 이번 반복에서 그 신호를 관측하지 못함, `null`은 비교 불가다. `replay_scope: reference-only`는 Intel 재현 판정에서 제외한다.
- 종료 0은 요청한 판독·사전 확인 성공 또는 해당 묶음 전 회차 통과, 1은 묶음 내 미통과·Maven 실패, 2는 실기 부재·입력 불일치·불완전한 회차 등이다. 종료 0도 최초 실패 해결이나 배포 승인이 아니다.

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

## 13단계 17 · 같은 환경의 회차끼리 비교

12단계의 arm64 원본 3회(회당 XML 22개·134건)를 다시 판독했다. 네 메서드 모두 세 번 통과했고 중앙값은 위 표 순서대로 **0.518·0.064·0.039·0.001초**였다. 별도로 [원장](../native/runs.csv)의 Intel ZIP 세 개를 해시·실행 ID·커밋·집계와 대조했다. `archived_intel`의 원본은 `issues: null`(메서드 미상), 대조군은 `{}`(AI core 미통과 없음), 추가 진단만 링크 55행의 시간 초과 신호가 있다. Intel에는 메서드 시간이 없어 로컬 통계에 합산하지 않는다. **세 ZIP과 기존 XML의 재판독이지 새 Intel 실행이 아니다.**

저장소 루트에서 `BASE`는 `build/phase12/18` 아래 완료한 한 묶음(`summary.json`과 `1/`부터 시작하는 회차 폴더), `ORIGINAL`·`CONTROL`·`DIAGNOSTIC`은 각각 위 세 실행의 `*-macos-line51-1.zip`이 있는 폴더로 지정한다. 첫 명령은 기존 자료만 읽어 JSON을 출력한다. 두 번째는 `MVN`에 Maven 3.9.16의 `bin/mvn` 경로를 지정하고 **새로** 세 번 실행한다. 보존 자료 없이 로컬 반복만 하려면 `--baseline`·`--intel`을 생략한다.

```bash
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.ai-timing.run \
  --replay "${BASE:?}" --intel "${ORIGINAL:?}" "${CONTROL:?}" "${DIAGNOSTIC:?}"
MVN="${MVN:?}" mise exec python@3.12.16 -- python -B -m verification.runtime.controls.ai-timing.run \
  --runs 3 --baseline "$BASE" --intel "$ORIGINAL" "$CONTROL" "$DIAGNOSTIC"
```

[실행기](ai-timing/run.py)는 `build/phase5/runtime/objects.git`에서 고정 커밋의 부모 POM·모듈 POM·소스를 매회 새로 풀고 원본 시험 해시를 대조한다. `build/phase7/maven51`은 읽기 전용이며 매회 별도 홈·임시 폴더·JVM에서 [macOS 통신·쓰기 제한](../native/macos.md)과 Maven `-o`를 적용한다. 모델 호출 없이 AI core만 사전에 정한 2–5회 직렬 실행한다. 제한 시간 변경이나 실패 재시도는 없다. 새 결과는 `build/phase13/17` 아래 별도 폴더의 `summary.json`에 남긴다. 원시 로그와 XML은 공개하지 않는다.

- `--baseline`은 별도 묶음의 회차별 XML을 다시 읽어 집계와 대조한다. 커밋·macOS·아키텍처·CPU 모델/논리 수·Java/javac가 같고 각 XML의 OS·JVM 공급사/빌드·인코딩·언어가 일치해야 한다. **측정 당시 부하와 캐시까지 같다는 뜻은 아니다.**
- `runs[].evidence`는 미통과의 종류·예외·원인·시험 행을 남긴다. `case_seconds`는 원본 제한 행·호출당 초와 결과별 회차(`outcomes`)를 표시한다. 최소·중앙·최대는 통과한 메서드 전체 시간만 사용하며, 양쪽 모두 전 회차 통과한 메서드에만 `baseline.median_delta_seconds`(현재 − 기준, 초)가 있다. 메서드 시간에서 제한 시간을 빼서 시간 초과 여부를 추정하지 않는다.
- 종료 0은 현재 로컬 묶음 전부 통과, 1은 해당 묶음의 미통과 또는 Maven 실패, 2는 인자·근거·환경 불일치 또는 회차당 프로세스 120초 초과다. 수집 불완전이나 프로세스 시간 초과는 중단하고 JUnit 시간 초과로 세지 않는다. 과거 Intel 실패와 배포 **HOLD**는 종료 0이어도 바뀌지 않는다.

## 보존 자료 판독

저장소 루트에서 기존 자료만 읽는다. 새 Maven 실행·모델 호출·서비스 기동은 없다. 두 번째 명령의 `EXTRACTED`는 [호스팅 대조군](../native/README.md)의 검증된 `control-macos-line51-<시도>` 압축 해제 디렉터리다.

```bash
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.macos_ai \
  --source build/phase8/05/source51 --reference
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.macos_ai \
  --source build/phase7/source51 --control "${EXTRACTED:?}"
```

원본 시험 파일의 상대 경로와 바이트를 SHA-256으로 확인하고 134개 메서드를 식별한다. `--reference`는 보존된 22개 XML의 전체 사례와 JVM을 대조한다. `--control`은 `revision.json`, `work/result.json`, `work/cases.json`에서 원본 커밋·Intel·[파일 처리 패치](beta-offline-io.md) 해시·집계와 미통과 목록을 대조한다. 대조군에는 통과 메서드별 시간은 없다. 종료 2는 판독 불가, 1은 AI 미통과 또는 전체 Maven 실패, 0은 선택 자료의 대조 성공이다. 대조군의 실패 식별자를 과거 원본에 소급하지 않는다. 제한 완화·생략·재시도 없이 **HOLD**를 유지한다.

### 2026-12-30 미착수 그룹 재실행

원본 실행 52731384594(커밋 `d97a3d0`, 빈 커밋 push)의 `line51` macOS Intel은 과거 원본과 같은 2,697/2,710·실패 1·오류 7·종료 1이다. 대조군 진단 실행 52731499380(커밋 `19374a7`)은 macOS line51 전체 통과(3,099/3,104·종료 0)다. 원장 9행 추가(`build/phase16/stage2-zip/`). 제한 완화·생략·재시도 없이 HOLD를 유지한다.
