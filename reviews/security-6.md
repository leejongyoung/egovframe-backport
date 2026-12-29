# 실행환경 5.1.0-Beta-2의 Spring Security 6.5 수정 이력과 전환 조건

2026-12-29 대조. **검토 대상 4건 모두 Spring이 명시한 6.5 수정판은 구독 전용 `6.5.13`이다.** 공개 수정판은 7.x에 있다. [센터의 Beta-2 배포](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)는 Boot 3.5.16·Framework 6.2.19-egov.2·Security **6.5.11-egov.2** 조합이다. 7.x 모듈 하나를 이 조합에 끼워 넣는 것은 같은 계열의 업데이트가 아니다.

## 어느 지원 일정이 적용되는가

- **Spring OSS:** [Security 지원표](https://spring.io/projects/spring-security#support)와 [원자료](https://spring.io/page-data/projects/spring-security/page-data.json)에서 6.5.x 최초 공개는 2025-05, OSS 종료는 **2026-06**이다. [6.5.11 공개일](https://spring.io/blog/2026/06/09/spring-security-releases-2026-06)은 2026-06-09다. 이 날짜나 Boot의 종료일을 Security 지원 종료일로 쓰지 않는다.
- **Spring Enterprise:** 6.5.x 종료 월은 **2032-06**이다. [지원 정책](https://spring.io/support-policy/)은 관련 프로젝트 일정을 Boot에 맞추고, 3.5 같은 메이저의 마지막 마이너에 구독 지원 5년을 추가한다. [공개 문서 목록](https://enterprise.spring.io/page-data/projects/spring-security/page-data.json)에 6.5.13·6.5.14가 있어도 OSS 배포나 재배포 허가를 뜻하지 않는다. 계약상 제공 버전과 센터판 혼용 시 지원 범위를 공급자에게 확인한다.
- **표준프레임워크센터:** [2026-11-09 공지 1971](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)의 [5.x 서비스 종료 월](../compatibility/support.md)도 **2032-06**이다. 이후 백포팅·호환성 확인 등은 종료하고 기술 문의·전환 안내는 계속한다. Beta-2 개별 수정 일정이나 Spring 구독 자격은 이 공지로 알 수 없다.

## 2026-11-19 공개분 중 Beta-2 검토 대상

[공개 원장](../advisories/egov.3.csv)의 `Spring Security` 14건에서 `decision_51`이 `기존 BOM 백포팅 후보`인 4건을 [계열별 대조표](line51.md#spring-security--4건)와 [조건표](security.csv)의 `(cve, 5.1.0-Beta-2)`에 연결했다. [태그 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L74)이 지정한 [센터 BOM](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/6.5.11-egov.2/spring-security-bom-6.5.11-egov.2.pom)의 **기본 버전 숫자**를 비교했다. 모듈은 모두 `org.springframework.security` 그룹이다.

| Spring 권고 | 관리 모듈 | 6.5 범위 → Enterprise 전용 | OSS 수정판 | 배포 명세와 설정에서 대조할 항목 |
| --- | --- | --- | --- | --- |
| [CVE-2026-59331](https://spring.io/security/cve-2026-59331/) | [`spring-security-rsocket`](../compatibility/bom.csv#L117) | 6.5.0–6.5.12 → 6.5.13 | 7.1.3 / 7.0.9 | RSocket 접속 정책과 기본 Basic 인증 변환기 사용 여부. HTTP Basic과 구분한다. |
| [CVE-2026-59273](https://spring.io/security/cve-2026-59273/) | [`spring-security-web`](../compatibility/bom.csv#L121) | 6.5.0–6.5.12 → 6.5.13 | 7.1.3 / 7.0.9 | 11월 23일 정정된 설명을 기준으로 `ELRequestMatcher` 속성 바인딩과 실제 매칭 규칙을 대조한다. |
| [CVE-2026-59400](https://spring.io/security/cve-2026-59400/) | [`spring-security-oauth2-client`](../compatibility/bom.csv#L113) | 6.5.0–6.5.12 → 6.5.13 | 7.1.3 / 7.0.9 | OAuth2·OIDC 등록 명세와 `ClientRegistration` 출력 서식을 확인한다. 실제 로그·비밀값은 수집하지 않는다. |
| [CVE-2026-59329](https://spring.io/security/cve-2026-59329/) | [`spring-security-core`](../compatibility/bom.csv#L108) | 6.5.0–6.5.12 → 6.5.13 | 7.1.3 / 7.0.9 | 로그인 경로의 인증 관리자 타입을 확인한다. 동기식 폼 로그인과 리액티브 인증을 구분한다. |

나머지 **10건**은 [제품별 대조](security.md#두-기준선에서-제외한-10건)에서 7.x만 명시한다. 11월 19일 2건의 OSS 수정판은 각각 [7.1.3·7.0.9](https://spring.io/security/cve-2026-59330/), [7.1.3](https://spring.io/security/cve-2026-59333/)이다. 12월 17일 8건은 모두 [7.2.1·7.1.4·7.0.10](https://spring.io/security/cve-2026-59458/)이다. 7.x로 전환할 때는 이 10건도 다시 대조한다. 별도 제품 Spring Authorization Server는 이 집계에 넣지 않았다.

## 같은 6.5 계열의 이전 수정과 센터 이력

- **6월 9일:** [이전 표본](../advisories/prior.csv)의 SAML 3건과 X.509 1건은 [Spring의 6.5.11 공개 수정 목록](https://spring.io/blog/2026/06/09/spring-security-releases-2026-06)에 있다. 네 건의 6.5 범위는 6.5.10까지다. 이를 11월 권고의 조치 근거로 쓰지 않는다.
- **8월 20일:** 아래 5건에 Spring이 명시한 6.5 범위는 6.5.0–6.5.11, 수정판은 구독 전용 **6.5.12**와 OSS **7.1.1·7.0.7**이다. 센터는 [11월 17일 공지 1972 1절](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)에서 이를 두 차수로 나눠 발표했다.
  - 이전 `egov.1` 3건: [CVE-2026-59270](https://spring.io/security/cve-2026-59270/)은 이전 표본에도 있다. 나머지는 [CVE-2026-41707](https://spring.io/security/cve-2026-41707/)·[CVE-2026-47841](https://spring.io/security/cve-2026-47841/)이다.
  - 추가 `egov.2` 2건: [CVE-2026-47842](https://spring.io/security/cve-2026-47842/)·[CVE-2026-59276](https://spring.io/security/cve-2026-59276/). [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)와도 일치한다.

[공지 원장](../history/official.csv)과 [FAQ 원장](../history/faq.csv)은 [보관한 센터 본문을 대조하는 방식](../history/reconciliation.md)으로 확인했다. 두 목록 모두 11월 19일 검토 대상과 겹치는 번호는 **0건**이다. 공지가 이틀 앞서므로 누락을 미조치로 해석하지 않는다.

## 공식 배포판별 판정 · HOLD

**6.5 유지안은 수정 빌드의 근거가 부족하고, 공개 7.1 전환안은 Beta-2 소스를 그대로 다시 컴파일할 수 없는 API 차이가 있다.** [Central의 `spring-security-bom` 목록](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-bom/maven-metadata.xml)에서 6.5의 마지막 항목은 [6.5.11](https://github.com/spring-projects/spring-security/releases/tag/6.5.11)이다. Enterprise 문서 목록의 6.5.13·6.5.14는 내려받거나 API를 확인하지 않았다.

| 경로 | Boot / Framework / Security | 근거와 한계 |
| --- | --- | --- |
| 센터 유지 | 3.5.16 / 6.2.19-egov.2 / 6.5.11-egov.2 | [센터 BOM 해시](../artifacts/poms.csv#L267)와 [원본 대비 차이](../upstream/security.md)는 후속 수정의 증명이 아니다. 구독판과 등가로 보지 않는다. |
| [공개 4.1.3](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.3/spring-boot-dependencies-4.1.3.pom) | 4.1.3 / 7.0.11 / 7.1.3 | [Central BOM 게시 11월 19일](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-bom/7.1.3/)과 [GitHub 릴리스 11월 20일 UTC · `9f4c34f`](https://github.com/spring-projects/spring-security/releases/tag/7.1.3)을 구분한다. 위 4건의 OSS 명시 버전과 일치한다. |
| [공개 4.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom) | 4.1.4 / 7.0.12 / 7.1.4 | [Central BOM](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-bom/7.1.4/)과 [GitHub 릴리스 · `dd37f35`](https://github.com/spring-projects/spring-security/releases/tag/7.1.4)는 모두 12월 17일이다. 7.1 후속판이며 4건의 명시 버전과 일치하지 않는다는 것만으로 반영 여부를 판정하지 않는다. |

7.0.x는 2026-12, 7.1.x는 2027-07이 OSS 종료 월이다. [7.0.9](https://github.com/spring-projects/spring-security/releases/tag/7.0.9)나 [Boot 4.2.1의 Security 7.2.1](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.2.1/spring-boot-dependencies-4.2.1.pom)은 아래 API 대조 대상이 아니다.

## Beta-2가 직접 쓰는 API

[Foundation](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.security/pom.xml#L5-L71)은 `spring-security-config`·`spring-security-taglibs`, [Boot 스타터](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.security/pom.xml#L5-L55)는 `spring-boot-starter-security`를 선언한다. 두 모듈의 부모는 `egovframe-rte-root:5.1.0`이다. [루트의 BOM import](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L515-L520)는 `spring.security.version`, [앱용 부모](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L20-L72)는 `spring-security.version`을 쓴다. 한쪽 속성 변경으로 양쪽이 바뀌지 않는다.

| Beta-2의 호출부 | 6.5.11-egov.2 → 7.1.3·7.1.4 공통 결과 |
| --- | --- |
| [Foundation 필터 체인](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.security/src/main/java/org/egovframe/rte/fdl/security/config/EgovSecurityConfiguration.java#L379-L428) · [스타터 필터 체인](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.security/src/main/java/org/egovframe/boot/security/EgovSecurityConfiguration.java#L292-L313) | **유지되는 선언:** `SecurityFilterChain.matches`·`RequestMatcher.matches`의 인자는 계속 `jakarta.servlet.http.HttpServletRequest`다. 두 구현은 이미 [Lambda DSL](https://docs.spring.io/spring-security/reference/6.5/migration-7/configuration.html)과 `PathPatternRequestMatcher.withDefaults()`를 쓴다. `Builder.matcher(String)`도 남는다. [경로 기준](https://docs.spring.io/spring-security/reference/6.5/migration-7/web.html)과 실제 규칙 순서는 별도 대조한다. |
| [Foundation 인증 공급자](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.security/src/main/java/org/egovframe/rte/fdl/security/config/EgovSecurityConfiguration.java#L243-L303) · [스타터 인증 공급자](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.security/src/main/java/org/egovframe/boot/security/EgovSecurityConfiguration.java#L152-L212) | **소스 변경 필수:** `DaoAuthenticationProvider()`와 `setUserDetailsService`가 없다. 두 모듈 모두 `DaoAuthenticationProvider(UserDetailsService)`로 만들고 자체 하위 클래스 `EgovDaoAuthenticationProvider`도 생성자에서 `super(userDetailsService)`를 호출해야 한다. `new RoleHierarchyImpl()`과 `setHierarchy` 대신 `RoleHierarchyImpl.fromHierarchy(String)`를 쓴다. 이 생성자와 정적 팩터리는 센터판에도 있다. |
| [Foundation의 `EgovMultipleRoleAuthorizationManager`](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.security/src/main/java/org/egovframe/rte/fdl/security/config/EgovMultipleRoleAuthorizationManager.java#L39-L55) · 스타터의 [동명 클래스](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.security/src/main/java/org/egovframe/boot/security/EgovMultipleRoleAuthorizationManager.java#L60-L72)와 [DB 인가 관리자](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.security/src/main/java/org/egovframe/boot/security/EgovDatabaseAuthorizationManager.java#L77-L103) | **재정의 계약 변경:** `AuthorizationManager<T>`의 추상 메서드는 `check(Supplier<Authentication>, T)`에서 `AuthorizationResult authorize(Supplier<? extends Authentication>, T)`로 바뀌고 `check`는 사라진다. Foundation은 `check`만 구현한다. 스타터는 `authorize`도 있지만 `Supplier<Authentication>`이어서 새 선언을 재정의하지 못한다. 세 구현 모두 변경 대상이다. 클래스 파일의 타입 소거만 보면 놓치는 차이다. |
| [Foundation 서비스](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.security/src/main/java/org/egovframe/rte/fdl/security/secureobject/EgovSecuredObjectService.java#L47-L56) · [스타터 서비스](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.security/src/main/java/org/egovframe/boot/security/secureobject/EgovSecuredObjectService.java#L41-L50) | **JAR 이동:** 두 공개 반환형에 쓰인 `ConfigAttribute`와 `SecurityConfig`·`AccessDecisionManager`는 `core`에서, `FilterInvocationSecurityMetadataSource`·`FilterSecurityInterceptor`는 `web`에서 `spring-security-access`로 이동했다. `FilterInvocation` 자체는 `web`에 남는다. [기존 인가 API](https://docs.spring.io/spring-security/reference/7.1/servlet/authorization/architecture.html#authz-legacy-note)를 유지하면 `access`를 직접 선언하고 앱의 컴파일·실행 경로까지 확인한다. BOM import만으로 추가되지 않으며 이 의존성만으로 위 메서드 차이가 해소되지 않는다. |

[스타터의 자동 설정 순서](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.security/src/main/java/org/egovframe/boot/security/EgovSecurityConfiguration.java#L28-L79)도 Boot 3의 JDBC·Servlet 보안 설정을 참조한다. [Boot 4의 JDBC 경로](../compatibility/upgrade.md)와 [공통 보안 설정](https://docs.spring.io/spring-boot/4.1/api/java/org/springframework/boot/security/autoconfigure/SecurityAutoConfiguration.html)·[Servlet 설정](https://docs.spring.io/spring-boot/4.1/api/java/org/springframework/boot/security/autoconfigure/web/servlet/ServletWebSecurityAutoConfiguration.html)을 구분해 `after`·`before`의 대상과 실제 빈 등록 순서를 확인한다.

### 공개 선언 대조 재현

[센터 core](../artifacts/checksums.csv#L279)·[web](../artifacts/checksums.csv#L335)과 [공개판 두 조합](../tools/upgrade_compatibility.py#L37-L51)의 JAR 8개는 SHA-256이 원장과 일치했다. 아래는 저장소 루트에서 기존 Maven 형식 캐시를 읽는 Bash 명령이다. 클래스 목록과 공개 선언만 비교하며 앱을 실행하지 않는다.

```bash
for v in 6.5.11-egov.2 7.1.3 7.1.4; do
  repo=build/phase10/24
  modules=(core web access)
  if [[ $v == 6.* ]]; then repo=build/phase7/maven51; modules=(core web); fi
  cp=
  for m in "${modules[@]}"; do
    jar="$repo/org/springframework/security/spring-security-$m/$v/spring-security-$m-$v.jar"
    shasum -a 256 "$jar" || exit 1
    unzip -Z1 "$jar" | grep -E '/(AuthorizationManager|ConfigAttribute|SecurityConfig|AccessDecisionManager|FilterInvocation|FilterInvocationSecurityMetadataSource|FilterSecurityInterceptor)\.class$' || exit 1
    cp="${cp:+$cp:}$jar"
  done
  javap -public -classpath "$cp" org.springframework.security.{authorization.AuthorizationManager,authentication.dao.DaoAuthenticationProvider,access.hierarchicalroles.RoleHierarchyImpl,web.SecurityFilterChain,web.util.matcher.RequestMatcher,web.servlet.util.matcher.PathPatternRequestMatcher,web.servlet.util.matcher.PathPatternRequestMatcher\$Builder} || exit 1
done
```

## HOLD 재검토 조건

1. **유지안:** 센터가 네 건별로 대상 빌드·수정 커밋·빌드 입력과 배포 BOM·JAR 해시를 연결하거나, 정당한 이용·재배포 권한과 혼용 지원 범위를 확인한 구독판으로 같은 근거를 확보한다. 해당 실물로 API와 회귀를 다시 확인한다.
2. **공개 전환안:** [Boot 전환 기준](boot.md)에 맞춰 Java 17 이상·외부 WAR의 Servlet 6.1 이상을 고정한다. 각 조합의 부모·세 BOM·실제 의존성 트리와 해시를 남기고 두 모듈과 동일 소비자의 변경 전후 컴파일·기동 결과를 분리한다. 격리된 시험 데이터로 로그인·로그아웃, 역할 상속, URL별 허용·거부와 매핑 재적용 전후, 원래 조합으로 복구를 확인한다. Foundation의 `AuthorizationFilter` 앞 인터셉터와 스타터의 `anyRequest().access(...)`는 별도 경로다.
3. **공통:** 공개 선언 대조는 배포 호환성·수정 반영·영향의 판정이 아니다. [권고별 검토](coverage.md)와 [후보의 출처·권리·독립 검토](../contribution/candidate.md)는 별도이며 이번 대조로 상태를 변경하지 않는다.
