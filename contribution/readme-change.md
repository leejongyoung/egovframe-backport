# 실행환경 README 변경안 확인하기

[문서 PR 초안](pull-request.md)의 예시를 [실행환경 README.md](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md)의 Spring Boot 설명과 ‘요구사항’ 사이에 추가하는 [패치](runtime-readme.patch)입니다. 코드나 POM은 바꾸지 않습니다. 업스트림에 제출한 변경이 아닙니다.

## 기준 원문과 적용 방법

2026-12-29에 확인한 공식 `main` 커밋과 원본 `README.md`의 SHA-256을 아래에 고정했습니다. 이 저장소 루트에서 실행하면 [원문](https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md)을 내려받아 해시와 패치 적용 가능 여부를 확인한 뒤, `build/` 아래의 별도 사본에만 적용합니다. 다시 실행하면 검토용 사본을 덮어씁니다.

```sh
(
  set -eu
  base=89b47b26edfc57d2033fe04412ddd9e45960fd31
  sha256=1f25609aa863bc4afd5a4f7dd173c4cb45b4f0dda236595a22b1d17510714235
  dir=build/phase4/readme
  patch=contribution/runtime-readme.patch
  mkdir -p "$dir/preview"
  curl -fsSL "https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/$base/README.md" -o "$dir/README.md"
  printf '%s  %s\n' "$sha256" "$dir/README.md" | shasum -a 256 -c -
  cp "$dir/README.md" "$dir/preview/README.md"
  git apply --check --directory="$dir/preview" "$patch"
  git apply --directory="$dir/preview" "$patch"
)
```

해시가 다르면 적용하지 말고 기준 커밋과 내려받은 파일을 확인합니다. `build/phase4/readme/preview/README.md`를 마크다운 미리보기로 열어 기존 버전표와 Spring Boot 설명이 유지되는지, 예시가 별도 문단으로 표시되는지 확인합니다. 패치 적용만으로 링크 대상이나 배포 파일의 내용을 확인할 수는 없습니다. 링크별 대조 항목은 [수동 검토 절차](pull-request.md#junit-테스트-junit-tests)를 따릅니다.
