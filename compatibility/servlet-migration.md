# Servlet 전환 · 원본 두 태그의 Java 참조

**2026-12-29 · 보류(HOLD).** 4.3.2 제품 소스에서 `javax.servlet`을 가져오는 파일은 25개다. Beta-2에서는 27개가 `jakarta.servlet`을 가져온다. 이 중 **경로가 같고 이름의 첫 부분만 바뀐 선언은 12개 파일의 36건**이다. 전환 대상이 두 파일 늘었다거나, 나머지 13개가 아직 `javax.servlet`을 쓴다는 뜻이 아니다. Beta-2의 제품·시험 Java에서 `javax.servlet` 선언과 직접 적은 전체 이름은 모두 0건이다. 외부 WAR 호환 여부는 별도다.

## 무엇이 바뀌었나

[4.3.2](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9) 원본 파일 1,416개 중 Java는 제품 419개·시험 395개다. [5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)는 1,655개 중 543개·655개다. 아래는 `src/main/java`와 `src/test/java`의 **import 선언 수**다. `static`도 포함하고 `*`는 한 건으로 센다. `대응`은 같은 상대 경로에서 `javax.X`가 사라지고 `jakarta.X`가 새로 생긴 서로 다른 이름 쌍이다. 이동·개명·와일드카드 전개는 추정하지 않는다.

| API | 제품 4.3.2 → Beta-2 | 대응 | 시험 4.3.2 → Beta-2 | 대응 |
| --- | ---: | ---: | ---: | ---: |
| `servlet` (HTTP·JSP 포함) | 63 → 72 | 36 | 29 → 34 | 21 |
| `annotation` | 12 → 11 | 9 | 94 → 105 | 74 |
| `validation` | 46 → 48 | 46 | 4 → 17 | 4 |
| `persistence` | 0 → 19 | 0 | 16 → 21 | 6 |
| `jws` | 8 → 8 | 8 | 0 → 4 | 0 |
| `xml.bind` | 2 → 2 | 2 | 0 → 6 | 0 |
| `xml.ws` | 5 → 6 | 5 | 1 → 2 | 1 |
| `mail` | 0 → 0 | 0 | 8 → 7 | 5 |
| `activation` | 0 → 0 | 0 | 0 → 0 | 0 |
| **위 API 합계** | **136 → 166** | **106** | **152 → 196** | **111** |
| Java SE `javax.sql` | 29 → 30 | — | 34 → 106 | — |
| Java SE `javax.xml` 계열 | 20 → 16 | — | 12 → 16 | — |
| 별도 API `javax.cache` | 0 → 0 | — | 0 → 3 | — |

- 전체 대응은 제품 52개·시험 89개 파일이다. Servlet 시험은 20개 → 21개 파일 중 13개에서 대응한다. 제품의 [HTMLTagFilter 원본](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/filter/HTMLTagFilter.java#L18-L19)과 [Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/filter/HTMLTagFilter.java#L18-L19)는 `servlet.*`와 `servlet.http.HttpServletRequest` 두 건이다. MVC 외에 접근 제어 인터셉터·Excel 뷰·웹서비스 서블릿도 바뀐다.
- `javax.sql.DataSource`, `javax.xml.parsers`와 `javax.xml.namespace.QName`은 그대로 둔다. 같은 `xml` 아래의 `bind`·`ws`와 구별한다. Beta-2 시험의 JCache는 Java SE나 Servlet 전환 건이 아니다. **`javax.` 일괄 치환은 부적합하다.**
- `import` 밖에서 직접 적은 전체 이름은 표와 별도다. 제품은 양쪽 0건, 시험은 4.3.2에서 Mail 1건, Beta-2에서 Mail 1·Persistence 1·Validation 8·JCache 3건이다. 주석·문자열·문자 리터럴·텍스트 블록은 제외했다. [4.3.2의 예외 이름 문자열](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/bind/exception/EgovRestExceptionHandler.java#L108)이 [Beta-2의 클래스 참조](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/bind/exception/EgovRestExceptionHandler.java#L190-L191)로 바뀐 사례는 대응 쌍에 들어가지 않는다.

## 의존성 선언과 WAR에서의 작동 조건

1. 4.3.2 루트와 Web 설정 부모의 Servlet API 관리 버전은 각각 `javax.servlet-api` 4.0.1·3.1.0, Beta-2는 `jakarta.servlet-api` 6.0.0·5.0.0이다. 두 태그의 MVC 모듈은 Servlet·JSP API를 `provided`로 선언한다. [Boot 4.1 외부 WAR](https://docs.spring.io/spring-boot/4.1/system-requirements.html)는 **Java 17 이상·Servlet 6.1 이상**이 필요하다. Beta-2도 패키지명 일치만으로 이 조건을 입증하지 못한다.
2. Activation 참조 0건은 의존성 부재가 아니다. [Beta-2 루트](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L712-L714)는 `jakarta.activation:jakarta.activation-api` 2.1.4를, [Web 설정 부모](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.web.config.parent/pom.xml#L304-L311)는 같은 API와 `com.sun.activation:jakarta.activation`을 각각 2.0.1로 관리한다. 두 POM의 직접 관리 항목이지 실제 채택 버전이나 Mail 사용 증명이 아니다.
3. 필터의 활성화는 등록 경로와 설정으로 판정한다. 예를 들어 [Beta-2 logging 자동설정](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.logging/src/main/java/org/egovframe/boot/logging/EgovLoggingConfiguration.java#L44-L74)이 적용될 때 `org.egovframe.logging.enabled`와 하위 `request.enabled`는 미지정도 허용하지만 `trace.enabled`는 `true`여야 한다. 두 필터의 import를 세어 둘 다 동작했다고 판단하지 않는다.
4. 4.3.2는 필터·래퍼·태그·메서드 인자까지 Jakarta API로 다시 컴파일하고, 두 계열 모두 배포 서술자·필터 매핑·실제 해결된 의존성을 대조한다. 컨테이너 제공 API를 WAR의 `WEB-INF/lib`에 중복 포장하지 않는다. [전환 시험](../verification/transition/README.md)의 외부 컨테이너 기동·요청 결과와 대상 앱의 실제 등록·실행 기록은 이 소스 계수와 구분한다.

## 재현

저장소 루트에서 두 커밋이 든 로컬 Git 객체 저장소를 사용한다. [대조기](../tools/servlet_migration.py)는 [릴리스 원장](../artifacts/releases.csv)과 고정 커밋을 확인하고 일회용 경로에 푼 파일별 Git blob·실행 비트와 루트 POM SHA-256을 대조한다. Java 소스를 실행하지 않는다.

```sh
mkdir -p build/phase11/26
GIT_NO_LAZY_FETCH=1 mise exec python@3.12.16 -- python -m tools.servlet_migration \
  --objects build/phase5/runtime/objects.git > build/phase11/26/migration.json
mise exec python@3.12.16 -- python -m unittest discover -s tests -p test_servlet_migration.py
```

`line43`·`line51`의 `main`·`test` 아래 `families`가 집계, `paths`가 파일별 선언과 본문 참조다. `changed`에는 대응한 옛 이름만 남긴다. 없는 항목은 0건이다. 원본 대조·수집 오류는 종료 2다. 종료 0은 대조 완료이지 컴파일·배포 성공이 아니다. 두 고정 소스의 어휘 단위 조사로서 Java 유니코드 이스케이프 전처리, 타입 해석, 생성 소스·설정 파일·리플렉션 분석을 하지 않는다.
