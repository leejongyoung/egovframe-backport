# 공개 수정판으로 옮길 때 달라지는 BOM과 클래스 경로

**2026-12-29 대조 · 두 계열 모두 HOLD.** 4.3.2의 최소 Java 8로는 대상 클래스 파일을 읽을 수 없다. 5.1.0-Beta-2는 최소 Java 17이 같아도 스타터가 참조하는 JDBC 설정 클래스의 패키지가 다르다. 두 계열 모두 Security 클래스 일부의 소속 JAR이 달라진다. 따라서 **기존 POM에서 버전만 바꿔도 된다는 근거가 없다.** 실행환경이나 배포물을 교체하지 않았다.

## 어떤 수정판을 비교했나

[11월 19일 Boot 4.1.3](https://github.com/spring-projects/spring-boot/releases/tag/v4.1.3)과 [12월 17일 Boot 4.1.4](https://spring.io/blog/2026/12/17/spring-boot-4-1-4-available-now)는 [권고 원장](../advisories/egov.3.csv)의 `oss_fixes`에 있는 공개판이다. 예: [4.1.3](https://spring.io/security/cve-2026-59414/), [4.1.4](https://spring.io/security/cve-2026-59463/). 각 Boot 원본 POM이 **실제로 가져오는 세 BOM**을 그대로 비교했다. 서로 다른 시점의 버전을 섞거나 최댓값을 골라 조합하지 않았다.

| 기준 또는 대상 · Boot 원본 POM | Framework | Security | Integration |
| --- | --- | --- | --- |
| [4.3.2](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L81-L85) · [2.7.18](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/2.7.18/spring-boot-dependencies-2.7.18.pom) | 5.3.39-egov.2 | 5.8.16-egov.2 | 5.5.20-egov.2 |
| [5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73-L93) · [3.5.16](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/3.5.16/spring-boot-dependencies-3.5.16.pom) | 6.2.19-egov.2 | 6.5.11-egov.2 | 6.5.10-egov.2 |
| OSS [4.1.3](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.3/spring-boot-dependencies-4.1.3.pom) | [7.0.11](https://repo.maven.apache.org/maven2/org/springframework/spring-framework-bom/7.0.11/spring-framework-bom-7.0.11.pom) | [7.1.3](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-bom/7.1.3/spring-security-bom-7.1.3.pom) | [7.1.3](https://repo.maven.apache.org/maven2/org/springframework/integration/spring-integration-bom/7.1.3/spring-integration-bom-7.1.3.pom) |
| OSS [4.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom) | [7.0.12](https://repo.maven.apache.org/maven2/org/springframework/spring-framework-bom/7.0.12/spring-framework-bom-7.0.12.pom) | [7.1.4](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-bom/7.1.4/spring-security-bom-7.1.4.pom) | [7.1.4](https://repo.maven.apache.org/maven2/org/springframework/integration/spring-integration-bom/7.1.4/spring-integration-bom-7.1.4.pom) |

기준 두 행은 [센터 BOM 6개](bom.csv)의 관리값이다. Boot 기본값은 각각 `5.3.31 / 5.7.11 / 5.5.20`, `6.2.19 / 6.5.11 / 6.5.10`이다. 숫자가 같아도 `-egov.2`를 뗀 원본으로 대신하지 않았다.

[4.3.2 검토표](../reviews/line43.md) 31건과 [베타 검토표](../reviews/line51.md) 38건에서 **원장에 적힌 OSS 수정판과 정확히 같은 버전**을 세면 다음과 같다. 이는 버전 선택의 근거이지 조치 건수가 아니다. CLI는 원장 건수를 다시 집계하지 않는다.

| 대상 | Framework (4.3.2 / 베타) | Security (4.3.2 / 베타) | Integration (4.3.2 / 베타) |
| --- | ---: | ---: | ---: |
| 4.1.3의 관리값 | 11 / 14 | 4 / 4 | 9 / 12 |
| 4.1.4의 관리값 | 5 / 5 | 0 / 0 | 2 / 3 |

예를 들어 [Security 원문](https://spring.io/security/cve-2026-59331/)의 7.1.3과 4.1.4가 관리하는 7.1.4는 다른 버전이다. 0은 미반영을 뜻하지 않는다. **같은 마이너 계열의 Enterprise 수정판과 이 OSS 전환안은 별개**다. [지원 경로](support.md)에서 구분하며 상용 자료는 내려받거나 대체 검증하지 않았다.

## 관리 좌표 대조 결과

대상 두 판의 `groupId:artifactId` 집합은 같았다. 아래 숫자는 **공통 / 기존에만 있음 / 대상에만 있음** 순서로, 버전까지 같다는 뜻이 아니다.

| 계열 | Framework | Security | Integration | 세 BOM 합계 |
| --- | ---: | ---: | ---: | ---: |
| 4.3.2 | 21 / 1 / 1 | 18 / 2 / 7 | 34 / 3 / 9 | **73 / 6 / 17** |
| 5.1.0-Beta-2 | 22 / 1 / 0 | 18 / 0 / 7 | 41 / 0 / 2 | **81 / 1 / 9** |

두 계열에서 `spring-jcl`이 기존에만 있다. 4.3.2에는 `spring-security-openid`, `spring-security-remoting`, `spring-integration-gemfire`, `spring-integration-rmi`, `spring-integration-security`도 기존에만 있다. 대상 BOM에서 관리하지 않는다는 뜻이지 해당 기능이나 JAR이 모든 저장소에서 없어졌다는 뜻은 아니다. 반대로 대상에 새로 있는 `spring-security-access` 등도 **BOM import만으로 클래스 경로에 추가되지 않는다.**

## API 표본에서 확인한 차이

기준별 5개, 대상별 7개 JAR에서 `org.springframework.` 뒤의 다음 9개 경로를 찾고, 존재한 클래스의 기본 엔트리에서 [class 파일 주 버전](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html#jvms-4.1)을 읽었다. 양쪽 기준에서 위치가 같았고 두 대상끼리도 같았다. `—`는 해당 표본에서 찾지 못했다는 뜻이다.

| 클래스 경로 | 두 기준 JAR | 두 대상 JAR |
| --- | --- | --- |
| `util.StringUtils` | spring-core | spring-core |
| `security.core.Authentication` | spring-security-core | spring-security-core |
| `security.access.SecurityConfig` | spring-security-core | spring-security-access |
| `security.web.util.matcher.RequestMatcher` | spring-security-web | spring-security-web |
| `security.web.access.intercept.FilterSecurityInterceptor` | spring-security-web | spring-security-access |
| `integration.channel.DirectChannel` | spring-integration-core | spring-integration-core |
| `boot.autoconfigure.condition.ConditionalOnProperty` | spring-boot-autoconfigure | spring-boot-autoconfigure |
| `boot.autoconfigure.jdbc.DataSourceAutoConfiguration` | spring-boot-autoconfigure | — |
| `boot.jdbc.autoconfigure.DataSourceAutoConfiguration` | — | spring-boot-jdbc |

- **4.3.2:** 표본 주 버전이 52 → 61이다. Java 8에서 61을 읽을 수 없다. [Boot 4.1 요구 조건](https://docs.spring.io/spring-boot/4.1/system-requirements.html)에 맞춰 Java 17 이상, `javax.servlet` → `jakarta.servlet` 이행과 외부 WAR용 Servlet 6.1 이상을 먼저 검토한다.
- **베타:** 61 → 61이어도 [EgovAccessConfiguration의 import](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.access/src/main/java/org/egovframe/boot/access/EgovAccessConfiguration.java#L24-L25)가 가리킨 JDBC 경로는 대상 표본에 없다. [Boot JDBC 모듈](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-jdbc/4.1.4/)의 동명 클래스는 패키지가 다르다. 스타터의 참조와 WAS 사양을 따로 대조해야 한다. 4.3.2에 같은 import가 있다는 뜻은 아니다.
- **공통:** [4.3.2 설정](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Boot/org.egovframe.security.spring.boot.starter/src/main/java/org/egovframe/boot/security/EgovSecurityConfiguration.java#L28)과 [베타 설정](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.security/src/main/java/org/egovframe/rte/fdl/security/config/EgovSecurityConfiguration.java#L53)이 참조하는 `FilterSecurityInterceptor`의 위치가 [access 모듈](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-access/7.1.4/)로 바뀐다. 실제 선택 여부는 앱의 의존성 트리에서 확인해야 한다. `DirectChannel`은 [공통 시험](../verification/src/test/java/org/egovframe/backport/IntegrationTest.java)의 표본으로, 운영 사용 근거가 아니다.

## 재현

저장소 루트에서 Python 3.12 이상을 사용한다. `--line`과 `--boot`를 생략하면 각 두 계열을 모두 비교한다.

```sh
python3 -m tools.upgrade_compatibility --online --line 4.3.2 --boot 4.1.3
python3 -m tools.upgrade_compatibility --online --line 5.1.0-Beta-2 --boot 4.1.4
```

`--online`은 센터와 Maven Central의 고정 URL만 메모리로 읽는다. Maven 형식의 로컬 캐시가 있다면 대신 `--repository "$CACHE"`를 사용한다. 여러 저장소는 이 옵션을 반복하며 첫 파일의 해시가 다르면 다음 저장소로 우회하지 않는다. 위 표는 로컬 캐시 방식의 네 조합 결과다.

전체 비교는 POM 16개와 JAR 24개를 읽는다. 센터는 [POM](../artifacts/poms.csv)·[JAR](../artifacts/checksums.csv) 원장, Central은 [도구](../tools/upgrade_compatibility.py)에 기록한 SHA-256으로 대조한다. Boot의 세 import·속성과 표본 Boot JAR 관리값, 세 제품 BOM의 직접 관리 좌표·버전, 기준의 [실행환경 원장](runtime.csv)·[BOM 원장](bom.csv)을 확인한다. 종료 코드 `2`는 입력·대조 오류, `0`은 **비교 완료**이지 호환성 통과가 아니다.

메서드 시그니처·동작, 전체 클래스 경로, 유효 POM, 애플리케이션 빌드·기동은 검사하지 않았다. 실제 변경 검토에는 [Boot 전환 조건](../reviews/boot.md)에 따라 공급자의 조합 지원, 별도 빌드·회귀·복구 결과가 필요하다. 이 대조로 권고 영향, 패치 반영, 승인 또는 배포 여부를 판정하지 않는다.
