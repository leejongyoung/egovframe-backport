# Beta-2 · 기본 시험과 서비스 모듈의 분리 실행

**2026-12-29 · HOLD.** [Beta-2 태그](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)를 두 번 추출했다. Linux arm64, JDK 17, Maven 3.9.16에서 시험했다. 각 사본의 Maven은 성공했지만 하나의 원본 전체 통과로 합산하지 않는다.

| 새 사본 | 범위 | XML | 통과 / 사례 | 실패·오류 | 건너뜀 |
| --- | --- | ---: | ---: | ---: | ---: |
| `default` | 34개 프로젝트, [외부 URL 대신 같은 내용의 로컬 입력](../controls/beta-offline-io.md)만 적용 | 374 | 3,099 / 3,104 | 0 | 5 |
| `services` | 선택한 네 모듈과 선행 모듈 포함 7개 프로젝트 | 45 | 200 / 200 | 0 | 0 |
| 위 `services`의 부분집합 | 서비스 모듈만, 선행 시험 제외 | 6 | 37 / 37 | 0 | 0 |

기본 사본의 다섯 건은 Windows 전용 파일 시험이다. 이와 별도로 네 모듈의 POM이 `skipTests=true`로 실행을 끈다. 서비스 사본은 그 네 설정만 `false`로 바꿔 `-pl … -am`으로 실행한다. 원본 Java의 클래스·메서드 목록과 XML이 일치했다. `psl.data.mongodb` 3건, `psl.reactive.mongodb` 1건, `psl.reactive.cassandra` 5건, `psl.reactive.redis` 28건이다. 서비스별 설정 시험도 포함하므로 37건 모두가 실제 DB 왕복이라는 뜻은 아니다.

## Phase 12 · 21 서비스만 재실행

저장소 루트에서 [격리 실행 이미지](../container/README.md), [서비스용 로컬 이미지](../services/README.md), 보존한 `build/phase5/runtime/objects.git`, 읽기 전용 Maven 캐시 `build/phase7/maven51`, `build/phase9/12/line51-arm64.iid`가 필요하다. Docker의 로컬 Unix 소켓과 일반 계정에서 [실행기](run.sh)를 호출한다.

```sh
bash verification/runtime/beta-services/run.sh --services-only
```

기본 시험은 네트워크 없이 실행한다. 서비스 시험은 MongoDB·Redis·Cassandra의 준비를 확인하고 외부망 없는 별도 컨테이너의 루프백에서만 실행한다. 호스트에 포트를 게시하지 않는다. 정상 종료와 신호 수신 때 이 실행에서 만든 컨테이너만 정리한다.

매번 `build/phase12/21/services-*/`에 새 사본을 만든다. 서비스 데이터는 임시 메모리 파일 시스템에만 둔다. [MongoDB](../services/mongodb.sh)·[Redis](../services/redis.sh)·[Cassandra](../services/cassandra.sh)의 고정 이미지와 초기화 절차는 4.3.2와 공유하되 제품과 시험 소스는 Beta-2 태그에서 추출한다. `inputs`의 커밋·실행 이미지 ID·이름 접두사, `network.before`와 `network.after`의 서버 ID·망·포트·이미지 일치, `cleaned`의 정리 확인을 함께 본다.

[판독기](report.py)는 `expected.json`과 `services/`의 `maven.status`, `maven.log`, Surefire XML을 대조한다. `results.json`의 `scope=services`에서 `totals`는 선행 모듈 포함, `service_totals`는 네 모듈만이다. 모듈별 `case_ids`에 중복·누락·예상 밖 사례가 있거나 건너뛴 경우도 미통과다. **종료 0은 이 범위만 통과**이며 기본 시험은 실행하지 않는다. 종료 1은 시험·준비 실패 등을 포함하며 판독 오류·중단 등 다른 비정상 종료도 통과가 아니다. 원시 로그·XML은 제출하지 않는다.

인자 없이 실행하면 기본 사본도 따로 준비한다. 위 표는 이전 `build/phase11/16/services-*/` 기록으로, 기본 사본의 `partial`과 `pom_skips` 때문에 엄격 종료 **1**이었다.
