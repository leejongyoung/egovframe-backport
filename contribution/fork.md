# 실행환경 공개 포크에서 README 작업 분리하기

**첫 대상은 `eGovFramework/egovframe-runtime:main`, 새 작업 브랜치 후보는 `leejongyoung/egovframe-runtime:docs/503-maven-sources`입니다.** 포크의 기본 브랜치 `work`에서 시작하지 않습니다. 2026-12-29 공개 기록 조회 기준이며, 새 브랜치를 만들거나 게시한 기록이 아닙니다.

## 어느 브랜치에서 시작할까

[포크 정보](https://api.github.com/repos/leejongyoung/egovframe-runtime)의 `fork`는 `true`, 공개 범위는 `public`, `parent`와 `source`는 모두 [eGovFramework/egovframe-runtime](https://github.com/eGovFramework/egovframe-runtime)입니다. 새 포크를 만들거나 기본 브랜치를 바꿀 필요가 없습니다.

| 확인한 브랜치 | 이번 작업에서의 처리 |
| --- | --- |
| [업스트림](https://github.com/eGovFramework/egovframe-runtime/branches/all) 기본 `main`과 [포크](https://github.com/leejongyoung/egovframe-runtime/branches/all)의 `main` | 조회 시 둘 다 [`89b47b26`](https://github.com/eGovFramework/egovframe-runtime/commit/89b47b26edfc57d2033fe04412ddd9e45960fd31)입니다. 이후 서로 달라질 수 있어 **업스트림**에서 직접 분기합니다. |
| 포크 기본 `work` | [기준 커밋과 비교](https://github.com/leejongyoung/egovframe-runtime/compare/89b47b26edfc57d2033fe04412ddd9e45960fd31...5d6efdb36ec1dd4cd238d92d05b30c0ab1a5f456)하면 29개 커밋이 앞섭니다. 여기서 README만 고쳐도 기존 커밋이 PR에 따라옵니다. |
| 포크 `upstream-submit` → [#497](review-497.md), `upstream-submit-19` → [#508](review-508.md) | 각각 공식 `main`을 대상으로 하는 별개 PR의 원본 브랜치입니다. 어느 쪽도 수정하거나 새 문서 작업에 병합하지 않습니다. |
| 포크 `contribution`, `fix/35-partition-credit-rows`, `verify/35-excel`, `verify/35-runtime`, `legacy/pre-sync-5.0.x` | 기존 작업은 그대로 둡니다. 공식 [CI 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)의 `contribution`은 실행 조건입니다. 조회 당시 공식 브랜치 목록에는 없으며 PR 대상 지시가 아닙니다. |
| 양쪽의 `5.1.x`, `5.0.x`, `4.0.x`–`4.3.x`, `3.9.x`, `3.10.x` | 예시의 버전과 제출 대상을 구분합니다. 유지관리자가 특정 계열을 요청할 때만 해당 공식 브랜치에서 별도 분기하고 그 계열의 POM과 예시를 다시 확인합니다. |

## 합의 후 새 사본에서 준비하기

[공식 기여 안내](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L472-L479)는 이슈 논의 → 포크에서 분기 → 테스트 작성·전체 통과 확인 → PR 순서입니다. 먼저 [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)에서 기존 저장소 설정에 덧붙일 소스 JAR 예시, 대상 `main`, 문서 변경의 시험 범위를 협의합니다. `docs/503-maven-sources`는 조회 당시 포크에 없던 제안명이지 공식 규칙이 아닙니다. [#505](https://github.com/eGovFramework/egovframe-runtime/issues/505)는 별도 논의입니다.

아래는 **합의 후** 이 비공개 저장소 루트에서 실행할 예시입니다. 임시 디렉터리에 공식 `main`만 복제하고 기존 공개 포크를 `origin`으로 등록합니다. 새 사본의 인덱스에 [검토한 패치](runtime-readme.patch)만 적용하며 커밋·푸시는 하지 않습니다.

```sh
(
  set -eu
  patch="$PWD/contribution/runtime-readme.patch"
  base=89b47b26edfc57d2033fe04412ddd9e45960fd31
  topic=docs/503-maven-sources
  dir=$(mktemp -d /tmp/egov-runtime.XXXXXXXX)
  printf '작업 사본: %s\n' "$dir"
  git clone --origin upstream --branch main --single-branch --no-tags \
    https://github.com/eGovFramework/egovframe-runtime.git "$dir"
  cd "$dir"
  git remote add origin https://github.com/leejongyoung/egovframe-runtime.git
  git config --local push.default nothing
  test "$(git remote get-url upstream)" = https://github.com/eGovFramework/egovframe-runtime.git
  test "$(git remote get-url origin)" = https://github.com/leejongyoung/egovframe-runtime.git
  test "$(git remote get-url --push --all origin)" = https://github.com/leejongyoung/egovframe-runtime.git
  test "$(git rev-parse upstream/main)" = "$base"
  used=$(git ls-remote --heads origin refs/heads/docs "refs/heads/$topic" "refs/heads/$topic/*")
  test -z "$used"
  git switch --no-track -c "$topic" upstream/main
  git apply --index --check "$patch"
  git apply --index "$patch"
  test "$(git diff --cached --name-only)" = README.md
  git diff --cached --check
  git diff --cached
)
```

명령이 실패하면 중단합니다. 이름이 겹치면 기존 브랜치를 삭제하거나 덮어쓰지 말고 새 이름을 선택합니다. 기준이 바뀌었거나 패치가 맞지 않으면 최신 원문에서 중복 여부부터 확인하고 [기준과 패치](readme-change.md)를 다시 검토합니다. 기존 작업 사본을 초기화하거나 강제로 동기화하지 않습니다.

## 공개 포크에 올리기 전

[제출 권한과 서명](upstream.md#제출-권한과-서명)을 먼저 확인합니다. 위 예시는 로컬 검토까지입니다. `push.default nothing`은 대상 지정 없는 기본 푸시를 막기 위한 설정이지 공개 차단 장치가 아닙니다. 댓글·포크 게시·PR·첨부물은 각각 승인된 범위에서만 공개합니다. 승인 전에는 공개 PR 초안이나 화면 업로드도 하지 않습니다.

1. **푸시하는 순간 공개됩니다.** PR을 열기 전이라도 마찬가지입니다. 새 사본에서 작성자 이름·메일과 커밋 문구까지 검토합니다. 비공개 저장소를 원격으로 연결하거나 이력을 옮기지 않습니다. [검토 ZIP](package.md), 내부 경로·연락처·인증 정보, 로그와 검토 메모도 올리지 않습니다.
2. [화면·링크 확인](readme-change.md)과 합의한 시험을 마친 뒤 새 사본에서 README 변경만 한 커밋으로 준비합니다. `git status --short`는 비어 있고, `git log --format=fuller upstream/main..HEAD`에는 검토한 커밋 하나만, `git diff upstream/main...HEAD`에는 루트 `README.md`의 예시만 있어야 합니다. 실행되지 않은 CI를 통과로 적지 않습니다.
3. `git ls-remote upstream refs/heads/main`의 SHA가 위 기준과 같은지, 포크의 새 이름이 여전히 비어 있는지 다시 확인합니다. 달라졌다면 제출을 멈춥니다. [공개 승인](approval.md) 후에만 `origin`의 새 브랜치 하나를 대상으로 삼고 강제 푸시는 하지 않습니다. PR 비교 화면에서 **base: 공식 `main` ← compare: 본인 포크의 새 브랜치**와 변경 파일 한 개를 다시 확인합니다. [PR 문안](readme-pr.md)은 `Refs #503`으로 연결하고 이슈를 자동 종료하지 않습니다.
