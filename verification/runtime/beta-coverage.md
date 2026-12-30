# Beta-2 전체 회귀 · 실행별 도달 범위

**2026-12-30 · HOLD.** [Beta-2 원본](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)과 Phase 13·14 Linux 기본 대조군은 각각 **3,099/3,104**다. 원본 POM이 끈 서비스 네 모듈의 **37/37**은 별도 실행이다. 기본 시험의 미실행을 메우지 않으며 전건 통과가 아니다. **엄격 종료 코드는 1**이다. Maven 성공과 별개로 기본 사본에 Windows 전용 파일 시험 생략 5건과 서비스 네 모듈의 비활성 설정이 남았다. 호스팅 러너는 새로 실행하지 않았다.

## 분모와 미실행

- 기본 시험은 전체 34개 프로젝트 중 POM 3개, 시험 없는 스타터 3개, POM에서 `skipTests`를 켠 서비스 4개를 뺀 **24개**다. `expected_tests`는 [로컬 원본](line51.md#전체-프로젝트의-기본-시험)의 프로젝트별 기록 수를 기준으로 한다. `count_differences`는 서로 상쇄되는 증감도 프로젝트별로 남긴다.
- **통과 / 기록**의 분모는 해당 실행의 XML 사례 수다. 기록 = 통과 + 실패 + 오류 + 건너뜀, 실행 = 기록 − 건너뜀이다. `missing_projects`는 실행 0건인 시험 대상과 사유, `failed_projects`는 Maven 실패 프로젝트와 실패·오류 수다. 프로젝트 생략은 사례 건너뜀에 포함하지 않는다.
- [Linux 서비스 사본](beta-services/README.md)은 원본 Java에서 추출한 네 모듈의 사례 목록을 기준으로 삼는다. 전체 7개 프로젝트의 200건에서 선행 `fdl.logging` 40건, `fdl.cmmn` 123건, 루트 0건을 뺐다. `psl.data.mongodb` 3건, `psl.reactive.cassandra` 5건, `psl.reactive.mongodb` 1건, `psl.reactive.redis` 28건의 사례 ID에 누락·추가가 없었다. 설정 시험도 있어 37건 모두 DB 왕복을 입증하지는 않는다.

| 사본 | Maven | 도달 / 대상 | XML | 통과 / 기록 | 실패·오류·건너뜀 |
| --- | --- | ---: | ---: | ---: | ---: |
| 로컬 macOS 원본 `clean verify` | 성공 | 24 / 24 | 374 | 3,099 / 3,104 | 0·0·5 |
| Phase 14 Linux arm64 기본 `services-wwH04Tij/default` | 성공 | 24 / 24 | 374 | 3,099 / 3,104 | 0·0·5 |
| Phase 14 Linux arm64 서비스만 `services-wwH04Tij/services` | 성공 | 4 / 4 | 6 | 37 / 37 | 0·0·0 |
| Phase 13 Linux arm64 기본 · [로컬 입력](controls/beta-offline-io.md) `services-hBnrZkS3/default` | 성공 | 24 / 24 | 374 | 3,099 / 3,104 | 0·0·5 |
| Phase 13 Linux arm64 서비스만 `services-hBnrZkS3/services` | 성공 | 4 / 4 | 6 | 37 / 37 | 0·0·0 |
| Linux arm64 기본 · [로컬 입력](controls/beta-offline-io.md) `services-GcY6UAhj/default` | 성공 | 24 / 24 | 374 | 3,099 / 3,104 | 0·0·5 |
| Linux arm64 서비스만 `services-SV09aNP7/services` | 성공 | 4 / 4 | 6 | 37 / 37 | 0·0·0 |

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

## 두 Linux 실행의 사례별 대조

```sh
mise exec python@3.12.16 -- python -B -m tools.beta_coverage \
  --verify build/phase14/24/services-wwH04Tij \
  --compare-legacy build/phase12/21/services-hBnrZkS3
```

각 실행을 원본과 먼저 대조하고 두 실행의 `모듈 + 클래스#메서드`와 결과를 직접 비교한다. `legacy_comparison.changes`의 기본 24개·서비스 4개·선행 시험 2개 모듈 모두 누락·추가·결과·생략 사유 차이가 없었다(`cases_match=true`). 각 실행의 `service_only.overlap_differences`도 비었다. 선행 163건은 기본 사본에도 있는 같은 ID로, 서비스 실적에 더하지 않는다. 서비스 사본의 선택 범위 밖 모듈에서 시험 XML이 나오면 판독을 중단한다.

- `skip_reasons`는 사례별 XML 사유다. 같은 5건이 Linux에서는 `Disabled on operating system: Linux`, 원본에서는 `Disabled on operating system: Mac OS X`였다. 원본 사유가 다르면 판독을 중단하고 Linux 사유가 없거나 다르면 `reconciled`가 거짓이다.
- `unreported`는 예상했지만 XML에 없는 ID와 프로젝트 분류다. `disabled_service_ids`는 기본 POM 비활성 때문에 기본 분모 밖인 37건이다. 어느 쪽도 XML의 `skipped` 수에 보태지 않는다.
- 두 실행 모두 `ids_complete=true`, `reconciled=true`이나 `strict_passed=false`로 종료 1이다. Phase 14 XML은 실행 ID에 연결되지만 `legacy_comparison.previous`의 Phase 13 XML은 그렇지 않다. 이 비교로 이전 XML의 출처나 Windows 결과까지 입증할 수 없다.

## 기본·서비스 한 쌍 검사

Phase 14부터 [격리 실행기](beta-services/README.md)로 두 사본을 만들고 저장소 루트에서 `mise exec python@3.12.16 -- python -B -m tools.beta_coverage --verify "$run"`으로 검사한다. `run`은 실행기가 출력한 결과 경로다. 호스팅 자료는 필요 없다. `--baseline` 기본값은 `build/phase8/05`다.

- 기본 사본은 원본 `clean verify`의 3,104개 ID 및 각 결과와, 서비스 사본은 원본 Java에서 추출한 37개 ID 및 각각의 통과 여부와 대조한다. `differences`의 `missing`·`unexpected`는 대체·누락 ID, `outcomes`는 같은 ID에서 달라진 결과다. 서비스의 선행 163건은 원본과 별도 대조해 `prerequisite_differences`에만 남기며 37건에 더하지 않는다.
- 네트워크 격리·정리 기록을 확인하고 각 사본의 집계와 XML에서 실행 ID와 범위를 확인한다. `ids_complete`는 사례 목록 일치, `reconciled`는 원본 대비 기본 결과 일치 및 별도 서비스·선행 사례 통과를 뜻한다. **일치해도 원본에서 건너뛴 사례는 미실행**이다. `strict_passed`는 기본의 건너뜀·POM 비활성까지 없어야 한다.
- 종료 0은 엄격 검사 통과, 1은 건너뜀·미통과 등 회귀 기준 미충족, 2는 실행 ID·범위 불일치, 증빙 누락·모순, 사례 ID 누락·추가 등이다. 어느 경우에도 배포 승인과 무관하다.

실행 ID를 넣기 전의 Phase 13 보관본은 아래처럼 재판독한다. `--legacy`는 ID 없는 두 사본에만 사용한다. 이 보관본에서 `xml_run_bound=false`, `ids_complete=true`, `reconciled=true`이고 세 가지 사례 차이는 모두 비었다. `strict_passed=false`로 종료 1이다. 이전 XML만으로 실행 간 혼입을 배제할 수는 없다.

```sh
mise exec python@3.12.16 -- python -B -m tools.beta_coverage \
  --verify build/phase12/21/services-hBnrZkS3 --legacy
```

## 재판독

저장소 루트에서 [판독기](../../tools/beta_coverage.py)를 실행한다. `--inventory`는 로컬 원본과 Linux 두 사본의 Maven 로그·Surefire XML을 [다시 집계](../../tools/reactor51.py)해 `results.json`과 대조한다.

- 원본은 태그의 POM과 `src` 파일 총 1,575개, Linux 기본은 그중 스트림 시험 한 파일만 바꾼 사본, 서비스는 네 POM의 `skipTests`만 끈 사본이어야 한다. 파일 경로와 내용의 SHA-256을 사본별로 확인한다. Linux의 `inputs`에서는 커밋도 대조한다. 로컬의 파일 일치는 같은 트리를 가리키는 다른 커밋과의 구별까지 보장하지 않는다.
- 원본을 기준으로 채택하려면 XML 374개의 프로젝트별 `클래스#메서드` 집합과 생략한 5개 ID가 보관 기준과 같아야 한다. XML의 OS·아키텍처·실행 경로와 사례 중복·재시도도 확인한다. 기본 대조군의 `baseline_ids_match`와 `baseline_skips_match`가 각각 사례·생략 ID 일치 여부다.
- `service_only.reactor_totals`는 선행 시험 포함, `service_only.totals`는 네 모듈만이다. `expected.json`도 원본 37개 ID와 대조한다. 서비스용 `all_passed`는 Maven 성공, 사례 일치, 전건 통과 및 판독 문제 없음이 모두 필요하다. [서비스 격리·정리 기록](ai-integrations/README.md)은 별도로 확인한다.
- 호스팅은 [원장](native/runs.csv)에 등록된 Beta-2 ZIP 해시·Maven 종료·집계를 확인하고 내부 `work/result.json`을 읽는다. 호스팅 XML 원문이나 통과 사례 ID를 검증한 결과는 아니다.

```bash
mise exec python@3.12.16 -- python -B -m tools.beta_coverage \
  --inventory build/phase8/05 --linux build/phase12/21/services-hBnrZkS3 \
  --hosted build/phase10/hosted-M3p5dBem/52468091367 \
           build/phase11/hosted-NO5kPZz7/{52474598740,52477356831}
```

기본과 서비스를 함께 실행한 경우 `--linux`에 두 폴더의 상위 경로를 준다. 이전 두 실행은 위 명령에서 `--linux build/phase11/16/services-GcY6UAhj --services build/phase12/21/services-SV09aNP7`로 바꿔 대조한다. 이때는 `--services`로 지정한 실행의 `scope=services`와 모듈별 `case_ids`를 대조하고 기본 사본과 함께 보관된 서비스 결과는 읽지 않는다. 이전 기본 대조군도 원본과 사례 ID 3,104개와 생략 ID 5개가 일치했다.

2026-12-30 재집계(`build/phase16/24/run-95PzWknR`, 위 명령 그대로)에서 판정 HOLD, baseline 24/24 프로젝트·XML 374개·통과 3,099/3,104·생략 5, 서비스 37/37(실패·오류·생략 0)이 재확인됐다. 종료 0·판정 HOLD 그대로다.

`baseline`, `default_linux`, `service_only`, `native`의 실행·OS별 결과를 따로 출력한다. 종료 0은 **재집계 완료**로 Maven 실패도 그대로 포함한다. 필수 근거가 없거나 불일치하면 종료 2다.

한 번의 실행에서 네 모듈 도달 여부만 판정하려면 `--local` 또는 `--result`를 쓴다. `--result`는 [native](native/README.md) 결과 한 파일만 읽으므로 실행·시도·OS·커밋과 아티팩트 무결성은 별도로 확인한다.

```bash
mise exec python@3.12.16 -- python -B -m tools.beta_coverage --local build/phase8/05
run=build/phase10/hosted-M3p5dBem/52468091367
for os in linux windows macos; do
  mise exec python@3.12.16 -- python -B -m tools.beta_coverage \
    --result "$run/original-$os-line51-1/work/result.json" || printf '%s 종료 %s\n' "$os" "$?"
done
```

`--local`과 `--result`의 종료 0은 네 모듈 전부 통과 및 Maven 성공, 1은 네 모듈 미완료 또는 Maven 실패, 2는 판독 불가다. 0이어도 다른 프로젝트의 시험 비활성화·사례 건너뜀은 남을 수 있다.
