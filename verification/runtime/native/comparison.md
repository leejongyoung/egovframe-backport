# 3개 OS의 원본·시험 전용 대조군·별도 진단

**x64 보관본 15건 중 Maven 성공은 Linux Beta-2 대조군 1건뿐이다. 두 계열 모두 HOLD다.** 이번 대조에서 호스팅 신규 실행은 0건이다. Windows와 Intel macOS도 과거 결과이며 현재 환경에서 다시 시험한 값이 아니다.

각 칸은 **Maven 결과 · XML 사례 통과/전체 · XML이 있는 프로젝트 수**다. 프로젝트 전체는 4.3.2가 31개, Beta-2가 34개다. ‘대상 아님’은 진단을 편성하지 않은 조합으로, 실패나 프로젝트 생략이 아니다.

| OS · 계열 | 원본 | 대조군 | 별도 진단 |
| --- | --- | --- | --- |
| Linux · 4.3.2 | 실패 · 1,848/1,878 · 22개 | 실패 · 1,888/1,904 · 23개 | 대상 아님 |
| Linux · Beta-2 | 실패 · 2,821/2,827 · 22개 | **성공 · 3,099/3,104 · 24개** | 대상 아님 |
| macOS · 4.3.2 | 실패 · 1,848/1,878 · 22개 | 실패 · 1,888/1,904 · 23개 | 대상 아님 |
| macOS · Beta-2 | 실패 · 2,697/2,710 · 20개 | 실패 · 3,092/3,104 · 24개 | 실패 · 2,981/2,987 · 22개 |
| Windows · 4.3.2 | 실패 · 1,812/1,846 · 20개 | 실패 · 1,826/1,846 · 20개 | 실패 · 1,826/1,846 · 20개 |
| Windows · Beta-2 | 실패 · 2,816/2,827 · 22개 | 실패 · 3,094/3,104 · 24개 | 실패 · 3,095/3,104 · 24개 |

## Maven 성공과 시험 범위 읽기

- **일부 건너뜀(`partial`)**은 프로젝트가 성공했지만 XML에 통과와 건너뜀이 함께 있는 경우다. 15건 중 7건에서 파일 처리 모듈이 해당한다. 4.3.2의 Linux·macOS 대조군은 57/61, Beta-2의 Linux·macOS 대조군과 macOS 진단은 186/191, Windows Beta-2 대조군·진단은 183/191이다. 따라서 Linux Beta-2도 5건은 통과가 아니다. 원본처럼 오류도 있으면 `partial`이 아니라 `test-issues`다.
- **XML에 전부 건너뜀(`all-skipped`)**으로 기록된 프로젝트는 이번 15건에 없다. 이는 XML 자체가 없는 경우와 다르다. Linux Beta-2 대조군의 성공 34개 중 10개는 POM 3개, 시험 비활성화 4개, 시험 없음 3개로 XML이 없다. XML 유무는 코드 커버리지나 모든 시험 ID의 일치를 뜻하지 않는다.
- **진단의 분모는 해당 작업에 한정한다.** macOS Beta-2 진단은 프로젝트 성공/실패/생략이 31/1/2다. [AI core 실패](../controls/macos-ai.md)로 생략된 연동 두 프로젝트를 대조군의 117건으로 채우지 않는다. Windows 4.3.2는 20/8/3으로 Excel·배치·JPA가 생략됐고, Windows Beta-2는 33/1/0으로 [배치 오류](../controls/windows-batch.md) 1건이 남았다.

## 처음 달라진 프로젝트와 리액터 미실행

보관 15건의 Actions 작업은 **성공 1·실패 14·취소 0**이다. 진단 미편성 3칸은 이 분모에 없다. 작업별로 중복을 포함해 프로젝트 실패는 **66회**, 리액터 미실행(`SKIPPED`)은 **21회**다. 이와 별개로 XML에 기록된 사례 건너뜀은 **80건**이며 모두 `fdl.filehandling`에서 나왔다. 실패한 프로젝트의 건너뜀도 포함한다. XML이 없는 나머지는 POM 45회, 시험 소스 없음 28회, 시험 없음 24회, 시험 비활성화 32회, MVC 컴파일 실패 7회다. 컴파일 실패는 실패 66회에 포함된다.

아래는 **원본 → 대조군 → 별도 진단** 순서다. `없음`은 해당 작업에서 미실행 프로젝트가 없다는 뜻이다. `—`는 작업 자체가 없다. 프로젝트명에서 `org.egovframe.rte.`를 생략했다.

