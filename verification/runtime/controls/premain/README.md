# macOS Intel의 Mockito 시작 계측

**HOLD.** macOS 15 Intel에서 보관한 Beta-2 시도 1의 통과/전체다. 새 실행이 아니다.

| 모듈 | [원본](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1) | [파일 처리 대조](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1) | [세 모듈 시작 계측 진단](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1) |
| --- | ---: | ---: | ---: |
| Reactive | 15/16 | 15/16 | 16/16 |
| Boot Logging | 12/17 | 12/17 | 17/17 |
| Excel | reactor 미실행 | 64/65 | 65/65 |

원본에서 파일 처리 시험에 오류가 있었고 Excel은 실행되지 않았다. 원본에는 사례별 기록이 없다. `passed_delta`는 **대조 → 진단** 차이다. 대조와 진단 모두 XML 4·5·15개, 시험 16·17·65건이다. 대조의 `IllegalStateException` 1·5·1건은 진단에서 관측되지 않았다. 보관본에 통과 메서드 목록이 없고 세 모듈을 함께 바꿨으므로 사례별 동일성·단독 효과·동적 부착 실패를 단정하지 않는다.

전체 Maven 종료는 **각각 1**(2,697/2,710 · 3,092/3,104 · 2,981/2,987)이다. 진단에서 [AI core 시간 초과](../macos-ai.md)가 남았다.

**2026-12-30 재실행.** BILLING 정정 후 대조군 진단 실행 52712635527(커밋 `60e0aec`)의 `line51` macOS Intel 전체 시험이 **전체 통과**(통과 3,099/3,104·오류 0·Maven 종료 0)다. 과거 진단(전체 종료 1)과 다르고 과거 파일 처리 대조(전체 종료 0)와 같은 방향이다. 원본 실행 52710166389(커밋 `b2c6606`)의 `line51`은 과거 원본과 같은 2,697/2,710·실패 1·오류 7·종료 1이다. 근거 `build/phase16/16`·원장 행 추가. 세 모듈을 함께 바꾼 진단이므로 단독 효과는 여전히 미확정이다. arm64 시험을 Intel 결과에 넣지 않는다.

## 오프라인 재판독

저장소 루트에서 아래 예시의 폴더를 각 실행의 `*-macos-line51-1.zip` 보관 위치에 맞춘다. 기본 Git DB는 `build/phase5/runtime/objects.git`이다.

```bash
premain() {
  mise exec python@3.12.16 -- python -B -m verification.runtime.controls.premain.run \
    --original build/phase10/hosted-M3p5dBem/52468091367 \
    --control build/phase11/hosted-NO5kPZz7/52474598740 \
    --diagnostic build/phase11/hosted-NO5kPZz7/52477356831 "$@"
}
premain
```

[원장](../../native/runs.csv)의 ZIP SHA-256, 시도별 워크플로 커밋, macOS X64, [Beta-2 원본](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1), 집계와 대조·진단 패치를 확인한다. `runs`에 실행·산출물 ID, 해시, 파일 처리 및 전체 결과를 남긴다. `build/phase15/21`의 임시 사본에서 원본 시험 수와 보관 미통과 사례의 클래스·메서드를 대조한다. `recorded_verdicts`는 실제 보관한 메서드 판정만 표시한다. 원본은 기록 자체가 없고(`null`), 대조 98건 중 7건, 진단 98건 중 0건만 ID가 남았다. `unrecorded`는 실행 집계 중 ID가 없는 건수다. [진단 패치](../../native/run.py)는 JaCoCo `prepare-agent`를 `@{argLine}`으로 유지하고 해당 Surefire JVM에만 Mockito 5.24.0을 추가한다. 보관 ZIP은 실제 포크 인수·JaCoCo 실행 자료·JDK 세부 빌드의 증거가 아니다.

## 같은 Intel 호스트에서 모듈별 비교

**로컬 macOS 15 Intel 전용**이다. 위 세 ZIP과 Git DB, [검증 기준](../../../../artifacts/build-environment.md)의 Intel용 Temurin **17.0.21.1+2**(`JAVA_HOME`), Maven **3.9.16**의 `bin/mvn`(`MVN`), [JUnit Platform 제공자 포함](../../native/README.md) 전용 캐시를 준비한다. 두 환경 변수 모두 절대 경로를 쓴다. 위 함수를 정의한 셸에서 실행한다.

```bash
premain --preflight --repo build/phase7/maven51 &&
premain --rerun --repo build/phase7/maven51
```

- `--preflight`는 시험을 시작하지 않는다. arm64·Rosetta·다른 OS·GitHub Actions를 거부한다. JaCoCo 0.8.15와 Mockito 5.24.0 JAR의 SHA-256, 오프라인 제공자, 격리 안에서 `javac`와 Maven을 구동하는 JVM의 배포판·빌드·경로·OS를 확인한다. `preflight.status`가 `unavailable`이면 `local` 실측은 없다. `ready`도 시험 통과가 아니다.
- `--rerun`도 같은 확인부터 한다. [macOS 격리](../../native/macos.py)로 통신을 차단하고 캐시는 읽기만 한다. 모듈마다 새 사본 한 쌍에서 `-o -fae -pl 대상하나 -am clean test`를 각각 실행하고 이를 **3쌍씩** 반복한다(총 18회). 두 사본에 같은 파일 처리 대조를 적용하고 두 번째에만 **대상 POM 하나**의 시작 계측을 추가한다. 동적 부착 허용·금지 옵션은 넣지 않는다.
- `local.modules`의 `pairs`에 각 실행의 패치·선별 프로젝트 상태·Maven 종료·메서드별 판정·생략 사유 해시·미통과 사례를 남긴다. 대상 포크 명령과 각 XML의 `sun.java.command`를 연결하고 JVM·macOS 버전·격리 경로·메서드 목록·JaCoCo 자료를 확인한다. 두 클래스 경로의 일치와 JAR 해시·순서를 대조한다. Byte Buddy 본체는 Boot Logging 1.18.3, 나머지 1.17.7이며 에이전트는 1.17.7이다. Mockito Core·JUnit Jupiter 5.24.0, Objenesis 3.3도 확인한다.
- `changes`는 쌍별 판정 변화, `stable`은 같은 조건을 반복했을 때의 일치다. `matches_archive`는 보관 **미통과** 메서드·상태·예외 형식·행·원인 형식까지 같은지를 나타낸다. 원문 로그·XML은 임시 사본과 함께 삭제한다.

기본 종료 0은 보관 진단 세 모듈 통과, 1은 미통과다. `--preflight`는 환경이 준비되면 0이다. `--rerun`은 아홉 쌍 모두 **대조 오류까지 재현**되고 각 진단의 선별 Maven과 대상 사례가 모두 통과해야 0이다. 양쪽 모두 통과해도 대조 오류가 재현되지 않으면 1이다. 입력·환경·증거 불일치나 시간 초과는 2다. 전체 reactor 승인과 구분한다.

**2026-12-30 단계 2 호스팅 재실행.** 원본 실행 52731384594(커밋 `d97a3d0`, 빈 커밋 push)의 `line51` macOS Intel은 과거 원본과 같은 2,697/2,710·실패 1·오류 7·종료 1이다. 대조군 진단 52731499380(커밋 `19374a7`)은 macOS line51 전체 통과(3,099/3,104·종료 0)로 BILLING 정정 후와 같은 방향이다. 원장 9행 추가(`build/phase16/stage2-zip/`). 단독 효과는 여전히 미확정이다.
