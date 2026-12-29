# 모아 업무포털 · 두 공개 Boot 판의 통합 대조

같은 업무 신청을 두 합성 계정으로 작성하고 승인한다. [Beta-2 스타터](../starters/README.md)의 기준 JAR 네 개를 담은 Boot **3.5.16**과 이행 사본 네 개를 담은 **4.1.4**에서 같은 포털 소스와 시험을 사용한다. 센터 BOM·실행환경 전체나 운영 애플리케이션이 아니다. **두 계열 모두 HOLD**다.

[실제 데스크톱·모바일 화면](screens/README.md) · [WAR별 의존성](../../../sbom/portal-dependencies.md) · [포장 명세](../../../sbom/portal.md) · [출처 관측서](../../../artifacts/portal-observation.md)

## 통합 실행 결과

| 공개 Boot | 외부 Tomcat | 같은 시험 메서드 | WAR 내장 JAR | 시험 경로에만 있는 JAR |
| --- | --- | ---: | ---: | ---: |
| 3.5.16 | 10.1.55 | 22/22 | 50 | 33 |
| 4.1.4 | 11.0.30 | 22/22 | 60 | 36 |

두 판에서 외부 컨테이너에 WAR를 배치하고 로그인한 뒤 배포를 해제하면 404가 나오고, 재배포 후에는 이전 세션을 거부했다. 별도 JVM에서 기준 → 이행 → 기준으로 돌아와 로그인과 기준 클래스·설정·의존성 해시 복귀를 확인했다. WAR에 포함된 라이브러리의 추가·제거·버전 변경은 합쳐서 57건이다. 두 WAR의 명세와 관측서를 각각 재계산해 대조했으나 별도 서명이 없어 서명 검증은 모두 거부됐다.

## 실행 순서

Python 3.12, [Maven 3.9.16](../../maven/README.md), JDK 17을 사용한다. 아래 명령은 저장소 루트 기준이다. `JAVA_HOME`·`MAVEN_HOME`은 설치 폴더, `STARTERS`는 [네 스타터를 모두 실행](../starters/README.md)한 `build/phase12/starters/run-…` 디렉터리다. 무수정 컴파일 미통과 기록은 그대로 두고, 기준·이행 패키징과 시험이 통과한 입력만 받는다.

```sh
python3 -m verification.transition.portal.run --maven "$MAVEN_HOME" --starters "$STARTERS" --online
```

- 최초 공개 Maven 의존성 준비에만 `--online`을 사용한다. 캐시가 있으면 이를 빼고 오프라인으로 실행한다. 초기화한 `build/phase13/portal/{baseline,migrated}/repository` 두 곳은 같은 시험용 좌표의 다른 바이트를 분리한다. 캐시를 동시에 갱신하거나 다른 실행의 스타터로 덮어쓰지 않는다.
- 첫 줄에 출력된 새 실행 폴더를 `RUN`으로 지정한다. 각 `portal/` 사본의 `maven.log`, `exit.txt`, `target/surefire-reports`, `target/portal-1.war`, `target/classpath.txt`는 내부용이다. 빌드·시험 미통과는 종료 1, 입력·근거 불일치는 2다. 미완성 실행은 기존 성공 기록으로 채우지 않는다.
- `--verify`는 원본 스타터 기록과 두 판의 소스·POM, Maven 및 JUnit 기록, WAR에 든 네 스타터의 바이트와 실제 앱 클래스·리소스를 다시 대조한다. 신뢰하는 로컬 실행만 사용한다. 출처 서명이나 임의 코드의 안전성 검사가 아니다.

```sh
python3 -m verification.transition.portal.run --verify "$RUN"
python3 -m verification.transition.portal.preview --run "$RUN" --phase migrated --port 8080
```

터미널에서 이번 실행에만 사용할 **시험용 비밀번호**를 입력한다. `http://127.0.0.1:8080/`에서 **신청 담당자**로 로그인해 업무 신청 → 제목 작성 → 신청하기를 선택한다. 로그아웃한 뒤 같은 비밀번호로 **승인 담당자**를 선택하고 신청함에서 해당 항목을 승인한다. 다시 신청자로 들어가 승인 완료 상태와 사용자 관리 메뉴가 없음을 확인한다. 공지 제목을 누르면 본문을 읽을 수 있다. `Ctrl+C`로 종료한다. 기준판은 `--phase baseline`으로 별도 기동한다.

미리보기는 검증한 실행의 컴파일 출력과 시험 클래스 경로로 시작한다. 두 판을 같이 열려면 서로 다른 포트를 지정한다. 브라우저 쿠키는 포트로 격리되지 않아 미리보기는 세션 쿠키 이름도 포트별로 나눈다. H2는 각 기동에만 존재한다. 두 판 사이에서 데이터를 이관하거나 실제 개인정보를 입력하지 않는다. 외부 WAR 시험은 이 미리보기와 달리 별도 서블릿 컨테이너에 최종 WAR를 배치한다. 시험 서버와 결과물을 외부에 공개하지 않는다.

다음 명령은 새 출력 파일을 지정해 실행한다. `parity`는 Maven·XML의 메서드와 의존성을, `rollback`은 실제 세 번의 JVM 기동과 계정 응답을 확인한다.

```sh
python3 -m verification.transition.portal.parity --run "$RUN" --output build/phase13/23/parity.json
python3 -m verification.transition.portal.rollback --run "$RUN" --output build/phase13/32/rollback.json
```

## 네 모듈을 함께 쓸 때

`Globals.Auth`에는 한 값만 넣는다. `session`은 Access 자동설정, `security`는 Security 자동설정을 선택한다. 이 예제에서는 Security가 로그인·세션·CSRF와 DB의 URL 정책을 맡는다. [애플리케이션 구성](src/main/java/org/egovframe/backport/portal/StarterBindings.java)이 실제 Access DAO와 조회 서비스를 같은 DB에 연결하고, 메뉴와 저장 요청은 로그인 때 받은 역할을 현재 DB 권한과 대조한다. 두 인증기를 동시에 켜거나 빈 덮어쓰기를 허용하지 않는다.

Logging은 요청별 추적 정보와 예외 처리 후 정리를, Crypto는 일회성 시험 설정과 기존 서비스의 한글 왕복을 확인한다. 신청 데이터의 암호화나 운영 키 관리 검증을 의미하지 않는다. [후보 판정](../../../contribution/candidate.md)은 무수정 컴파일 결과를 별도로 유지한다.
