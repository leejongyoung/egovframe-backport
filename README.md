# egovframe-backport

전자정부 표준프레임워크의 **공식 보안 조치 이력**과 **다음 차수에 검토할 공개 권고**를 실행환경별로 대조하는 비공개 기여 저장소입니다.

> `egov.3`는 이 저장소의 검토 차수입니다. 센터가 발표한 버전이나 배포 일정이 아닙니다. 여기에는 Spring 패치 원본이나 배포 바이너리가 없습니다.

[공식 이력](history/README.md) · [검토 목록](advisories/README.md) · [호환성 기준](compatibility/README.md) · [기여 절차](CONTRIBUTING.md)

## 무엇을 확인할 수 있나요?

| 질문 | 자료 | 읽는 기준 |
|---|---|---|
| 센터가 이미 조치했다고 공지한 항목인가? | [공식 조치 이력](history/official.csv) | 실행환경과 CVE를 함께 조회합니다. Jackson 버전 변경은 백포팅과 구분합니다. |
| 이번 차수에 어떤 권고를 검토할까? | [신규 공개 권고](advisories/egov.3.csv) | 2026-11-17 공지 이후 11-19·12-17에 공개된 Spring 권고 148건입니다. 범위 밖인 항목도 제외 근거와 함께 보존합니다. |
| 이전 권고가 다른 계열에서만 조치됐나? | [이전 권고 재검토](advisories/prior.csv) | 별도로 선별한 28건입니다. 공식 목록에 없다는 이유만으로 미조치로 판정하지 않습니다. |
| 어떤 버전과 모듈을 비교했나? | [실행환경 기준](compatibility/runtime.csv) · [BOM 모듈](compatibility/bom.csv) | 릴리스 태그의 관리 버전과 실제 애플리케이션에 포함된 라이브러리는 다를 수 있습니다. |

## 로컬에서 확인하기

저장소 루트에서 Python 3.12 이상으로 실행합니다. 별도 패키지 설치, Maven 인증, 네트워크 연결은 필요하지 않습니다.

```sh
python3 tools/catalog.py check
python3 tools/catalog.py summary
python3 tools/catalog.py list --line 4.3.2 --scope core --severity HIGH
```

`list`는 탭으로 구분된 표를 출력합니다. `--severity`에는 `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`를 지정합니다. `--line`을 생략하면 같은 CVE를 한 행으로 보여 주며, `4.3.2` 또는 `5.1.0-Beta-2`를 지정하면 그 계열에서 검토할 항목만 남깁니다.

| `--scope` | 범위 |
|---|---|
| `core` (기본) | 기존 Spring Framework·Security·Integration BOM에 해당하는 후보 |
| `current` | 새 권고 전체. 계열을 지정하면 버전 범위 밖이거나 기준 버전을 모르는 항목은 제외 |
| `prior` | 이전 권고 중 지정한 계열에서 공식 반영 여부를 추가 확인할 항목 |

예를 들어 `CVE-2026-59270`은 5.1.0 Beta 2의 공식 조치 이력에 있지만 4.3.2에서는 재검토 대상으로 남습니다. 따라서 한 계열의 조치 기록을 근거로 두 계열에서 동시에 제외하지 않습니다.

## 변경 검증

`check`는 CSV 구조, 중복, 공개일과 조치 차수, 공식 이력과 검토 판정의 일치 여부, 핵심 후보의 BOM 버전·모듈을 대조합니다. 외부 URL의 응답이나 실제 배포물의 취약 여부, 패치 효과는 검증하지 않습니다. 새 공지 묶음을 추가할 때는 원문에서 확인한 공개일별 건수를 [검증 기준](tools/catalog.py)의 `BULLETINS`에 함께 반영합니다.

```sh
python3 -m unittest discover -s tests
```

[GitHub Actions](.github/workflows/catalog.yml)는 PR과 `main` 푸시에서 같은 검사와 집계를 수행합니다. 게시·배포 권한은 사용하지 않습니다.

## 근거와 기여 범위

- [표준프레임워크센터 배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [Spring 보안 권고](https://spring.io/security/)가 판단의 출발점입니다.
- 센터 빌드의 소스 위치와 반영 내역은 [실행환경 이슈 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503), Spring Boot 대응 범위는 [이슈 #505](https://github.com/eGovFramework/egovframe-runtime/issues/505)에서 논의합니다. 이슈 자체는 공식 조치 근거가 아닙니다.
- 새 변경 제안은 [기여 절차](CONTRIBUTING.md)를 따릅니다. 비공개 제보나 실제 운영 환경 정보는 이 저장소의 이슈·PR·CSV에 기록하지 않습니다.
