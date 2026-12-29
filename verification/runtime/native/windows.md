# Windows Server 2025 원본 전체 시험

[Original runtime tests](../../../.github/workflows/native.yml)의 `Original / windows / line43`과 `Original / windows / line51`을 **각각 새 GitHub 호스팅 VM**에서 실행한다. [Windows 전용 5건](../windows/README.md)의 과거 결과와 이번 전체 시험은 별개다. 기존 5건으로 전체 성공을 추정하거나 이번 집계에 더하지 않는다. 제출·배포 **HOLD**는 유지한다.

| 작업 | 고정 원본 | 시험 JVM | 판독 시 주의점 |
| --- | --- | --- | --- |
| `line43` · 4.3.2 | `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9` | Temurin 8 | [기존 원본 집계](../tests43.md)의 validation 클래스 누락, 선행 실패에 따른 미실행과 서비스·외부 조회 오류를 구분한다. validation JAR이나 시험 수정안을 넣지 않는다. |
| `line51` · 5.1.0-Beta-2 | `617153f5854ed707b93a3783f2b95743035460b1` | Temurin 17 | [기본 시험](../line51.md)에서 원본 POM이 생략한 모듈과 OS 조건에 따른 메서드 건너뜀을 구분한다. Windows 전용 메서드 실행 여부는 해당 실행의 기록으로만 판단한다. |

**전체**는 원본 루트에서 모듈·메서드를 선별하지 않고 Maven 3.9.16으로 `-o -fae clean test`를 요청한다는 뜻이다. 모든 프로젝트가 시험 단계에 도달하거나 모든 시험이 통과한다는 뜻은 아니다. 태그·커밋·파일·루트 POM 검증, Maven 검증과 전용 캐시 준비는 공통 절차를 따른다. 온라인 준비 단계에서는 시험을 실행하지 않는다. 개인 PC·자체 호스팅 러너에서 같은 명령을 직접 실행하지 않는다.

## 시험 격리

- [Windows 실행기](windows.py)는 공통 워크플로가 임시 드라이브 루트에 만든 짧은 전용 경로 안의 원본·Maven·홈·저장소·임시 폴더·로그만 허용한다. `cmd.exe`의 AutoRun과 지연 확장, Maven 사용자 시작 스크립트를 끈다. 지정 JDK와 Windows 시스템 경로만 검색하며 공백이 있는 인수는 인용한다.
- `-o`는 Maven의 저장소 접근만 제한한다. 호스팅 이미지의 Visual C++ x64와 Windows SDK로 임시 실행기를 만들고 Windows Filtering Platform(WFP)의 **동적 세션**에서 지정 JDK의 `java.exe`, `javac.exe`, 있는 경우 `javaw.exe`와 내장 JRE의 Java 실행 파일에만 필터를 붙인다. IPv4·IPv6의 소켓 바인드와 송신 연결을 모두 차단하며 루프백도 예외로 두지 않는다. 기존 DB·서비스의 상태를 바꾸거나 접속해 보지 않는다.
- JVM이 Windows 이름 확인 서비스로 외부 조회를 넘기지 않도록 JDK 17은 `localhost`만 있는 전용 hosts 파일을 쓴다. JDK 8은 Java DNS 공급자 하나만 사용하는지 확인하고 그 공급자의 소켓도 같은 필터로 차단한다. 시스템 hosts와 DNS 설정은 바꾸지 않는다.
- 같은 세션에서 시험 전에 JVM이 루프백 임의 포트에 **바인드만** 시도한다. `listen`·`connect`는 하지 않는다. 바인드가 성공하거나 격리 준비에 실패하면 Maven을 시작하지 않는다. 일시 정지 상태로 만든 자식은 종료 시 하위 프로세스까지 정리하는 Windows Job Object에 넣은 후 실행한다. 작업 핸들을 닫은 뒤 동적 세션을 닫으면 전용 필터가 사라진다. 비정상 종료 시에도 세션과 마지막 작업 핸들의 수명에 묶인다. 영구 방화벽 규칙을 만들거나 프로필을 변경하지 않는다.
- 이는 고정된 원본과 지정 JVM을 위한 통제다. 임의의 다른 실행 파일이나 호스트 파일 시스템 전체를 격리하는 장치는 아니다. 기존 DB가 있는 환경, 다른 JDK로 분기하는 빌드, 임의 코드의 실행에는 사용하지 않는다.

