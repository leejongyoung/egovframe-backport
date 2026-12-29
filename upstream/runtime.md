# 공식 실행환경 소스와 배포 기준 구분하기

2026-12-29 KST에 [공식 저장소의 기본 브랜치](https://api.github.com/repos/eGovFramework/egovframe-runtime)와 [브랜치 목록](https://api.github.com/repos/eGovFramework/egovframe-runtime/branches?per_page=100)을 조회했습니다. [README 변경안](../contribution/readme-change.md)은 **`main`의 고정 원문**과 대조하고, 정식 배포 버전을 재현할 때는 해당 **Final 태그가 가리킨 커밋**을 사용합니다. 아래 버전은 각 커밋의 루트 `pom.xml`에 적힌 프로젝트 버전과 `spring.framework.version`입니다. 개별 애플리케이션이 실제로 선택한 의존성 버전은 아닙니다.

| 기준 | 커밋 | 프로젝트 | Spring Framework |
|---|---|---|---|
| `main` (개발) | [89b47b26edfc57d2033fe04412ddd9e45960fd31](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/pom.xml) | 5.1.0 | 6.2.19-egov.2 |
| `5.1.x` = `v5.1.0-Beta-2` | [617153f5854ed707b93a3783f2b95743035460b1](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml) | 5.1.0 | 6.2.19-egov.2 |
| `v5.1.0-Beta` | [cd9938f5471a0f17afc8fbb234b15703f1d8f918](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml) | 5.1.0 | 6.2.19 |
| `5.0.x` | [b7272f25550c9f4836ed901241ac72eec7b0cab1](https://github.com/eGovFramework/egovframe-runtime/blob/b7272f25550c9f4836ed901241ac72eec7b0cab1/pom.xml) | 5.0.0 | 6.2.11 |
| `v5.0.2-Final` | [8f47a567ec4a8d3969f423c195115648cf562ae0](https://github.com/eGovFramework/egovframe-runtime/blob/8f47a567ec4a8d3969f423c195115648cf562ae0/pom.xml) | 5.0.2 | 6.2.11 |
| `4.3.x` = `v4.3.2-Final` | [34c80d0f2c1dd6aaa491481e27a9961fa7222fb9](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml) | 4.3.2 | 5.3.39-egov.2 |

## 2026-12-30 KST 빌드 태그 재확인

공식 API에서 브랜치 11개·태그 13개·공개 릴리스 13건을 다시 조회했습니다. 고정 기준 대비 경보는 없고 최신 릴리스는 여전히 Beta-2입니다. 5.1 Final 태그와 릴리스는 없습니다. 다음 세 태그 모두 공개 커밋·트리가 보관 Git 객체와 일치했고, 보관 커밋과 루트 POM SHA-256도 [원장](../artifacts/releases.csv)과 일치했습니다.

| 태그 | 커밋 앞 8자리 | 루트 트리 |
|---|---|---|
| `v4.3.2-Final` | [34c80d0f](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/commits/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9) | `f4528e474eed4f6e5bfb59fb193a992fd4d49252` |
| `v5.1.0-Beta` | [cd9938f5](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/commits/cd9938f5471a0f17afc8fbb234b15703f1d8f918) | `2b998f64df84ead92e2e033d3a9879b2f8a9ca07` |
| `v5.1.0-Beta-2` | [617153f5](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/commits/617153f5854ed707b93a3783f2b95743035460b1) | `e243504ce9e6cde056ee5866a3275cf84ab685c1` |

**`main`과 트리가 같은 태그는 이 중 Beta-2뿐이며, 커밋은 셋 모두 `main`과 다릅니다.** 기존 `build/phase7/source51`과 `build/phase8/05/source51`의 루트 POM은 모두 Beta가 아닌 Beta-2의 해시와 같습니다. 따라서 전자를 Beta 원문으로 사용하지 않습니다. POM만으로 작업 사본의 전체 트리나 센터가 실제로 빌드한 커밋을 확정할 수 없습니다.

## 2026-12-29 KST 확인 결과

**`main`에 새 커밋은 없고, 5.1 Final도 공개되지 않았습니다.** [최근 커밋](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits?per_page=5)에서 `main`의 마지막 커밋은 2026-11-17 08:56:43 UTC의 `Update to v5.1.0 Beta 2`입니다. 직전 커밋 `b7272f25`는 README 배지 변경입니다. 저장소의 `pushed_at`(12월 28일 21:18:41 UTC)은 `main`의 커밋 시각이 아닙니다. [Parsson 업데이트](https://github.com/eGovFramework/egovframe-runtime/commit/5e9748f96392b0198058e7c99bb1711161424d08)는 21:18:40 UTC에 `89b47b26`을 부모로 만든 별도 Dependabot 브랜치의 커밋입니다.

- 공개 브랜치 11개는 `main`, `3.9.x`·`3.10.x`·`4.0.x`·`4.1.x`·`4.2.x`·`4.3.x`·`5.0.x`·`5.1.x`, Dependabot 2개([HttpClient](https://github.com/eGovFramework/egovframe-runtime/commit/04063c038f7afe9f8eb75165a0d8a53a8174e3d7)·Parsson)입니다. 아래 `ls-remote` 결과와 기존 `refs.tsv`를 대조했을 때 브랜치 11개와 태그 13개의 대상 커밋은 모두 같았습니다. 브랜치가 남아 있다는 사실은 유지보수 지원 약속이 아닙니다.

- [현재 `main` HEAD](https://api.github.com/repos/eGovFramework/egovframe-runtime/branches/main)는 [기록한 `89b47b26`](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/commits/89b47b26edfc57d2033fe04412ddd9e45960fd31)과 같은 커밋입니다. [Beta-2 `617153f5`](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/commits/617153f5854ed707b93a3783f2b95743035460b1)와는 커밋이 다르지만 [전체 트리 `e243504ce9e6cde056ee5866a3275cf84ab685c1`](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/trees/e243504ce9e6cde056ee5866a3275cf84ab685c1?recursive=1)가 같습니다. **두 기준 모두 변경 파일 0개, 변경 모듈 0개**입니다. 루트와 하위 모듈 33곳의 POM·README, `LICENSE`, 이슈·PR 양식도 그대로입니다.
- [Beta-2에서 `main`까지의 이력](https://api.github.com/repos/eGovFramework/egovframe-runtime/compare/617153f5854ed707b93a3783f2b95743035460b1...89b47b26edfc57d2033fe04412ddd9e45960fd31)은 `diverged`입니다. `main`에만 1개, Beta-2에만 3개 커밋이 있습니다. [세 점 비교](https://docs.github.com/en/pull-requests/reference/branches#three-dot-and-two-dot-git-diff-comparisons)의 파일 목록은 공통 조상 `b7272f25`부터의 차이입니다. 여기에 나온 AI·Batch·Boot 등을 Beta-2 이후 변경으로 세지 않습니다.
- [태그 13개](https://api.github.com/repos/eGovFramework/egovframe-runtime/tags?per_page=100)와 [공개 릴리스 13건](https://api.github.com/repos/eGovFramework/egovframe-runtime/releases?per_page=100)의 태그명이 일치합니다. 5.1 계열은 Beta와 Beta-2뿐입니다. [GitHub 최신 릴리스](https://api.github.com/repos/eGovFramework/egovframe-runtime/releases/latest)는 [v5.1.0 Beta 2](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)(2026-11-17 08:54:43 UTC)입니다. 13건 모두 `prerelease: false`이므로 이 값이나 POM의 `5.1.0`만으로 정식 배포로 판단하지 않습니다.
- 5.x에서 가장 높은 Final 버전은 [v5.0.2-Final](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.0.2-Final)(2026-09-22 UTC)이고, 4.3 계열은 [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v4.3.2-Final)(2026-11-17 UTC)입니다. 게시일과 버전 순서는 다릅니다.

반대로 [5.0.x](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/trees/b7272f25550c9f4836ed901241ac72eec7b0cab1?recursive=1)와 [v5.0.2-Final](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/trees/8f47a567ec4a8d3969f423c195115648cf562ae0?recursive=1)은 240개 파일이 다릅니다. 실행환경 태그를 웹 예제의 릴리스나 [센터 빌드의 개별 소스 JAR](pairing.md)과 같은 기준으로 간주하지 마세요.

## 공개 API로 다시 대조하기

저장소 루트에서 Python 3.12 이상으로 실행합니다. 매번 새 경로에 JSON을 보관합니다.

```sh
mkdir -p build/phase15/04
dir=$(mktemp -d build/phase15/04/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.runtime_watch --online --strict \
  --archive build/phase5/runtime/objects.git > "$dir/runtime.json" && cat "$dir/runtime.json"
```

- `head`는 조회한 기본 브랜치·커밋·트리입니다. `branches`와 `tags`에는 대상 커밋을, `releases`에는 태그별 공개 시각을 기록합니다. `drift`는 [고정 관측값](../tools/runtime_watch.py)과 비교한 기본 브랜치명·커밋·트리 변경, 브랜치·태그·공개 릴리스 각각의 추가·누락, GitHub 최신 릴리스 변경과 기존 릴리스의 `prerelease` 전환을 표시합니다. `dependabot/` 브랜치는 목록에만 남기고 새 브랜치 경보에서 제외합니다. 제목·게시일 이력은 [릴리스 관측](releases.md)에서 따로 비교합니다.
- 이름이 같아도 커밋이 달라지면 `drift.moved_branches`·`drift.moved_tags`에 표시됩니다. `baseline.tags`와 `tags` 등에서 양쪽 커밋을 찾아 아래 방식으로 대조하세요. 주석 태그의 설명·서명만 바뀐 경우는 감지하지 않습니다.
- `build_sources`는 위 세 태그의 공개 커밋과 트리를 기본 브랜치와 각각 비교합니다. 없는 태그는 `drift.missing_tags`에서 확인합니다. `--archive`를 지정하면 `archived_sources`에 보관 태그의 커밋·트리·루트 POM SHA-256이 추가됩니다. 보관 커밋이나 POM이 고정값과 다르거나 동일 커밋의 트리가 다르면 종료 2입니다. 보관본 없이 공개 정보만 조회하려면 `--archive`와 경로를 생략하세요.
- `final_5_1`은 이름이 `v5.1.<숫자>-Final`인 태그와 공개 릴리스를 각각 보여 줍니다. `paired`는 양쪽에 있고 `prerelease: false`인 이름입니다. 한쪽에만 있거나 다른 명명법을 쓰면 `added_tags`와 `added_releases`도 확인하세요. 일치해도 배포 승인이나 센터 파일의 동일성을 의미하지 않습니다.
- `changes`는 고정한 두 커밋의 공통 트리와 현재 트리가 다를 때만 양쪽 경로·객체 ID·파일 모드를 대조합니다. 경로 이동은 삭제와 추가로 표시합니다. `modules`는 변경 경로에서 가장 가까운 하위 `pom.xml`의 디렉터리이며 루트 POM 변경이 미치는 영향까지 추정하지 않습니다. `poms`와 `documents`(Markdown·AsciiDoc·reStructuredText, LICENSE·NOTICE, `docs/`와 이슈 양식)는 별도로 확인합니다.
- `--online`은 인증 없이 GitHub 공개 API에 GET만 보냅니다. 성공은 `0`, `--strict`를 덧붙이면 `drift`에 차이가 있을 때 `1`입니다. 조회 실패·응답당 4 MiB 초과·잘린 트리·브랜치/태그/릴리스 중 빈 목록 또는 100건 이상인 목록·기본 브랜치나 최신 릴리스와 목록 간 불일치는 `2`로 중단합니다. 조회 시점이 서로 다를 수 있으므로 이때는 새 경로에서 다시 조회하세요. 빈 출력은 변경 없음이 아닙니다.
- 관측 결과로 기준 커밋·[배포 원장](../artifacts/releases.csv)·패치 원문 해시를 바꾸지 않습니다. 트리가 같아도 커밋이나 대상 브랜치가 바뀌면 원문과 제출 대상을 다시 확인하세요.

## 별도 디렉터리에 원문 받기

저장소 루트에서 실행합니다. `build/`가 무시되는지 확인한 뒤 매번 새 디렉터리에서 공개 참조와 Git 객체만 받습니다. 기존 작업 트리나 원격 설정을 바꾸지 않습니다. `refs.tsv`에는 모든 브랜치와 태그를 기록하고 비교용 객체는 표에 필요한 계열만 받습니다.

```sh
(
  set -eu
  git check-ignore -q build/phase5/runtime/
  mkdir -p build/phase5/runtime
  dir=$(mktemp -d build/phase5/runtime/run-XXXXXXXX)
  echo "$dir"
  cd "$dir"
  url=https://github.com/eGovFramework/egovframe-runtime.git
  git ls-remote --symref "$url" HEAD 'refs/heads/*' 'refs/tags/*' >refs.tsv
  git init --bare -q objects.git
  git -C objects.git fetch --no-tags "$url" 'refs/heads/main:refs/heads/main' \
    'refs/heads/5.*:refs/heads/5.*' 'refs/heads/4.3.x:refs/heads/4.3.x' \
    'refs/tags/v5.*:refs/tags/v5.*' 'refs/tags/v4.3.*:refs/tags/v4.3.*'
  sha=89b47b26edfc57d2033fe04412ddd9e45960fd31
  test "$(awk '$1=="ref:" && $3=="HEAD" {print $2}' refs.tsv)" = refs/heads/main
  test "$(awk '$2=="HEAD" {print $1}' refs.tsv)" = "$sha"
  test "$(git -C objects.git rev-parse refs/heads/main)" = "$sha"
  git -C objects.git archive -o "../$sha.tar" "$sha"
  mkdir "$sha"
  tar -xf "$sha.tar" -C "$sha"
  chmod -R a-w "$sha" "$sha.tar"
  printf '%s  %s\n' 1f25609aa863bc4afd5a4f7dd173c4cb45b4f0dda236595a22b1d17510714235 \
    "$sha/README.md" | shasum -a 256 -c -
)
```

기본 브랜치나 커밋이 바뀌면 내보내기 전에 중단됩니다. 이때 이전 기준을 덮어쓰지 말고 아래 명령으로 새 참조와 파일 차이를 먼저 확인하세요. 원문 해시가 다르면 패치를 적용하지 않습니다. 수정이나 빌드에는 읽기 전용 원본 대신 새 디렉터리에 tar를 다시 풉니다.

## 네트워크 없이 두 시점 비교하기

위에서 출력한 경로를 `dir`에 지정합니다. 최초 보관본은 아래 경로를 사용합니다. `refs.tsv`에서 주석 태그는 태그 객체가 아니라 `^{}` 행의 커밋과 비교합니다.

```sh
(
  set -eu
  dir=build/phase5/runtime
  cd "$dir/objects.git"
  for ref in main 5.1.x v5.1.0-Beta-2 v5.1.0-Beta 5.0.x v5.0.2-Final 4.3.x v4.3.2-Final; do
    git show -s --format="$ref %H %T" "$ref^{commit}"
    git show "$ref:pom.xml" | awk '/<version>/ && !seen++ || /<spring.framework.version>/'
  done
  git diff --shortstat v5.0.2-Final 5.0.x
  git diff --shortstat v5.1.0-Beta-2 main
  git diff 89b47b26edfc57d2033fe04412ddd9e45960fd31 main -- README.md pom.xml
)
```

`%H`는 커밋, `%T`는 파일 트리입니다. 이전 커밋을 찾을 수 없거나 조회 시점과 가져온 참조가 다르면 같은 기준으로 판단하지 말고 보관본과 새 원문을 별도로 대조합니다. 태그와 트리 일치는 배포 바이너리의 동일성이나 서명 검증을 대신하지 않습니다.
