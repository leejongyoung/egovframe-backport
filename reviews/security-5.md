# 4.3.2 · Spring Security 5.8.x 공식 수정 이력

2026-12-29 기준. [신규 원장](../advisories/egov.3.csv)의 Spring Security 14건 중 `decision_43`이 `기존 BOM 백포팅 후보`인 **4건 모두 5.8.29가 상용 지원 전용**이다. 원문이 제시한 공개 수정판은 **7.1.3과 7.0.9**로, 4.3.2에서 Security만 교체할 수 있는 5.8.x 공개 수정판은 아니다. 나머지 10건은 [제품별 대조표](security.md)의 7.x 범위이며 별도 제품인 Spring Authorization Server는 합산하지 않는다.

## 지원 종료와 배포 기록

- **Spring OSS:** [Security 지원표 원자료](https://spring.io/page-data/projects/spring-security/page-data.json)의 5.8.x는 최초 2022-11, OSS 종료 2023-12다. 이후 [2024-03-01 일정 조정 공지](https://spring.io/blog/2024/03/01/support-timeline-announcement-for-spring-framework-6-0-x-and-5-3-x)는 5.8.x도 Framework 5.3.x와 함께 **2024-08-31**에 OSS 지원을 마치도록 변경했다. [Maven Central의 core 5.8.16](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/5.8.16/) 게시일은 2024-11-18이다. [공개 버전 목록](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/maven-metadata.xml)의 5.8.x 마지막 번호는 5.8.16이지만 게시일이 지원 연장일은 아니다.
- **Spring Enterprise:** 같은 지원표의 5.8.x 종료 월은 **2029-06**이다. [지원 정책](https://spring.io/support-policy)은 Boot 계열에 일정을 연결하고 마지막 부 버전의 구독 지원을 연장한다. [Enterprise 목록](https://enterprise.spring.io/page-data/projects/spring-security/page-data.json)에 5.8.29와 5.8.30이 함께 있어도 아래 권고의 명시 수정판은 5.8.29다. 목록 공개와 [구독 저장소](https://enterprise.spring.io/lts-releases) 이용 권한, 재배포 허가는 구분한다.
- **표준프레임워크 센터:** [지원 일정 대조](../compatibility/support.md)에 기록한 [2026-11-09 공지 1971](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)의 4.x 서비스 종료 월도 **2029-06**이다. 이는 센터의 백포팅·호환성 확인 등 서비스 일정이지 Spring 구독이나 개별 수정판 배포 약속이 아니다.

## 2026-11-19 공개분 · 4.3.2 검토 단위 4건

[실행환경 태그의 버전](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L81-L85)과 [BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L346-L352)에 따라 [센터 `org.springframework.security:spring-security-bom:5.8.16-egov.2`](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/5.8.16-egov.2/spring-security-bom-5.8.16-egov.2.pom)의 기본 버전 5.8.16을 비교했다. `-egov.2`의 수정 내용은 숫자로 판정하지 않는다. [계열별 질문](line43.md)과 [사용 조건표](security.csv)의 `(cve, line)`별로 다음 자료를 확인한다.

| Spring 원문 | 관리 모듈 | 원문 구간 → Enterprise 전용 | OSS 수정판 | 정상 기능 호환성 확인 |
| --- | --- | --- | --- | --- |
| [CVE-2026-59331](https://spring.io/security/cve-2026-59331/) | `spring-security-rsocket` | 5.8.0–5.8.28 → 5.8.29 | 7.1.3 / 7.0.9 | HTTP Basic과 구분해 RSocket 인터셉터의 기본·사용자 지정 변환기 선택과 정상 연결 인증을 대조한다. |
| [CVE-2026-59273](https://spring.io/security/cve-2026-59273/) | `spring-security-web` | 5.8.0–5.8.28 → 5.8.29 | 7.1.3 / 7.0.9 | 11월 23일 정정 설명을 기준으로 `ELRequestMatcher` 속성 바인딩과 고정 요청 규칙을 구분하고 업무 경로별 매칭 결과를 비교한다. |
| [CVE-2026-59400](https://spring.io/security/cve-2026-59400/) | `spring-security-oauth2-client` | 5.8.0–5.8.28 → 5.8.29 | 7.1.3 / 7.0.9 | OAuth2·OIDC 등록 ID로 클라이언트를 조회하는지, 진단 서식이 `ClientRegistration` 전체 문자열에 의존하는지 확인한다. 실값·로그는 수집하지 않는다. |
| [CVE-2026-59329](https://spring.io/security/cve-2026-59329/) | `spring-security-core` | 5.8.0–5.8.28 → 5.8.29 | 7.1.3 / 7.0.9 | 동기식 `DaoAuthenticationProvider`와 리액티브 인증 관리자를 구분하고 정상 로그인 뒤 사용자와 권한 매핑을 비교한다. |

공개 배포는 Central의 [7.1.3](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/7.1.3/)·[7.0.9](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/7.0.9/)에서 확인했다. 권고별 수정판과 배포 구분은 각 원문의 `Mitigation` 표를 따른다. 네 건 모두 5.7.27과 6.5.13도 `Enterprise Support Only`이므로 Boot 기본 5.7 계열로 되돌리거나 6.5 계열로만 옮기는 것은 공개 수정판 경로가 아니다.

## 센터 조치 이력과 별도 확인분

[2026-11-17 공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972) 2절의 [공식 이력](../history/official.csv)에서 4.3.2의 Security는 6건이다. [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)와 [보관본 대조 기록](../history/reconciliation.md)에서도 추가분 4건이 일치한다. 다음은 **CVE로 연결한 두 공급자의 기록**이며 센터가 해당 Enterprise 패키지를 사용했다는 뜻이 아니다.

| 센터 차수 | Spring 원문 | 5.8.x 수정판(Enterprise 전용) | 당시 OSS 수정판 |
| --- | --- | --- | --- |
| egov.1 | [CVE-2025-22228](https://spring.io/security/cve-2025-22228/) | 5.8.18 | 6.4.4 / 6.3.8 |
| egov.1 | [CVE-2026-22732](https://spring.io/security/cve-2026-22732/) | 5.8.24 | 7.0.4 / 6.5.9 |
| egov.2 | [CVE-2026-22746](https://spring.io/security/cve-2026-22746/) | 5.8.25 | 7.0.5 / 6.5.10 |
| egov.2 | [CVE-2026-41706](https://spring.io/security/cve-2026-41706/) | 5.8.26 | 7.0.6 / 6.5.11 |
| egov.2 | [CVE-2026-47842](https://spring.io/security/cve-2026-47842/) · [CVE-2026-59276](https://spring.io/security/cve-2026-59276/) | 5.8.28 | 7.1.1 / 7.0.7 |

[이전 권고 표본](../advisories/prior.csv) 5건과 11월 19일의 4건은 위 4.3.2 공지 목록에서 확인되지 않는다. 다른 계열의 공지나 같은 수정판 번호로 반영 여부를 추정하지 않는다.

| 이전 표본 | Spring 원문 | 5.8.x 수정판(Enterprise 전용) | 당시 OSS 수정판 |
| --- | --- | --- | --- |
| SAML | [CVE-2026-40988](https://spring.io/security/cve-2026-40988/) · [CVE-2026-41003](https://spring.io/security/cve-2026-41003/) · [CVE-2026-41694](https://spring.io/security/cve-2026-41694/) | 5.8.26 | 7.0.6 / 6.5.11 |
| X.509 | [CVE-2026-47838](https://spring.io/security/cve-2026-47838/) | 5.8.27 | 6.5.11 |
| 내장 LDAP | [CVE-2026-59270](https://spring.io/security/cve-2026-59270/) | 5.8.28 | 7.1.1 / 7.0.7 |

## 4.3.2 유지와 공개판 전환 · HOLD

**Java 8·`javax.servlet`을 유지한다면 센터의 후속 배포 또는 사용 권한이 있는 5.8.x 지원판을 검토한다.** 센터에는 반영 차수·수정 커밋·빌드 입력과 배포 해시를, 구독 공급자에는 Boot 2.7.18·Framework 5.3.39-egov.2와의 혼용 지원 범위를 확인해야 한다. [공개 원본과 센터 `core` JAR](../upstream/security.md)의 해시는 다르다. 공개 5.8.16으로 센터판이나 구독판을 대신 검증할 수 없다. 상용 파일을 입수하거나 시험하지 않았다.

반면 [Boot 4.1.3 / 4.1.4](../compatibility/upgrade.md)는 각각 Framework 7.0.11 / 7.0.12, Security **7.1.3 / 7.1.4**를 관리한다. 앞의 네 원문에 명시된 판은 7.1.3이고, 7.1.4는 다음 Boot 조합의 비교 대상이다. 7.0.x의 OSS 종료 월은 2026-12, 7.1.x는 2027-07이다. 두 비교 대상 모두 표본 클래스 주 버전이 52에서 61로 올라가며 [Java 17 이상·외부 WAR용 Servlet 6.1 이상](https://docs.spring.io/spring-boot/4.1/system-requirements.html)이 필요하다. **JDK만 올리고 Security 버전만 교체해도 다음 호출은 호환되지 않는다.**

### 소비자별 클래스 경로

아래 모듈명에서 `spring-security-`를 생략했다. [센터 BOM](../compatibility/bom.csv)의 20개는 관리 목록이지 앱에 넣을 JAR 목록이 아니다.

- **일반 웹 모듈:** [fdl.security POM](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.security/pom.xml#L44-L129)은 `config`·`taglibs`를 직접 선언하고 `javax.servlet-api`는 `provided`로 둔다. [센터 `taglibs` POM](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-taglibs/5.8.16-egov.2/spring-security-taglibs-5.8.16-egov.2.pom)이 `acl`·`core`·`web`을 가져온다. [10차 격리 회귀](../contribution/phase10.md)의 이 모듈 Surefire XML 5개 모두 `java.class.path`에 위 5개와 `crypto`까지 **6개가 5.8.16-egov.2**, Servlet API는 4.0.1이었다. `rsocket`·`oauth2-client`는 이 시험 경로에 없었다. 실제 앱의 선택 기능이나 WAS 제공 파일은 별도다.
- **Boot 스타터:** [4.3.2 스타터](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Boot/org.egovframe.security.spring.boot.starter/pom.xml#L45-L56)는 웹·JDBC·Security 스타터를 선언한다. [Boot 2.7.18 스타터 POM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-starter-security/2.7.18/spring-boot-starter-security-2.7.18.pom)의 `config`·`web` 5.7.11과 실행환경 루트의 5.8.16-egov.2는 다르다. 대상은 `spring-boot-starter-security` → `spring-boot-security` → `config`·`web`이다([4.1.3](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-security/4.1.3/spring-boot-security-4.1.3.pom) · [4.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-security/4.1.4/spring-boot-security-4.1.4.pom)). 위 일반 웹 모듈의 시험 결과를 이 스타터의 기동 근거로 쓰지 않는다.
- **기존 인가 API 유지 시:** 5.8의 `core`에 있던 `SecurityConfig`와 `web`에 있던 `FilterSecurityInterceptor`는 두 7.1 판에서 모두 `access`로 옮겨졌다. [스타터의 필터 등록](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Boot/org.egovframe.security.spring.boot.starter/src/main/java/org/egovframe/boot/security/EgovSecurityConfiguration.java#L283-L289)뿐 아니라 [일반 모듈의 XML 빈과 투표기](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.security/src/main/resources/META-INF/spring/security/security-config.xml#L122-L134)도 대상이다. [공식 전환 지침](https://docs.spring.io/spring-security/reference/7.1/migration/servlet/authorization.html)에 따라 `org.springframework.security:spring-security-access`를 해당 BOM 버전으로 **컴파일·실행 경로에 명시**하거나 기존 인가 구성을 `AuthorizationManager`로 이행한다. BOM 가져오기만으로는 추가되지 않고, [`access` POM](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-access/7.1.4/spring-security-access-7.1.4.pom)도 `web`을 가져오지 않는다.

### 같은 클래스 이름으로 남는 API 차이

| 4.3.2 호출 지점 | 센터 5.8.16-egov.2 | 공개 7.1.3·7.1.4의 요구 사항 |
| --- | --- | --- |
| [`EgovSecurityConfiguration.authenticationManager`](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Boot/org.egovframe.security.spring.boot.starter/src/main/java/org/egovframe/boot/security/EgovSecurityConfiguration.java#L53-L59) | [인자 없는 생성자와 `setUserDetailsService`](https://docs.spring.io/spring-security/site/docs/5.8.16/api/org/springframework/security/authentication/dao/DaoAuthenticationProvider.html) | [`new DaoAuthenticationProvider(jdbcUserService())`](https://docs.spring.io/spring-security/reference/7.1/api/java/org/springframework/security/authentication/dao/DaoAuthenticationProvider.html)로 생성한다. 기존 서비스 설정 메서드는 없고 `setPasswordEncoder`는 남는다. |
| [`SelfRegexRequestMatcher.matches`](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.security/src/main/java/org/egovframe/rte/fdl/security/securedobject/impl/SelfRegexRequestMatcher.java#L21-L40) | [`javax.servlet.http.HttpServletRequest`](https://docs.spring.io/spring-security/site/docs/5.8.16/api/org/springframework/security/web/util/matcher/RequestMatcher.html) | [`jakarta.servlet.http.HttpServletRequest`](https://docs.spring.io/spring-security/reference/7.1/api/java/org/springframework/security/web/util/matcher/RequestMatcher.html)로 구현을 다시 컴파일한다. 두 Servlet API를 함께 넣어도 기존 메서드는 새 인터페이스를 구현하지 않는다. |

[스타터의 `authorizeRequests().antMatchers(...)`](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Boot/org.egovframe.security.spring.boot.starter/src/main/java/org/egovframe/boot/security/EgovSecurityConfiguration.java#L86-L100)는 [Lambda DSL](https://docs.spring.io/spring-security/reference/6.5/migration-7/configuration.html)의 `authorizeHttpRequests`·`requestMatchers`로 바꾸고 [기본 경로 해석 변경](https://docs.spring.io/spring-security/reference/6.5/migration-7/web.html)에 맞춰 컨텍스트 경로를 제외한 절대 경로와 규칙 순서를 대조한다. [5.8 → 6](https://docs.spring.io/spring-security/reference/6.5/migration/index.html)에서 메서드 인가가 매개변수 이름을 쓰면 `-parameters`도 확인한다.

### 오프라인 재현과 판정 범위

저장소 루트에서 [기존 비교 도구](../tools/upgrade_compatibility.py)로 두 조합의 BOM·표본 JAR 해시와 클래스 위치를 대조한 뒤 JDK 17 이상의 `javap`로 위 두 공개 선언을 읽는다. 다음은 센터와 Central 캐시를 나눈 경우다. 앱이나 시험을 실행하지 않는다.

```sh
set -e
mise exec python@3.12.16 -- python -m tools.upgrade_compatibility --line 4.3.2 \
  --repository build/phase3/maven --repository build/phase10/24
security_api() {
  p=$1/org/springframework/security/spring-security
  v=$2
  printf '\n%s\n' "$v"
  javap -public -classpath "$p-core/$v/spring-security-core-$v.jar:$p-web/$v/spring-security-web-$v.jar" \
    org.springframework.security.authentication.dao.DaoAuthenticationProvider \
    org.springframework.security.web.util.matcher.RequestMatcher
}
security_api build/phase3/maven 5.8.16-egov.2
security_api build/phase10/24 7.1.3
security_api build/phase10/24 7.1.4
```

재검토에는 각 앱의 유효 POM·의존성 트리와 최종 WAR/JAR·WAS 제공 파일을 맞춘 뒤, 같은 소비자의 변경 전후 컴파일·XML 빈 생성·필터 체인 기동과 정상 로그인 후 사용자·업무 권한 매핑을 비교한 기록이 필요하다. 선택 기능은 위 네 항목별로 구분한다. 이 정적 대조는 [검토 상태](README.md)나 HOLD를 바꾸지 않으며 조치 완료·배포 호환성을 판정하지 않는다.
