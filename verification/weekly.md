# 주간 점검 실행과 결과 확인

2026-12-29 11:44 KST에 비공개 저장소 `main`의 [8ddcc79](https://github.com/leejongyoung/egovframe-backport/commit/8ddcc79a35d0d99cdc2ebaa79c368764a8093248)에서 아래 세 작업을 **수동으로 각 1회** 실행했다. 모두 성공했지만 Maven 색인 5건은 확인하지 못했다. 예약 실행 여부나 배포 가능성을 검증한 결과는 아니다.

| 월요일 예약 시각(KST) · 실행 기록 | 작업 요약과 산출물 대조 | 보관 설정 · 당시 만료 예정일 |
| --- | --- | --- |
| 07:17 [Upstream observations](https://github.com/leejongyoung/egovframe-backport/actions/runs/52435365299) | `upstream-observations`의 `releases.json`에 실행환경 13건·웹 예제 4건·공지 13건. 첫 관측이라 `changes.json` 없음 | 30일 · 2027-01-28 |
| 08:27 [Spring disclosure review](https://github.com/leejongyoung/egovframe-backport/actions/runs/52435370663) | 2026-11-17 기준 공개 권고 148건, `spring-disclosure-review/review.csv` 296행(헤더 제외). 핵심 후보 고유 38건은 검토 대기열이지 영향 판정이 아님 | 14일 · 2027-01-12 |
| 09:17 [Java verification](https://github.com/leejongyoung/egovframe-backport/actions/runs/52435360446) | `verification-reports/summary.md` 11/11 조합 통과, 영수증 2/2 일치. 시험 XML·클래스 경로 자료·보고서 총 14묶음 | 14일 · 2027-01-12 |

- **첫 관측:** `maven.md`에서 원장과 파일 9건이 일치했다. 별도로 Batch·Integration·Security·Framework BOM과 Spring Core의 버전 색인(`maven-metadata.xml`)은 HTTP 404였다. 신규 배포나 변경 없음으로 해석하지 않는다. 직전 `main` 성공분의 관측 자료가 남아야 두 시점을 비교하며, Maven은 근거 잠금도 같아야 한다. 수동 성공분도 다음 비교 기준이 될 수 있다.
- **Java 범위:** Maven 3.9.16 기준은 4.3.2/JDK 8, 5.1.0-Beta-2/JDK 17이다. Gradle 9.9.4 탐색은 각각 JDK 17·21·25와 21·25였다. 공통 7조합 각 27건, 기준 JDK별 Tomcat 3건·페이지 이동 예제 2건으로 실패·오류·건너뜀은 없었다. [90일 보관본](retention.md)은 성공한 예약 실행 전용이라 생성·업로드·해시 기록 단계가 생략됐다.
- **이 기록 밖:** 이후 추가한 실행환경 트리·공지/FAQ 조치 목록 대조, DB 시험, Maven·Gradle 의존성 비교, 별도 웹 예제 브라우저 시험은 위 실행에 포함되지 않았다.

## 다음 점검 절차

먼저 예약 기록을 찾는다. 기록이 없거나 실패하면 해당 주는 미확인으로 남긴다. 아래 `wf`는 위 세 작업의 `upstream.yml`, `advisories.yml`, `verification.yml`과 새 [웹 예제 검증](web-sample/weekly.md)의 `web-sample.yml` 중 하나다. 실행한 커밋의 워크플로를 기준으로 다음을 확인한다.

- [점검 결과 요약](health.md)에서 예약과 수동 실행을 구분한다. 상위 프로젝트 관측에는 [Boot 지원표](../contribution/boot-review.md)를 추가했다. Spring 점검은 같은 입력에서 `review.csv`와 [기존 후보 조치 근거](../advisories/evidence.md) `advisory-evidence.json`을 만든다. 변경·제한·누락은 경고로 남기며 검토 상태를 자동으로 바꾸지 않는다.

- 관측에서는 [실행환경 변경](../upstream/releases.md)과 [공지·FAQ 차이](../history/reconciliation.md)의 확인 불가·변경 경고를 성공 여부와 별도로 읽는다.
- Java는 DB 시험이 포함된 버전부터 [13개 조합과 영수증 2개](summary.md)에 더해 [Maven·Gradle 의존성 5쌍](parity.md)을 확인한다. 이전 버전의 11개 조합으로 대신하지 않는다.
- 월요일 09:47 KST 웹 예제는 [화면 5장과 WAR 해시](web-sample/report.md)가 들어 있는 `web-sample-board/board.html`만 14일 보관한다. [수동 실행 결과](web-sample/hosted.md)는 예약 실행과 별개다. `line43`은 수동 실행 전용이다.

```sh
repo=leejongyoung/egovframe-backport
wf=upstream.yml
gh run list -R "$repo" -w "$wf" -b main --event schedule -L 5 \
  --json databaseId,createdAt,headSha,conclusion,url
gh repo view "$repo" --json nameWithOwner,visibility,defaultBranchRef
gh api "repos/$repo/commits/main" --jq .sha
gh workflow view "$wf" -R "$repo" --ref main --yaml
```

수동 실행은 별도 허가가 있을 때만 한다. 비공개 저장소·대상 커밋·작업 이름을 확인하고, 입력 없는 `workflow_dispatch`, `contents: read`(관측은 추가로 `actions: read`), 게시 단계가 없는지 대조한다. 승인 범위와 다르면 중단한다.

```sh
gh workflow run "$wf" -R "$repo" --ref main
```

반환된 URL 끝 숫자를 `RUN`으로 지정한다. 실패 시 재실행하지 말고 실패 단계와 누락 자료를 기록한다. 성공해도 실행 요약의 경고와 실제 파일을 대조한다.

```sh
: "${RUN:?실행 ID 필요}"
gh run watch "$RUN" -R "$repo" --exit-status
gh run view "$RUN" -R "$repo" --json event,headSha,attempt,conclusion,url
gh api "repos/$repo/actions/runs/$RUN/artifacts" --paginate \
  --jq '.artifacts[] | [.name,.expired,.expires_at] | @tsv'
mkdir -p build/weekly
gh run download "$RUN" -R "$repo" -D "$(mktemp -d "build/weekly/$RUN.XXXXXX")"
```

실행 링크와 파일은 비공개다. 만료·삭제된 파일은 이전 성공분으로 대신하지 않는다. 예약 보관본은 [검증 절차](retention.md)에 따라 별도로 해시를 대조한다.
