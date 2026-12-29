# 실행환경 README 변경안 확인하기

[문서 PR 초안](readme-pr.md)의 [패치](runtime-readme.patch)는 [실행환경 README의 ‘주요 라이브러리 버전’](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#주요-라이브러리-버전)에 `spring-webmvc` 소스 JAR을 찾는 예시 한 건만 추가합니다. [기존 Maven 저장소 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L215)과 코드·POM은 바꾸지 않습니다. 업스트림에 제출한 변경이 아닙니다.

## 기준 확인

2026-12-29에 [공식 저장소](https://github.com/eGovFramework/egovframe-runtime)의 `HEAD`와 `refs/heads/main`은 모두 [89b47b26edfc57d2033fe04412ddd9e45960fd31](https://github.com/eGovFramework/egovframe-runtime/commit/89b47b26edfc57d2033fe04412ddd9e45960fd31)이었습니다. [루트 README 원문](https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md)의 SHA-256은 `1f25609aa863bc4afd5a4f7dd173c4cb45b4f0dda236595a22b1d17510714235`입니다.

**최신 여부는 온라인에서 따로 확인합니다.** 다음 명령의 `ref:`가 `refs/heads/main`이고 두 커밋이 위 기준과 같아야 합니다. 다르면 이전 보관본의 시험 결과를 재사용하지 말고 [새 원문을 별도 경로에 받아](../upstream/runtime.md#별도-디렉터리에-원문-받기) 예시가 이미 있는지, 삽입 위치와 내용이 여전히 맞는지 검토합니다.

```sh
git ls-remote --symref https://github.com/eGovFramework/egovframe-runtime.git HEAD refs/heads/main
```

## 오프라인 적용 시험

저장소 루트에서 Python 3.12와 Git으로 실행합니다. [공식 Git 객체 보관본](../upstream/runtime.md#별도-디렉터리에-원문-받기)이 없다면 먼저 온라인에서 준비합니다. 새로 받았다면 `dir`을 그때 출력된 경로로 바꿉니다.

```sh
dir=build/phase5/runtime
python3 -m tools.readme_trial --git-dir "$dir/objects.git"
```

**2026-12-29 시험 결과:** 루트 `README.md` 한 파일에 ‘요구사항’ 바로 앞 7줄을 추가하고 삭제한 줄은 없었습니다. 기존 Maven 저장소 설정은 한 번만 남았습니다. 변경본 SHA-256은 `2d8627b5212355f914602ceb02857e559bdd1efe79cbcc5b59fc03a3bb725cea`입니다.

시험은 보관본의 `refs/heads/main`과 원문 해시, [검토용 ZIP](package.md)에 고정한 패치를 대조하고 임시 사본에만 적용합니다. 기준이 다르거나 이미 예시가 있거나 다른 파일까지 바꾸는 패치라면 실패합니다. 원본·인덱스·작업 트리는 바꾸지 않으며, 네트워크에 접속하지 않으므로 원격 `main`의 이후 변경은 알 수 없습니다.

화면 비교용 파일이 필요할 때만 아래처럼 두 사본을 새 디렉터리에 저장합니다. `--preview`는 검사를 통과한 변경본만 표준 출력에 씁니다.

```sh
(
  set -eu
  mkdir -p build/phase6/06
  out=$(mktemp -d build/phase6/06/preview-XXXXXXXX)
  python3 -m tools.readme_trial --git-dir "$dir/objects.git" --preview > "$out/after.md"
  git -C "$dir/objects.git" cat-file blob 89b47b26edfc57d2033fe04412ddd9e45960fd31:README.md > "$out/before.md"
  echo "$out"
)
```

## 수동 검토 절차

패치 적용 여부와 링크·내용 검토는 별개입니다. 아래 항목은 실제로 확인한 뒤에만 PR의 시험 결과에 기록합니다.

1. 위 경로의 `before.md`와 `after.md`를 같은 폭으로 미리 봅니다. 버전표와 Spring Boot 설명이 그대로이고 ‘요구사항’ 앞에 두 단계와 주의 문구가 표시되는지 확인합니다. ‘Maven 저장소에 배포’의 저장소 설정이 중복되지 않아야 합니다.
2. 예시의 루트 POM 링크에서 `spring-framework-bom`의 `scope`가 `import`이고 `version`이 `${spring.framework.version}`인지 확인합니다. 버전 링크의 속성값 `6.2.19-egov.2`와 BOM 링크의 버전을 대조합니다. 예시의 기준은 `v5.1.0-Beta-2`이며 패치 대상인 `main`과 구분합니다.
3. BOM의 `dependencyManagement`에서 `spring-webmvc`를 찾아 모듈 POM의 `groupId:artifactId:version`과 비교합니다. 두 곳 모두 `org.springframework:spring-webmvc:6.2.19-egov.2`여야 합니다.
4. 소스 JAR 링크에서 같은 모듈·버전의 `spring-webmvc-6.2.19-egov.2-sources.jar`가 내려받아지는지, 압축 목록에 `.java` 파일이 있는지 확인합니다. 파일명의 `-sources`는 Maven 분류자(classifier)가 `sources`임을 뜻합니다. 이 대조만으로 앱에 포함된 버전이나 빌드에 사용한 커밋을 판정하지 않습니다.