## 증거와 진단

1. 같은 실행·시도의 `original-windows-line43-시도번호`, `original-windows-line51-시도번호`에서 각각 `revision.json`의 `RUNNER_OS=Windows`, `RUNNER_ARCH`, `GITHUB_SHA`, 원본 `commit`과 작업 로그의 실제 러너 이미지·JDK를 대조한다. 서로 다른 시도의 결과를 합치지 않는다.
2. 작업 로그의 `Windows: dynamic WFP IPv4/IPv6, JVM bind denied, job and session closed`는 사전 확인과 종료 정리가 끝났다는 뜻이다. **시험 성공 표시는 아니다.** `result.json`의 Maven 종료 코드와 리액터·시험 집계를 함께 판독한다. 격리 확인이나 요약이 없으면 전체 결과는 미확인으로 둔다. 원시 바이너리 병합 로그, 시험 XML, 개인 경로와 캐시는 게시하지 않는다.
3. `vswhere`·`cl` 오류는 이미지의 Visual C++ x64·Windows SDK, `Fwpm*` 오류는 Base Filtering Engine과 동적 필터 생성 권한, `AssignProcessToJobObject`는 러너의 중첩 작업 허용 여부를 확인한다. `JVM isolation probe` 오류는 선택한 JDK·이름 확인 공급자와 바인드 거부 여부부터 확인한다. 격리를 풀어 재시도하지 않는다.
4. 오프라인 플러그인·의존성 누락은 캐시 준비 문제로 구분한다. DB 연결, 외부 URL·스키마 조회, 소켓을 쓰는 라이브러리의 초기화 실패는 기록에 남기되 서비스가 있는 환경의 제품 회귀로 단정하지 않는다. 경로 길이·드라이브·줄바꿈 차이는 새 VM의 원본 파일 해시와 전용 경로부터 확인한다.

**확인 범위(2026-12-29):** 로컬에서 공백 경로 인용, 셸 확장 인수·비 Windows 환경 거부를 확인했다. 네트워크를 끈 일회용 Linux 컨테이너의 Temurin 8·17에서 사전 확인 코드를 컴파일하고 바인드 차단이 없으면 거부함을 확인했다. [호스팅 Windows 실행](../../../contribution/phase10.md) 두 건은 모두 SDK 빌드, 동적 WFP 적용, 바인드 거부, 작업·세션 종료와 시험 집계를 확인했지만 Maven은 실패했다.

근거(2026-12-29 확인): GitHub [Windows 2025 이미지](https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-Readme.md)·[러너 변수](https://docs.github.com/en/actions/reference/workflows-and-actions/variables), Microsoft [동적 세션](https://learn.microsoft.com/en-us/windows/win32/api/fwpmu/nf-fwpmu-fwpmengineopen0)·[응용 프로그램 식별](https://learn.microsoft.com/en-us/windows/win32/api/fwpmu/nf-fwpmu-fwpmgetappidfromfilename0)·[ALE 계층](https://learn.microsoft.com/en-us/windows/win32/fwp/ale-layers)·[필터 등록](https://learn.microsoft.com/en-us/windows/win32/api/fwpmu/nf-fwpmu-fwpmfilteradd0)·[Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects), OpenJDK [8 이름 확인](https://github.com/openjdk/jdk8u/blob/master/jdk/src/share/classes/java/net/InetAddress.java)·[8 DNS 공급자](https://github.com/openjdk/jdk8u/blob/master/jdk/src/share/classes/sun/net/spi/nameservice/dns/DNSNameService.java)·[17 hosts 파일](https://github.com/openjdk/jdk17u/blob/master/src/java.base/share/classes/java/net/InetAddress.java).
