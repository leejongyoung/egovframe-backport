# Linux·Windows·macOS 공통 회귀 시험

**현행 기준은 한 번의 비공개 Actions 실행에서 같은 시도·커밋의 여섯 조합이 모두 통과하는 것이다.** `v2-linux-windows-macos`는 각 OS에서 `line43` / Temurin 8과 `line51` / Temurin 17을 대조한다. [보관본](platform-results.json)은 `python -m tools.platform_results check`로 확인한다. 과거 네 조합, 로컬 실행, 공개 포크 결과로 빠진 조합을 채우지 않는다.

[공통 시험](regression.md)은 신청서 바인딩, 한글 MVC 요청과 UTF-8 응답, 권한 위임·복원, 메시지 순서, H2 트랜잭션을 비교한다. [기준 JDK](jdks.csv)와 Maven 3.9.16을 사용한다. 같은 계열의 OS별 결과만 비교하며 [배포판 비교](vendors.md), Gradle 탐색, 실제 웹 서버·외부 DB 시험, [원본의 Windows 전용 시험](runtime/windows/README.md)과 구분한다.

## Phase 9 실측 · 2026-12-29 KST

[비공개 실행 52457889883 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52457889883/attempts/1)에서 **6/6 조합, 총 162건 통과**. 검증 전용 브랜치 `verify/phase9-native-runners`의 커밋 `bde98c78833170cc92eb297e10e2fb277483247a`을 사용했다. 여섯 조합 모두 관측한 OS·시험 메서드 목록이 계획과 일치했고 실패·오류·건너뜀은 없었다.

| 관측 OS·CPU | 4.3.2 · Temurin 1.8.0_514 | 5.1.0-Beta-2 · Temurin 17.0.21.1 |
| --- | ---: | ---: |
| Linux amd64 | 27/27 | 27/27 |
| Windows amd64 | 27/27 | 27/27 |
| macOS x86_64 | 27/27 | 27/27 |

[보관 근거](platform-results.json)의 SHA-256은 `e297ef142261a59f0281ac0d7b9f7e935835743e3fd3d930d2a75712aefe1bc0`이다. 이 결과는 검증 브랜치에 포함되지 않은 Phase 9 작업 전체나 `main`의 검증이 아니다.

## 과거 결과 · Phase 8 · Linux·Windows

