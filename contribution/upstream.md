# 실행환경 README 기여 절차와 브랜치 선택

**2026-12-29 기준 · 미제출** — [실행환경 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503)의 세 번째 요청인 Maven 저장소 안내만 먼저 논의합니다. 이 문서는 비공개 검토용이며, 이슈에 답변을 남기거나 PR을 제출하지 않았습니다.

## 업스트림이 명시한 절차

- [README ‘기여하기’](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#기여하기)는 **이슈를 먼저 만들어 변경 논의 → 포크 후 브랜치 생성 → 테스트 작성 및 전체 통과 확인 → PR 생성** 순서로 안내합니다. 문서 변경에 대한 테스트 면제나 필수 브랜치 이름은 명시하지 않습니다.
- 새 이슈에는 [버그·기능·발전 방안 양식](https://github.com/eGovFramework/egovframe-runtime/tree/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/ISSUE_TEMPLATE)이 있습니다. [발전 방안 제안](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/ISSUE_TEMPLATE/improvement_plan.yml#L12-L55)은 아이디어명, 300자 이내 요약, 제안 배경이 필수이고 기대효과·자유기술·참고문헌은 선택입니다. 기존 #503에 의견을 보태는 경우와 구분합니다.
- [PR 양식](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/pull_request_template.md#L1-L35)은 수정 사유와 내용, JUnit·수동 테스트, 사용 브라우저, 변경 전후 화면 또는 영상을 요청합니다. 미리 표시된 버그수정·JUnit·수동 테스트의 `[x]`를 지우고 문서 변경은 기타, 실제 수행한 시험과 사용한 브라우저만 대문자 `[X]`로 표시합니다. 미실행 항목은 사유를 쓰고 화면 자료도 공개 가능 여부를 따로 확인합니다.

## 제출 권한과 서명

기준은 공식 `main`의 [`89b47b26edfc57d2033fe04412ddd9e45960fd31`](https://github.com/eGovFramework/egovframe-runtime/tree/89b47b26edfc57d2033fe04412ddd9e45960fd31)입니다. 아래 API 값은 조회일의 설정이며 커밋에 고정되지 않습니다.

- [README 라이선스](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L445-L447)는 Apache-2.0입니다. [LICENSE 제1조](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/LICENSE#L48-L60)에 따르면 저작권자 또는 권한을 받은 주체가 프로젝트에 포함시키려는 목적으로 보낸 내용은 **이슈의 제안 문구도** 기여에 해당할 수 있습니다. [제5조](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/LICENSE#L130-L136)는 명시적으로 달리 밝히지 않은 기여에 추가 조건 없이 같은 라이선스를 적용하며 별도 체결한 계약을 변경하지 않습니다. 따라서 댓글 전부터 직접 작성한 내용과 제3자 자료를 구분하고 소속 기관을 대신할 권한과 기존 계약을 확인합니다.
- [공개 커뮤니티 정보](https://api.github.com/repos/eGovFramework/egovframe-runtime/community/profile)의 `contributing`은 `null`입니다. 기준 트리·README·PR 양식·[워크플로](https://github.com/eGovFramework/egovframe-runtime/tree/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows)에서 별도 기여자 계약(CLA) 체결이나 DCO `Signed-off-by`를 요구하는 문구는 확인되지 않았습니다. [저장소 설정](https://api.github.com/repos/eGovFramework/egovframe-runtime)의 `web_commit_signoff_required: false`는 웹 커밋의 서명 문구 설정일 뿐입니다. `git commit -s`의 확인 문구와 `-S`의 암호학적 서명은 다릅니다.
- [공식 main](https://api.github.com/repos/eGovFramework/egovframe-runtime/branches/main)은 `protected: true`입니다. [공개 규칙 조회](https://api.github.com/repos/eGovFramework/egovframe-runtime/rules/branches/main) 결과가 빈 배열이어도 보호 설정 전체나 별도 계약·서명 면제를 보장하지 않습니다. 제출 시 추가 요구가 나오면 중단하고 제출자 본인이 권한과 조건을 확인합니다. 다른 사람 명의로 동의하거나 서명하지 않습니다.

## 브랜치와 병합 사례를 읽는 법

[기본 브랜치](https://api.github.com/repos/eGovFramework/egovframe-runtime)는 `main`이며, [브랜치 목록](https://github.com/eGovFramework/egovframe-runtime/branches/all)에는 `5.1.x`·`4.3.x` 등도 있습니다. 조회 당시 `contribution`은 목록에 없지만, [당시 main의 CI 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)은 `contribution`으로의 푸시와 그 브랜치를 대상으로 하는 PR만 지정합니다. 이 설정은 PR 대상 지정 규칙이 아닙니다. `main` 대상 PR에 해당 워크플로 결과가 없더라도 통과로 기록하지 않습니다.

같은 README 배지 수정도 대상에 따라 포크 브랜치와 PR을 분리한 사례가 있습니다.

| 병합된 PR | 포크의 작업 브랜치 → 업스트림 대상 | 참고할 점 |
| --- | --- | --- |
| [#468](https://github.com/eGovFramework/egovframe-runtime/pull/468) | `overpassion:docs/readme-badge-color` → `main` | 기타(문서)로 분류하고 JUnit 미선택 이유, 링크와 화면 수동 확인 결과를 기재했습니다. |
| [#469](https://github.com/eGovFramework/egovframe-runtime/pull/469) | `overpassion:docs/readme-badge-color-5.0.x` → `5.0.x` | 해당 계열에 맞춰 버전 표기를 바꾸고 별도로 제출했습니다. |

이는 병합 사례입니다. `docs/` 접두사, 모든 계열 동시 제출, 수동 확인만으로 충분하다는 규칙을 뜻하지 않습니다.

## 이번 제안의 진행안

| 기존 이슈 | 조회 당시 상태 | 이 제안에서의 처리 |
| --- | --- | --- |
| [#503 자체 빌드 변경 내역·소스 위치](https://github.com/eGovFramework/egovframe-runtime/issues/503) | 열림 · 댓글 0건 | 중복 이슈 대신 여기서 README 예시의 범위, 대상 브랜치와 문서 검증 방법을 먼저 협의합니다. 배포된 소스 JAR을 찾는 방법은 수정 커밋·패치 공개 요청에 대한 답이 아니므로 PR에는 `Refs #503`만 쓰고 자동 종료하지 않습니다. |
| [#505 Spring Boot 3.5.x 지원 종료 후 대응](https://github.com/eGovFramework/egovframe-runtime/issues/505) | 열림 · 댓글 0건 | Boot 조치 여부, 백포트 계획과 4.x 지원은 별도 논의입니다. 이 PR에 지원 일정이나 버전 변경을 넣지 않습니다. |

1. **논의 전** 최신 이슈·PR과 [기여 안내](https://github.com/eGovFramework/egovframe-runtime#기여하기)를 다시 확인합니다. 이슈가 열려 있다는 사실은 센터의 답변이나 동의가 아닙니다. 이미 반영된 내용은 다시 제안하지 않습니다. [공개 승인](approval.md) 전에는 비공개 검토에 그치며, 댓글 공개 허가는 [포크 게시](fork.md)나 PR·첨부물 공개 허가로 확대하지 않습니다.
2. **범위 합의 후** 실행환경 포크의 별도 작업 사본에서 `origin`은 본인 포크, `upstream`은 `https://github.com/eGovFramework/egovframe-runtime.git`인지 확인합니다. 첫 대상은 `main`을 제안합니다. `git fetch upstream main` 후 `git switch --no-track -c docs/503-maven-sources upstream/main`으로 분기합니다. 비공개 저장소 이력이나 기존 작업 브랜치를 기반으로 삼지 않습니다.
3. **변경은 루트 `README.md` 한 파일로 제한합니다.** [적용 절차](readme-change.md)에 따라 [문서 패치](runtime-readme.patch)의 기준 커밋과 렌더링, POM → BOM → 모듈 POM·소스 JAR의 좌표를 확인합니다. 저장소 설정과 공지 목록은 예시에 반복하지 않습니다. [PR 문안](readme-pr.md)에는 실제 확인한 결과만 표시하고, 업스트림 시험 요건을 충족하지 못했다면 미실행·실패 사유를 밝히고 제출 전 담당자와 범위를 조율합니다.
4. **공개 전** `git diff --check upstream/main`과 `git diff --name-only upstream/main`으로 공백 오류와 변경 파일을 확인합니다. 제출자가 공개 범위를 승인한 뒤에만 포크의 해당 브랜치에서 `eGovFramework/egovframe-runtime:main`으로 제안합니다. PR 비교 화면에서도 README 외의 변경이나 비공개 자료가 없는지 확인합니다.
5. **다른 계열은 요청이 있을 때만** 해당 업스트림 브랜치에서 새로 분기합니다. 예를 들어 `5.1.x`는 `docs/503-maven-sources-5.1.x`에서 별도 PR로 다룹니다. `4.3.x`에는 5.1 예시를 그대로 옮기지 않고 해당 계열의 POM과 배포 좌표부터 다시 확인합니다.
