# 5.1.0-Beta-2 · Windows 파일 처리 판정

**경로 처리 코드는 변경하지 않는다. HOLD 유지.** Windows의 건너뜀 8건은 Windows 전용 시험 5건과 다른 집합이다. 네트워크를 차단한 원본에서 발생한 오류 1건도 건너뜀과 별개다.

## 확인한 범위

- [원본 전체 실행 #52468091367, 시도 1](../../../contribution/phase10.md)에서 `fdl.filehandling`은 세 OS 모두 XML 17개·191건, 실패 0·오류 1이다. Windows Server 2025는 통과 182·건너뜀 8, Ubuntu와 macOS는 각각 통과 185·건너뜀 5다. 이 집계에는 메서드와 예외가 없어 원본의 오류를 URL이나 Windows 경로 문제로 확정할 수 없다.
- [Windows 선별 실행 #52456741973](../windows/README.md)의 [기록](../windows/result.json)과 원본의 Windows 전용 클래스·메서드 5쌍이 일치했다. 이 실행에서 5/5가 통과했다.
- [별도 macOS 기본 시험](../line51.md)의 `build/phase8/05/source51`에 남은 파일 모듈 XML 17개에서 191건 중 186건 통과, 5건 건너뜀을 확인했다. 건너뜀은 위 Windows 전용 5쌍과 정확히 일치했다. 비 Windows 전용 8건과 원본 `FilehandlingServiceTest#testIOUtils`가 모두 통과했다. 이 결과를 호스팅 원본이나 대조군에 더하지 않는다.

## 어떤 조건이 다른가

[태그 617153f5 시험 소스](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling)에서 191건은 Windows 전용 5건, Windows에서 제외하는 8건, 두 조건이 없는 178건이다. 정확한 `클래스#메서드`는 아래 판독기로 출력한다.

| 조건 | 클래스와 원본 행 | 검증하는 차이 |
| --- | --- | --- |
| `EnabledOnOs(WINDOWS)` 1 | `EgovFilesTest:238` | 역슬래시가 경로 구분자다. |
| 같은 조건 4 | `EgovFilesSecurityTest:80,94,103,113` | 드라이브 절대·UNC·루트 상대, **임시 기준 경로와 같은 드라이브**의 상대 표기, ADS·끝 공백, 예약 장치명이다. 상대 표기는 기준 경로의 루트에서 드라이브를 얻는다. |
| `DisabledOnOs(WINDOWS)` 2 | `EgovFilesTest:246,257` | POSIX에서 역슬래시는 파일명 문자다. 어휘적 정규화와 링크를 따라간 실제 경로는 별개다. |
| 같은 조건 1 | `EgovFilesDeleteRecursivelyTest:25` | 끊긴 심볼릭 링크 자체의 삭제다. |
| 같은 조건 2 | `archive/EgovArchivesSecurityTest:166,177` | 기존 디렉터리 링크와 파일 링크가 있을 때 압축 해제 결과를 확인한다. |
| 같은 조건 3 | `upload/EgovFileStoreSecurityTest:96,108,122` | 링크가 있는 경로의 조회·삭제와 루트 자체가 링크인 정상 배치를 구별한다. |

비 Windows 전용 8건 중 7건은 링크를 만든다. `EgovFilesTest`는 직접 생성하고, 삭제 시험은 `UnsupportedOperationException`, 압축·저장 시험은 여기에 `IOException`까지 `assumeTrue(false, …)`로 처리한다. Linux·macOS에서 이로 인해 건너뛴 사례는 Windows 전용 5건에 포함하지 않는다. 한편 `EgovArchivesSecurityTest:62`의 드라이브 문자 시험은 OS별 기대값이 달라도 양쪽에서 실행하는 공통 시험이다. `os.name`을 바꾸거나 조건을 지우지 않는다.

## URL만 바꾼 대조군

[실행 #52474598740 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)에서 Windows는 183/191과 비 Windows 전용 건너뜀 8건, Linux·macOS는 각각 186/191과 Windows 전용 건너뜀 5건이었다. 세 OS 모두 파일 모듈 XML 17개, 오류·실패 0, 건너뛴 ID가 원본의 OS 조건과 일치했다. 전체 Maven은 Linux만 성공했다.

[원본 502–509행](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/FilehandlingServiceTest.java#L502-L509)은 외부 HTTPS 스트림을 연 뒤 비어 있지 않은지 본다. [시험 수정안](beta-offline-io.patch)은 같은 메서드에서 UTF-8 바이트 스트림을 읽고 LF와 한글까지 같은지 비교한다. URL 도달이나 TLS는 검증하지 않는다. 운영 파일 API, 경로 해석, OS 조건은 수정하지 않는다.

저장소 루트에서 [판독기](windows_files.py)를 실행한다. `source`는 수정 전 태그 압축 해제본, `base`는 [호스팅 대조군](../native/README.md)의 실행·시도·검증 커밋과 ZIP 해시를 확인한 **한 OS의 line51** 압축 해제 루트다. OS별로 따로 판독한다.

```bash
py="$(mise where python@3.12.16)/bin/python3"
source=build/phase7/source51
"$py" -B -m verification.runtime.controls.windows_files --source "$source"
"$py" -B -m verification.runtime.controls.windows_files --source "$source" --control "$base"
```

`--control`은 `revision.json`과 `work/{result,cases}.json`에서 태그 커밋·OS·보고 단계·패치 해시와 파일 모듈만 대조한다. **기대값**은 XML 17개·191건, 모듈 성공, 실패·오류 0, Windows는 183건 통과와 위 8쌍만 건너뜀, Linux·macOS는 186건 통과와 위 5쌍만 건너뜀이다. 누락·중복·다른 미통과가 있으면 `matches=false`다. `issues`는 통과 명단이 아니므로 일치해도 개별 통과나 과거 오류의 원인을 증명하지 않는다. `testIOUtils`가 여전히 오류라면 해당 행·예외를, 다른 메서드라면 그 메서드의 실제 단계를 확인한다. 단순 통과 수 차이로 경로 수정이나 네트워크 허용을 결정하지 않는다.

종료 1은 기대값 불일치 또는 전체 Maven 실패, 2는 입력 대조 오류다. 종료 0도 조건부 건너뜀을 통과로 바꾸지 않으며 전체 시험의 엄격 판정이 아니다.
