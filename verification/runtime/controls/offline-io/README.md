# Beta-2 파일 시험의 로컬 입력 대조군

외부 응답을 읽는 시험은 [원본 `FilehandlingServiceTest`](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/FilehandlingServiceTest.java#L501-L509)의 `testIOUtils` 한 건이다. 격리 시험에서는 [기존 패치](../beta-offline-io.patch)만 적용한다. `commons.apache.org` 대신 영문·LF·한글을 담은 UTF-8 메모리 스트림을 읽고 전체 문자열과 비교한다. HTTPS 연결·TLS·외부 응답 자체는 시험하지 않는다.

| 원본 행 | 시험 | 대조군 입력 |
| --- | --- | --- |
| 503 | `testIOUtils` | 메모리 스트림으로 교체 |
| 550 | `testLineIterator` | 클래스패스의 `lineIteratorFixture.txt` 유지 |
| 128·580·616 | `testCaching`·`testCaching1`·`testCaching3` | 클래스패스 디렉터리 유지 |
| 574 | `testUserAuthentication` | 작업 디렉터리의 파일을 가리키는 VFS URL 유지 |

`URL` 가져오기나 라이선스 안내문은 외부 조회가 아니다. 로컬 URL을 쓰는 다섯 건도 같은 실행에 포함한다. 이 목록은 고정 태그의 파일 처리 모듈에 한정하며 다른 모듈의 통신 여부를 판정하지 않는다.

## 보존한 모듈 전체 결과 대조

[두 선별 실행](../../ai-integrations/README.md)의 파일 처리 모듈만 비교했다. Linux arm64·JDK 17.0.20.1에서 양쪽 모두 XML 17개와 소스의 `@Test` 선언이 일치했다. 중첩 클래스까지 포함한 **191개 `클래스#메서드`가 모두 동일**했다. `testIOUtils`만 원본 503행의 `UnknownHostException: commons.apache.org`에서 통과로 바뀌었다. 나머지 190건은 로컬 입력 5건을 포함해 185건 통과, Windows 전용 5건 건너뜀으로 같았다.

저장소 루트에서 다음 명령은 두 소스와 XML을 읽기만 한다. 네트워크·Git·Docker·Maven을 쓰지 않고 같은 입력에 같은 JSON을 출력한다. XML의 `basedir`와 실제 모듈 위치가 일치해야 한다.

```bash
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.offline-io.run --compare \
  build/phase12/selected-D91cfZ5r/src build/phase12/selected-a6uCvdqG/src
```

`comparison.case_ids`는 공통 ID, `changed`는 결과가 달라진 ID와 `[원본, 대조군]` 결과다. `unexpected`에는 양쪽 모두 같은 실패인 경우도 포함한다. 종료 0은 위 차이만 확인했다는 뜻이며 **원본 통과가 아니다**. 다른 결과는 1, 소스·환경·ID·집계 불일치나 원본 외부 오류 근거 불일치는 2다. 두 실행의 대상 모듈 구성이 달라 파일 처리 밖의 결과는 비교하지 않는다.

## 새 사본의 선별 시험

```bash
io() { mise exec python@3.12.16 -- python -B -m verification.runtime.controls.offline-io.run "$@"; }
io --audit-original build/phase7/source51
io --prepare
io --run
```

- `--audit-original 경로`와 `--audit-control 경로`는 지정한 소스 루트를 읽기만 한다. 루트·모듈 POM과 모듈 `src/` 전체 36개 파일의 상대 경로와 바이트를 SHA-256으로 대조한다. 두 종류를 뒤바꾸거나 다른 변경이 섞이면 거부한다. `target`이나 과거 XML은 읽지 않는다.
- `--prepare`는 `build/phase5/runtime/objects.git`의 `v5.1.0-Beta-2` 커밋을 확인하고 `build/phase14/22/`의 임시 사본에서만 패치 전후를 대조한다. 위 세 가지 소스 확인은 `evidence=source-audit`이며 시험 결과가 아니다.
- `--run`은 같은 절차로 새 사본을 준비하고 로컬 Docker의 `build/phase9/12/line51-arm64.iid` 이미지와 `build/phase7/maven51` 캐시를 쓴다. 입력을 읽기 전용으로 연결하고 외부망과 이미지 내려받기를 차단한다. 임시 공간의 소스와 캐시 사본에서 Maven `-o clean test`로 여섯 건만 실행한다. 원본 실행이나 외부 연결 재시도는 없다.

실행 결과는 표준 출력 JSON의 `evidence=local-linux-arm64-control`, `control_run`으로만 기록한다. 임시 사본은 종료 시 제거한다. Maven 종료 0과 지정한 여섯 메서드의 단일 Surefire XML이 모두 필요하다. Linux arm64·JDK 17·선별식·작업 위치·패치 해시 속성과 실제 사례별 결과도 대조한다. 종료 0은 해당 작업 성공, 1은 Maven 실패 또는 미통과, 2는 입력·환경·근거 오류다.

[기존 단일 시험](../beta-offline-io.md) 및 [세 OS 기록](../windows-files.md)과 합산하지 않는다. 과거 원본의 오류 원인을 이 대조군으로 확정하지 않으며 두 계열과 `egov.3` 모두 **HOLD**다.
