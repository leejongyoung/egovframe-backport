# Beta-2 Excel·MVC·AI 연동 시험 도달 여부

**2026-12-29 · HOLD.** [로컬 원본 기본 시험](line51.md#전체-프로젝트의-기본-시험)에서는 네 모듈에 모두 도달했고 394건이 통과했다. [호스팅 원본](../../contribution/phase10.md) 실행 `52468091367`에서는 세 OS 모두 Excel·MVC가 생략됐고 macOS에서는 AI 연동 두 모듈도 생략됐다. 로컬 결과로 이 공백을 채우지 않는다.

| 한 번의 실행 | Excel | MVC | ai.langchain4j | ai.springai | 도달 / 네 모듈 모두 통과 | 전체 Maven | 전체 사례 건너뜀 |
|---|---:|---:|---:|---:|---|---|---:|
| 로컬 macOS `clean verify` | 65/65 | 212/212 | 57/57 | 60/60 | 4 / 예 | 성공 | 5 |
| Linux `clean test` | 생략 | 생략 | 57/57 | 60/60 | 2 / 아니요 | 실패 | 5 |
| Windows `clean test` | 생략 | 생략 | 57/57 | 60/60 | 2 / 아니요 | 실패 | 8 |
| macOS `clean test` | 생략 | 생략 | 생략 | 생략 | 0 / 아니요 | 실패 | 5 |

- 분수는 통과/보고된 사례 수다. 생략은 Maven `SKIPPED`로 이 모듈의 XML이 없다. `skipped_cases`는 별개로 Surefire가 건너뛴 사례 수다. 위 네 실행에서는 모두 `fdl.filehandling`에만 있다. 로컬은 Windows 조건부 5건이다. 호스팅 요약만으로 사례 이름이나 실패 원인은 알 수 없다.
- 네 실행 모두 `tests_skipped_projects`는 `psl.data.mongodb`, `psl.reactive.cassandra`, `psl.reactive.mongodb`, `psl.reactive.redis` 네 곳이다. POM 설정으로 시험 실행이 꺼진 프로젝트이며 위 건너뜀 수에 더하지 않는다.
- `reached`는 `tests - skipped > 0`이다. 오류·실패도 실행에 포함한다. 대상의 `all_passed`는 원본 사례 수와 XML 수(표 순서대로 15·33·13·12)가 각각 일치하고 전부 통과한 경우다. 최상위 `all_reached`와 `all_passed`도 네 모듈만 가리킨다. 개수 일치는 클래스·메서드 집합의 동일성을 입증하지 않는다. 전체 시험 통과·배포 승인 판정이 아니다.

## 외부 URL을 로컬 입력으로 바꾼 경우

[대조군 #52474598740 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)에서는 세 OS 모두 네 모듈까지 도달했다. Linux와 Windows는 각각 394/394, macOS는 393/394다. Windows는 Batch 오류로 전체 Maven은 실패했다. macOS의 Excel 64/65에서 `EgovExcelBatchUploadTest.testDefaultUploadExcelAutoIsUnsupportedForOtherImplementations` 174행의 `Mockito.mock`이 `IllegalStateException`으로 끝났다. [이 모듈만 별도 계측하는 차이](controls/macos-excel.patch)는 최초 대조군에 포함하지 않았다. [기본 사본과 추가 서비스 사본](beta-services/README.md)도 합산하지 않는다.

[추가 진단 #52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)에서 macOS Excel은 65/65, MVC는 212/212였다. 대신 [AI core 제한 시간 초과](controls/macos-ai.md)로 연동 두 모듈이 생략됐다. 앞선 117건을 가져와 이번 실행의 통과로 기록하지 않는다.

## 재판독

저장소 루트에서 [판독기](../../tools/beta_coverage.py)를 실행한다. `--local`은 보관한 한 디렉터리의 `source51` POM·Surefire XML과 `verify.log`를 [전체 판독기](../../tools/reactor51.py)로 다시 집계하고 `results.json`과 대조한다. `--result`는 [native](native/README.md) 결과 한 파일만 읽는다. 실행·시도·OS·커밋과 아티팩트 무결성은 별도로 확인한다. 호스팅 원본 XML을 재판독한 결과가 아니다.

```bash
mise exec python@3.12.16 -- python -m tools.beta_coverage --local build/phase8/05
run=build/phase10/hosted-M3p5dBem/52468091367
for os in linux windows macos; do
  mise exec python@3.12.16 -- python -m tools.beta_coverage \
    --result "$run/original-$os-line51-1/work/result.json" || printf '%s 종료 %s\n' "$os" "$?"
done
```

새 실행은 `mise exec python@3.12.16 -- python -m tools.beta_coverage --result "$work/result.json"`으로 따로 판독한다. 종료 0은 네 모듈 전부 통과 및 Maven 성공, 1은 네 모듈 미완료 또는 Maven 실패, 2는 판독 불가다. 0이어도 다른 프로젝트의 시험 비활성화·사례 건너뜀은 남을 수 있다.
