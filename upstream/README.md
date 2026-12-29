# 센터 빌드의 소스 JAR 확인

이 표는 소스 JAR의 **파일명**을 조사한 기준 기록입니다. 이후 [고지 본문 대조](notices.md)는 바이너리까지 포함하고 제3자 접두사가 붙은 고지 파일도 읽으므로 집계가 다릅니다. 파일은 [검증 캐시](cache.md)에만 보관하고, [소스·바이너리 대응](pairing.md)은 별도 근거로 확인합니다.

2026-12-29에 [관리 좌표](../artifacts/coordinates.csv)별로 [공식 Maven 저장소](https://maven.egovframe.go.kr/maven/)의 `artifact-version-sources.jar`를 조회했습니다. [결과](sources.csv)의 한 행은 태그 수와 무관하게 `group,artifact,version` 한 조합입니다.

| 차수 | 소스 JAR 확인 | 그중 라이선스·고지 파일명 확인 | 404·410 | 확인 불가 | BOM 제외 |
|---|---:|---:|---:|---:|---:|
| egov.1 | 145 | 19 | 0 | 0 | 5 |
| egov.2 | 177 | 21 | 0 | 0 | 7 |
| 합계 | 322 | 40 | 0 | 0 | 12 |

- `found`: ZIP 디렉터리와 로컬 헤더를 확인하고 크기가 0보다 큰 `.java`, `.kt`, `.groovy`, `.scala`, `.aj` 항목 중 하나 이상을 찾았습니다. `sha256`은 받은 JAR 전체 바이트에 대해 직접 계산한 값으로, 센터 서명이나 공식 체크섬이 아닙니다. 압축 내용의 무결성이나 바이너리와의 대응까지 검증하지 않습니다.
- `missing`은 공식 URL에서 HTTP 404 또는 410을 받은 경우에만 씁니다. 그 외 조회 실패나 유효한 소스 JAR로 확인하지 못한 경우는 `unknown`, POM 전용 `-bom`은 `not-applicable`입니다. 확인하지 못한 해시와 근거는 비웁니다.
- `license_evidence`는 파일명이 `LICENSE`, `LICENCE`, `NOTICE`이거나 이 이름 뒤에 `.`, `_`, `-`로 구분한 접미사가 붙은 ZIP 내부 경로입니다. 대소문자를 구분하지 않고 찾아 `;`로 구분했습니다. 내용은 읽거나 추출하지 않았습니다. 빈칸은 라이선스나 고지 의무가 없다는 뜻이 아닙니다.

322개 모듈의 [수정 소스 출처 단서](origins.md)와 [재배포 전 귀속 고지 점검표](attribution.md)는 POM과 소스·바이너리를 함께 봅니다. 위 파일명 통계 대신 해당 GAV의 근거와 미확인 항목을 확인하세요.

## 제품별 공개 원본

[Spring Framework](framework.md) · [Spring Security](security.md) · [Spring Integration](integration.md) · [Micrometer](micrometer.md)

각 제품의 공개 태그는 비교 기준입니다. 같은 버전 접두사나 매니페스트의 리비전만으로 센터 수정본의 커밋을 확정하지 마세요. [모듈별 이용 조건 검토](rights.md)에서 미확인 항목을 찾고, [빌드 환경 명세](../artifacts/build-environment.md)와 [공급자에게 확인할 질문](../contribution/supplier.md)을 대조합니다.

## 로컬 캐시 대조

저장소 루트에서 Python 3.12 이상으로 실행합니다. Maven을 호출하거나 파일을 내려받지 않습니다.

```sh
mkdir -p build
python3 -m tools.sources --repository "$HOME/.m2/repository" > build/local-sources.csv
diff -u upstream/sources.csv build/local-sources.csv
```

로컬 결과의 `url`은 비교할 공식 주소이지 캐시의 실제 다운로드 출처가 아닙니다. 캐시에 없는 항목도 `unknown`입니다. 해시가 다르면 공식 기록을 덮어쓰지 말고 저장소·미러와 버전을 먼저 대조하세요. 갱신할 때는 공식 URL의 응답을 직접 확인하고 같은 좌표에 상태, 원본 JAR의 SHA-256, 내부 근거 경로를 남기며 이 문서의 확인일과 집계도 갱신합니다. JAR이나 추출한 소스는 커밋하지 않습니다.

[동일 좌표의 POM](../artifacts/poms.csv)에 적힌 라이선스·SCM 선언은 별도 근거입니다. 소스 공개, 파일명, POM 선언만으로 정확한 패치 커밋이나 재배포 권한을 확정할 수 없습니다. 재배포 전에는 해당 버전의 라이선스 원문, 저작권·제3자 고지와 변경 표시 의무를 별도로 확인하세요.
