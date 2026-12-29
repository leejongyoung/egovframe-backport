# 실행환경 README 변경안 확인하기

[문서 PR 초안](readme-pr.md)의 [패치](runtime-readme.patch)는 [실행환경 README의 ‘주요 라이브러리 버전’](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#주요-라이브러리-버전)에 `spring-webmvc` 소스 JAR을 찾는 예시 한 건만 추가합니다. [기존 Maven 저장소 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L215)과 코드·POM은 바꾸지 않습니다. 업스트림에 제출한 변경이 아닙니다.

## 기준 원문과 적용 방법

2026-12-29에 확인한 공식 `main` 커밋과 원본 `README.md`의 SHA-256을 아래에 고정했습니다. 이 저장소 루트에서 실행하면 [원문](https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md)을 내려받아 해시와 패치 적용 가능 여부를 확인한 뒤, `build/` 아래의 별도 사본에만 적용합니다. 다시 실행하면 검토용 사본을 덮어씁니다.

```sh
(
  set -eu
  base=89b47b26edfc57d2033fe04412ddd9e45960fd31
  sha256=1f25609aa863bc4afd5a4f7dd173c4cb45b4f0dda236595a22b1d17510714235
  dir=build/phase5/patch
  patch=contribution/runtime-readme.patch
  mkdir -p "$dir/preview"
  curl -fsSL "https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/$base/README.md" -o "$dir/README.md"
  printf '%s  %s\n' "$sha256" "$dir/README.md" | shasum -a 256 -c -
  cp "$dir/README.md" "$dir/preview/README.md"
  git apply --check --directory="$dir/preview" "$patch"
  git apply --directory="$dir/preview" "$patch"
)
```

해시가 다르면 적용하지 말고 기준 커밋과 내려받은 파일을 확인합니다. 제출 대상 `main`이 기준 커밋에서 바뀌었다면 새 원문과 대조해 예시와 삽입 위치를 다시 검토합니다.

## 수동 검토 절차

패치 적용 여부와 링크·내용 검토는 별개입니다. 아래 항목은 실제로 확인한 뒤에만 PR의 시험 결과에 기록합니다.

1. `build/phase5/patch/README.md`와 `build/phase5/patch/preview/README.md`를 같은 폭으로 미리 봅니다. 버전표와 Spring Boot 설명이 그대로이고 ‘요구사항’ 앞에 두 단계와 주의 문구가 표시되는지 확인합니다. ‘Maven 저장소에 배포’의 저장소 설정이 중복되지 않아야 합니다.
2. 예시의 루트 POM 링크에서 `spring-framework-bom`의 `scope`가 `import`이고 `version`이 `${spring.framework.version}`인지 확인합니다. 버전 링크의 속성값 `6.2.19-egov.2`와 BOM 링크의 버전을 대조합니다. 예시의 기준은 `v5.1.0-Beta-2`이며 패치 대상인 `main`과 구분합니다.
3. BOM의 `dependencyManagement`에서 `spring-webmvc`를 찾아 모듈 POM의 `groupId:artifactId:version`과 비교합니다. 두 곳 모두 `org.springframework:spring-webmvc:6.2.19-egov.2`여야 합니다.
4. 소스 JAR 링크에서 같은 모듈·버전의 `spring-webmvc-6.2.19-egov.2-sources.jar`가 내려받아지는지, 압축 목록에 `.java` 파일이 있는지 확인합니다. 파일명의 `-sources`는 Maven 분류자(classifier)가 `sources`임을 뜻합니다. 이 대조만으로 앱에 포함된 버전이나 빌드에 사용한 커밋을 판정하지 않습니다.
