# 포털 WAR에 포함된 라이브러리 대조

[포털 통합 실행](../verification/transition/portal/README.md)의 `baseline`과 `migrated`를 **따로** 기록한다. 시험용 Maven 좌표가 같아도 두 판의 WAR와 스타터 JAR은 바이트가 다를 수 있다. 두 계열과 `egov.3` 모두 **HOLD**다.

저장소 루트에서 `RUN`을 검증한 포털 실행 디렉터리로 지정한다. 각 판의 `portal/target/portal-1.war`, `portal/target/classpath.txt`와 실행 폴더 옆의 `{baseline,migrated}/repository`를 빌드 당시 위치에 둔다. 생성할 때는 `created`와 아직 없는 출력 경로를 정한다. 재대조할 때는 최초 시각과 경로로 `portal_sbom --verify`만 실행한다.

```sh
created=$(date -u +%FT%TZ)
out=build/phase15/50/$(basename "${RUN:?포털 실행 디렉터리 필요}")
portal_sbom() {
  mise exec python@3.12.16 -- python -B -m verification.transition.portal.sbom \
    --run "$RUN" --created "$created" "$1" "$out"
}
portal_sbom --output && portal_sbom --verify
```

각 단계 폴더에는 다음 세 파일만 둔다.

| 파일 | 대조 기준 |
| --- | --- |
| `portal.cdx.json` | CycloneDX 1.6의 `metadata.component`는 `portal-1.war` 애플리케이션이다. `components`에는 `WEB-INF/lib` 바로 아래의 JAR만 두고 `evidence.occurrences`에 실제 경로를 기록한다. WAR의 `dependsOn`은 이 실행 경로에 포함된 `required` JAR의 `bom-ref` 목록이다. |
| `portal.spdx.json` | SPDX 2.3 문서가 WAR를 `DESCRIBES`하고 WAR에서 각 JAR로 `CONTAINS`와 `DEPENDS_ON` 관계를 하나씩 둔다. `sourceInfo`에는 내장 경로를 남긴다. 문서 주석에 CycloneDX 해시도 기록한다. |
| `receipt.json` | 2판 영수증에는 단계·UTC 생성 시각·WAR 식별자와 SHA-256, 포함 JAR 수, 두 명세의 바이트 수와 SHA-256, 시험 경로 파일의 SHA-256, 아래 직접 스타터와 제외한 컨테이너 JAR을 기록한다. |

[의존성 대조](../verification/transition/portal/dependencies.py)는 WAR 전체와 **압축을 푼 내장 JAR 각각**의 SHA-256을 계산한다. 같은 판의 Maven 시험 경로에서 JAR 바이트가 일치해야 좌표와 classifier를 얻는다. [시험 클래스 경로 전체를 기록하는 명세](trial.md)와 달리, WAR에 없는 테스트 도구·컨테이너 제공분은 두 명세의 구성품이나 의존 관계에 넣지 않는다.

- **직접 시험 스타터** — WAR 내장 포털 POM에 직접 선언한 `trial-access`, `trial-security`, `trial-crypto`, `trial-logging` 네 JAR의 PURL·내장 경로·SHA-256을 `direct_starters`에 기록한다. CycloneDX 구성품의 `egov:directStarter=true`와 SPDX `DEPENDS_ON`의 `comment`가 같은 네 대상을 가리켜야 한다. 표시가 없는 JAR을 전이 의존성으로 단정하지 않는다.
- **컨테이너 제공분** — POM의 `spring-boot-starter-tomcat`은 `provided`다. 이 스타터와 `tomcat-embed-core`, `tomcat-embed-el`, `tomcat-embed-websocket`은 시험 경로에 있고 WAR에는 없어야 한다. Boot 4에서는 `spring-boot-starter-tomcat-runtime`, `spring-boot-tomcat`, `spring-boot-web-server`도 같은 조건이다. `excluded_container`에는 이 4개·7개의 PURL과 SHA-256을 남긴다. WAR에서 이름만 바꿔 포함하거나 시험 경로에서도 빼면 실패한다. 운영 서버 설치 목록은 아니다.

두 형식을 대조할 때는 각 SPDX ID를 Maven PURL로 바꿔 CycloneDX의 `bom-ref`와 연결한다. WAR·JAR의 이름, 버전, classifier를 포함한 PURL, SHA-256, 내장 경로와 관계별 출발점·종착점·직접 스타터 표시가 일치해야 한다. 식별자 중복, 대상이 없는 관계, 누락·중복된 의존 관계는 거부한다. 관계 개수와 전체 대상 집합이 그대로여도 스타터와 일반 JAR의 의존 관계를 서로 바꾸면 실패한다. 이 관계는 **시험 WAR에서 내장 JAR로 향하는 관계**이며 JAR 사이의 호출이나 Maven 의존 트리를 나타내지 않는다.

`--verify`는 영수증을 신뢰하지 않고 WAR와 각 실행 입력부터 다시 계산해 파일 집합과 바이트를 대조한다. 두 문서를 똑같이 잘못 고치거나 영수증의 해시까지 갱신해도 실제 WAR와 다르면 실패한다. 이전 형식은 보존하고 새 경로에 생성한다. 생성·일치는 종료 `0`, 입력·출력 오류나 불일치는 `1`, 명령 인자 오류는 `2`다. 일치는 시험 통과·출처 서명·배포 승인과 별개다.

오프라인 시험: `mise exec python@3.12.16 -- python -B -m unittest discover -s tests -p 'test_portal_sbom.py'`.

### 2026-12-30 미착수 그룹 재실행

새 실행 쌍(`RUN=build/phase13/portal/run-k54h0p73`)으로 SBOM을 새로 만들고(`build/phase15/50/portal-run-k54h0p73`) `--verify`로 재생성 대조했다. 두 단계 모두 종료 0이며 WAR 의존 관계는 기존과 같은 규모다. 일치는 시험 통과·출처 서명·배포 승인과 별개이며 HOLD를 바꾸지 않는다.
