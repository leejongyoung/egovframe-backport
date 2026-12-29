# Beta-2 전체 회귀 · 실행별 도달 범위

**2026-12-29 · HOLD.** [Beta-2 원본](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)과 Linux 기본 사본은 각각 **3,099/3,104**다. 둘 다 파일 시험 5건을 건너뛰었고 POM에서 시험을 끈 서비스 네 곳은 이 분모에 없다. 서비스 사본의 **37/37**을 더하지 않는다. 아래는 보관 자료 재집계로, 호스팅 러너를 새로 실행한 결과가 아니다.

## 분모와 미실행

- 기본 시험은 전체 34개 프로젝트 중 POM 3개, 시험 없는 스타터 3개, POM에서 `skipTests`를 켠 서비스 4개를 뺀 **24개**다. `expected_tests`는 [로컬 원본](line51.md#전체-프로젝트의-기본-시험)의 프로젝트별 기록 수를 기준으로 한다. `count_differences`는 서로 상쇄되는 증감도 프로젝트별로 남긴다.
- **통과 / 기록**의 분모는 해당 실행의 XML 사례 수다. 기록 = 통과 + 실패 + 오류 + 건너뜀, 실행 = 기록 − 건너뜀이다. `missing_projects`는 실행 0건인 시험 대상과 사유, `failed_projects`는 Maven 실패 프로젝트와 실패·오류 수다. 프로젝트 생략은 사례 건너뜀에 포함하지 않는다.
- [Linux 서비스 사본](beta-services/README.md)은 원본 Java에서 추출한 네 모듈의 사례 목록을 기준으로 삼는다. 전체 7개 프로젝트의 200건에서 선행 `fdl.logging` 40건, `fdl.cmmn` 123건, 루트 0건을 뺐다. `psl.data.mongodb` 3건, `psl.reactive.cassandra` 5건, `psl.reactive.mongodb` 1건, `psl.reactive.redis` 28건의 사례 ID에 누락·추가가 없었다.

| 사본 | Maven | 도달 / 대상 | XML | 통과 / 기록 | 실패·오류·건너뜀 |
| --- | --- | ---: | ---: | ---: | ---: |
| 로컬 macOS 원본 `clean verify` | 성공 | 24 / 24 | 374 | 3,099 / 3,104 | 0·0·5 |
| Linux arm64 기본 · [로컬 입력](controls/beta-offline-io.md) | 성공 | 24 / 24 | 374 | 3,099 / 3,104 | 0·0·5 |
| Linux arm64 서비스만 | 성공 | 4 / 4 | 6 | 37 / 37 | 0·0·0 |

### 보관한 호스팅 x64 결과

[원본 #52468091367](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1) · [대조군 #52474598740](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1) · [진단 #52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1) 각 시도 1이다. **대조군 Linux만 Maven 성공**이다. 진단에는 Linux 작업이 없다.

| 실행 · OS | 도달 / 대상 | 통과 / 기록 | 실패·오류·건너뜀 | 미실행 프로젝트 (원본 대비 사례 차이) | 실패·오류 프로젝트 |
| --- | ---: | ---: | ---: | --- | --- |
| 원본 Linux | 22 / 24 | 2,821 / 2,827 | 0·1·5 | Excel·MVC (−277) | 파일 |
| 원본 Windows | 22 / 24 | 2,816 / 2,827 | 1·2·8 | Excel·MVC (−277) | 파일·Batch |
| 원본 macOS | 20 / 24 | 2,697 / 2,710 | 1·7·5 | Excel·MVC·AI 연동 둘 (−394) | AI core·파일·Reactive·Boot Logging |
| 대조군 Linux | 24 / 24 | 3,099 / 3,104 | 0·0·5 | 없음 | 없음 |
| 대조군 Windows | 24 / 24 | 3,094 / 3,104 | 1·1·8 | 없음 | Batch |
| 대조군 macOS | 24 / 24 | 3,092 / 3,104 | 0·7·5 | 없음 | Excel·Reactive·Boot Logging |
| 진단 Windows | 24 / 24 | 3,095 / 3,104 | 0·1·8 | 없음 | [Batch](controls/windows-batch.md) |
| 진단 macOS | 22 / 24 | 2,981 / 2,987 | 1·0·5 | AI 연동 둘 (−117) | [AI core](controls/macos-ai.md) |

## Excel·MVC·AI 연동 시험 도달 여부

로컬 원본에서는 네 모듈의 394건이 통과했다. [호스팅 원본](../../contribution/phase10.md)에서는 세 OS 모두 Excel·MVC가 생략됐고 macOS에서는 AI 연동 두 모듈도 생략됐다. 로컬 결과로 이 공백을 채우지 않는다.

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

저장소 루트에서 [판독기](../../tools/beta_coverage.py)를 실행한다. `--inventory`는 로컬 원본과 Linux 두 사본의 POM·Maven 로그·Surefire XML을 [다시 집계](../../tools/reactor51.py)해 보관한 `results.json`과 대조한다. 호스팅은 [원장](native/runs.csv)에 등록된 Beta-2 ZIP 해시·Maven 종료·집계를 확인하고 내부 `work/result.json`을 읽는다. 호스팅 XML 원문이나 통과 사례 ID를 검증한 결과는 아니다.

```bash
mise exec python@3.12.16 -- python -m tools.beta_coverage \
  --inventory build/phase8/05 --linux build/phase11/16/services-GcY6UAhj \
  --hosted build/phase10/hosted-M3p5dBem/52468091367 \
           build/phase11/hosted-NO5kPZz7/{52474598740,52477356831}
```

`baseline`, `default_linux`, `service_only`, `native`의 실행·OS별 결과를 따로 출력한다. 종료 0은 **재집계 완료**로 Maven 실패도 그대로 포함한다. 필수 근거가 없거나 불일치하면 종료 2다.

한 번의 실행에서 네 모듈 도달 여부만 판정하려면 `--local` 또는 `--result`를 쓴다. `--result`는 [native](native/README.md) 결과 한 파일만 읽으므로 실행·시도·OS·커밋과 아티팩트 무결성은 별도로 확인한다.

```bash
mise exec python@3.12.16 -- python -m tools.beta_coverage --local build/phase8/05
run=build/phase10/hosted-M3p5dBem/52468091367
for os in linux windows macos; do
  mise exec python@3.12.16 -- python -m tools.beta_coverage \
    --result "$run/original-$os-line51-1/work/result.json" || printf '%s 종료 %s\n' "$os" "$?"
done
```

`--local`과 `--result`의 종료 0은 네 모듈 전부 통과 및 Maven 성공, 1은 네 모듈 미완료 또는 Maven 실패, 2는 판독 불가다. 0이어도 다른 프로젝트의 시험 비활성화·사례 건너뜀은 남을 수 있다.
