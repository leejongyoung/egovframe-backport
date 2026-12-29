# 4.3.2 · Windows 조건부 시험 4건

`v4.3.2-Final`의 [EgovFilesSecurityTest 82–125행](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesSecurityTest.java#L82-L125)은 JUnit 4의 `Assume`으로 OS를 확인한다. 모듈은 `org.egovframe.rte.fdl.filehandling`이다. [Beta-2 선별 5건](README.md)과 달리 `EgovFilesTest`는 대상이 아니다.

```text
org.egovframe.rte.fdl.filehandling.EgovFilesSecurityTest#윈도우_드라이브_UNC_루트상대_경로는_차단된다
org.egovframe.rte.fdl.filehandling.EgovFilesSecurityTest#윈도우_드라이브_상대_경로는_기준_드라이브_기준으로_붙어_기준_안에_남는다
org.egovframe.rte.fdl.filehandling.EgovFilesSecurityTest#윈도우_ADS와_끝_공백은_경로로_해석되지_않아_거부된다
org.egovframe.rte.fdl.filehandling.EgovFilesSecurityTest#윈도우_예약_장치명은_거부된다
```

[대조군 #52474598740 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)의 Windows Server 2025에서 네 ID가 한 번씩 **4/4 통과**했다. Linux와 macOS에서는 같은 네 ID가 각각 건너뜀이었다. Windows의 파일 모듈 전체는 55/61이다. 나머지 다섯 건은 링크 관련 건너뜀이며 `FilehandlingServiceTest.testUserAuthentication` 477행에서 `FileSystemException`이 별도로 발생했다. 조건부 네 건이 성공했어도 이 모듈이나 빌드 전체가 통과한 것은 아니다.

[추가 진단 #52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)도 조건부 4/4였다. `testUserAuthentication`의 오류 스택은 `resolveFile` 분류다. 파일 생성 이전의 경로 해석과 드라이브 보존 여부를 먼저 비교한다. 인증 서버 접속이나 계정 문제의 증거는 없다.

## 실행과 격리

새 GitHub 호스팅 Windows Server 2025 x64 VM에서 [공통 준비](../native/README.md)와 [Windows 격리](../native/windows.md)를 적용한다. 원본 커밋과 시험용 변경 `file-home`·`offline-io`·`security-xsd`를 구분해 기록한다. 전용 캐시와 시험 제공자 준비 중에는 시험을 실행하지 않는다. 별도 홈·임시 폴더와 새 소스에서 Temurin 8·Maven 3.9.16으로 루트 `-o -fae clean test`를 한 번 실행한다. `-Dtest` 선별, OS 속성 변경, 조건 제거, 재시도는 하지 않는다.

`-o`만으로는 격리되지 않는다. 지정 JVM의 IPv4·IPv6 바인드와 송신을 루프백까지 막는 동적 WFP 세션, Java DNS 공급자 및 바인드 거부 확인이 필요하다. 격리 실패 시 중단한다. 기존 DB나 개인 PC에서 실행하지 않는다.

## 판독

같은 실행의 Maven 로그와 XML을 [리액터 기준](../tests43.md)으로 대조한 뒤, 작업 사본을 정리하기 전에 [사례 판독기](../native/cases.py)에 해당 소스 루트를 넘긴다. 다음은 **이미 생성한 XML만 읽는** 예다.

```bash
mise exec python@3.12.16 -- python -c 'import json,sys; from pathlib import Path; from verification.runtime.native.cases import collect; print(json.dumps(collect(Path(sys.argv[1]), "line43"), ensure_ascii=False, indent=2))' "$SOURCE"
```

- 같은 실행·시도의 Windows 기록, Java 8, 위 네 ID가 각 한 번씩 `windows43`에 있고 **모두 `passed`**여야 4/4다. 누락·중복·재시도 흔적·XML 집계 불일치는 판독 오류다. Windows 아닌 환경의 건너뜀은 통과가 아니다. [10차 Linux 회귀](../../../contribution/phase10.md)나 이전 Windows 모듈 합계로 채우지 않는다.
- `issues`는 모든 모듈의 `failure`·`error`·`skipped`다. 해당하는 조건부 시험은 두 목록에 모두 있으므로 합산하지 않는다. 프로젝트 생략은 사례가 아니다. 모듈별 상태 건수를 같은 실행의 `failures`·`errors`·`skipped`와 대조한다. `line51`에서는 `windows43`이 빈 목록이다.
- 매개변수·동적 이름의 꼬리를 제거하므로 같은 메서드의 여러 호출이 같은 이름으로 남을 수 있다. `type`은 허용한 예외 클래스만 남긴다. 실패·오류의 `line`은 해당 시험 클래스의 첫 확인 가능 프레임 행 번호, `cause`는 마지막 `Caused by:`의 허용된 클래스다. 근거가 없으면 행 번호는 `null`, 클래스는 빈 문자열이다. 메시지·경로·인수·스택·표준 출력과 원시 XML은 공유하지 않는다.

네 건의 판정은 전체 Maven 성공이나 배포 승인을 뜻하지 않는다. **HOLD 유지.**
