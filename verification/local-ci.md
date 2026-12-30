# 로컬 CI · Catalog 대체 실행

비공개 호스팅 실행이 결제·한도 문제로 막혀 있을 때 **현재 작업 트리**를 검사한다. GitHub 작업을 예약하거나 결과를 업로드하지 않는다. 로컬 통과는 호스팅 복구나 다른 OS에서의 통과, 제출·배포 승인이 아니다. 두 계열 모두 **HOLD**다.

Git과 Python 3.12 표준 라이브러리가 필요하다. 신뢰하는 변경만 있는 저장소 루트에서 목적에 맞는 명령을 실행한다. `mise` 없이도 같은 Python 3.12로 `python`부터 실행할 수 있다. 아래는 macOS·Linux 예시다. `-B`는 쓰기만 막으므로 **실행기 자체도 기존 캐시에서 읽지 않도록** `-X pycache_prefix=/dev/null`을 함께 쓴다.

```sh
mise exec python@3.12.16 -- python -B -E -S -X pycache_prefix=/dev/null -m tools.local_ci --check-parity
mise exec python@3.12.16 -- python -B -E -S -X pycache_prefix=/dev/null -m tools.local_ci
mise exec python@3.12.16 -- python -B -E -S -X pycache_prefix=/dev/null -m tools.local_ci --integrations
```

- 기본값은 [Catalog](../.github/workflows/catalog.yml)의 Python 명령을 순서대로 실행한다. 목록·출처·검토 자료와 미제출 초안 ZIP을 대조하고, `tests` 및 별도 런타임·Maven 시험을 실행한 뒤 관리 SBOM 두 개와 차이표·현황판을 만든다. 교차 OS 단계는 [기존 보관 근거](platform.md)와 현재 시험 입력의 대조이지 Windows 재실행이 아니다.
- `--integrations`는 위 검사가 통과해야 [Java 조합 및 통합 시험](README.md)의 `python -m tools.run_matrix --integrations`까지 실행한다. Maven 3.9.16, Gradle 9.9.4와 JDK 8·17·21·25가 필요하다. `mise` 설치 경로 밖의 JDK는 `JAVA_8_HOME` 등으로 지정한다. 실행별 새 캐시를 쓰므로 공개 저장소·예제 파일 접근과 루프백 통신이 필요하다. 인증 정보 없는 전용 환경에서 실행한다. Java·Maven·Gradle 옵션 환경 변수가 설정돼 있으면 덮어쓰지 않고 중단한다.

## 동등성 범위

`--check-parity`는 복사·시험 없이 [로컬 목록](../tools/local_ci.py)과 Catalog를 대조한다. 기본 실행과 통합 실행도 사본에서 먼저 같은 검사를 한다. 현재 형식의 `run` 단일 행·블록과 줄 이음을 읽어 Python 명령 20개의 순서·인자·요약 리디렉션, 명령별 필수 출력과 `catalog-review` 업로드 경로 7개를 대조한다. `managed-*.cdx.json`은 두 계열 파일 모두 필요하다. 미제출 ZIP은 검증에만 쓰고, `$GITHUB_STEP_SUMMARY`에 추가하는 내용은 로컬 `catalog.md`에 쓴다. 둘 다 업로드 목록에서 제외한다.

워크플로를 실행 입력으로 쓰지 않는다. 명령과 출력이 일치해도 LF 기준 SHA-256이 다르면 중단한다. 변경 시 실행 환경·권한·보관 정책과 형식까지 검토한 뒤 목록과 지문을 갱신한다. 대조 통과는 실행 결과나 파일 내용이 같다는 뜻이 아니다.

Actions의 이벤트·동시 실행 취소, 커밋 체크아웃과 토큰 권한, Ubuntu 24.04 러너·5분 제한, 작업 요약 게시와 아티팩트 업로드·14일 보관은 재현하지 않는다. 로컬은 현재 OS의 Python 3.12에 `-E -S -B -X utf8`을 적용하고 단계별 실행과 그 하위 Python에서 기존 바이트코드 캐시를 사용하지 않는다. `--integrations`의 Java 검사는 Catalog 밖의 추가 검사다.

## 판정과 보관

실행 시 처음 출력한 `build/phase15/49/run-…/`만 확인한다. 대조 전용 모드는 지문·명령 수·업로드 경로를 표준 출력에만 표시하며, 실행 시에는 `summary.json`의 `catalog_parity`에서 확인한다.

