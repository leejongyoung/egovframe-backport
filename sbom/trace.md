# 빌드한 WAR의 JAR을 두 목록과 대조하기

**웹 예제에 포함된 파일은 WAR에서 직접 읽는다.** [검증 SBOM](README.md#2-검증-빌드가-해석한-jar-명시적-입력)은 별도 Maven 검증 프로젝트의 시험 클래스 경로이고, [관리 SBOM](README.md#1-관리-버전-목록-기본)은 실행환경에서 선택 가능한 버전이다. 어느 쪽도 웹 예제의 배포 명세가 아니다.

## 비교할 파일 선택

2026-12-29 기준 아래 두 예제를 구분한다. 앞선 웹 검증에서는 두 WAR 모두 `WEB-INF/lib`에 JAR이 61개였지만, 개수가 같아도 파일이나 좌표가 같다는 뜻은 아니다.

| `--line` | 웹 예제 원본과 빌드 조건 | 비교할 WAR |
| --- | --- | --- |
| `4.3.2` | [v4.3.0 원본](https://github.com/eGovFramework/egovframe-web-sample/tree/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9)에 [4.3.2 파생 POM](../verification/web-sample/line43.md) 적용, JDK 8. [Servlet API 제외 실험](../verification/web-sample/servlet.md) **전**의 기준본 | `v4.3.0/target/web-example-1.0.0.war` |
| `5.1.0-Beta-2` | [개발본](https://github.com/eGovFramework/egovframe-web-sample/tree/6e2493d4854118c4e36887424a53c361cc6a77f5)의 원본 POM, JDK 17, [센터 배포 파일 사용](../verification/web-sample/weekly.md) | `dev-5.1.0/target/egovframe-web-sample-5.1.0.war` |

## 2026-12-29 · 실제 파일 대조

로컬 Chrome 시험에서 기록한 WAR SHA-256과 대조 영수증의 해시가 세 건 모두 같았다. 표의 숫자는 `WEB-INF/lib` 안에서 관측한 JAR 경로 수다.

| WAR · SHA-256 앞 12자리 | 전체 | 양쪽 | 검증만 | 관리만 | 양쪽 미관측 | 같은 이름에 다른 해시 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 기준 · `18bfcce98617` | 61 | 10 | 0 | 2 | 49 | 0 |
| 4.3.2 Servlet API 두 JAR 제외 · `a1161ecbb27b` | 59 | 10 | 0 | 2 | 47 | 0 |
| 5.1 개발본 · `a9754f0b8855` | 61 | 13 | 1 | 3 | 44 | 0 |

제외한 두 JAR은 양쪽 목록에 모두 없었다. 검증·관리 SBOM만 대조하면 이번 포장 변경을 놓친다. **두 목록에 없다는 이유만으로 오류나 안전 여부를 판정할 수 없다.** 실제 배포 범위는 WAR 영수증과 함께 확인한다.

## 영수증 만들기

저장소 루트에서 Python 3.12 이상으로 실행한다. `war43`과 `war51`은 위 빌드에서 얻은 **파일 경로**다. 각각 [build43.sh](../verification/web-sample/build43.sh)와 [build-dev.sh](../verification/web-sample/build-dev.sh)의 표준 출력으로도 얻을 수 있다. `sboms`는 [두 프로필의 검증 SBOM을 만든 디렉터리](README.md)로, 기존 검증 실행을 사용할 때는 그 실행의 `sbom/`을 지정한다. 아래 대조 자체에는 네트워크·Maven 캐시·JDK가 필요 없다.

```sh
set -eu
: "${war43:?4.3.2 기준 WAR 경로}" "${war51:?5.1.0 개발본 WAR 경로}"
sboms=${sboms:-build/sbom}
python3 -m tools.artifact_trace --war "$war43" --line 4.3.2 \
  --sbom "$sboms/verification-resolved-4.3.2.cdx.json" \
  --output build/phase7/trace-4.3.2.json
python3 -m tools.artifact_trace --war "$war51" --line 5.1.0-Beta-2 \
  --sbom "$sboms/verification-resolved-5.1.0-Beta-2.cdx.json" \
  --output build/phase7/trace-5.1.0-Beta-2.json
```

[대조 도구](../tools/artifact_trace.py)는 [잠금 명세와 검증 빌드 영수증 검사](../artifacts/integrity.md)를 먼저 수행한다. 다른 계열의 검증 목록, 관리 목록을 넣은 경우, 관리 좌표의 해시가 달라진 경우 등에는 중단한다. 관리 목록은 같은 계열로 `tools.sbom`에서 다시 구성한다. `--line`은 **비교 기준**이다. WAR의 빌드 계열을 자동으로 판정하지 않으므로 원본과 빌드 조건을 먼저 확인한다.

## 결과 읽기

1. `war`, `verification_resolved`, `managed`, `evidence_lock`의 `bytes`와 `sha256`으로 입력을 구별한다. `managed`는 `python3 -m tools.sbom --output build/sbom`이 만드는 해당 계열의 JSON 바이트 기준이다. `tag`와 `runtime_pom`은 관리 버전의 근거이지 웹 예제 소스의 태그·POM이 아니다.
2. `libraries`는 `WEB-INF/lib` 바로 아래 `.jar` 파일을 경로순으로 나열한다. WAR 압축을 푼 **JAR 파일 자체**의 크기와 SHA-256을 기록한다. JAR 내부 클래스를 풀어 다시 해시하지 않는다. 각 행의 `verification_resolved`와 `managed` 배열에는 해당 SHA-256을 가진 모든 Maven PURL이 들어간다. 이름이 바뀌어도 바이트가 같으면 연결하며, 한 해시에 좌표가 여러 개이면 출처를 하나로 단정하지 않는다.
3. `summary`의 `both`(양쪽), `verification_only`(검증만), `managed_only`(관리만), `neither`(양쪽에 없음)를 더하면 `jars`다. **WAR 경로 수**이므로 같은 파일이 두 경로에 있으면 두 번 센다. 반대로 각 목록의 `not_observed`는 그 목록의 `components`개 **좌표** 중 같은 바이트가 WAR에서 발견되지 않은 PURL과 해시다. 예컨대 시험 전용 JAR이 여기 있어도 배포 누락을 뜻하지 않는다.
4. `filename_conflicts`는 Maven 기본 파일명과 같지만 해시가 다른 경우다. 행에서 목록·PURL·기대 해시를 확인한다. 요약은 해당 경로 수로, 위 네 분류와 겹친다. 같은 이름만으로 좌표를 연결하지 않는다. 이 차이와 미관측 항목은 실패 코드가 아니라 검토 대상이다. 해당 빌드의 캐시 파일, 의존성 트리, 재패키징 여부를 먼저 대조한다.

```sh
python3 - <<'PY'
import json
from pathlib import Path
for line in ('4.3.2', '5.1.0-Beta-2'):
    receipt = json.loads(Path(f'build/phase7/trace-{line}.json').read_bytes())
    print(line, receipt['war']['sha256'], receipt['summary'])
    for jar in receipt['libraries']:
        if jar['filename_conflicts'] or not (jar['verification_resolved'] or jar['managed']):
            print(jar['path'], jar['sha256'], jar['filename_conflicts'])
PY
```

재검사할 때는 같은 입력으로 다른 출력 경로에 만든 뒤 `cmp`로 비교한다. 시각·로컬 입력 경로를 넣지 않는다. WAR를 다시 압축하거나 검증 JSON의 공백만 바꿔도 파일 전체 해시는 바뀔 수 있다. 빌드 간에는 `libraries`의 경로와 JAR 해시도 따로 비교한다. WAR·JAR·캐시는 올리지 않고 영수증도 로컬 `build/`에서만 다룬다.

## 범위 밖

- `WEB-INF/classes`, 하위 디렉터리, 중첩 JAR, 컨테이너 제공 라이브러리, 런타임에 추가·로딩한 클래스는 조사하지 않는다. WAR 전체 해시에 포함되어도 개별 의존성으로 식별하지 않는다. JAR의 ZIP 목록은 열어 보지만 내부 파일 전수 검사나 서명 검증은 하지 않는다.
- 예제용 입력 제한은 WAR와 항목 크기 합계 각각 256 MiB 이하, 항목 16,384개 이하, 항목당 32 MiB 이하(매니페스트 1 MiB)다. 중복·비정상 경로, 암호화, 지원하지 않는 압축, 대상 JAR 부재 등은 오류다.
- 일치는 비교 목록의 바이트와 같다는 뜻이다. 실제 배포 서버의 구성, 시험 통과, 패치 효과, 공급자 인증, 재배포 권한을 증명하지 않는다. 미관측 역시 사용하지 않는다는 증거가 아니다.
