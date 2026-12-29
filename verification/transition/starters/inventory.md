# 23 · Beta-2 starter 네 모듈의 의존성

2026-12-29 KST · 비공개 · **HOLD**. [원본 Boot](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1/Boot) 네 POM은 소비자용 starter-parent가 아니라 [실행환경 루트](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml)의 `dependencyManagement`를 상속한다. Boot 버전만 바꿔도 이 관리 항목들이 공개 BOM으로 바뀌지는 않는다.

## 직접 선언과 사용처

공통 compile은 `spring-boot-autoconfigure`, `spring-boot-starter-web`이다. `spring-boot-autoconfigure-processor`, `spring-boot-configuration-processor`는 optional compile(소비자에 자동 전파되지 않음), Lombok은 provided다. 아래는 공통 외 선언이다. `test`는 원본만 집계하며 전환 시험이 추가한 라이브러리는 제외한다.

| 모듈 | 추가 compile | main import 예 | test |
|---|---|---|---|
| access | spring-boot-starter-jdbc | JdbcTemplate, DataSourceAutoConfiguration, Jakarta Servlet | 없음 |
| crypto | commons-codec, commons-io, jasypt | Base64, FileUtils, StandardByteDigester | 없음 |
| logging | micrometer-tracing | Tracer, FilterRegistrationBean, EnvironmentPostProcessor | spring-boot-starter-test; JUnit Jupiter, ApplicationContextRunner, Logback |
| security | spring-boot-starter-jdbc, spring-boot-starter-security, jakarta.annotation-api, jackson-core/databind/annotations | NamedParameterJdbcTemplate, PostConstruct, JsonIgnore, SecurityAutoConfiguration | 없음 |

## 버전 출처

[공개 3.5.16](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/3.5.16/spring-boot-dependencies-3.5.16.pom)과 [공개 4.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom)는 각각 독립 비교다. 앞 표의 직접 선언은 Beta 루트 속성으로 결정되며 Jackson만 루트가 가져온 Jackson BOM 내부 속성까지 따른다. 아래 마지막 세 줄은 관련 import BOM 버전이다.

| 항목 | Beta-2 | 공개 3.5.16 | 공개 4.1.4 |
|---|---|---|---|
| Spring Boot 직접 선언 전체 | 3.5.16 | 3.5.16 | 4.1.4 |
| Lombok | 1.18.48 | 1.18.46 | 1.18.48 |
| commons-codec | 1.22.1 | 1.18.0 | 1.21.0 |
| commons-io / jasypt | 2.22.0 / 1.9.3 | — | — |
| micrometer-tracing | 1.5.12-egov.2 | 1.5.12 | 1.7.4 |
| jakarta.annotation-api | 2.1.1 | 2.1.1 | 3.0.0 |
| Jackson 2 core / databind | 2.21.8 | 2.21.4 | 2.21.9 |
| Jackson annotations | 2.21 | 2.21 | 2.21 |
| Spring Framework BOM | 6.2.19-egov.2 | 6.2.19 | 7.0.12 |
| Spring Security BOM | 6.5.11-egov.2 | 6.5.11 | 7.1.4 |
| JUnit BOM | 5.12.2 | 5.12.2 | 6.0.3 |

`—`는 조사한 관리 범위에 없어 별도 버전 근거가 필요하다는 뜻이다. Beta의 Tracing은 루트 직접 관리가 tracing BOM 1.5.12보다 우선한다. 공개 4는 tracing BOM을 사용하며 `tools.jackson:jackson-bom:3.1.9`도 가져온다. 그렇다고 원본 `com.fasterxml.jackson.core` 선언이 Jackson 3으로 변하지는 않는다.

## 로컬 JAR에서 확인한 이동

- access·security: `spring-boot-autoconfigure`의 `org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration` → `spring-boot-jdbc`의 `org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration`.
- security: 같은 기존 JAR의 `org.springframework.boot.autoconfigure.security.servlet.SecurityAutoConfiguration` → `spring-boot-security`의 `org.springframework.boot.security.autoconfigure.SecurityAutoConfiguration`.
- security: `ConfigAttribute`, `SecurityConfig`는 `spring-security-core`에서, `FilterInvocationSecurityMetadataSource`는 `spring-security-web`에서 `spring-security-access`로 이동했다. 패키지가 같아도 클래스 경로를 확인해야 한다.
- logging: `org.springframework.boot.env.EnvironmentPostProcessor`와 `FilterRegistrationBean`은 양쪽 `spring-boot` JAR에 있다. 클래스 존재만으로 등록·호출 동작은 판단하지 않는다.

## 오프라인 재현

저장소 루트에서 고정 커밋을 담은 `build/phase5/runtime/objects.git`와 로컬 Maven 저장소 `build/phase7/maven51`, `build/phase11/transition/public/repository`를 읽는다. 경로 변경 시 각각 `--objects`, `--old`, `--new`를 쓴다.

```sh
mkdir -p build/phase12/23
mise exec python@3.12.16 -- python verification/transition/starters/inventory.py > build/phase12/23/inventory.json
mise exec python@3.12.16 -- python -m unittest discover -s tests -p test_starter_inventory.py
```

JSON은 모듈별 GA·scope·optional, 관리 버전과 선언식, main/test Java import, 관련 BOM, Boot·Security 명시 클래스의 로컬 JAR 위치를 구분한다. 직접 관리와 Jackson 2·Tracing BOM만 펼치며 `null`은 이 범위 밖이다. 와일드카드는 import 목록에만 남긴다. 빈 JAR 목록은 해당 저장소·버전에서 못 찾았다는 뜻이다. 성공 종료는 정적 조사 완료일 뿐 Maven 전이 의존성 해석, 실행 클래스 경로, 빌드·시험 성공 또는 채택 승인이 아니다.
