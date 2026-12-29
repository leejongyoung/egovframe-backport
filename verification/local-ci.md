# 로컬 CI · Catalog 대체 실행

비공개 호스팅 실행이 결제·한도 문제로 막혀 있을 때 **현재 작업 트리**를 검사한다. GitHub 작업을 예약하거나 결과를 업로드하지 않는다. 로컬 통과는 호스팅 복구나 다른 OS에서의 통과, 제출·배포 승인이 아니다. 두 계열 모두 **HOLD**다.

Git과 Python 3.12 표준 라이브러리가 필요하다. 신뢰하는 변경만 있는 저장소 루트에서 아래 두 명령 중 하나를 실행한다. `mise` 없이도 같은 Python 3.12로 `python -m tools.local_ci`를 실행할 수 있다.

```sh
mise exec python@3.12.16 -- python -m tools.local_ci
mise exec python@3.12.16 -- python -m tools.local_ci --integrations
```

- 기본값은 [Catalog](../.github/workflows/catalog.yml)의 Python 명령을 순서대로 실행한다. 목록·출처·검토 자료와 미제출 초안 ZIP을 대조하고, `tests` 및 별도 런타임·Maven 시험을 실행한 뒤 관리 SBOM 두 개와 차이표·현황판을 만든다. 교차 OS 단계는 [기존 보관 근거](platform.md)와 현재 시험 입력의 대조이지 Windows 재실행이 아니다.
- `--integrations`는 위 검사가 통과해야 [Java 조합 및 통합 시험](README.md)의 `python -m tools.run_matrix --integrations`까지 실행한다. Maven 3.9.16, Gradle 9.9.4와 JDK 8·17·21·25가 필요하다. `mise` 설치 경로 밖의 JDK는 `JAVA_8_HOME` 등으로 지정한다. 실행별 새 캐시를 쓰므로 공개 저장소·예제 파일 접근과 루프백 통신이 필요하다. 인증 정보 없는 전용 환경에서 실행한다. Java·Maven·Gradle 옵션 환경 변수가 설정돼 있으면 덮어쓰지 않고 중단한다.

## 판정과 보관

처음 출력한 `build/phase12/02/run-…/`만 확인한다. `work/`에는 Git 추적 파일의 현재 내용과 무시하지 않은 미추적 파일도 들어간다. 이전 `build/`나 Git 이력은 복사하지 않는다. 작업 중인 파일도 검사하므로 복사하는 동안 편집하지 않는다. [명령 목록](../tools/local_ci.py)은 고정되어 있고 YAML을 명령으로 해석하지 않는다. 워크플로가 바뀌면 로컬 실행을 중단한다. 명령·필수 산출물을 대조한 뒤 LF 기준 SHA-256을 함께 갱신한다.

- `summary.json`: 실행 환경·시작 시각·입력 지문·단계별 명령, 종료 코드, 시간(ms), Python 시험 수, 산출물 경로(`work/` 기준). 첫 실패에서 중단하며 뒤 단계는 `not_run`이다. 실행 준비에 실패하면 단계가 없을 수 있다. 상세 오류는 터미널에서 확인한다.
- `work/catalog.md`, `work/build/reports/index.html`, `work/build/sbom/`: 요약, 오프라인 현황판, 관리 명세와 차이표. Java 추가 시 `work/build/verification/run-…/summary.md`도 확인한다. Java 보고서가 있어도 마지막 클래스 경로 대조 실패는 전체 실패다.
- **종료 0과 전체 `passed`만 통과**다. 검사·입력 오류는 1, 인자·Python 버전 오류는 2다. 중단되거나 요약이 없으면 통과로 보지 않는다. 사본·ZIP·로컬 경로·캐시를 포함한 실행 폴더를 커밋하거나 공유하지 않는다.
