# 시험 산출물과 Maven 시험 클래스 경로

**2026-12-29 · 비공개 · HOLD.** [Beta-2](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)에서 파생한 [Logging 시험 모듈](../verification/transition/starters/logging/)의 Boot 4.1.4 사본을 대조했다. 대상은 **`org.egovframe.backport:trial-logging:1` JAR 1개와 같은 실행에서 해석한 시험 의존 JAR 74개**다. 두 형식과 영수증 모두 재생성 결과가 일치했다. 원본 태그의 배포 JAR이나 [공통 시험 SBOM](pair.md)을 대신하지 않는다.

| 파일 | SHA-256 |
| --- | --- |
| `trial-logging-1.jar` | `2dc0847885b4c0423217bc3eb282aa47ae195956b20c09cd8d04af2e821f297e` |
| `trial.cdx.json` | `9b1ef8eaca1dfc96d23ef97936509792c6096596b234eeda11e25dbc6fc0670c` |
| `trial.spdx.json` | `f538f4627295a82353ca5f3a71b65814a4f7774a10dc298e8c9e658de164f445` |
| `receipt.json` | `7c8fc25f057e80a8c964f1627fb460130c34d09f6b4053531fe95d5eeed5d635` |

## 네 스타터 통합 실행

[네 모듈을 한 번에 대조한 실행](../verification/transition/starters/README.md)에서도 패키징 단계 8건을 각각 다시 계산했다. 아래는 각 모듈의 Maven 시험 클래스 경로에 있던 의존 JAR 수다. 모듈 간 중복이 있으므로 합계는 고유 의존성 수가 아니다. 앞의 단독 Logging 실행과 통합 실행의 JAR·명세를 서로 바꾸어 쓰지 않는다.

| 단계 | Access | Security | Logging | Crypto |
| --- | ---: | ---: | ---: | ---: |
| Boot 3.5.16 기준 | 71 | 76 | 69 | 69 |
| Boot 4.1.4 이행 | 80 | 89 | 74 | 74 |

8건 모두 CycloneDX·SPDX·영수증이 재생성한 바이트와 같았고 [출처 관측서](../artifacts/attestation.md)도 일치했다. 서명 번들 없이 별도 검증을 요청하자 8건 모두 거부됐다. 무수정 컴파일 단계는 JAR을 만들지 않으므로 대상이 아니다.

## 로컬 재대조

저장소 루트에서 같은 모듈의 `package` 결과와 `dependency:build-classpath`가 쓴 시험 경로 목록, 해당 Maven 저장소를 지정한다. 신뢰하는 로컬 입력만 쓴다. 아래는 보관한 결과를 읽는 명령이다.

```sh
module=build/phase12/starters/run-yrm8hz9r/migrated/logging
created=2026-12-29T09:23:58Z
out=build/phase12/39/logging
trial() {
  mise exec python@3.12.16 -- python -m tools.trial_sbom \
    --artifact "$module/target/trial-logging-1.jar" --pom "$module/pom.xml" \
    --classpath "$module/target/classpath.txt" --repository build/phase12/starters/public/repository \
    --created "$created" "$1" "$out"
}
trial --verify
```

새로 만들 때는 `created=$(date -u +%FT%TZ)`와 `build/phase12/39/` 아래 **새** `out`을 정해 `trial --output && trial --verify`를 실행한다. 최초 UTC 시각을 보존한다. 정상 생성·일치는 종료 `0`, 파일·내용 오류는 `1`, 인자 오류는 `2`다. 기존 결과를 고치거나 캐시를 다시 받지 않는다.

- 일반 Maven `artifactId-version.jar` 또는 `.war`를 받는다. 모듈 POM의 리터럴 좌표(부모의 그룹·버전 상속 가능)로 파일명과 내장한 `META-INF/maven/그룹/모듈/pom.xml`의 해시를 확인한다. 로컬 부모는 `../pom.xml`을 지원한다. 위 실측은 JAR이다.
- CycloneDX 1.6의 `metadata.component`는 시험 산출물, `components`는 **실제 경로 목록**에 있는 JAR이다. POM의 관리 버전에서 추정해 보태지 않는다. Maven 저장소 상대 좌표·classifier별로 파일의 SHA-256을 구하며 같은 좌표 중복이나 한 모듈·classifier의 복수 버전은 거부한다. `scope: excluded`는 운영 필수 목록이 아니라는 뜻이다.
- SPDX 2.3은 산출물을 `DESCRIBES`, 시험 JAR을 `TEST_DEPENDENCY_OF`로 연결하고 양쪽에 같은 PURL과 SHA-256을 기록한다. 시험 경로에는 테스트 도구와 제공 범위 의존성도 있다. 직접·전이 관계, JAR·WAR 내장 목록이나 운영 설치 상태를 추정하지 않는다.
- 절대 경로 대신 모듈·로컬 부모 POM과 원본 경로 목록의 SHA-256을 CycloneDX에 남긴다. 경로 목록의 순서나 저장소 위치가 바뀌어도 원본 해시가 달라진다. 영수증은 두 명세의 크기·해시와 시험 산출물을 묶는다. `--verify`는 입력 파일부터 다시 계산해 출력 파일 집합과 바이트를 대조한다. 일치는 빌드 출처·서명·시험 통과·배포 승인의 증명이 아니다.

오프라인 시험: `mise exec python@3.12.16 -- python -m unittest discover -s tests -p test_trial_sbom.py`.
