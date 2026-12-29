# 변경 파일에 따른 Java CI 선택

[Java verification](../.github/workflows/verification.yml)은 **문서만 바뀐 PR**에서만 Java 검증을 생략한다. [Catalog](../.github/workflows/catalog.yml)의 검사와 실행 조건은 바꾸지 않는다.

| 이벤트·변경 예 | Java 작업 |
| --- | --- |
| PR: `README.md`와 `verification/tomcat/README.md`만 수정 | `select-java`에서 `docs` 판정. JDK 행렬과 `matrix-report` 생략 |
| PR: 문서와 `verification/pom.xml` 함께 수정, Java·시험 자원·CSV·도구·워크플로 변경, 알 수 없는 경로 | `full`: [JDK 7개 조합](jdks.csv)과 `matrix-report` 모두 실행 |
| PR: 기준 커밋에 판정기가 없거나 비교 범위·건수가 불확실 | 전체 실행. 판정 작업 자체가 실패해도 행렬을 요청하고 실패 상태를 숨기지 않음 |
| `main` 푸시, 수동 실행, 월요일 예약 | 경로 판정 없이 문서 변경도 전체 실행. 예약 보관 조건은 그대로 유지 |

## 생략할 수 있는 범위

- PR의 시험 병합 커밋과 두 부모를 이벤트의 SHA와 대조한다. `base`에서 시험 병합본까지 Git이 보고한 변경 전체를 읽는다. 워크플로의 `paths` 필터나 API의 첫 페이지로 판단하지 않는다. 변경이 없거나 `changed_files`와 건수가 다르면 전체를 실행한다.
- [기준 커밋의 판정기](../tools/ci_selection.py)가 허용한 경로만 인정한다. 루트 `README.md`·`CONTRIBUTING.md`, `.github/pull_request_template.md`, `DOC_DIRS`에 명시한 디렉터리 바로 아래의 영문·숫자로 시작하는 `.md` 파일이 대상이다. 파일명에는 영문·숫자와 `-`, `_`, `.`만 허용한다. 하위 디렉터리, 실행 파일, 심볼릭 링크는 자동으로 포함하지 않는다.
- Git의 NUL 구분 경로를 사용하고 이름 변경은 삭제·추가로 모두 확인한다. Java 파일을 문서로 옮겨도 생략하지 않는다. PR이 바꾼 판정기를 실행하지 않으며 `pull_request`, `contents: read`, 체크아웃 자격 증명 미보존을 유지한다.

`docs`는 **Java 미실행**이지 통과가 아니다. [실행 대조](actions.md)와 [주간 점검](health.md)은 경로 판정을 검증 건수로 세지 않으며 여전히 8건을 요구한다. 문서 PR에는 Java 산출물이 없다. 두 계열과 `egov.3`의 HOLD 판정은 변하지 않는다.

## 로컬 확인

저장소 루트에서 실행한다. 아래 마지막 명령은 과거 병합의 154개 변경 경로를 **현재 정책으로 재분류**한다. 세 명령의 정상 종료 코드는 0이다.

```sh
mise exec actionlint@1.7.12 -- actionlint .github/workflows/verification.yml
mise exec python@3.12.16 -- python -B -m unittest tests.test_ci_selection tests.test_actions_summary tests.test_weekly_health
GITHUB_EVENT_NAME=pull_request GITHUB_SHA=c784dcea9b3300bc26c9f1e00081c484b74d1f85 \
  BASE_SHA=84d6d4d3db69b72edfa5c49615292133de2031a1 HEAD_SHA=44c69248246b9df9b2843afbab9031d5197c3da5 \
  CHANGED_FILES=154 mise exec python@3.12.16 -- python -B -m tools.ci_selection
```

로컬에서 actionlint와 35개 시험을 통과했고 과거 병합은 `full`이었다. 300개 문서 뒤에 빌드 파일 하나가 있는 경우도 전체 검증 대상으로 판정했다. GitHub 호스팅 실행이나 비용 절감 실측이 아니다. [러너 배정 차단](actions-usage.md)은 별도다.
