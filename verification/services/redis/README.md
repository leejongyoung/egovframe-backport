# Redis 실제 서버 연동 · 5.1.0-Beta-2

**2026-12-29 KST · macOS arm64에서 3건 통과, 실패·오류·건너뜀 각 0건.** [실행환경 태그의 커밋 `617153f5`](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1/Persistence/org.egovframe.rte.psl.reactive.redis)에서 `EgovRedisConfiguration`과 `EgovRedisRepository`를 컴파일했다. Spring이 관리하는 연결 팩터리로 Redis 7.4.12에 인증해 데이터를 읽고 썼다. 컨테이너 안의 `redis-cli`와 양방향으로 값을 대조한 뒤 `DBSIZE`는 0이었다.

## 재현

저장소 루트에서 Bash, Git, tar, Python 3.12, JDK 17, Maven 3.9.16, 로컬 Docker를 사용한다. Docker에서 이 저장소의 작업 경로를 읽기 전용으로 연결할 수 있어야 한다.

```bash
export JAVA_HOME=$(python3 -m tools.jdks --home 17)
export PATH="$JAVA_HOME/bin:$PATH"
bash verification/services/redis/run.sh
```

- [실행기](run.sh)는 `build/phase5/runtime/objects.git`이 없으면 임시 저장소로 공식 태그를 받아 커밋을 대조한다. 다른 로컬 Git 저장소를 쓰려면 해당 커밋이 있는 경로를 `EGOV_RUNTIME_GIT`으로 지정한다. 체크아웃한 파일이나 기존 `target`은 쓰지 않는다.
- 기본적으로 임시 Maven 저장소와 [Central·센터 설정](../../web-sample/settings.xml)을 사용한다. 재사용하려면 `EGOV_MAVEN_REPO`에 쓰기 가능한 전용 저장소의 절대 경로를 지정한다. 관측 시에는 `build/phase8/05/repo`의 별도 복사본에 `MAVEN_ARGS=-o`를 적용했다. 첫 실행에는 준비되지 않은 Git 객체·Maven 의존성·Docker 이미지를 받을 네트워크가 필요하다.
- `redis:7-alpine`의 다이제스트 `sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe`를 사용한다. 호스트의 `127.0.0.1`에 Docker가 임의 포트를 배정한다. 임시 인증 파일과 메모리 전용 데이터 영역을 사용하며, 일반 종료·오류·중단 시 해당 컨테이너와 임시 입력을 삭제한다.

## 판독

[별도 시험](RedisServiceTest.java) 전에 `redis-cli`가 기록한 이번 실행의 식별자를 저장소로 읽는다. 시험 후에는 저장소가 바꾼 한글 값을 `redis-cli`로 확인하고 마지막 키를 지운다.

| 시험 | 확인한 동작 |
| --- | --- |
| 조건부 저장·수정·삭제 | 없는 키 갱신 거절, 중복 삽입 거절과 기존 값·만료 시간 유지, 교체 전후 한글 값, 연속 삭제 결과 1·0과 재조회 시 값 없음 |
| 목록 | 앞쪽 삽입 순서, 인덱스 조회·수정, 중복 2개 삭제와 남은 항목, 전체 삭제 후 길이 0 |
| 서버 오류 | 문자열 키에 목록 항목을 추가하면 Redis가 `WRONGTYPE`을 반환함. 다른 예외로 통과하지 않으며 원래 값 보존과 삭제도 확인 |

`build/phase9/22/run.*/redis/target/surefire-reports/`에 실행별 결과가 남는다. **종료 코드 0과 마지막 서버 대조 메시지까지** 확인한다. Maven 성공이나 XML만으로는 마지막 대조를 보장하지 않는다. 원본 XML에는 로컬 경로 등이 포함되므로 공유하지 않는다.

관측 환경은 Temurin 17.0.21.1, Maven 3.9.16, Spring Framework `6.2.19-egov.2`, Spring Data Redis `3.5.13`, Reactor Core `3.7.19-egov.2`, Lettuce `6.8.2.RELEASE`였다. 임시 사본에서 Redis 모듈의 `skipTests`만 해제하고 선행 모듈과 함께 `test`까지 실행했다. Maven 버전 `5.1.0`은 정식판 출처를 뜻하지 않는다. [기본 원본 시험이나 설정 시험 4건](../../runtime/line51.md#원본-pom에서-제외한-설정-시험-8건)과 합산하지 않는다. 단일 노드의 저장소 동작을 확인한 것이며 재기동 후 복구, 디스크 영속성, TLS·클러스터는 시험하지 않았다.
