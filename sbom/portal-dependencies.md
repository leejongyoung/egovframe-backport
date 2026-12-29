# 통합 포털 WAR 의존성 명세

[포털 통합 실행](../verification/transition/portal/README.md) 하나에서 Boot 3.5.16 기준(`baseline`)과 4.1.4 이행(`migrated`)을 따로 대조한다. 같은 시험 스타터 좌표도 두 판의 바이트가 다를 수 있어 저장소를 합치지 않는다. **비공개 로컬 관측이며 egov.3과 두 계열 모두 HOLD**다.

저장소 루트에서 `RUN`에 보관한 포털 `run-*` 디렉터리를 지정한다. 두 단계의 `portal/target/{classpath.txt,portal-1.war}`와 실행 디렉터리 옆의 `{baseline,migrated}/repository`가 필요하다. 빌드 때와 같은 위치에서 실행한다. Maven이나 네트워크는 사용하지 않는다.

```sh
mise exec python@3.12.16 -- python -B -m verification.transition.portal.dependencies \
  --run "${RUN:?포털 실행 디렉터리 필요}" --output build/phase13/37/inventory
```

새 출력 디렉터리 아래 각 단계의 `dependencies.json`을 읽는다. 정상은 종료 `0`, 입력 불일치·기존 출력 경로 등은 `1`, 인자 오류는 `2`다. 다시 계산할 때는 다른 새 경로를 사용한다.

- `sha256`은 WAR 전체, `classpath_sha256`은 Maven이 `includeScope=test`로 기록한 경로 목록 원본의 SHA-256이다. 절대 경로 자체는 명세에 싣지 않는다.
- `packaged`는 WAR의 `WEB-INF/lib/` 바로 아래 JAR이다. `path`는 WAR 내부 경로, `sha256`은 압축을 푼 JAR 바이트의 해시다. 시험 경로에서 같은 해시를 가진 JAR의 Maven 저장소 경로로 `purl`을 구한다. 예를 들어 `org/example/lib/1/lib-1-linux-x86_64.jar`는 `pkg:maven/org.example/lib@1?classifier=linux-x86_64`다. WAR에서 파일명이 바뀌어도 이름으로 좌표를 추정하지 않는다.
- `classpath_only`는 시험 경로에는 있지만 WAR에 없는 JAR의 PURL과 해시다. 두 목록의 합이 해석된 시험 경로 전체다. 시험 도구와 컨테이너 제공 의존성이 섞일 수 있으므로 전부 `test` 또는 `provided`로 단정하지 않는다. 포장 명세에는 `packaged`만 사용한다.

해당 단계 저장소 밖의 JAR, 좌표 중복, 한 모듈·classifier의 복수 버전, 같은 바이트의 복수 좌표, WAR 내부 중복·미식별 JAR이나 일반 포털과 다른 JAR 배치는 거부한다. 이 대조는 시험 성공이나 운영 환경의 설치 목록, 서명·배포 승인을 증명하지 않는다.
