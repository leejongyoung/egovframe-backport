# 같은 실행환경의 검증 SBOM 이력

[검증 프로젝트](../verification/README.md)의 **Maven 시험 클래스 경로**를 두 번 수집했다면 4.3.2는 4.3.2끼리, 5.1.0-Beta-2는 5.1.0-Beta-2끼리 비교한다. [계열 비교 예시](comparison.md)의 20개·22개는 MVC·JDBC 회귀 시험을 추가하기 전의 표본이다. 시험 의존성이 바뀐 뒤에도 이 숫자를 통과 기준으로 쓰지 않는다. 관리 버전 목록, 공식 웹 예제, 운영 설치 목록이나 공급자 배포 명세를 이 이력에 합치지 않는다.

## 두 시점 보관하기

저장소 루트에서 Python 3.12 이상으로 실행한다. `BEFORE_DIR`과 `AFTER_DIR`은 각 검증 실행의 `sbom/` 디렉터리다. 각각 `verification-resolved-<계열>.cdx.json`과 `receipt-<계열>.json`이 두 계열 모두 있어야 한다. [검증 목록](README.md)과 [빌드 영수증](../artifacts/integrity.md)을 같은 실행에서 가져온다. 출력 디렉터리를 재사용한다면 **다음 실행 전에** 먼저 기준을 보관한다.

```sh
set -e
HISTORY=build/phase4/sbom-history
BEFORE=$(python3 -m tools.sbom_history snapshot --history "$HISTORY" --input "$BEFORE_DIR")
AFTER=$(python3 -m tools.sbom_history snapshot --history "$HISTORY" --input "$AFTER_DIR")
printf '기준 %s\n비교 %s\n' "$BEFORE" "$AFTER"
python3 -m tools.sbom_history compare "$BEFORE" "$AFTER" --history "$HISTORY" \
  --output build/phase4/sbom-changes.md
```

- `snapshot`은 네 파일을 복사해 계열·목록 종류·좌표·JAR SHA-256과 영수증을 검사한 뒤 한 디렉터리로 보관한다. 파일명별 크기와 SHA-256을 정렬한 JSON의 SHA-256이 **시점 ID**다. 경로·시각·임의 번호를 넣지 않는다. 같은 입력은 같은 ID를 반환하고 기존 파일을 덮어쓰지 않는다. 서로 다른 실행이라도 네 파일이 같으면 한 시점으로 취급한다.
- ID는 시간순 번호가 아니다. 검토자는 **기준 ID와 해당 코드 리비전**을 보관소와 별도로 기록한다. 재검증할 때는 기록한 기준 ID를 첫 인수로 사용한다. 새 빌드에서 기준과 비교 ID를 모두 다시 구하면 이전 기준에서 벗어났는지 알 수 없다. `build/`를 지우기 전 필요한 시점 디렉터리를 비공개로 별도 보존한다. ID 자체는 서명이나 승인 증거가 아니다.
- `compare`는 두 ID를 파일에서 다시 계산하고 현재 배포 근거 잠금으로 영수증을 재검사한다. 파일 누락·변조, 이전 SBOM의 영수증 재사용, 잠금 변경 등은 오류(`2`)다. 실패했다면 기존 보고서를 이번 결과로 쓰지 않는다. 원래 잠금과 입력을 확인하고 기존 보관 파일을 수정하지 않는다. 다른 잠금에서 만든 두 목록의 구성만 확인하려면 [개별 비교](comparison.md)를 사용한다.

## 여러 빌드에서 의존성 수명주기 추적하기

첫 빌드와 마지막 빌드만 비교하면 중간에 사라졌다가 돌아온 좌표를 놓친다. `--record`에 **빌드 식별자와 시점 ID**를 한 쌍씩, 오래된 실행부터 두 번 이상 지정한다. 위의 두 실행 뒤에 `NEXT_DIR`의 검증 결과를 추가하는 예다.

```sh
set -eu
NEXT=$(python3 -m tools.sbom_history snapshot --history "$HISTORY" --input "$NEXT_DIR")
python3 -m tools.sbom_lifecycle --history "$HISTORY" \
  --record local-01 "$BEFORE" --record local-02 "$AFTER" --record local-03 "$NEXT" \
  --output build/phase6/26/sbom-lifecycle.md
```

- 예시 이름 대신 실행 ID와 시도 번호 등 **서로 다른 식별자**를 쓴다(영숫자로 시작하는 ASCII 영숫자·`.`·`_`·`-` 1~80자). 경로나 인증 정보를 넣지 않는다. 별도 실행에서 같은 시점 ID가 나와도 각 실행을 남긴다. 순서는 입력 순서이며 파일 시각이나 ID로 추정하지 않는다. 실행하지 않았거나 증거가 없는 회차는 미관측으로 세지 않는다.
- 각 시점의 두 계열과 영수증을 `compare`와 같은 기준으로 확인한다. 목록 종류·계열이 다르거나 영수증과 목록·현재 잠금이 맞지 않으면 중단한다. 이 검사만으로 두 계열이 실제 같은 실행에서 나왔는지 증명할 수 없다. [실행별 보관본](../verification/retention.md)의 커밋·시도·시점 ID를 대조한 뒤 넣는다.
- 각 계열의 `group:artifact[:classifier]@버전`별로 **최초·마지막 관측 순서와 최종 상태**를 읽는다. 첫 목록은 기준이며 이후 처음 보이면 ‘추가’, 직전 목록에만 있으면 ‘미관측’, 한 번 이상 빠진 뒤 다시 보이면 ‘재등장’이다. 버전이나 classifier가 바뀌면 별개 좌표다. 미관측이 이어지면 첫 전환만 센다.
- ‘기록 변경’은 같은 좌표가 **직전에 관측됐을 때**와 해시·라이선스 선언·`scope`를 비교한 결과다. 재등장과 동시에 집계할 수 있다. 현재 검증 형식은 JAR SHA-256 하나와 `scope: excluded`를 기록하고 라이선스 선언은 넣지 않는다. 배포 JAR 대조 ‘범위 밖’은 영수증에서 공식 파일과 대조하지 않은 좌표이며, 관측에서 제외한 것이 아니다. 미관측은 운영 제거·지원 종료를, 재등장은 지원 재개를 뜻하지 않는다.
- 기본은 `0`, `--strict`는 중간에만 변동이 있어도 보고서를 쓴 뒤 `1`이다. 입력·출력 오류는 `2`이며 기존 보고서를 새 결과로 쓰지 않는다. 출력은 보관소 밖의 `.md` 파일로 지정한다.

