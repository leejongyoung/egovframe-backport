# macOS Intel 원본 전체 시험

[Original runtime tests](../../../.github/workflows/native.yml)의 `Original / macos / line43`과 `Original / macos / line51`은 [2026-12-29 호스팅 실행](../../../contribution/phase10.md)에서 모두 `sandbox-exec`을 적용하고 시험 집계까지 마쳤지만 Maven은 실패했다. 로컬 Apple Silicon 결과나 [공통 회귀 시험](../../platform.md)과 합산하지 않는다. 제출·배포 보류(HOLD)는 유지한다.

| 작업 | 원본 커밋 | 시험 JVM | 확인할 자료 |
| --- | --- | --- | --- |
| `line43` | 4.3.2 · `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9` | Temurin 8 | `original-macos-line43-<시도 번호>` |
| `line51` | 5.1.0-Beta-2 · `617153f5854ed707b93a3783f2b95743035460b1` | Temurin 17 | `original-macos-line51-<시도 번호>` |

## 격리 범위

- [GitHub 호스팅 러너 목록](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)과 [기본 환경 변수](https://docs.github.com/en/actions/reference/workflows-and-actions/variables) 확인일: 2026-12-29. 두 작업 모두 `macos-15-intel` 전용이다. [실행기](macos.py)는 `github-hosted`·macOS 15·`x86_64`가 아니거나 지정 경로가 러너 임시 폴더 밖으로 해석되면 중단한다. 개발자 계정에서 러너 환경 변수를 흉내 내 실행하지 않는다.
- 태그·원본 확인과 의존성 준비는 시험과 구별한다. 공통 실행기가 준비한 Maven 3.9.16으로 루트에서 `-o -fae clean test`를 실행한다. 원본의 기본 시험 선택을 유지하며 서비스 모듈을 빼거나 시험 설정을 교체하지 않는다. `-fae`도 선행 모듈 실패로 생긴 미실행을 없애지는 않는다.
- `-o`만으로 시험의 접속을 막을 수 없다. `/usr/bin/sandbox-exec`로 Maven과 자식 JVM의 발신·수신·바인딩을 금지한다. 루프백 DB도 예외가 아니다. 서비스나 포트를 열지 않고 방화벽 설정도 바꾸지 않는다. 정책 적용에 실패하면 격리 없이 재시도하지 않는다.
- 쓰기는 일회용 원본 사본·홈·임시 폴더·Maven 저장소와 `/dev/null`에만 허용한다. Maven 시작 설정 스크립트를 생략하고 공통 실행기의 전용 홈과 JVM 옵션을 넘긴다. 표준 출력·오류는 부모가 새로 연 하나의 바이너리 로그에 기록한다. 이 정책은 모든 파일 **읽기**를 막는 장치가 아니므로 개인 자료가 있는 장비를 사용하지 않는다.

## 결과 확인 순서

1. Actions의 작업 설정에서 이미지와 CPU를 확인한다. 같은 실행·같은 시도의 `revision.json`에서 `GITHUB_SHA`(검증 저장소), 원본 커밋, `RUNNER_OS=macOS`, `RUNNER_ARCH=X64`, `LINE`을 대조한다. `work/result.json`의 실행 결과와 함께 보며, 아티팩트 보관 기간은 14일이다. 로그·XML·로컬 경로·캐시를 공개하지 않는다.
2. `macOS: sandbox-exec, deny outbound/inbound/bind, disposable writes only`는 정책을 적용한 셸에 진입했음을 나타낸다. 시험 통과나 외부 접속 실험의 결과가 아니다. 표시가 없으면 먼저 준비 단계 실패·러너 종류·임시 경로·격리 도구 실행 오류·작업 취소를 구분한다. 결과가 없으면 0건 통과가 아니라 미수집이다.
3. 오프라인 아티팩트 누락은 캐시 준비 문제다. 시험 중 망을 열지 말고 준비 단계를 점검한다. `Operation not permitted`는 파일 쓰기나 소켓 제한일 수 있다. [DB·URL 의존 시험](../tests43.md#서버와-파일-격리), [기존 5.1 계열 시험 범위](../line51.md)와 구별해 해당 모듈과 실패 단계를 확인한다. 접속 오류는 서비스 호환성 판정이 아니며, 기존 DB에 연결해 재현하지 않는다.
4. Maven 종료 상태와 프로젝트별 성공·실패·생략, 시험 통과·실패·오류·건너뜀·미실행을 분리한다. 컴파일 실패나 하위 모듈 생략을 시험 통과로 세지 않는다. 한 계열의 성공으로 다른 계열이나 Apple Silicon 지원을 판정하지 않는다.