| OS · 계열 | 원본 미실행 | 대조군 미실행 | 진단 미실행 | 원본→대조군 첫 차이 | 대조군→진단 첫 차이 |
| --- | --- | --- | --- | --- | --- |
| Linux · 4.3.2 | fdl.excel | 없음 | — | 12번 fdl.filehandling | — |
| Linux · Beta-2 | fdl.excel, ptl.mvc | 없음 | — | 14번 fdl.filehandling | — |
| macOS · 4.3.2 | fdl.excel | 없음 | — | 12번 fdl.filehandling | — |
| macOS · Beta-2 | ai.langchain4j, ai.springai, fdl.excel, ptl.mvc | 없음 | ai.langchain4j, ai.springai | 2번 ai.core | 2번 ai.core |
| Windows · 4.3.2 | bat.core, fdl.excel, psl.data.jpa | bat.core, fdl.excel, psl.data.jpa | bat.core, fdl.excel, psl.data.jpa | 12번 fdl.filehandling | 프로젝트 집계 동일 |
| Windows · Beta-2 | fdl.excel, ptl.mvc | 없음 | 없음 | 14번 fdl.filehandling | 9번 bat.core |

첫 차이는 루트를 1번으로 세어 **리액터 상태·분류·XML 수·사례 집계** 중 하나라도 달라지는 첫 프로젝트다. 4.3.2는 보관 JSON이 POM 선언 순서라 같은 원본의 Maven `Reactor Summary`(`build/phase9/05/original/maven.log`)를, Beta-2는 원본 보고서가 보존한 리액터 순서를 기준으로 고정했다. 실제 호스팅 실패 시각이나 최초 실패 메서드를 복원한 것이 아니다. 예컨대 Windows 4.3.2의 첫 실패는 세 작업 모두 4번 `psl.dataaccess`다. 원본과 대조군은 12번에서 처음 달라지지만 둘 다 실패다(사례 실패 1→0, 오류 2→1, 통과 53→55). 진단과 대조군의 집계가 같아도 개별 사례가 같다는 뜻은 아니다.

## 원본과 대조군의 차이

**두 계열 모두 보류(HOLD).** [원본 실행 52468091367](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1)은 Maven 성공 0/6, [대조군 실행 52474598740](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)은 **Linux Beta-2만 성공**했다. 모두 `stage=report`까지 도달했다. 나머지 11건은 `maven-failure`이고 실행기 오류가 아니다. 별도 진단 실행은 포함하지 않았다.

[실행 조건](README.md)은 x64 호스팅 러너에서 외부 통신을 막고 루트의 `-o -fae clean test`를 한 번씩 실행하는 것이다. 원본 캐시 준비 뒤 시험 사본에서만 4.3.2는 XSD·홈 경로·외부 조회, Beta-2는 외부 조회를 바꿨다. validation 클래스나 별도 서버는 넣지 않았다. 여러 시험을 함께 바꾼 결과에서 개별 수정의 효과를 분리할 수 없다.

프로젝트는 **성공/실패/생략**, 사례는 XML에 기록된 **통과/전체**다. 실패·오류·건너뜀은 사례 수다. 차이는 대조군에서 원본을 뺀 값이다.

| OS · 계열 | 프로젝트 전 → 후 | 통과/전체 전 → 후 | 통과 차이 | 실패/오류/건너뜀 전 → 후 | XML 전 → 후 |
| --- | --- | --- | ---: | --- | --- |
| Linux · 4.3.2 | 22/8/1 → 25/6/0 | 1,848/1,878 → 1,888/1,904 | +40 | 2/24/4 → 1/11/4 | 156 → 162 |
| macOS · 4.3.2 | 22/8/1 → 25/6/0 | 1,848/1,878 → 1,888/1,904 | +40 | 2/24/4 → 1/11/4 | 156 → 162 |
| Windows · 4.3.2 | 19/9/3 → 20/8/3 | 1,812/1,846 → 1,826/1,846 | +14 | 2/27/5 → 1/14/5 | 138 → 138 |
| Linux · Beta-2 | 31/1/2 → 34/0/0 | 2,821/2,827 → 3,099/3,104 | +278 | 0/1/5 → 0/0/5 | 326 → 374 |
| macOS · Beta-2 | 26/4/4 → 31/3/0 | 2,697/2,710 → 3,092/3,104 | +395 | 1/7/5 → 0/7/5 | 301 → 374 |
| Windows · Beta-2 | 30/2/2 → 33/1/0 | 2,816/2,827 → 3,094/3,104 | +278 | 1/2/8 → 1/1/8 | 326 → 374 |

