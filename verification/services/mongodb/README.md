# MongoDB 7 · 실행환경 5.1.0-Beta-2 저장소 연동

2026-12-29 KST에 macOS arm64, Temurin 17.0.21.1, Maven 3.9.16에서 **동기 2건·리액티브 2건 통과**를 확인했다. 실패·오류·건너뜀은 모두 0건이다. 로컬 `mongo:7`은 MongoDB `7.0.50`이었고 이미지 다이제스트는 `sha256:2e7d41a1f44c2298ee549ab9be485f1e09fc80864b39d55b2a738d7bd8651208`이었다. 태그가 가리키는 이미지는 바뀔 수 있다.

[Beta-2 커밋](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)의 루트 POM과 `EgovMongoDbRepository`, `EgovReactiveMongoDbRepository` 소스를 복사해 SHA-256을 대조한 뒤 별도 [Maven 프로젝트](pom.xml)에서 컴파일한다. 버전은 부모 POM의 관리 값을 쓴다. 원본의 시험 생략 설정을 바꾸지 않는다. **[기본 빌드](../../runtime/line51.md)에서 빠진 원본 시험을 실행한 결과가 아니라 [별도 연동 시험](src/test/java/org/egovframe/backport/MongoServiceTest.java)이다.**

## 실행

저장소 루트에서 Bash, `shasum`, Python 3.12, JDK 17, Maven 3.9.16, 로컬 Docker 엔진과 `mongo:7` 이미지가 필요하다. 이미지가 없으면 먼저 `docker pull mongo:7`로 준비한다. [실행기](run.sh)는 이미지를 내려받지 않는다.

```bash
export JAVA_HOME=$(python3 -m tools.jdks --home 17)
export PATH="$JAVA_HOME/bin:$PATH"
bash verification/services/mongodb/run.sh
```

- 기본 입력은 `build/phase8/05/source51`이다. 원본 `target`이나 기존 JAR은 사용하지 않는다. 소스가 없다면 다음처럼 Git 저장소에서 고정 커밋의 세 파일만 읽을 수 있다.

  ```bash
  mkdir -p build/phase9/21
  git init --bare -q build/phase9/21/runtime.git
  git -C build/phase9/21/runtime.git fetch --no-tags --depth=1 \
    https://github.com/eGovFramework/egovframe-runtime.git refs/tags/v5.1.0-Beta-2
  EGOV_RUNTIME_GIT=build/phase9/21/runtime.git bash verification/services/mongodb/run.sh
  ```

- Maven은 [공통 설정](../../web-sample/settings.xml)으로 Central과 센터 저장소를 조회한다. `build/phase9/21/repo` 대신 `EGOV_MAVEN_REPO`로 쓰기 가능한 전용 캐시를 지정할 수 있다. 관측 시 `build/phase8/05/repo`의 복사본을 썼다. 빈 캐시에서의 다운로드를 검증한 결과는 아니다.
- 매번 `build/phase9/21/run.*/mongodb`에서 `MongoServiceTest`만 실행한다. `target/surefire-reports/TEST-org.egovframe.backport.MongoServiceTest.xml`의 시험 이름 네 개와 실패·오류·건너뜀 0건을 확인한 다음 서버의 문서를 독립 조회한다. Maven 성공만으로 통과하지 않는다. 원본·캐시·XML은 제출하지 않는다.

## 확인한 동작

| 경로 | 검증 |
| --- | --- |
| `syncCrud`, `reactiveCrud` | 각각 ID 1·2로 한글 문서를 등록하고 목록을 읽었다. 수정 시 반환한 변경 전 값과 반대편 클라이언트로 읽은 변경 후 값을 대조했다. 삭제한 문서와 삭제 후 부재도 확인했다. |
| `syncDuplicate`, `reactiveDuplicate` | 각각 ID 3·4를 같은 키와 다른 제목으로 다시 등록했다. 동기 예외와 리액티브 오류 신호가 모두 `DuplicateKeyException`이며, 다른 클라이언트로 읽은 원본이 유지됐다. |
| JVM 종료 후 `mongosh` | `verification.entries`에 `3: 동기 원본`, `4: 리액티브 원본` 두 건만 남았다. 삭제한 ID 1·2는 없었다. |

전용 컨테이너의 27017을 `127.0.0.1`의 임의 포트에만 연결한다. 두 Spring Data 팩터리는 시험 종료 시 클라이언트를 닫고 실행기는 성공·실패 시 해당 컨테이너와 익명 볼륨을 제거한다. eGovFrame의 연결 팩터리, 인증·복제·재기동 후 내구성이나 센터 배포 JAR의 동일성을 검증한 것은 아니다.