- `work/`에는 Git 추적 파일의 현재 내용과 Git이 무시하지 않은 일반 미추적 파일이 들어간다. `.gitignore` 등으로 무시한 미추적 파일, 루트 `build/`, Git 이력 및 모든 `__pycache__/`는 복사하지 않는다. 원본 캐시를 삭제하지 않는다.
- 입력 목록에서 독립 `.pyc`·`.pyo`나 이름이 `.`으로 시작하는 미추적 파일·폴더 안의 파일을 발견하면 복사 전에 중단한다. 추적 중인 `.github/` 등의 파일은 지문에 포함한다. 의도한 소스인지 확인하고 불필요한 자료는 작업 트리 밖에 보관한다.
- 검사 도중 편집하지 않는다. 모든 단계가 끝나면 아래와 같은 입력·단계 기록·최종 산출물 대조를 거친 뒤에만 전체 `passed`를 기록한다. 보관 사본에는 원본의 무시 규칙을 다시 적용하지 않는다. 루트 `build/`와 `catalog.md`, 통합 실행의 정해진 Maven·Gradle 출력 폴더 밖에 캐시나 다른 파일을 더해도 대조가 실패한다.

- `summary.json`: 실행 환경·시작 시각·입력 지문·단계별 명령, 종료 코드, 시간(ms), Python 시험 수, 산출물 경로(`work/` 기준). 첫 실패에서 중단하며 뒤 단계는 `not_run`이다. 실행 준비에 실패하면 단계가 없을 수 있다. 상세 오류는 터미널에서 확인한다.
- `work/catalog.md`, `work/build/reports/index.html`, `work/build/sbom/`: 요약, 오프라인 현황판, 관리 명세와 차이표. Java 추가 시 `work/build/verification/run-…/summary.md`도 확인한다. Java 보고서가 있어도 마지막 클래스 경로 대조 실패는 전체 실패다.
- **종료 0과 전체 `passed`만 통과**다. 검사·입력 오류는 1, 인자·Python 버전 오류는 2다. 중단되거나 요약이 없으면 통과로 보지 않는다. 사본·ZIP·로컬 경로·캐시를 포함한 실행 폴더를 커밋하거나 공유하지 않는다.

## 보관 결과 재검증

아래 `run-…`을 확인할 실행의 실제 폴더명으로 바꾼다. 신뢰하는 로컬 실행만 원래 위치에서 대조한다. `--verify`는 시험·빌드를 다시 돌리거나 결과를 덮어쓰지 않는다.

```sh
mise exec python@3.12.16 -- python -B -E -S -X pycache_prefix=/dev/null -m tools.local_ci --verify build/phase15/49/run-…/summary.json
```

- **종료 0**은 현재 Catalog와 명령 순서·단계 수, 전체 및 각 단계의 통과 상태·종료 코드, 양수인 Python 시험 수, 필수 산출물 경로가 맞고, 현재 작업 트리와 보관된 `work/`의 입력 지문이 요약과 같다는 뜻이다. 입력이 바뀌었다면 이전 결과를 수정하지 말고 새로 실행한다.
- 파일이 있다는 것만으로는 통과하지 않는다. 현재 입력에서 모듈 명세, 검토 CSV 세 개, 미제출 ZIP, 관리 SBOM 두 개와 차이표, 현황판과 `catalog.md`를 다시 계산해 바이트를 대조한다. 누락·중복·링크·내용 변경 또는 잘못된 요약은 **종료 1**이다.
- 통합 실행이면 Java 단계까지 21단계를 요구한다. 보관한 JUnit XML·SBOM·영수증으로 보고서를 다시 대조하고 클래스 경로의 JAR도 다시 확인한다. 경로와 캐시를 유지해야 한다. 기본 20단계 통과는 Java 결과가 아니다.
- 재검증은 기록의 일관성 검사다. 서명된 실행 증명이나 호스팅 복구·승인은 아니며 **두 계열과 `egov.3` 모두 HOLD**다.

## 2026-12-30 미착수 그룹 재실행

네 명령을 모두 다시 돌렸다. `--check-parity`와 기본 실행은 종료 0(`build/phase15/49/run-7e5yujck`), 통합 실행도 종료 0이다(`build/phase15/49/run-cy7uv0cq`, Java 조합까지 21단계). Beta-2 17 JDK의 통합 단계는 통과했다. 판정(HOLD)은 그대로다.