- **4.3.2:** 세 OS 모두 Security는 성공으로 바뀌었지만 MVC의 `FieldChecks` 컴파일 실패와 서비스 연동 프로젝트 5개의 실패가 남았다. Linux·macOS는 파일 처리 성공 뒤 Excel 26건을 실행했다. Windows는 파일 처리 오류 1건, `psl.dataaccess` 오류 2건이 남았고 Excel·배치·JPA 프로젝트는 여전히 생략됐다. 대조군에서 Windows 조건부 4건은 Windows에서 통과하고 다른 두 OS에서는 건너뛰었다.
- **Beta-2:** 세 OS에서 파일 처리 프로젝트가 성공했고 Excel 65건과 MVC 212건을 실행했다. macOS는 AI 연동 117건도 실행했다. macOS의 전체 오류는 7건으로 같지만, 파일 처리 오류 1건이 사라지고 전에는 실행하지 못한 Excel에서 1건이 관측됐다. 반응형 모듈 1건과 Boot logging 5건도 남았다. Windows는 `bat.core` 실패 1건·오류 1건이다.
- `SKIPPED` 프로젝트는 XML 사례의 분모에 넣지 않는다. Beta-2의 `tests-skipped` 4개와 `no-tests` 3개는 프로젝트 성공에 포함된다. 따라서 Linux의 34/34도 모든 시험 통과를 뜻하지 않는다. 원본에는 사례별 기록이 없어 전후 오류의 메서드나 원인이 같다고 단정하지 않는다.

## 내려받은 두 실행 재대조

저장소 루트에서 원본과 대조군을 **서로 다른 빈 폴더**에 내려받는다. 아래 `gh` 명령은 비공개 저장소 접근 권한과 산출물 보관 기간 내에만 사용할 수 있다. 보관 사본이 있다면 두 경로만 바꿔 마지막 명령을 실행한다.

```bash
base=build/phase11/45
gh run download 52468091367 --dir "$base/original"
gh run download 52474598740 --dir "$base/control"
mise exec python@3.12.16 -- python -m tools.native_compare \
  --original "$base/original" --control "$base/control" --output "$base/comparison.json"
```

[대조 도구](../../../tools/native_compare.py)는 실행별 `original-` 또는 `control-`로 시작하는 `linux`, `macos`, `windows` × `line43`, `line51`의 시도 `1` 폴더 6개를 요구한다. `revision.json`에서 저장소·실행 번호·시도와 검증 커밋(원본 `7b41f0c5ccadb4356bd694e6c215be93cbef88a7`, 대조군 `5c039e6f5f0d9a9e0f9d8dd20c14854052443c33`), OS·아키텍처, [릴리스](../../../artifacts/releases.csv)와 소스 트리·파일 수·아카이브 해시를 확인한다. 대조군의 `work/cases.json`은 LF 기준 수정안 해시, 프로젝트별 미통과 사례 수와 Windows 조건부 기록을 확인한다. 폴더 옆의 보관용 ZIP·메타데이터는 읽지 않는다. 내려받은 JSON 사이의 대조이지 ZIP 출처 인증이나 원시 XML의 재판독은 아니다.

`work/result.json`의 준비·시험 종료 코드, 프로젝트 31개·34개의 상태와 분류, XML·사례 합계를 대조한다. `runner-failure`, 누락, 중복 키, 불일치는 종료 2로 중단한다. **종료 0은 비교 완료**다. 결과의 `pairs`에는 OS·계열별 `original`, `control`, `delta`(프로젝트 `reactor`와 사례 `totals`의 차이), `changes`(프로젝트 상태 전환)가 있다. 같은 실패 상태에서 달라진 사례 수는 두 `projects`를 직접 비교한다. 시험 실패나 보류를 성공으로 바꾸지 않는다.

## 원본 ZIP까지 확인하는 오프라인 대조

**2026-12-29 보관본 대조 결과:** 원본 6개, 1차 대조군 6개, [별도 진단 52477356831 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1) 3개 모두 [실행 원장](runs.csv)의 SHA-256과 일치했고, ZIP 안의 JSON과 추출본도 바이트 단위로 같았다. 진단 커밋은 `b15792aaca3c8da279a65e5e06dbb3803711e7f1`이다. Windows 두 계열과 macOS Beta-2의 **진단은 모두 Maven 실패**이며 위 여섯 쌍의 전후 집계에는 넣지 않았다. 호스팅 러너에서 새로 시험한 결과가 아니다.

