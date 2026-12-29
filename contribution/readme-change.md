# 실행환경 README 변경안 확인하기

[문서 PR 초안](readme-pr.md)의 [패치](runtime-readme.patch)는 [실행환경 README의 ‘주요 라이브러리 버전’](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#주요-라이브러리-버전)에 `spring-webmvc` 소스 JAR을 찾는 예시 한 건만 추가합니다. [기존 Maven 저장소 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L215)과 코드·POM은 바꾸지 않습니다. 업스트림에 제출한 변경이 아닙니다.

## 13차 · 패치와 PR 입력 문안 (2026-12-29 KST)

**패치는 그대로 사용합니다. 제출은 보류(HOLD)입니다.** 공식 `main`과 [기여 안내](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L472-L479), [PR 양식](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/pull_request_template.md)을 대조했습니다. [#503](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503)은 열림·잠금 없음, [댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503/comments)은 0건입니다. 대상 브랜치나 문서 시험 방법에 대한 합의는 확인되지 않았습니다.

- **파일 변경:** [패치](runtime-readme.patch)를 적용한 루트 `README.md`만 `+7/-0`입니다. 공식 원격과 원문, 열린 PR 3건의 head·diff, 로컬·센터 Maven 파일과 렌더링을 다시 대조해 아래와 같은 결과를 얻었습니다. 실제 제출 사본·커밋은 만들지 않았습니다.
- **제목:** `[문서] README에 Spring Framework BOM에서 spring-webmvc 소스 JAR을 찾는 예시 추가`
- **본문:** [별도 문안의 ‘수정 사유’부터 끝까지](readme-pr.md#수정-사유-reason-for-modification)입니다. 기타(문서)·수동 시험·기타(WebKit)만 선택합니다. 실행환경 빌드·JUnit은 이 변경으로 실행하지 않았습니다. 이번에 로컬 GFM 변환본을 WebKit **900×780**에서 나란히 대조했습니다. Spring Boot 인용문과 ‘요구사항’ 사이에 제목·두 단계(HTTPS 링크 3개와 2개)·주의 문단이 보였습니다. GitHub 미리보기나 Safari 결과가 아닙니다. 화면 자료는 내부 비교용이며 첨부하지 않습니다. 양식이 요청하는 전후 자료와 시험 범위는 제출 전 협의합니다.
- **이슈 연결:** 원문은 `관련 이슈:` 뒤에 #503 링크를 둡니다. 자동 종료 지시가 없고 `Refs #503`이라는 문자열도 없습니다. [포크 절차](fork.md)에 맞춘 표기 변경안은 **해당 한 줄만 `Refs #503`으로 교체**하는 것입니다. 아래 출력은 교체 전 고정 원문입니다. 입력창에서 임의로 바꾸지 말고 표기를 확정한 뒤 변경 시 [원문·인계 기준과 결정](reviews.md)을 다시 검토합니다.

[패치](runtime-readme.patch)와 [PR 문안](readme-pr.md)은 각각 `pending`입니다. PR 문안 전체 SHA-256은 `7e900e72b8ed01b3ad11f8b2980cac1775f16bb4fbe3c2009ce3bef6bf975a0f`이며 패치 해시는 아래 적용 표에 있습니다. 두 건의 [내부 동의](reviews.md)와 [별도 공개 승인](approval.md) 없이 게시하지 않습니다.

### 입력란별로 오프라인 대조하기

패치 적용 시험을 통과하고 PR 문안이 [인계 기준](../tools/review_packet.py)과 [공개 범위](../tools/publication.py)에 맞을 때만 `--pr-field`가 해당 입력값을 UTF-8로 출력합니다. `# PR 제목`과 `# PR 본문`은 구분자입니다. 제목에는 줄바꿈이 없고 본문은 마지막 줄바꿈까지 보존합니다. 두 출력은 검토용이며 새 승인 원문이 아닙니다.

```sh
(
  set -eu
  mkdir -p build/phase13/50
  out=$(mktemp -d "$PWD/build/phase13/50/fields-XXXXXXXX")
  for field in title body; do
    TMPDIR="$out" mise exec python@3.12.16 -- python -B -m tools.readme_trial \
      --git-dir build/phase5/runtime/objects.git --pr-field "$field" > "$out/$field.txt"
  done
  shasum -a 256 "$out/title.txt" "$out/body.txt"
)
```

| 검토용 입력 | 바이트 | SHA-256 |
| --- | ---: | --- |
| 제목 | 94 | `25657348cdb694b0beb9efe8a686c8c0c66dd9b7e9cbb1e89a69f00c726084fc` |
| 본문 | 2,778 | `b91304e3c331a7372d074196ba6e2bf04338b23100aa1ce49d6d3846c74b9c84` |

## 기준 확인

**제안 대상은 `eGovFramework/egovframe-runtime:main`입니다.** 2026-12-29 [공식 저장소](https://github.com/eGovFramework/egovframe-runtime)의 공개 참조와 보관한 Git 객체를 대조했습니다. 아직 유지관리자가 지정한 제출 대상은 아닙니다.

| 참조 | 확인 결과와 용도 |
| --- | --- |
| `HEAD` → `refs/heads/main` | 둘 다 [89b47b26edfc57d2033fe04412ddd9e45960fd31](https://github.com/eGovFramework/egovframe-runtime/commit/89b47b26edfc57d2033fe04412ddd9e45960fd31)입니다. 이 커밋에서만 패치를 시험했습니다. |
| `refs/heads/contribution` | 공식 원격 조회에 해당 행이 없었습니다. [기준 커밋의 CI](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)는 `contribution` 푸시와 이 브랜치 대상 PR을 지정합니다. 포크에 같은 이름의 브랜치가 있어도 공식 제출 대상으로 삼지 않으며 `main`의 CI 통과로 해석하지 않습니다. |
| `5.1.x` · `v5.1.0-Beta-2` | 둘 다 [617153f5854ed707b93a3783f2b95743035460b1](https://github.com/eGovFramework/egovframe-runtime/commit/617153f5854ed707b93a3783f2b95743035460b1)입니다. `main`과 [파일 트리](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/trees/e243504ce9e6cde056ee5866a3275cf84ab685c1?recursive=1)는 같지만 커밋은 다릅니다. 태그는 본문에 인용한 POM의 기준이지 분기점이 아닙니다. |

**12차 제출 전 판정(2026-12-29 KST): 보류(HOLD).** [#503 공개 기록](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503)을 별도로 확인했습니다. 열린 상태로 댓글은 0건이며 소스 위치 예시의 범위·대상 브랜치·시험 기준에 대한 합의는 확인되지 않았습니다. 실제 제출 사본 검증과 [문서별 동의](reviews.md)·[공개 승인](approval.md)이 남았습니다. 댓글이나 PR을 게시하지 않았습니다.

## 현재 원문과 열린 PR 대조 · 2026-12-29 KST

`--preflight`는 **종료 0**이었습니다. 공식 `main` 커밋과 [README 원문](https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/main/README.md)·패치·변경본의 SHA-256, 적용 후 트리 ID가 아래 기록과 일치했습니다. 패치의 전후 문맥 3행씩은 원문 151–156행 한 곳에만 있었습니다. 줄 이동 없이 154–160행에 예시가 들어갔고 ‘요구사항’은 154행에서 161행으로 이동했습니다. 적용한 인덱스와 파일에 `git apply --reverse --check --index`도 통과했습니다. 이번에는 제출용 사본이나 커밋을 만들지 않았습니다.

[열린 PR 목록](https://github.com/eGovFramework/egovframe-runtime/pulls) 3건의 공개 차이를 `git apply --numstat`으로 읽었습니다. **루트 README를 바꾸는 PR은 0건**입니다. 다른 PR의 코드를 적용하거나 병합 시험을 한 것은 아닙니다.

| 공개 변경 | head | 변경 파일 | 이 예시와의 관계 |
| --- | --- | ---: | --- |
| [#497](https://github.com/eGovFramework/egovframe-runtime/pull/497/files) | `2d30f4c4` | 11 | 루트 POM의 변경 구간은 1099–1109행의 Surefire 설정입니다. 예시가 인용한 버전·BOM 선언과 겹치지 않습니다. 나머지는 Batch·Excel 시험입니다. |
| [#508](https://github.com/eGovFramework/egovframe-runtime/pull/508/files) | `c1b442d8` | 12 | CI 전용 Maven 설정에서 같은 센터 저장소를 사용합니다. JDK·Windows 관련 변경이며 소스 JAR 안내는 추가하지 않습니다. |
| [#517](https://github.com/eGovFramework/egovframe-runtime/pull/517/files) | `5e9748f9` | 1 | `Parent/org.egovframe.web.config.parent/pom.xml`의 Parsson 변경입니다. 루트 POM이나 예시 좌표의 변경이 아닙니다. |

`--preflight`는 공개 목록의 페이지·전체 건수와 열린 PR 번호·head, 각 [공개 diff](https://patch-diff.githubusercontent.com/raw/eGovFramework/egovframe-runtime/pull/497.diff)의 SHA-256을 검토한 값과 대조합니다. 목록 형식 변경, 다음 페이지 발생, PR 추가·종료, head나 diff 변경은 모두 재검토 사유입니다. Git의 `refs/pull/*/head`만으로는 열린 PR을 구분할 수 없습니다. 목록과 diff는 차례로 조회하므로 같은 시각의 스냅샷을 보장하지 않습니다.

## 원격과 커밋 전 변경을 함께 확인하기

보관본에는 일부 브랜치만 있어 `contribution` 유무를 판정할 수 없습니다. `--preflight`는 로컬 적용·렌더링과 별도 PR 문안의 해시·공개 범위를 검사한 후 [공식 원격](https://github.com/eGovFramework/egovframe-runtime)에 `git ls-remote --symref`로 직접 질의하고, GitHub 공개 원문·PR과 예시의 네 주소를 HTTPS GET으로 확인합니다. 원문이나 패치를 렌더링 서비스에 보내지 않습니다. `--staged`를 함께 쓰면 **지정한 사본의 실제 인덱스**도 대조합니다.

아래는 이번에 사용한 로컬 보관 경로입니다. `--preflight`를 `--render`로 바꾸면 원격 조회 없이 같은 패치와 로컬 Maven 파일 세 건을 확인합니다. Maven을 실행하거나 캐시에 쓰지 않습니다. 렌더러가 없다면 다음 예시처럼 별도 경로에 설치해 `PYTHONPATH`를 바꿉니다.

```sh
mkdir -p build/phase13/50
TMPDIR="$PWD/build/phase13/50" PYTHONPATH="$PWD/build/phase9/31/check-pfxDs3jF/renderer" \
  mise exec python@3.12.16 -- python -B -m tools.readme_trial \
  --git-dir build/phase5/runtime/objects.git --maven-dir build/phase3/maven --preflight
```

아래는 제출 작업 사본이 없어도 시험할 수 있는 절차입니다. 비공개 저장소 루트에서 Python 3.12와 아래 보관본을 사용합니다. [cmarkgfm](https://pypi.org/project/cmarkgfm/2025.10.22/)은 별도 경로에 설치합니다. 빈 임시 저장소에 보관본을 읽기 전용 객체 공급원으로 연결하고, 원격 연결이나 커밋 없이 분기점과 패치 적용 상태만 재현합니다.

```sh
(
  set -eu
  mkdir -p build/phase13/50
  out=$(mktemp -d "$PWD/build/phase13/50/check-XXXXXXXX")
  export TMPDIR="$out" PYTHONPATH="$out/renderer"
  python3 -m pip install --no-cache-dir --only-binary=:all: --target "$PYTHONPATH" cmarkgfm==2025.10.22
  archive="$PWD/build/phase5/runtime/objects.git"
  base=89b47b26edfc57d2033fe04412ddd9e45960fd31
  copy="$out/trial"
  export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_NO_LAZY_FETCH=1
  export GIT_NO_REPLACE_OBJECTS=1 GIT_ALLOW_PROTOCOL=''
  git init --quiet --template= --object-format=sha1 -b docs/503-maven-sources "$copy"
  printf '%s\n' "$archive/objects" > "$copy/.git/objects/info/alternates"
  git -C "$copy" update-ref refs/remotes/upstream/main "$base"
  git -C "$copy" update-ref HEAD "$base"
  git -C "$copy" read-tree -mu "$base"
  git -C "$copy" apply --index --whitespace=error "$PWD/contribution/runtime-readme.patch"
  python3 -m tools.readme_trial --git-dir "$archive" --preflight --staged "$copy"
  printf '시험 경로: %s\n' "$out"
)
```

**이전 임시 사본 시험(2026-12-29):** 커밋 전 인덱스에는 검토한 README 변경만 있었습니다. 이번 원격·링크 재검사에는 `--staged`나 `--committed`를 지정하지 않았습니다.

- 원격에서 `HEAD`의 대상과 커밋, `main`, `5.1.x`, `v5.1.0-Beta-2`의 다섯 행을 순서와 관계없이 대조합니다. 기본 브랜치 변경, 같은 트리의 다른 커밋, `contribution` 등장, 태그의 별도 역참조 행, 누락·중복도 불일치입니다.
- 조회에 실패하거나 결과가 다르면 제출 준비를 멈추고 [새 원문을 별도 경로에 받아](../upstream/runtime.md#별도-디렉터리에-원문-받기) 대상과 기여 안내, 예시 중복 여부, 삽입 위치와 링크를 재검토합니다. `--remote-refs 파일`은 과거 조회 결과를 오프라인에서 대조하는 용도입니다. 시점과 출처를 보증하지 않으므로 `--preflight`와 함께 쓰거나 실시간 조회 대신 쓸 수 없습니다.

## 오프라인 적용 시험

저장소 루트에서 Python 3.12와 `git ls-tree --format`을 지원하는 Git으로 실행합니다. [공식 Git 객체 보관본](../upstream/runtime.md#별도-디렉터리에-원문-받기)이 없다면 먼저 온라인에서 준비합니다. 새로 받았다면 `dir`을 그때 출력된 경로로 바꿉니다.

```sh
dir=build/phase5/runtime
python3 -m tools.readme_trial --git-dir "$dir/objects.git"
```

**2026-12-29 시험 결과:** 추적 파일 1,655개 중 루트 `README.md` 한 파일만 바뀌었습니다. ‘요구사항’ 바로 앞에 7줄 추가, 삭제 0줄이며 기존 Maven 저장소 설정은 한 번만 남았습니다. `pom.xml` 34개를 포함한 나머지 1,654개의 경로와 파일 객체 ID가 같고, 전체 파일 모드 변경은 0건입니다.

| 대조 항목 | 확인값 |
| --- | --- |
| [루트 README 원문](https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md) SHA-256 | `1f25609aa863bc4afd5a4f7dd173c4cb45b4f0dda236595a22b1d17510714235` |
| [검토용 ZIP](package.md)에 고정한 패치 SHA-256 | `75789e4a1e243856ee87693ad725f84f2082504df3b49532e62656d11f4e5c9e` |
| 변경본 README SHA-256 | `2d8627b5212355f914602ceb02857e559bdd1efe79cbcc5b59fc03a3bb725cea` |
| 적용 전 → 후 Git 트리 ID | `e243504ce9e6cde056ee5866a3275cf84ab685c1` → `e1549fcd07d7e90aa1b3e9eb149c6c56cd3a0d32` |

보관본의 `refs/heads/main`과 고정 커밋, 적용 전 트리 ID와 두 입력 해시를 대조합니다. 전체 파일 객체의 크기를 확인한 뒤 빈 임시 저장소에서 `git read-tree -m -u`로 기준 트리 전체를 꺼냅니다. `git apply --index --whitespace=error`로 파일과 인덱스에 함께 적용했습니다. **`git diff --cached --check`를 통과했고 `git diff-files`에 남은 차이는 없었습니다.** `git diff-tree -r`로 적용 전후 전체를 비교하고, 작업 트리의 README가 예시 7줄만 삽입한 원문과 바이트 단위로 같은지 확인합니다. 누락된 객체, 문맥 불일치, 예상 밖의 경로·모드·내용 변경이 있으면 실패합니다.

도구가 만든 임시 저장소는 실행 후 삭제됩니다. 별도로 만든 `trial` 사본은 남습니다. 위 트리 ID는 파일 상태의 비교값이지 공개 커밋이 아닙니다. `tools.readme_trial`은 보관본·기존 인덱스·작업 트리를 변경하지 않습니다. 기본 실행은 오프라인이며 원격 참조나 렌더링을 확인하지 않습니다.

기본 실행에서도 `v5.1.0-Beta-2`의 커밋과 루트 POM의 두 줄 링크를 대조합니다. `--maven-dir`을 지정하면 로컬의 BOM·모듈 POM·소스 JAR을 각각 원장의 URL별 SHA-256과 비교합니다. 이번에는 로컬과 센터 양쪽에서 BOM 관리 좌표와 모듈 POM이 `org.springframework:spring-webmvc:6.2.19-egov.2`로 같았습니다. 소스 JAR 목록에는 `org/springframework/web/servlet/DispatcherServlet.java`를 포함해 `.java` 364개가 있었습니다. 소스와 바이너리의 빌드 관계를 증명하지는 않습니다.

## 렌더링과 링크 확인 · 2026-12-29 KST

- **로컬 HTML:** 위 `--render` 실행에서 변경 전후 README 전체를 GitHub Flavored Markdown으로 변환했습니다. 버전표와 Spring Boot 인용문까지, 그리고 ‘요구사항’부터 문서 끝까지 HTML이 각각 같았습니다. 사이에 강조한 예시 제목, 두 항목의 번호 목록, 주의 문단이 생겼습니다. 첫 항목의 링크 3개와 둘째 항목의 링크 2개는 **표시명·순서·HTTPS 주소가 모두 일치**했습니다. Markdown 문자열만이 아니라 목록 안의 실제 `<a href>`를 대조했습니다.
- **공개 주소 응답:** 별도 HTTPS GET으로 중복을 제외한 주소 4개가 모두 HTTP 200이었습니다. 루트 POM 링크 둘은 같은 파일의 다른 줄을 가리킵니다. `#` 뒤는 서버에 보내지 않으므로 보관본의 `617153f5`에서 [508~514행의 BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514)와 [73행의 버전 속성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73)을 따로 확인했습니다. 센터에서 받은 BOM·모듈 POM·소스 JAR은 각각 6,007·3,012·856,341바이트였으며 [POM 기록](../artifacts/poms.csv)과 [소스 기록](../upstream/sources.csv)의 SHA-256과 일치했습니다. [#503 대조 절차](source-review.md)에서는 바이너리도 별도로 확인합니다.
- **남은 확인:** 로컬 변환 결과는 GitHub PR 미리보기나 브라우저 화면 검사가 아닙니다. 이번 적용 시험에서 실행환경 빌드와 JUnit을 실행하지 않았습니다. 공개 주소 응답은 조회 당시의 결과이며 `--render`로 갱신되지 않습니다.

화면 비교용 파일이 필요할 때만 아래처럼 두 사본을 새 디렉터리에 저장합니다. `--preview`는 검사를 통과한 변경본만 표준 출력에 씁니다.

```sh
(
  set -eu
  mkdir -p build/phase13/50
  out=$(mktemp -d "$PWD/build/phase13/50/preview-XXXXXXXX")
  TMPDIR="$out" python3 -m tools.readme_trial --git-dir "$dir/objects.git" --preview > "$out/after.md"
  GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL= GIT_NO_REPLACE_OBJECTS=1 \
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

## 제출 담당자에게 넘길 범위

[공식 기여 안내](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L472-L479)에 따라 [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)에서 소스 위치 예시의 범위·대상·시험 요건을 먼저 협의합니다. 변경 이력 공개까지 해결한 것이 아니므로 `Refs #503`으로만 연결합니다. 문서 변경에 시험 면제가 명시돼 있지 않습니다. [PR 양식](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/pull_request_template.md)에 맞춰 실제 수행한 시험과 브라우저·화면 자료, 미실행 사유를 구분합니다.

`main`으로 합의한 경우 [포크 작업 절차](fork.md)에 따라 `upstream/main`에서 새로 분기한 `docs/503-maven-sources`에 **패치 한 건만** 적용합니다. 위 임시 `trial`이 아니라 실제 제출용 사본을 지정합니다. 아래 명령은 비공개 저장소 루트에서 `out`을 위 시험 경로로, `copy`를 제출용 사본의 절대 경로로 설정한 뒤 **각 단계에서 해당 명령만** 실행합니다.

```sh
# 커밋 전: git diff --cached --check와 변경 내용 검토 후
TMPDIR="$out" PYTHONPATH="$out/renderer" python3 -m tools.readme_trial \
  --git-dir build/phase5/runtime/objects.git --preflight --staged "$copy"

# 별도로 한 커밋을 준비한 후: 공개 여부를 결정하기 직전
TMPDIR="$out" PYTHONPATH="$out/renderer" python3 -m tools.readme_trial \
  --git-dir build/phase5/runtime/objects.git --preflight --committed "$copy"
```

| 시점 | 중단 조건 |
| --- | --- |
| 공통 | 공식 원격 조회 불일치·실패, 사본의 `upstream/main` 또는 작업 브랜치 이름 불일치, 작업 트리에 추가 변경이나 Git이 보고한 미추적 파일이 있음 |
| 커밋 전 | `HEAD`가 고정한 `main`이 아님, 인덱스에 루트 `README.md` 외 변경이나 모드 변경이 있음, README 내용이 적용 시험 결과와 한 바이트라도 다름 |
| 커밋 후 | `HEAD`의 부모가 정확히 하나가 아니거나 그 부모가 고정한 `main`이 아님, 전체 트리가 위 적용 후 ID와 다름, 인덱스에 추가 변경이 있음. 최종 파일이 같아도 중간 커밋·병합은 허용하지 않음 |

검사를 통과해도 **공개 허가가 아닙니다.** 출력한 `HEAD`와 실제 제출할 커밋, 작성자·커밋 문구, 포크 주소와 브랜치 이름 사용 여부, 이슈의 최신 답변은 [포크 절차](fork.md)에 따라 별도 확인합니다. 비공개 이력·검토 ZIP·로그는 옮기지 않으며 [공개 승인](approval.md) 전에는 댓글·포크 게시·PR·첨부물 공개를 진행하지 않습니다.
