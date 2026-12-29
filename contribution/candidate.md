# 내부 릴리스 후보 검토

**2026-12-29 KST · 두 계열 모두 보류.** 공개 배포본을 사용한 시험은 통과했지만 센터 수정본의 빌드 근거, 수정·재배포 권리 확인과 이식 패치 승인이 없다. `egov.3`은 검토 차수다. 새 버전이나 배포 파일을 만들지 않는다.

## 한 실행으로 검토서 만들기

저장소 루트에서 Python 3.12로 실행한다. `ROOT`는 [연동 시험까지 실행](../verification/README.md#전체-조합-검사)한 결과 디렉터리 한 곳으로 바꾼다. 아래 경로는 이번 로컬 관측 예시이며 저장소에 포함되지 않는다.

```sh
ROOT=build/verification/run-yp_e9vyw
python3 -m tools.candidate --input "$ROOT" --output build/phase7/candidate.md
python3 -m tools.candidate --input "$ROOT" --output build/phase7/candidate.md --strict
```

- 기본 종료 코드 `0`은 **검토서 작성 성공**이다. `--strict`는 같은 검토서를 남기되 양쪽 검토가 모두 완료되지 않으면 `1`이다. 현재는 자동 검사가 전부 통과해도 `1`이 정상이다. 완료되더라도 배포 허가는 아니다.
- 잘못된 입출력, 원장 손상, 검토 근거 누락이나 잠금 기준 변경은 `2`다. 기존 출력은 이번 결과가 아니다. 출력은 입력 밖의 저장소 `build/` 아래 `.md`만 지정한다. 원장·검토 상태를 고치거나 패치·배포 디렉터리를 만들지 않는다.
- [잠금 원장 7개](../artifacts/evidence-lock.json)를 다시 대조한다. 해시로 고정한 배포 근거와 [공개 권고](../advisories/egov.3.csv)·[담당자 결정](../reviews/decisions.csv)은 별개다. 실행환경 재빌드·교차 OS와 승인 미확인 사항은 아래 날짜의 별도 관측이다. 잠금 기준이나 근거가 바뀌면 사람이 이 판단을 다시 검토해야 한다.

## 무엇을 비교했는가

| 범위 | 4.3.2 · Java 8 · javax | 5.1.0-Beta-2 · Java 17 · jakarta |
| --- | ---: | ---: |
| 관리 모듈 중 바이너리·소스 JAR 원장 쌍 (BOM 제외) | 84/84 | 99/99 |
| 검토 완료 / 핵심 공개 권고 | 0/31 | 0/38 |
| 공통·연동 시험 조합 통과 | 7/7 | 6/6 |
| JUnit `testcase` (조합별 반복 포함) | 119 | 92 |
| 검증 Maven SBOM 중 배포 원장 일치 / 대조 범위 밖 | 17 / 6 | 19 / 6 |
| Maven·Gradle 간 일치한 JDK 쌍 · 쌍마다 대조한 JAR | 3/3 · 23개 | 2/2 · 25개 |
| 실행환경 Git 원본 재빌드 JAR 전체 SHA-256 일치 | 0/27 (MVC 미생성) | 0/31 |

[통합 검증](../verification/summary.md)은 기존 `summary.md`를 읽지 않고 XML과 소스 시험 목록, 기준 Maven SBOM·영수증을 다시 대조한다. 공통 7조합 × 27건, 계열마다 Tomcat 3건·H2/HSQLDB 6건·예제 일부 2건으로 합계 **13조합 211건**이다. 탐색 JDK의 성공은 공식 지원 근거가 아니다. [교차 OS](../verification/platform.md)는 별도 2/4다. Linux 두 조합만 관측했고 Windows는 미실행이다.

[시험 JAR 대조](../verification/parity.md)는 공통 시험 7개 디렉터리의 `test-classpath.txt`와 로컬 JAR 또는 조합별 `parity.json` 한 종류만 사용한다. 두 자동 검사가 통과하면 기준 Maven의 **전체** 목록을 같은 계열 검증 SBOM과 좌표·분류자·버전·SHA-256으로 다시 맞춘다. 두 도구에서 똑같이 바뀐 의존성과 이전 SBOM이 섞여도 보류한다. 일부 조합 누락·혼용·불일치는 원본을 보존하고 해당 실행부터 다시 점검한다. 영수증만으로 실행 시점·배포 권한은 확인할 수 없다.

## 보류를 해소하려면

1. **권고 담당자** — [검토 절차](../reviews/README.md)에 따라 Framework·Security·Integration의 `(CVE, 계열)`별로 원문, BOM, 사용 조건을 대조한다. 상태 행이 없으면 `pending`이다. `reviewing`, `needs-confirmation`, `deferred`는 미완료다. `reviewed`는 해당 근거 검토만 뜻하며 패치 승인이 아니다. [Boot](../reviews/boot.md)는 별도 검토한다.
2. **빌드 담당자** — [4.3.2 원본](../verification/runtime/line43.md)은 `FieldChecks` 누락으로 MVC 컴파일에 실패했다(30/31). [센터 validation 0.9](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar)를 Maven 의존성으로 사용한 대조군 30/30을 합산하지 않는다. [조립 입력](../artifacts/fieldchecks.md)을 확인해 대체 없이 다시 빌드한다. [5.1.0-Beta-2 원본](../verification/runtime/line51.md)은 시험 생략 패키징 34/34와 별도 MVC 4건 통과다. 클래스가 31/31 일치해도 [JAR 전체](../artifacts/jar-comparison.md)는 다르다. Maven 버전 `5.1.0`만으로 태그를 정하지 말고 커밋·도구·ZIP 설정을 연결한다.
3. **소스·권리 검토자** — 위 실행환경 빌드와 [센터 포크별 원본](../upstream/origins.md)을 구분한다. [공개 논의 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503)만으로 원본이나 허가를 추정하지 않는다. 실제 대상별 기준 커밋, 수정 순서, 생성 입력, 결과 해시를 잇고 [수정·재배포 조건](../upstream/rights.md), 변경 표시·고지·제3자 조건의 검토 근거를 확보한다. 불명확하면 반입을 보류한다.
4. **패치 검토자·결정권자** — [기여 기준](../CONTRIBUTING.md#향후-패치와-배포-준비-조건)에 맞춘 원본·수정 커밋과 이식 차이, 변경 전후 회귀 기록, 실제 후보 파일 해시와 SBOM을 독립 검토한다. 현재 검증용 SBOM이나 README 문서 패치는 대체물이 아니다. 대상·범위·해시별 명시적 결정이 없으면 중단한다. [문서 제출 승인](approval.md)과 후보 채택·배포 결정은 별개다.