2026-12-29 [비공개 Actions 실행 52443783513, 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443783513/attempts/1)에서 당시 계획인 4/4 조합, 총 108건이 통과했다. [검증 커밋 `5d7e178a`](https://github.com/leejongyoung/egovframe-backport/commit/5d7e178afc925a7a7532c92c48e9d017b301a79b)에는 macOS 작업이 없었다.

| 관측 OS·CPU | 실행환경 | 관측 JDK | 실행 / 예정 | 실패 / 오류 / 건너뜀 |
| --- | --- | --- | ---: | --- |
| Linux amd64 | 4.3.2 | `1.8.0_514` | 27 / 27 | 0 / 0 / 0 |
| Windows amd64 | 4.3.2 | `1.8.0_514` | 27 / 27 | 0 / 0 / 0 |
| Linux amd64 | 5.1.0-Beta-2 | `17.0.21.1` | 27 / 27 | 0 / 0 / 0 |
| Windows amd64 | 5.1.0-Beta-2 | `17.0.21.1` | 27 / 27 | 0 / 0 / 0 |

과거 영수증에는 `scope`와 `run`이 없다. 반입 당시 GitHub API로 연결한 실행 정보와 원래 보관한 해시를 그대로 사용한다. 다음 명령은 저장소 이력에서 **당시 보관본**을 꺼내 네 조합과 당시 입력 범위(`verification/pom.xml`, `verification/jdks.csv`, `verification/src/`)를 현재 파일과 대조한다. 보관 근거의 SHA-256은 `dbe2a36ccfd12a1675f42242e840fe19f45bd9444f0dea393e6285d88e2a4701`이다. `--historical`의 통과는 현행 후보 검토에 쓰지 않는다.

```sh
mkdir -p build/phase9/33
git show a184525:verification/platform-results.json > build/phase9/33/phase8.json
python -m tools.platform_results check --historical --input build/phase9/33/phase8.json
```

## 보관본 확인과 갱신

저장소 루트에서 `python -m tools.platform_results check`로 여섯 영수증의 무결성, 범위·시도·조합, JVM·시험 결과를 오프라인으로 확인한다. 현행 입력 해시에는 위 세 경로와 [워크플로](../.github/workflows/platform.yml), [집계 도구](../tools/platform_results.py)가 들어간다. 커밋의 파일과 현재 파일의 SHA-256을 대조할 때 CRLF는 LF로 통일한다. 건수가 같아도 입력이 바뀌면 다시 실행해야 한다. 후보 검토에서는 보관본이 없거나 다른 시도의 자료가 섞이면 교차 OS 근거를 보류한다. 이 검사는 운영 환경 지원이나 배포 승인이 아니다.

새 결과는 성공한 **한 시도**의 실행 번호, 시도 번호, 전체 커밋 ID를 순서대로 공백으로 구분해 입력한다. 해당 커밋이 로컬 저장소에 있어야 하며 GitHub CLI에 비공개 저장소의 Actions 읽기 권한이 필요하다.

```sh
read -r RUN ATTEMPT REVISION
python -m tools.platform_results ingest --run "$RUN" --attempt "$ATTEMPT" \
  --revision "$REVISION" --output build/phase9/33/platform-results.json &&
python -m tools.platform_results check --input build/phase9/33/platform-results.json
```

`ingest`는 로컬 디렉터리에 실행 번호를 붙이지 않는다. GitHub API로 저장소·워크플로·커밋·시도와 결과를 대조하고, 그 실행의 `platform-시도-OS-계열` 여섯 ZIP을 ID별로 내려받아 API의 SHA-256과 파일 구성을 검사한다. `collect --actions`가 각 영수증에 기록한 범위·실행·시도·커밋도 모두 일치해야 한다. 보관본의 해시는 변경 감지용이지 GitHub의 서명이 아니다. 14일 보관 기간이 지나면 원본 ZIP을 다시 확인하지 못할 수 있다.

검사와 원본 대조가 끝난 결과만 `cp build/phase9/33/platform-results.json verification/platform-results.json`으로 교체하고 실행 링크와 관측 결과도 함께 갱신한다. 실패·누락 시 기존 보관본은 이전 커밋의 근거일 뿐 새 실행의 성공으로 보지 않는다.

## 과거 로컬 근거와 미확인 범위

[검증 POM](pom.xml)과 `src/`만 복사한 별도 작업 디렉터리에서 계열별로 `mvn -B -ntp -Pline43 clean test` 또는 `mvn -B -ntp -Pline51 clean test`를 실행했다. 시험 JVM의 OS·CPU와 버전은 Surefire XML 기준이다.

| OS·CPU | 실행환경 | 관측 java.version · java.vendor | 예정 | 실행 | 실패 / 오류 / 건너뜀 | 판정 |
| --- | --- | --- | ---: | ---: | --- | --- |
| Linux aarch64 | 4.3.2 | `1.8.0_504` · Temurin | 27 | 27 | 0 / 0 / 0 | 통과 |
| Linux aarch64 | 5.1.0-Beta-2 | `17.0.20.1` · Eclipse Adoptium | 27 | 27 | 0 / 0 / 0 | 통과 |
| Windows | 4.3.2 | — | 27 | — | — | 미실행 |
| Windows | 5.1.0-Beta-2 | — | 27 | — | — | 미실행 |

- Linux 컨테이너 이미지: JDK 8 `maven@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175`, JDK 17 `maven@sha256:1a352420f7aba21f5ad08df31bab55f74c013fb491f1ae8ab1dd7ff9ed698584`.
- 로컬 Windows ARM64 VM은 현재 Parallels 에디션에서 복원 가능한 시작과 `prlctl exec`를 사용할 수 없어 시작하지 않았다. 호스팅 Windows amd64 결과는 ARM64 검증을 대신하지 않는다.

## 수동 실행과 판정

[Platform regression](../.github/workflows/platform.yml)은 `workflow_dispatch`만 허용하고 `contents: read`만 요청한다. 기본 브랜치에 워크플로가 반영되고 실행 승인을 받은 뒤 **Actions → Platform regression → Run workflow**에서 검토한 리비전을 선택한다. `ubuntu-24.04`, `windows-2025`, `macos-15-intel` 각각에서 두 계열을 독립 실행한다. 한 조합이 실패해도 나머지를 중단하지 않는다.

- macOS에서 `line43`은 [Temurin 8의 x64 배포본](https://api.adoptium.net/v3/assets/latest/8/hotspot?architecture=x64&image_type=jdk&os=mac&vendor=eclipse)을 사용한다. CPU 종류가 달라지지 않도록 `line51`의 Temurin 17도 같은 [Intel 러너](https://github.com/actions/runner-images#available-images)에서 실행한다. `os.name`이 `Mac OS X` 또는 `macOS`인 시험 JVM을 `macos`로 기록한다. Intel 결과는 Apple Silicon 네이티브 실행의 근거가 아니다.
- 세 OS 모두 PowerShell 7에서 [Maven 3.9.16 압축 파일](https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.16/apache-maven-3.9.16-bin.tar.gz)의 SHA-512를 확인하고 `mvn` 또는 `mvn.cmd`를 직접 호출한다. 빈 사용자·전역 설정, 작업별 임시 저장소와 UTF-8을 사용한다. 의존성은 [Maven Central](https://repo.maven.apache.org/maven2/)과 [표준프레임워크 공개 저장소](https://maven.egovframe.go.kr/maven/)에서 받는다.
- [집계 도구](../tools/platform_results.py)는 `src/test/java`의 JUnit 4 `@Test` 목록과 Surefire 클래스·메서드를 대조한다. 예정 수는 고정된 27이 아니라 해당 리비전의 목록에서 계산한다. 실행 수는 `testcase` 수에서 건너뜀을 뺀 값으로 실패와 오류를 포함한다. Maven 성공, 모든 XML의 `egov.line`·JDK·OS·배포판 일치, 목록·집계 일치, 중복·실패·오류·건너뜀 없음이 모두 필요하다. 실행 수만 같아도 메서드가 바뀌면 미통과다.
- 작업 간 전달 자료는 조합별 JSON 한 개씩이며 14일 보관한다. 시험 범위, 실행·시도 번호와 커밋, OS·CPU 구분, 숫자형 JDK 버전, 조합·빌드 상태, 건수와 판정용 참·거짓 값만 담는다. 원본 XML, 로그, 경로, 클래스패스, 캐시, JAR은 업로드하지 않는다. `report --actions` 작업의 요약에서 여섯 조합의 예정·실행·통과를 확인한다.
- 자료가 없으면 누락으로 남긴다. Maven 준비·다운로드 문제는 시험 단언 실패와 구별하고 취소·러너 미배정은 작업 기록으로 확인한다. 전체 실행이 취소되면 요약도 없을 수 있다. 같은 실행의 **같은 시도** 자료만 읽으므로 재검증할 때는 실패한 작업만이 아니라 전체 작업을 다시 실행한다. 6/6이 아니면 교차 OS 통과로 기록하지 않는다.

## 로컬 재현

저장소 루트에서 Python 3.12와 PowerShell 7을 사용한다. [독립 설정 방법](README.md#공개-저장소와-캐시)에 따라 공개 저장소만 쓰는 작업 환경을 준비한다. 아래는 세 OS에서 각각 Temurin 8로 `line43`을 실행하는 예다. 같은 OS의 두 번째 시험은 `JAVA_HOME`과 `PATH`를 Temurin 17로 바꾸고 `$profileName`을 `line51`로 바꾼다. 이전 `clean`의 XML을 잃지 않도록 각 실행 직후 수집한다.

```powershell
$system = if ($IsWindows) { 'windows' } elseif ($IsLinux) { 'linux' } elseif ($IsMacOS) { 'macos' } else { throw '지원하지 않는 OS' }
$profileName = 'line43'
$env:JAVA_TOOL_OPTIONS = '-Dfile.encoding=UTF-8'
$mvn = if ($IsWindows) { 'mvn.cmd' } else { 'mvn' }
& $mvn -B -ntp -V -f verification/pom.xml "-P$profileName" clean test
$status = if ($LASTEXITCODE -eq 0) { 'success' } else { 'failure' }
python -m tools.platform_results collect --os $system --profile $profileName --maven $status --input verification/target/surefire-reports --output build/platform
```

한 검증마다 새 `build/platform/`을 사용한다. `collect`는 같은 조합의 기존 JSON을 덮어쓰지 않으며, 미통과 결과도 기록한 뒤 종료 코드 1을 반환한다. 같은 리비전·같은 검증에서 얻은 `linux-line43.json`, `linux-line51.json`, `windows-line43.json`, `windows-line51.json`, `macos-line43.json`, `macos-line51.json`을 한 디렉터리에 모은다.

```sh
python -m tools.platform_results report --input build/platform --output build/platform.md
```

누락·형식 오류·미통과가 있으면 표를 작성하고 종료 코드 1을 반환한다. Linux·Windows 네 조합만 통과하면 4/6이며 macOS 두 조합은 자료 누락으로 표시된다. 이 표는 운영 환경 호환성이나 공식 지원 범위를 판정하지 않는다.

## 공개 비교 자료 — 별도 제품 시험

2026-12-29 [공개 포크의 Windows 대조 실행](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52439804145)은 [#497 보완본과 #508 동시 적용본 `490580de`](https://github.com/leejongyoung/egovframe-runtime/commit/490580deedc684a4d43c3cafcd7de8aa2aa75aaa)에서 [Temurin 17](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52439804145/job/162219760994)·[21](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52439804145/job/162219761370)·[25](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52439804145/job/162219761434) 세 작업이 성공했다. [작성자 집계](https://github.com/leejongyoung/egovframe-runtime/issues/35#issuecomment-8172984293)는 JDK별 3,132건 통과·8건 제외·실패와 오류 0건이다. [해당 워크플로](https://github.com/leejongyoung/egovframe-runtime/blob/490580deedc684a4d43c3cafcd7de8aa2aa75aaa/.github/workflows/verify-matrix-27.yml)는 외부 DB 관련 4개 모듈을 제외한 실행환경 소스와 Excel 원본 보존을 확인했다. 이 저장소의 배포 JAR 기반 공통 시험과 대상·제외 기준이 다르고 JDK 8 결과도 없다. 공식 저장소 검사나 위 Windows 두 칸의 근거로 쓰지 않는다.
