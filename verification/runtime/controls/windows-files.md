# 4.3.2 · 5.1.0-Beta-2 Windows 파일 처리 판정

**경로 처리 코드는 변경하지 않는다. HOLD 유지.** Beta-2에서 Windows의 건너뜀 8건은 Windows 전용 시험 5건과 다른 집합이다. 네트워크를 차단한 원본에서 발생한 오류 1건도 건너뜀과 별개다.

## Linux에서 건너뛴 아홉 건과 Windows 메서드 기록

[4.3.2 서비스 대조군](../tests43.md)의 Linux XML 180개·1,957건에서 4건, [Beta-2 기본 사본](../beta-coverage.md)의 Linux XML 374개·3,104건에서 5건이 생략됐다. 공통 네 메서드도 계열별로 구분한다. 아래 링크는 **선언과 조건**을 함께 가리킨다. 앞 네 행은 `EgovFilesSecurityTest`, 마지막은 `EgovFilesTest`다.

| 메서드 | 4.3.2 선언 → `Assume` | Beta-2 `EnabledOnOs` → 선언 |
| --- | --- | --- |
| `윈도우_드라이브_UNC_루트상대_경로는_차단된다` | [83–84][a1] | [80–81][b1] |
| `윈도우_드라이브_상대_경로는_기준_드라이브_기준으로_붙어_기준_안에_남는다` | [96–97][a2] | [94–95][b2] |
| `윈도우_ADS와_끝_공백은_경로로_해석되지_않아_거부된다` | [105–106][a3] | [103–104][b3] |
| `윈도우_예약_장치명은_거부된다` | [115–116][a4] | [113–114][b4] |
| `윈도우에서는_역슬래시가_구분자라_탈출로_차단된다` | 대상 아님 | [238–239][b5] |

[a1]: https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesSecurityTest.java#L83-L84
[a2]: https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesSecurityTest.java#L96-L97
[a3]: https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesSecurityTest.java#L105-L106
[a4]: https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesSecurityTest.java#L115-L116
[b1]: https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesSecurityTest.java#L80-L81
[b2]: https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesSecurityTest.java#L94-L95
[b3]: https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesSecurityTest.java#L103-L104
[b4]: https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesSecurityTest.java#L113-L114
[b5]: https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesTest.java#L238-L239

4.3.2는 `os.name`을 소문자로 바꿔 `win`을 포함하는지 확인한다. `got: <false>, expected: is <true>`만으로는 이유를 알 수 없어 원본 조건·정확한 사례 ID·Linux 속성을 함께 확인한다. Beta-2의 메시지는 `Disabled on operating system: Linux`다.

- Windows 대조군 #52474598740 시도 1: [4.3.2는 네 ID 모두 통과 기록](../windows/line43.md)이 있다. **Beta-2의 다섯 ID는 모두 개별 기록이 없다.** 미통과 목록에 없다는 사실과 모듈 합계만으로 통과를 추정하지 않는다.
- [별도 Windows 선별 기록](../windows/result.json) #52456741973의 Beta-2 5/5는 위 대조군의 빈칸이나 Linux 생략을 채우지 않는다. 원본 #52468091367에는 두 계열 모두 메서드 기록이 없다. 새 Windows 실행도 없다.

저장소 루트에서 [판독기](../../../tools/platform_skips.py)에 두 Linux 사본의 소스 루트와 [검증한 대조군](../native/README.md)의 압축 해제 상위 경로를 준다. 각 ID의 `xml`은 해당 소스 루트 기준이다. `windows_control_missing`은 대조군만의 미보관 목록이다. 정상 판독도 생략이 남아 종료 1(HOLD), 입력 오류는 2다.

```sh
mise exec python@3.12.16 -- python -B -m tools.platform_skips \
  --line43 build/phase14/15/services-op13w64r/input/source43 \
  --line51 build/phase14/24/services-wwH04Tij/default/source \
  --control build/phase11/hosted-NO5kPZz7/52474598740
```

## Beta-2에서 확인한 범위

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
