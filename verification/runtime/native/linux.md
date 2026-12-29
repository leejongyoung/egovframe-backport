# Linux 원본 전체 시험 · Ubuntu 24.04

[Original runtime tests](../../../.github/workflows/native.yml)의 `Original / linux / line43`과 `Original / linux / line51`은 서로 다른 GitHub 호스팅 VM에서 실행한다. **전체**는 원본 루트에서 모듈·시험을 따로 고르지 않는다는 뜻이다. 선행 실패로 실행되지 않은 모듈이나 원본 POM에서 생략한 시험까지 통과했다는 뜻이 아니다.

| 작업 | 원본 커밋 | JVM | 비교할 기존 관측 |
| --- | --- | --- | --- |
| `line43` · 4.3.2 | `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9` | Temurin 8 | [Linux arm64 원본](../tests43.md)의 validation 클래스 누락, 서비스 부재·외부 조회·스키마·홈 경로 관련 실패, Excel 미실행 |
| `line51` · 5.1.0-Beta-2 | `617153f5854ed707b93a3783f2b95743035460b1` | Temurin 17 | [기본 시험](../line51.md)의 POM 생략 범위와 Windows 전용 건너뜀 |

기존 관측은 이번 호스팅 VM의 실적이나 성공 조건이 아니다. 원본 소스·시험 설정을 바꾸거나 validation JAR을 보충하지 않는다. 별도 서비스 대조군, Windows 선별 실행, 시험을 생략한 패키징 결과를 더하지 않는다.

## 격리 경계

1. 워크플로에서 태그·커밋·파일·루트 POM과 Maven 3.9.16 배포본을 확인하고 공통 실행기가 의존성을 준비한다. 이 준비 단계와 실제 시험을 구분한다. 시험 명령은 전용 저장소로 `-o -fae clean test`를 실행한다. `-o`만으로는 Java 시험 코드의 통신을 막지 못한다.
2. [Linux 실행기](linux.py)는 GitHub 호스팅 Ubuntu 24.04의 일반 사용자만 허용한다. 원본 작업 경로, Maven, 홈, 임시 경로와 로그 폴더는 해당 작업의 `RUNNER_TEMP` 아래에 둔다. `sudo -n`은 `unshare --net`과 전용 IPC·PID·마운트 공간을 만들고 초기화하는 데만 쓴다. 기존 네트워크·마운트 공간과 다른지 확인한 뒤 새 공간의 `lo`만 올린다. 호스트 인터페이스·방화벽은 바꾸지 않는다.
3. 마운트 전파는 `private`으로 고정한다. `/run`, `/tmp`, `/var/tmp`에 새 tmpfs를 씌워 통상적인 DB·DNS·Docker 파일 소켓도 보이지 않게 한다. 호스트의 `localhost`와 시험의 `localhost`는 다르다. 포트를 게시하거나 기존 DB·외부 서버에 접속해 차단 여부를 시험하지 않는다. 이는 고정된 원본 시험용이며 호스트 파일 전체를 숨기는 샌드박스는 아니다.
4. `setpriv`로 원래 UID·GID로 돌아가고 보조 그룹과 모든 capability를 버리며 `no_new_privs`를 설정한다. 비특권 단계에서 `/proc/self/status`와 `/proc/net/dev`로 권한과 `lo` 단독 구성을 확인한다. 그 뒤에만 격리된 홈·임시 경로, `JAVA_HOME`, `PATH`, `JAVA_TOOL_OPTIONS` 등 필요한 환경을 전달한다. Maven과 Surefire는 root로 실행하지 않는다. 실패 시 일반 네트워크로 재시도하지 않는다.

## 증거와 오류 판독

- 작업 로그의 `Linux: private net/mount, loopback only, runner uid/gid, no capabilities, no_new_privs`는 **시험 시작 전 격리 검사**가 통과했다는 표시다. Maven 종료 후 공통 실행기에 실제 종료 코드를 돌려준다. 이 표시만으로 시험 실행·성공을 인정하지 않는다.
- 같은 실행·시도의 `original-linux-line43-시도번호`와 `original-linux-line51-시도번호`에서 `revision.json`의 `RUNNER_OS`, `RUNNER_ARCH`, `GITHUB_SHA`, 원본 `commit`을 확인하고 `result.json`의 실제 판정을 각각 읽는다. 요약이 없거나 리액터·XML 집계가 끝나지 않았다면 미확인으로 둔다. 원시 병합 로그·시험 XML·홈·캐시는 업로드하지 않는다. 제출·배포 **HOLD**는 그대로다.
- `sudo/unshare`는 호스팅 러너 종류·비대화식 sudo·커널 네임스페이스 허용 여부, `ip link`는 iproute2와 루프백 초기화, `tmpfs`는 전용 마운트 허용 여부부터 확인한다. `setpriv/격리 검사`는 util-linux, 사용자·그룹과 capability, `/proc`과 인터페이스 목록을 확인한다. 문제를 피하려고 root로 시험하거나 호스트의 보안 설정을 완화하지 않는다.
- 격리 후 오프라인 플러그인·의존성이 없으면 캐시 준비 문제와 제품 시험 실패를 구분한다. 외부 주소 조회나 DB 연결 실패는 해당 시험의 실패로 남기되 서비스가 있는 환경의 회귀로 단정하지 않는다. 새 전용 VM에서 같은 검토 리비전으로 재실행하고 이전 결과를 덮어쓰지 않는다.

**확인 범위(2026-12-29):** 로컬의 통신이 차단된 일회용 Debian 컨테이너에서 비특권 검사 단계가 공백·따옴표가 있는 홈과 Java 옵션 및 자식 종료 코드 17을 보존하고, capability 상한이 남으면 자식 실행을 거부함을 확인했다. [호스팅 Ubuntu 실행](../../../contribution/phase10.md) 두 건은 모두 전용 네임스페이스·루프백·권한 제거를 확인하고 시험 집계까지 마쳤지만 Maven은 실패했다.

근거(2026-12-29 확인): GitHub [호스팅 러너와 sudo](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), [기본 환경 변수](https://docs.github.com/en/actions/reference/workflows-and-actions/variables), Ubuntu 24.04 [unshare(1)](https://manpages.ubuntu.com/manpages/noble/en/man1/unshare.1.html)·[setpriv(1)](https://manpages.ubuntu.com/manpages/noble/en/man1/setpriv.1.html), Linux [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html).