### 로컬 검증 기록 세 건의 예

MVC·JDBC 시험 추가 전과 이후 두 실행을 순서대로 대조했다. 두 번째와 세 번째는 서로 다른 빌드지만 네 파일이 같았다.

| 계열 | 첫 관측 수 | 두 번째 | 세 번째 | 두 번째에 처음 관측한 좌표 |
| --- | ---: | ---: | ---: | --- |
| 4.3.2 | 20 | 23 | 23 | `com.h2database:h2@2.2.224`, `org.springframework:spring-jdbc@5.3.39-egov.2`, `org.springframework:spring-test@5.3.39-egov.2` |
| 5.1.0-Beta-2 | 22 | 25 | 25 | `com.h2database:h2@2.2.224`, `org.springframework:spring-jdbc@6.2.19-egov.2`, `org.springframework:spring-test@6.2.19-egov.2` |

첫 시점 ID는 `4d1ce0e7ca4b00907f8f30ede900f15bfd7b7ec5f326e4c3057525c3039643fe`, 다음 두 실행은 `27b3403016624fe2f33f8d0f2478b2cecf988c21a5a6351105f432e5bde83f00`이다. 두 계열 모두 미관측 전환·재등장·기록 변경은 없었다. 추가된 Spring 두 좌표는 배포 JAR과 일치했고 H2는 대조 범위 밖이었다. 이 표는 해당 실행의 관측 예시이지 지원 목록이나 빌드 통과 기준이 아니다.

## 브라우저에서 시점 비교

위에서 구한 두 시점 ID를 입력한다. 이 명령도 시점의 무결성과 빌드 영수증을 대조한다.

```sh
python3 -m tools.sbom_board --history "$HISTORY" "$BEFORE" "$AFTER" \
  --output build/phase5/sbom-board.html
```

`build/phase5/sbom-board.html`을 열면 두 계열 각각의 전체 집계가 표시된다. 계열·구분·검색어로 아래 목록을 좁히고 좌표를 펼쳐 양쪽 해시·라이선스·scope를 확인한다. 같은 모듈의 버전 교체는 이전 좌표 ‘제거’와 새 좌표 ‘추가’로 표시한다. ‘기록 변경’은 같은 좌표에서 비교 항목이 달라진 경우다. 기본값은 차이가 있어도 성공이며, `--strict`는 차이를 발견하면 HTML을 남기고 `1`로 종료한다.

![MVC·JDBC 시험 추가 전후에 두 계열에서 각각 추가된 세 좌표](../reports/sbom.png)

## Actions에서 기준 자료 가져오기

[Java 검증](../.github/workflows/verification.yml)이 성공하면 작업 요약과 `verification-reports`의 `snapshot.md`에 검증한 커밋 SHA와 시점 ID가 표시된다. PR에서 검증한 커밋은 임시 병합 커밋일 수 있다. 같은 실행의 `classpath-line43`과 `classpath-line51`을 빈 폴더 한 곳에 풀고 위 `snapshot` 명령으로 ID를 재계산한다. 표시된 값과 일치할 때만 해당 시점으로 보관한다. 보관 설정은 14일이며 다른 실행의 파일이나 새로 만든 영수증을 섞지 않는다.

성공한 정기 실행의 [별도 보관본](../verification/retention.md)에는 같은 실행의 검증 목록과 영수증 두 쌍이 함께 들어 있다. 원시 시험 XML의 보관 기간은 연장되지 않는다.

## 차이 판독

보고서에서 **제거·공통·추가** 좌표와 공통 좌표의 해시 불일치를 계열별로 확인한다. 추가된 시험 라이브러리가 운영에도 설치됐다는 뜻은 아니다. 같은 좌표에서 SHA-256이 달라졌다면 양쪽 파일을 보존하고 출처를 다시 확인한다. 영수증은 관리 범위 밖 JAR의 진위를 인증하지 않는다.

기본 비교는 차이가 있어도 `0`이다. 기준과 같아야 하는 재실행은 `compare`에 `--strict`를 붙인다. 한 계열이라도 [비교 항목](comparison.md)이 다르면 보고서를 쓴 뒤 `1`로 종료한다. ID가 달라도 JSON의 공백·정렬만 다르면 구성 차이는 아니다. 보관소 밖의 `.md` 파일로 출력한다.

오프라인 시험:

```sh
python3 -m unittest discover -s tests -p 'test_sbom_history.py'
python3 -m unittest discover -s tests -p 'test_sbom_lifecycle.py'
```
