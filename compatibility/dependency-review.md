# 같은 계열의 의존성 변경 전후 비교

`tools.dependency_review`는 **공통 시험에서 실제로 선택한 JAR이 달라졌는지**와 **같은 시험이 전후에 어떤 결과를 냈는지**를 나눠 보여 준다. 두 계열의 차이나 관리 BOM만 비교하려면 [SBOM 비교](../sbom/comparison.md)를 사용한다.

## 실행

변경 전과 후에 각각 [통합 검증](../verification/README.md#전체-조합-검사) `python3 -m tools.run_matrix --integrations`를 실행하고 두 결과 디렉터리를 따로 보관한다. `BEFORE`와 `AFTER`에는 출력된 실행 루트를 지정한다. 검증 자료를 한 루트로 모은 [Actions 실행](../verification/actions.md)도 사용할 수 있다. 순서는 수정 시각이 아니라 인수로 정한다.

```sh
for line in 4.3.2 5.1.0-Beta-2; do
  python3 -m tools.dependency_review --line "$line" \
    --before "$BEFORE" --after "$AFTER" --output "build/phase8/33/$line.md"
done
```

- 각 실행의 [공통 시험 7개 조합](../verification/parity.md)은 모두 로컬 경로 목록과 해당 JAR을 갖추거나 모두 `parity.json`을 갖춰야 한다. **실행 사이**에는 형식이 달라도 된다. 각 실행 안에서 Maven과 Gradle의 좌표·SHA-256을 대조한다.
- 지정한 계열의 기준 Maven 목록을 `sbom/verification-resolved-<계열>.cdx.json`과 대조한다. [현재 잠금과 빌드 영수증](../artifacts/integrity.md)으로 `sbom/receipt-<계열>.json`까지 확인한다. 두 도구가 함께 바뀌어도 이전 SBOM을 재사용할 수 없다. 원장 밖 JAR은 배포본과 대조했다는 뜻이 아니다. **관리 좌표나 해시가 바뀌어 현재 잠금으로 검증할 수 없는 실행은 비교하지 않는다.**
- `summary.md` 대신 지정 계열의 공통·Tomcat·H2/HSQLDB·공식 예제 일부에 대한 JUnit XML을 [현행 시험 목록](../verification/summary.md)과 대조한다. 실행환경과 시험 JVM 주 버전이 맞아야 한다. JVM 버전 문자열이 서로 다른 경우도 표에 표시한다. 연동 시험의 별도 의존성 전체, 소스 본문·OS·설정의 동일성이나 자료의 생성 시점은 확인하지 않는다.

종료 코드 `0`은 보고서 생성과 시험 통과를 뜻한다. 버전 교체는 이전 좌표 제거와 새 좌표 추가로 표시하며 그 자체로 실패는 아니다. `1`이면 한쪽이라도 실패·오류·건너뜀이 있거나 같은 좌표의 해시가 달라 보고서를 남긴다. 해시가 다르면 두 입력을 보존하고 [출처](../artifacts/checksums.md)를 먼저 확인한다. `2`는 입력 누락·혼용, 검증 불일치 또는 입출력 오류로 새 보고서를 쓰지 못한 경우다. 기존 파일을 이번 결과로 사용하지 않는다.

## 2026-12-29 대조 결과

로컬 `run-15tdn0yi`와 [Actions 실행 52443739509](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739509)를 각각 기준으로 로컬 `run-yp_e9vyw`와 비교했다. 두 쌍 모두 각 실행의 Maven·Gradle 대조와 빌드 영수증 검사를 통과했다.

| 계열 | 공통 좌표 | 제거 / 추가 / 동일 좌표 해시 차이 | 배포 JAR 일치 / 범위 밖 | 시험 조합 통과 전 → 후 |
| --- | ---: | --- | --- | --- |
| 4.3.2 | 23 | 0 / 0 / 0 | 17 / 6 | 7/7 → 7/7 |
| 5.1.0-Beta-2 | 25 | 0 / 0 / 0 | 19 / 6 | 6/6 → 6/6 |

**두 비교 모두 의존성 변경이 없었다.** 같은 구성의 재실행 결과이며 새 버전으로 교체한 뒤의 호환성 근거가 아니다. 실제 변경이 있더라도 시험 결과만으로 원인, 운영 호환성, 보안 조치 효과나 배포 여부를 판정하지 않는다.
