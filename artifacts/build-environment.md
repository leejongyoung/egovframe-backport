# 계열별 재빌드 환경 명세

**현재 판정: 입력 부족 · 재빌드 미실행.** 실행환경을 빌드할 때는 `-egov.N` 배포물이 **입력**이고, 해당 포크를 다시 만들 때는 같은 파일이 **비교 대상**입니다. 두 작업의 소스·도구·결과를 따로 기록합니다. [공개 빌드 안내와 포크별 단서](reproducibility.md)는 출발점이지 공급자가 실제로 사용한 환경 명세가 아닙니다.

## 1. 실행환경 루트에서 고정할 값

[릴리스별 커밋과 루트 POM 해시](releases.csv)로 작업 트리를 선택합니다. 표는 네 원본 POM의 `modules`, `properties`, `build` 선언을 대조한 값입니다. 같은 열의 두 태그에 공통인 값만 묶었습니다.

| 항목 | [v4.3.1-Final](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/pom.xml#L876-L997) · [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L890-L1011) | [v5.1.0-Beta](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml#L903-L1024) · [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L1027-L1179) |
| --- | --- | --- |
| 루트 `artifactId` / 버전 | `org.egovframe.rte.root` / `4.3.1` 또는 `4.3.2` | `egovframe-rte-root` / 둘 다 `5.1.0` |
| 루트 직속 모듈 | [30개](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L11-L56) · Boot 3, Presentation 3, AI 없음 | [33개](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L11-L61) · Boot 4, Presentation 2, AI 3 |
| `java.version` / 컴파일 `release` | `1.8` / `8` (`java.release.version`) | `17` / `17` (`java.version`) |
| Compiler / Lombok 처리기 | 3.14.0 / 1.18.36 | 3.16.0 / 1.18.48 |
| Source / Javadoc | 3.3.1 / 3.11.2 | 3.4.0 / 3.12.0 |
| Surefire / JaCoCo | 3.5.2 / 0.8.12 | 3.6.0 / 0.8.15 |

- 네 루트 모두 `org.egovframe.rte` 그룹의 `pom` 프로젝트이며 기본 목표는 `install`입니다. 소스·보고서 인코딩은 UTF-8, Compiler의 `parameters`는 `true`입니다. `release`는 컴파일 대상입니다. Maven 실행 JVM이나 실제 `javac` 버전은 이 값으로 정할 수 없습니다.
- 표에서 생략한 Batch 1, Foundation 12, Integration 2, Persistence 7, Parent 2개는 두 계열의 경로가 같습니다. 5.1에는 `Presentation/spring-modules-validation`이 없고 Boot 경로가 바뀌며 logging 스타터와 AI의 core·langchain4j·springai가 들어갑니다. 모듈 수가 같아도 해당 태그의 경로별 `pom.xml`과 대조합니다. 선언 순서가 실제 빌드 순서이거나 모든 모듈이 JAR을 만든다고 가정하지 않습니다.
- **두 Beta는 로컬 Maven 저장소를 공유하지 않습니다.** 루트 GAV가 같아도 Framework가 `6.2.19`에서 `6.2.19-egov.2`로 바뀝니다. [Beta-2의 Enforcer 3.6.3](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L1150-L1177)은 Micrometer 전이 의존성까지 검사합니다. 일반판과 `-egov.2`를 허용하는 규칙만으로 실제 선택 버전을 확정하지 말고 모듈별 해석 결과를 보관합니다.

## 2. 공급자 확인 전에는 고정할 수 없는 값

태그별 실행환경과 포크별 빌드 프로젝트마다 아래 항목을 채웁니다. 배포판의 최소 요구 버전이나 [호환성 시험 JDK](../verification/jdks.md)를 누락값 대신 넣지 않습니다.

| 구분 | 재빌드 전에 확보할 기록 |
| --- | --- |
| 소스와 산출물 | 저장소·커밋, 배포 시점 변경분과 생성 입력을 포함한 트리 해시, 모듈 경로 → GAV·형식·classifier 대응표, 각 배포 원본의 SHA-256. 실행환경 자체의 원본 해시는 [포크 JAR 목록](checksums.csv)과 별도로 필요합니다. |
| 실행 환경 | OS·아키텍처와 이미지 해시, Maven 또는 Gradle 배포본과 래퍼 해시, 실행 JVM·컴파일러·Javadoc 도구별 공급사·전체 버전·해시, 도구 선택 규칙. |
| 실제 빌드 설정 | 작업 디렉터리·명령·옵션, 활성 프로필과 모듈 선택·순서, 테스트 제외 여부, 모듈별 최종 적용 POM 또는 Gradle 작업 설정. 부모·BOM·플러그인·처리기·전이 의존성까지 실제 해석된 버전·출처·해시를 고정합니다. 루트에서 버전을 지정하지 않은 JAR 플러그인도 포함합니다. |
| 바이트 결정 조건 | 로캘·시간대·줄바꿈·파일 권한, 생성 시각의 출처와 값, 아카이브 항목 순서·시각·압축 설정, 매니페스트 생성 및 서명 전후의 비교 지점. 비밀키나 인증 정보는 수집하지 않습니다. |

**포크별 예외:** 4.3.2의 Micrometer 1.9.17-egov.2 두 JAR은 `Build-Java-Version=20`, `compile_target_jdk=1.8`로 기록됐습니다. 실행 JVM과 대상을 한 값으로 합치지 않습니다. Beta-2의 기본 JAR에서 `META-INF/versions/` 아래 `.class` 항목은 `spring-core:6.2.19-egov.2`가 21에 1개, `reactor-core:3.7.19-egov.2`가 11에 1개·21에 9개입니다. 버전별 컴파일 및 조립 절차를 따로 요청합니다. 디렉터리 이름은 사용한 JDK 배포판의 증거가 아닙니다.

## 3. 단계별 진행 조건

1. **원본 대조.** [루트와 BOM](provenance.md), [배포 파일 캐시](../upstream/cache.md)를 준비하고 저장소 루트에서 아래 두 검사를 순서대로 실행합니다. 누락·불일치가 있으면 원본을 교체하지 말고 중단합니다.

   ```sh
   python3 -m tools.provenance check --inputs build/release-poms
   python3 -m tools.cache --repository build/phase3/maven --all
   ```

2. **입력 확정.** [재현성 CSV](reproducibility.md)의 `tag`와 `runtime_commit`을 먼저 선택하고 `group,artifact,version`으로 포크를 구분합니다. Phase 3의 325행 모두 `rebuild=not-run`, `assessment=insufficient-evidence`입니다. 위 캐시 978개는 배포 근거이지 완전한 빌드 저장소가 아닙니다. 2절의 자료와 비교 대상이 확보되지 않으면 해당 작업은 보류합니다.
3. **독립 실행.** 준비가 끝난 작업만 새 작업 트리 A·B에서 각각 수행합니다. 고정한 입력만 복제하고 로컬 저장소와 출력 디렉터리를 분리합니다. 빌드 캐시 재사용·외부 통신·배포는 차단합니다. 특히 다시 만들 대상의 기존 결과물을 입력에 섞지 않습니다. 미등록 의존성이 필요하거나 모듈·프로필·도구가 예상과 다르면 중단합니다.
4. **파일별 판정.** `태그 + GAV + 형식 + classifier`별로 원본·A·B의 크기와 SHA-256을 기록합니다. 예정 파일이 모두 있고 **원본 = A = B**일 때만 그 범위에서 바이트 일치로 판정합니다. A와 B만 같으면 반복 결과만 같을 뿐입니다. 서명 제거·ZIP 재포장 후의 비교는 차이 분석에만 사용하며, POM·기본 JAR·소스 JAR의 결과를 서로 대신하지 않습니다.
