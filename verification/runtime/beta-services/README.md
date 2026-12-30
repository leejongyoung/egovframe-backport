# Beta-2 · 기본 시험과 서비스 모듈의 분리 실행

**2026-12-29 · HOLD.** [Beta-2 태그](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)를 두 번 추출했다. Linux arm64, JDK 17, Maven 3.9.16에서 시험했다. 각 사본의 Maven은 성공했지만 하나의 원본 전체 통과로 합산하지 않는다.

| Phase 13 보관 사본 | 범위 | XML | 통과 / 사례 | 실패·오류 | 건너뜀 |
| --- | --- | ---: | ---: | ---: | ---: |
| `default` | 34개 프로젝트, [외부 URL 대신 같은 내용의 로컬 입력](../controls/beta-offline-io.md)만 적용 | 374 | 3,099 / 3,104 | 0 | 5 |
| `services` | 선택한 네 모듈과 선행 모듈 포함 7개 프로젝트 | 45 | 200 / 200 | 0 | 0 |
| 위 `services`의 부분집합 | 서비스 모듈만, 선행 시험 제외 | 6 | 37 / 37 | 0 | 0 |

기본 사본의 다섯 건은 Windows 전용 파일 시험이다. 이와 별도로 네 모듈의 POM이 `skipTests=true`로 실행을 끈다. 서비스 사본은 그 네 설정만 `false`로 바꿔 `-pl … -am`으로 실행한다. 원본 Java의 클래스·메서드 목록과 XML이 일치했다. `psl.data.mongodb` 3건, `psl.reactive.mongodb` 1건, `psl.reactive.cassandra` 5건, `psl.reactive.redis` 28건이다. 서비스별 설정 시험도 포함하므로 37건 모두가 실제 DB 왕복이라는 뜻은 아니다.

## Phase 14 · 24 두 사본 실행 및 재판독

저장소 루트에서 [격리 실행 이미지](../container/README.md), [서비스용 로컬 이미지](../services/README.md), 보존한 `build/phase5/runtime/objects.git`, 읽기 전용 Maven 캐시 `build/phase7/maven51`, `build/phase9/12/line51-arm64.iid`가 필요하다. Docker의 로컬 Unix 소켓과 일반 계정에서 [실행기](run.sh)를 호출한다.

```sh
bash verification/runtime/beta-services/run.sh
```

`결과:`에 표시된 **이번 실행의 경로**를 아래 명령에 입력한다. 기본 시험의 건너뜀이 남아 있으면 두 사본의 Maven 성공과 정리 완료 후에도 실행기는 1로 끝난다. 이때도 [재판독](../beta-coverage.md#기본서비스-한-쌍-검사)을 따로 진행한다.

```sh
read -r run
mise exec python@3.12.16 -- python -B -m tools.beta_coverage --verify "$run"
```

원본 보관 경로는 `build/phase8/05`이며 `--baseline`으로 지정할 수 있다. 각 사본의 집계 `execution`과 모든 Surefire XML의 `egovframe.backport.execution`에는 같은 실행 접두사와 해당 범위(`:default` 또는 `:services`)가 있어야 한다. 서비스 선행 모듈도 검사한다. `--verify`는 실행 ID가 다르거나 일부 증빙·사례 ID가 빠지면 종료 2, 전건 실행·통과하지 않으면 1이다. 서비스만 확인하려면 `bash verification/runtime/beta-services/run.sh --services-only`를 쓴다. 이 결과만으로는 한 쌍을 재판독할 수 없다.

기본 시험은 네트워크 없이 실행한다. 서비스 시험은 MongoDB·Redis·Cassandra의 준비를 확인하고 외부망 없는 별도 컨테이너의 루프백에서만 실행한다. 호스트에 포트를 게시하지 않는다. 정상 종료와 신호 수신 때 이 실행에서 만든 컨테이너만 정리한다.

매번 `build/phase14/24/services-*/`에 새 사본을 만든다. 서비스 데이터는 임시 메모리 파일 시스템에만 둔다. [MongoDB](../services/mongodb.sh)·[Redis](../services/redis.sh)·[Cassandra](../services/cassandra.sh)의 고정 이미지와 초기화 절차는 4.3.2와 공유하되 제품과 시험 소스는 Beta-2 태그에서 추출한다. `inputs`의 커밋·실행 이미지 ID·이름 접두사, `network.before`와 `network.after`의 서버 ID·망·포트·이미지 일치, `cleaned`의 정리 확인을 함께 본다.

[판독기](report.py)는 `expected.json`과 `services/`의 `maven.status`, `maven.log`, Surefire XML을 대조한다. `results.json`의 `scope=services`에서 `totals`는 선행 모듈 포함, `service_totals`는 네 모듈만이다. 모듈별 `case_ids`에 중복·누락·예상 밖 사례가 있거나 건너뛴 경우도 미통과다. **종료 0은 이 범위만 통과**이며 기본 시험은 실행하지 않는다. 종료 1은 시험·준비 실패 등을 포함하며 판독 오류·중단 등 다른 비정상 종료도 통과가 아니다. 원시 로그·XML은 제출하지 않는다.

위 표는 Phase 13에서 실행한 `build/phase12/21/services-hBnrZkS3` 기록이다. 기본 사본의 `partial`과 `pom_skips` 때문에 엄격 종료 **1**이었다.

**2026-12-30 재실행.** 같은 명령으로 두 사본을 다시 실행했다(`build/phase14/24/services-ZOPRwX0y`). 기본 사본은 통과 3,099/3,104·XML 374·건너뜀 5(Windows 전용)로 위 표와 같다. 서비스 사본은 선행 모듈 포함 200/200·서비스 4개 모듈만 37/37(모두 MongoDB 3·Reactive MongoDB 1·Cassandra 5·Redis 28)으로 같은 표의 결과를 재현했다. 각 `results.json`의 `exit_code`는 0이고 `services` 범위에서 `case_ids`에 중복·누락이 없다. 기본 사본의 `partial`(건너뜀 5건) 때문에 전체 실행은 종료 1이며 판독(HOLD)은 그대로다.
