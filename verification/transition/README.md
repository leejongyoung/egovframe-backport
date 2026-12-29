# 공개 Boot BOM 전환 시험

[정적 대조](../../compatibility/upgrade.md)에서 확인한 공개 Boot 4.1.3·4.1.4를 **같은 소비자 소스**에 한 번씩 적용한다. 4.3.2·5.1.0-Beta-2용 `-egov.2` BOM을 바꾸거나 센터 스타터를 배포하지 않는다. 이 결과는 공개판에서 기능을 사용할 수 있는지에 대한 근거다. 기존 앱을 변경 없이 이전할 수 있다는 판정이 아니다.

| 소비자 | 비교 범위 |
| --- | --- |
| [consumer](consumer/) | Boot 기동과 Framework·Security·Integration의 실제 선택 버전 |
| [jdbc](jdbc/) | JDBC 모듈·자동설정 이동 및 데이터베이스 동작 |
| [access](access/) | Security 클래스의 소속 JAR과 접근 제어 API |
| [auth](auth/) | 로컬 사용자 인증과 역할별 접근 결과 |
| [messaging](messaging/) | 메시지 전달과 오류 처리 |

## 기존 소비자 27건을 그대로 컴파일하면

2026-12-29에 Temurin 17·Maven 3.9.16으로 [기존 공통 시험](../src/test/java/org/egovframe/backport/)을 복사하고 의존성만 바꿨다. 두 공개판 모두 `SecurityTest.java` 60·61·67행에서 `AuthenticatedAuthorizationManager`·`AuthorityAuthorizationManager`의 `check`를 찾지 못했다. **버전만 올리는 안은 컴파일 미통과**다.

별도 사본의 [전환 차이](public-api.patch)는 세 호출을 `authorize`로 옮기고, Framework가 아닌 Commons Logging 1.3.6의 `Log` 버전과 새 BOM·Jakarta 네임스페이스를 검사한다. 인가·거부·컨텍스트 복원 등 동작 단언을 빼지 않았다. 4.1.3과 4.1.4에서 각 27/27 통과했고 원래의 클래스·메서드 목록과 일치했다. 이 결과는 센터 스타터나 전체 실행환경 시험이 아니다.

[재컴파일 대조기](recompile.py)는 아래 실행으로 공개 BOM 캐시를 먼저 준비한 뒤 `python3 -m verification.transition.recompile --maven "$MAVEN_HOME" --online`으로 실행한다. 첫 실행 이후 `--online`을 빼면 오프라인 전용이다. `build/phase11/transition/recompile-*/`의 `unchanged.log`와 `adapted.log`를 버전별로 구분한다. 수정 사본이 모두 통과해도 원본 Java가 컴파일되지 않으면 종료 1이다. 준비·검증 오류는 2다.

## 실측 범위와 한계

2026-12-29 두 공개 Boot 조합에서 위 다섯 소비자는 각각 기동 2건, JDBC 2건, Access 3건, 로그인 2건, 메시지 3건으로 **12/12** 통과했다. 실패·오류·건너뜀은 없었다. JDBC는 H2의 커밋·롤백, 로그인은 실제 루프백 HTTP의 세션·로그아웃과 읽기 계정 저장 거절(403)·쓰기 계정 저장(204), 메시지는 인메모리 채널의 순서와 오류 분리를 확인했다. 다른 실행의 결과를 이 분모에 넣지 않는다.

- [Java 전환](java/run.py): 4.3.2의 23개 JAR을 유지한 다섯 조합에서 공통 Framework 시험은 각 7/7이었다. 새 Spring Core는 클래스 버전 61이라 Java 8의 상한 52를 넘는다. 소비자만 `--release 8`로 빌드해도 Java 8에서 실행할 수 없다.
- [네임스페이스 이전](../../compatibility/servlet-migration.md): 두 태그의 동일 경로에서 제품 106건·시험 111건의 선언 변경이 확인됐다. 그중 Servlet은 각각 36건·21건이다.
- [WAR](war/README.md): Tomcat 11.0.27과 11.0.30에서 각각 Servlet 6.1 한글 응답 200·미매핑 404를 확인했다. 두 번째 조합에서는 브라우저에서도 `서울`을 확인했다.
- [롤백](rollback/run.py): Boot 3.5.16 → 4.1.4 → 원래 3.5.16의 세 프로세스에서 입력·설정 해시, 영수증과 이력의 연속성을 대조했다. 원본 바이너리를 다시 사용한 시험이며 운영 데이터베이스의 하향 마이그레이션을 검증하지 않는다.
- [원본 접근 제어 기준](access/baseline.py)은 센터 4.3.2·Beta-2에서도 같은 소비자를 컴파일하고 실행했다. 공개판 Access JAR을 제외한 음성 대조와 [Boot JDBC 클래스 이동](jdbc/imports.py)은 별도다. 구독판·실제 기관 앱·기존 전체 스타터의 호환성은 여전히 미확인이다.

## 새 소비자 실행

저장소 루트에서 Python 3.12, JDK 17의 `JAVA_HOME`과 [검증한 Maven 3.9.16](../maven/README.md) 홈을 지정한다. 원격 조회가 필요한 최초 실행만 `--online`을 준다. 온라인은 Maven 의존성 조회를 허용한다는 뜻이며 `-o`는 JVM의 네트워크를 차단하는 옵션이 아니다.

```sh
python3 -m verification.transition.run --maven "$MAVEN_HOME" --online
python3 -m verification.transition.run --maven "$MAVEN_HOME" --consumer jdbc auth --boot 4.1.4
```

[실행기](run.py)는 사용자 홈·임시 폴더를 분리하고 Maven 배포본의 기본 설정과 `build/phase11/transition/public/repository`만 사용한다. 각 버전마다 [부모 POM](pom.xml)과 시험 소스를 새 경로에 복사해 `clean test`를 실행한다. 하나의 전용 저장소에 쓰므로 두 명령을 동시에 실행하지 않는다.

- 출력 첫 줄의 폴더에 버전별 로그·Surefire XML과 `results.json`을 보관한다. 공유하거나 커밋하지 않는다. Boot 및 Framework·Security·Integration BOM 원문은 [기록한 SHA-256](../../tools/upgrade_compatibility.py)과 대조한다. 전이 의존성 전체에 대한 출처 증명을 의미하지 않는다.
- 종료 0은 선택한 모든 조합에서 Maven 성공, JDK 17 XML과 실제 사례 존재, 실패·오류·건너뜀 0을 뜻한다. 종료 1은 개별 조합 미통과, 종료 2는 입력·수집 또는 대조 오류다. 다른 실행의 통과 수로 대체하지 않는다.
- [Java 세대 전환](java/), [Servlet 6.1 WAR](war/), [롤백](rollback/)은 각 시험의 JDK·패키징·복구 순서가 달라 별도로 실행한다.