`--diagnostic`을 지정하면 **세 실행 모두** 다음 자료가 필요하다. 각 실행 폴더에 내려받을 당시의 산출물 목록 `artifacts.json`, 산출물별 원본 `<이름>.zip`과 추출 폴더 `<이름>/`를 나란히 둔다. `gh run download`로 얻은 추출본만 있거나 다시 압축했다면 이 검증을 대신할 수 없다. `base`는 보관 위치에 맞춘다.

```bash
base=build/phase11/hosted-NO5kPZz7
mkdir -p build/phase14/06
out=$(mktemp -d build/phase14/06/run-XXXXXXXX) &&
mise exec python@3.12.16 -- python -B -m tools.native_compare \
  --original build/phase10/hosted-M3p5dBem/52468091367 --control "$base/52474598740" \
  --diagnostic "$base/52477356831" --output "$out/comparison.json" > "$out/summary.md"
```

- 종료 0일 때 `summary.md`에서 실행별 Maven 성공 수와 OS·계열별 세 작업을 함께 읽는다. 표의 프로젝트 생략은 Maven이 실행하지 않은 프로젝트 수, 사례 건너뜀은 XML에 기록된 사례 수다. 마지막 열은 **성공한 프로젝트 중에서만** 미실행 사례를 보여 준다. 표 아래 차이는 대조군에서 원본을 뺀 값이다.
- JSON의 각 보관 작업에서 `coverage.without_xml`은 XML이 없는 프로젝트별 사유(프로젝트 생략·컴파일 실패 포함), `coverage.partial`과 `coverage.all-skipped`는 해당 프로젝트의 통과·전체·건너뜀 수다. `totals.xml`은 프로젝트 수가 아니라 XML 파일 수다.
- 원장의 실행·시도·커밋과 산출물 목록의 ID·이름·크기·다이제스트를 확인하고, [ZIP 판독기](../../../tools/receipt_archive.py)로 원본 해시와 항목, `revision.json`, Maven 종료 코드·사례·XML 합계를 대조한다. 대조군과 진단은 `work/cases.json`도 확인한다. 진단은 OS별 추가 수정안과 미통과 사례의 진단 분류를 구분한다.
- `matrix`의 OS·계열별 `jobs`에서 `original`, `control`, `diagnostic` 산출물 이름으로 `archives[실행 구분].jobs[이름]`을 찾는다. 작업마다 출처 `origin=retained`(보관본), Maven `status`, 실패·생략 프로젝트 목록 `failed_projects`·`skipped_projects`, 집계와 원장 정보가 있다. 진단 대상 밖만 `null`이다. 예정된 작업이 빠지면 보고서를 만들지 않는다. `pairs`에는 원본·대조군 여섯 쌍만 들어간다.
- `pairs[].first_divergence`는 원본→대조군, `matrix[].diagnostic_vs_control`은 대조군→진단이다. `position`·`project`와 달라진 `fields`별 `[전, 후]`가 남는다. 차이가 없으면 `null`, 진단 미편성이면 해당 비교 키가 없다. 작업별 `first_failure`·`failure_reasons`는 첫 실패와 전체 실패 분류, `unexecuted`는 기준 순서의 미실행 목록, `xml_skips`는 실패 여부와 무관한 프로젝트별 XML 건너뜀 수다.
- 원본·대조군 `actions.json`이나 진단 `execution.json`이 있으면 별도 작업 결론을 `hosted_conclusion`에 표시한다. ZIP 원장에 포함되지 않은 보조 기록이며, 진단 기록에는 시도 번호가 없다. 기록 파일이 없으면 `null`(미확인)이지 취소나 성공이 아니다. 작업 취소(`cancelled`)·작업 생략(`skipped`)은 보관된 Maven 결과와 별개다. 취소로 Maven 보고서가 없으면 비교를 중단한다.
- 출력은 입력 폴더 밖의 **새 JSON**이어야 한다. 누락·불일치나 기존 출력 경로는 종료 2다. 종료 0은 보관본 사이의 일치를 뜻하며, 서명된 출처 증명이나 원본 XML 재검증이 아니다. **HOLD 유지.**

### 2026-12-30 미착수 그룹 재실행

보관본 15건으로 오프라인 대조(`tools.native_compare`)를 다시 돌렸다. 종료 0(`build/phase14/06/run-vSglFDRh`)이며 원본·대조군·진단의 ZIP·추출본이 모두 일치했고 Maven 성공은 원본 0/6·대조군 1/6·진단 0/3 그대로다. 신규 호스팅 실행은 0건, HOLD 유지다.
