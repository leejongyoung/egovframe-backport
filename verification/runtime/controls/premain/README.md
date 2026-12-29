# 17 · macOS Intel의 Mockito 시작 계측

**HOLD.** macOS 15 Intel에서 보관한 Beta-2 시도 1의 통과/전체다. 새 실행이 아니다.

| 모듈 | [원본](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1) | [파일 처리 대조](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1) | [세 모듈 시작 계측 진단](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1) |
| --- | ---: | ---: | ---: |
| Reactive | 15/16 | 15/16 | 16/16 |
| Boot Logging | 12/17 | 12/17 | 17/17 |
| Excel | reactor 미실행 | 64/65 | 65/65 |

원본에는 사례별 기록이 없다. `passed_delta`는 **대조 → 진단** 차이다. 두 실행의 XML 수와 시험 수는 모듈별로 같다. 대조군의 오류 1·5·1건은 진단에 없었다. 통과한 메서드 목록은 보관되지 않아 사례별 동일성까지 입증하지 않는다. 세 모듈을 함께 바꿨으므로 단독 효과나 동적 부착 실패를 단정하지 않는다. 세 실행 모두 전체 Maven 종료는 1이다.

## 오프라인 재판독

저장소 루트에서 각 환경 변수에 해당 실행의 원본 ZIP이 있는 폴더를 지정한다. 기본 Git DB는 `build/phase5/runtime/objects.git`이다.

```bash
mise exec python@3.12.16 -- python -m verification.runtime.controls.premain.run \
  --original "$ORIGINAL" --control "$CONTROL" --diagnostic "$DIAGNOSTIC"
```

[원장](../../native/runs.csv)의 ZIP 해시·러너·원본 커밋·집계를 확인한다. [Beta-2](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)의 POM과 파일 처리 시험만 `build/phase12/17` 아래 임시 폴더로 읽어 [기존 실행기](../../native/run.py)의 진단 패치를 적용한다. 루트 JaCoCo `prepare-agent`를 `@{argLine}`으로 유지하고 해당 Surefire JVM에만 원본 Mockito 5.24.0을 `-javaagent`로 추가하는 설정을 검사한다. 동적 부착 허용 옵션을 추가하거나 [네트워크 격리](../../native/macos.py)를 바꾸지 않는다. 별도 Linux 시험의 `-XX:+DisableAttachMechanism`을 호스팅 JVM 옵션으로 간주하지 않는다. 설정 대조이며 실제 JVM 인수나 JaCoCo 실행 파일 검증은 아니다.

종료 0은 진단의 세 모듈 전부 통과, 1은 해당 모듈에 미통과 존재, 2는 입력·근거·설정 불일치다. 전체 reactor 승인과 구분한다.
