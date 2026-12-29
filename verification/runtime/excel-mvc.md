# Beta-2 기본 시험 · Excel과 MVC의 클래스·메서드 대조

**2026-12-29 KST · HOLD.** [태그 `617153f5`](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)의 기본 시험 277건은 **macOS arm64 원본과 Linux arm64 기본 대조군에서 각각 전부 통과**했다. 두 실행의 모듈별 `클래스#메서드`가 원본 선언과 일치했다. 이전 호스팅 원본 세 OS에서는 두 프로젝트 모두 생략됐다. 새 Windows 실행이나 다른 실행의 통과분을 합친 결과가 아니다.

| [기본 선택](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L1097-L1108) | XML / 메서드 소유 클래스 | 원본 선언 | macOS 통과 / 기록 | Linux 통과 / 기록 | 각 실행의 누락·추가·중복 |
|---|---:|---:|---:|---:|---:|
| `fdl.excel` | 15 / 15 | 65 | 65/65 | 65/65 | 0·0·0 |
| `ptl.mvc` | 33 / 35 | 212 | 212/212 | 212/212 | 0·0·0 |

- MVC의 [EgovMultipartFilesTest](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/src/test/java/org/egovframe/rte/ptl/mvc/upload/EgovMultipartFilesTest.java#L71-L183) XML 하나에는 외부 클래스 자체가 아니라 `$FileName` 4건·`$MultipleFiles` 6건·`$Resolver` 6건이 들어 있다. XML 수를 클래스 수로 보거나 표시 이름으로 비교하지 않는다.
- [macOS 원본](line51.md#전체-프로젝트의-기본-시험)은 JDK 17.0.21.1 `clean verify`, [Linux 기본 사본](beta-services/README.md)은 JDK 17.0.20.1 `clean test`이며 외부 URL 시험에만 로컬 입력을 썼다. 둘 다 Maven 3.9.16, 전체 34개 프로젝트 성공, XML 374개, **3,099/3,104**다. Windows 조건부 파일 시험 5건은 XML에 있으나 건너뛰었다. POM에서 시험을 끈 네 프로젝트와 별도 서비스 실행은 분모에 넣지 않는다.

## Phase 13 · 선별 실행에서의 생략과 복원

위 전체 실행과 별도로 [통합 판독 명령과 실행별 결과](ai-integrations/README.md)를 참고한다. `selected-D91cfZ5r`에서는 AI 세 모듈이 통과했지만 파일 시험의 외부 호스트 조회 오류 뒤 Excel·MVC가 reactor `SKIPPED`였다. XML은 각각 0개이고 미기록 ID는 각각 65개·212개다. `selected-a6uCvdqG`에서는 파일 시험의 입력을 로컬 스트림으로 바꿨고 Excel 15개 XML·65건, MVC 33개 XML·212건이 모두 원본 선언과 일치해 통과했다. 후자의 결과를 전자에 넣지 않으며 서비스 실행도 별도다.

## 이전 호스팅 기록 · x64 · 시도 1

[원본](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1) → [외부 입력 대조](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1) → [추가 진단](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)을 실행별로 읽었다. [원장](native/runs.csv)의 Beta-2 ZIP 8개에서 전체 집계와 프로젝트 상태를 확인했다. 원본에는 사례 목록이 없고 대조·진단에도 **미통과 ID만** 있다. 통과 건수가 같아도 전체 메서드 일치는 미확인이다.

| 구분 | OS | Excel | MVC | 전체 통과 / 기록 | 전체 XML | 원본 기본 3,104건과의 분모 차이 |
|---|---|---:|---:|---:|---:|---|
| 원본 | Linux | 생략 | 생략 | 2,821/2,827 | 326 | 두 모듈 −277 |
| 원본 | Windows | 생략 | 생략 | 2,816/2,827 | 326 | 두 모듈 −277 |
| 원본 | macOS | 생략 | 생략 | 2,697/2,710 | 301 | 두 모듈 −277, AI 연동 −117 |
| 대조 | Linux | 65/65 | 212/212 | 3,099/3,104 | 374 | 없음 |
| 대조 | Windows | 65/65 | 212/212 | 3,094/3,104 | 374 | 없음 |
| 대조 | macOS | 64/65 | 212/212 | 3,092/3,104 | 374 | 없음 |
| 진단 | Windows | 65/65 | 212/212 | 3,095/3,104 | 374 | 없음 |
| 진단 | macOS | 65/65 | 212/212 | 2,981/2,987 | 349 | AI 연동 −117 |

원본은 파일 처리 실패 뒤 두 프로젝트가 `SKIPPED`였다. 이는 XML의 개별 건너뜀(Windows 8건, 나머지 5건)과 다르다. 대조군 macOS에서 `EgovExcelBatchUploadTest#testDefaultUploadExcelAutoIsUnsupportedForOtherImplementations`가 오류였다. [Mockito 시작 계측 진단](controls/premain/README.md)에는 그 오류가 없었으나 [AI core 실패](controls/macos-ai.md)로 연동 두 모듈(57·60건)이 생략됐다. Windows는 [Batch](controls/windows-batch.md)에 미통과가 남았다. 전체 Maven 성공은 이 표에서 Linux 대조군뿐이다.

## 오프라인 재판독

저장소 루트에서 **보관한 실행**을 읽는다. 새 빌드나 다운로드가 아니다. [판독기](../../tools/excel_coverage.py)는 로컬 두 사본의 루트 및 대상 POM·`src` 해시, 전체 로그·XML·저장 집계와 대상 ID를 확인한다. 실행 중 변경되는 Excel `testdata`는 소스 해시에 포함하지 않는다. 호스팅은 ZIP SHA-256과 집계, 대조·진단의 시험 수정안 해시와 미통과 목록을 확인한다.

```sh
mise exec python@3.12.16 -- python -m tools.excel_coverage beta \
  --local build/phase8/05 --linux build/phase11/16/services-GcY6UAhj/default \
  --original build/phase10/hosted-M3p5dBem/52468091367 \
  --control build/phase11/hosted-NO5kPZz7/52474598740 \
  --diagnostic build/phase11/hosted-NO5kPZz7/52477356831 \
  --output build/phase12/20/excel-mvc.json
```

`inventory`는 대상별 XML 클래스와 전체 선언 ID, `runs`는 실행별 결과다. `denominator_delta`는 macOS 원본 대비 프로젝트별 기록 수 차이다. `ids_match`는 로컬 전수 대조 일치 `true`, 미보고 `false`, 호스팅 집계만 있으면 `null`이다. **실측 종료 1**은 대상 생략·미통과 또는 ID 누락, 2는 입력 불일치·판독 불가다. 0은 모든 실행에서 두 대상 집계가 통과하고 확인한 ID에 누락이 없다는 뜻에 한한다. 다른 프로젝트나 미확인 ID의 통과를 보장하지 않는다.
