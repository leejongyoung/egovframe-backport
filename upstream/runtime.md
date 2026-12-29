# 공식 실행환경 소스와 배포 기준 구분하기

2026-12-29에 [공식 실행환경 저장소](https://github.com/eGovFramework/egovframe-runtime)의 기본 브랜치 `main`을 조회했습니다. [README 변경안](../contribution/readme-change.md)은 **`main`의 원문**과 대조하고, 배포 버전을 재현할 때는 해당 **Final 태그가 가리킨 커밋**을 사용합니다. 아래 버전은 각 커밋의 루트 `pom.xml`에 적힌 프로젝트 버전과 `spring.framework.version`입니다. 개별 애플리케이션이 실제로 선택한 의존성 버전은 아닙니다.

| 기준 | 커밋 | 프로젝트 | Spring Framework |
|---|---|---|---|
| `main` (개발) | [89b47b26edfc57d2033fe04412ddd9e45960fd31](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/pom.xml) | 5.1.0 | 6.2.19-egov.2 |
| `5.1.x` = `v5.1.0-Beta-2` | [617153f5854ed707b93a3783f2b95743035460b1](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml) | 5.1.0 | 6.2.19-egov.2 |
| `5.0.x` | [b7272f25550c9f4836ed901241ac72eec7b0cab1](https://github.com/eGovFramework/egovframe-runtime/blob/b7272f25550c9f4836ed901241ac72eec7b0cab1/pom.xml) | 5.0.0 | 6.2.11 |
| `v5.0.2-Final` | [8f47a567ec4a8d3969f423c195115648cf562ae0](https://github.com/eGovFramework/egovframe-runtime/blob/8f47a567ec4a8d3969f423c195115648cf562ae0/pom.xml) | 5.0.2 | 6.2.11 |
| `4.3.x` = `v4.3.2-Final` | [34c80d0f2c1dd6aaa491481e27a9961fa7222fb9](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml) | 4.3.2 | 5.3.39-egov.2 |

`main`과 `5.1.x`는 커밋이 다르지만 전체 파일 트리 ID가 `e243504ce9e6cde056ee5866a3275cf84ab685c1`로 같습니다. `5.1.0`이라는 POM 값만으로 정식 배포를 뜻하지 않습니다. 반대로 `5.0.x`와 `v5.0.2-Final`은 240개 파일이 다릅니다. 실행환경 태그를 웹 예제의 릴리스나 [센터 빌드의 개별 소스 JAR](pairing.md)과 같은 기준으로 간주하지 마세요.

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
  for ref in main 5.1.x v5.1.0-Beta-2 5.0.x v5.0.2-Final 4.3.x v4.3.2-Final; do
    git show -s --format="$ref %H %T" "$ref^{commit}"
    git show "$ref:pom.xml" | awk '/<version>/ && !seen++ || /<spring.framework.version>/'
  done
  git diff --shortstat v5.0.2-Final 5.0.x
  git diff --shortstat v5.1.0-Beta-2 main
  git diff 89b47b26edfc57d2033fe04412ddd9e45960fd31 main -- README.md pom.xml
)
```

`%H`는 커밋, `%T`는 파일 트리입니다. 이전 커밋을 찾을 수 없거나 조회 시점과 가져온 참조가 다르면 같은 기준으로 판단하지 말고 보관본과 새 원문을 별도로 대조합니다. 태그와 트리 일치는 배포 바이너리의 동일성이나 서명 검증을 대신하지 않습니다.
