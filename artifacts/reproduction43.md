# 4.3.2 원본 JAR의 클래스와 포장 차이 분리

2026-12-29 KST · **`org.egovframe.rte:org.egovframe.rte.fdl.logging:4.3.2`는 원본 클래스만 다시 포장해도 센터와 5개 모두 다르다.** 태그에서 JDK 17로 다시 컴파일하면 5개 모두 같아졌다. 시각·권한을 고정한 두 새 빌드끼리는 전체 SHA-256이 같지만 센터와는 다르다. [원본 판정](../contribution/candidate-board.md)의 0/27과 **HOLD**를 유지한다.

## 센터 기준 실측

[센터 원장](build-inputs.json)의 기본 JAR과 [원본 빌드](../verification/runtime/line43.md) 중 MVC나 validation 없이 독립적으로 컴파일할 수 있고 클래스·매니페스트가 모두 다른 모듈을 골랐다. 센터 validation을 쓴 대조군이 아니다. 모든 행에서 공통 경로는 디렉터리 11개, 클래스 5개, 매니페스트와 Maven 파일 3개다. 표의 수는 해당 경로의 **불일치 개수**다. 순서는 중앙·로컬이 모두 같은 판정을 보였다.

| 대상 | 클래스 | 압축 데이터 | 중앙 / 로컬 DOS 시각 | 외부 속성 | 순서 | 전체 바이트 | 전체 SHA-256 일치 |
| --- | ---: | ---: | ---: | ---: | --- | ---: | --- |
| `original` 기존 JDK 8 원본 | 5 | 6 | 19 / 19 | 13 | 같음 | 7,722 | 아니오 |
| `repack` 원본 클래스, 고정, 022 | 5 | 5 | 7 / 7 | 12 | 다름 | 7,716 | 아니오 |
| `default` 새 컴파일, 시각 미지정, 022 | 0 | 0 | 19 / 19 | 0 | 다름 | 7,733 | 아니오 |
| `private` 새 컴파일, 고정, 077 | 0 | 0 | 7 / 7 | 13 | 다름 | 7,733 | 아니오 |
| `fixed-a`, `fixed-b` 각각 새 컴파일, 고정, 022 | 0 | 0 | 7 / 7 | 0 | 다름 | 7,733 | 아니오 |

- `repack`은 기존 `target/classes`의 권한을 보존하고 `jar`만 실행했다. 원본 JAR과 클래스 경로·바이트가 같은지 별도로 검사했다. 기존 매니페스트의 `Created-By`(JAR Plugin 3.5.0), `Build-Jdk-Spec`(1.8), `Java-Version` 차이는 없어졌지만 클래스 차이는 남았다. `repack`과 `fixed-a`는 같은 패키징 옵션이다. 재컴파일로 차이를 줄인 결과이지 특정 컴파일러 옵션 하나를 원인으로 확정한 것이 아니다.
- `private` → `fixed-a`에서 Maven 실행 마스크만 바꾸면 속성 차이가 13 → 0이다. `default` → `fixed-a`에서 `-Dproject.build.outputTimestamp=2026-11-16T17:42:28Z`를 주면 시각은 19 → 7이다. 센터 기록의 최빈값을 시험 입력으로 삼았으며 [DOS 시각](jar-times.md)에서 시간대를 알아낸 것이 아니다. 센터의 `META-INF/` 아래 7항목 중 `pom.xml`은 11월 10일 09:54:26, 나머지 6항목은 11월 16일 17:42:30이다. 한 시각으로는 모두 맞출 수 없다.
- 고정 빌드에서는 센터의 `logging/util/` → `logging/db/` 순서가 반대다. 두 JAR이 모두 7,733바이트여도 헤더 위치가 어긋난다. [바이트 대조](jar-delta.md)의 `aligned: null`은 잔차 0이 아니다. 시간·권한을 지우거나 정렬해 다시 해시하지 않았다.

| JAR | SHA-256 |
| --- | --- |
| 센터 | `40b83fe9284476aa38456c8f625b88409f3b5afb201997578da0d401415cdfa1` |
| 원본 | `b22046bddedf080bcc366cbe30167b1874152bee8575e71b62605a18d0310ed2` |
| `repack` | `6fa791d0d0fe9fc9927b59ce45a94033fd7db29cd6a0251f244e73fbef0738be` |
| `default` (시각에 따라 변동) | `a1125fbf7138c8b428b02bbdf58ee28b21ccea087e801f762b034a0f8828b01b` |
| `private` | `648d042bf6f81834a1296db4f272cfde4b03e75d1fb97883411399f183b5e451` |
| `fixed-a` = `fixed-b` | `5cc717277bcc84a1f7cce5106bd0ae07a1b35587bcb5344b74ee5eb9fc0b5e11` |

## 다시 측정하기

저장소 루트에서 비 root 계정으로 실행한다. [실험 코드](../verification/runtime/repro43/__main__.py)는 `build/phase8/04/source43`의 위 원본 해시와 `build/phase7/center`의 크기·해시를 확인한다. `build/phase5/runtime/objects.git`에서 `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9`의 루트 POM과 해당 모듈만 꺼낸다. `build/phase7`의 `apache-maven-3.9.12-bin.tar.gz`(원장 SHA-512 검사)와 `cache-jdk17-43`, `build/phase9/12/line51-arm64.iid`가 가리키는 로컬 JDK 17 이미지가 필요하다. Beta 소스나 산출물은 사용하지 않는다.

```sh
mise exec python@3.12.16 -- python -m verification.runtime.repro43
```

Linux arm64, Temurin 17.0.20.1, UTC, Maven 3.9.12 오프라인, JAR Plugin 3.4.1. 네트워크 없는 일회용 컨테이너에 입력을 읽기 전용으로 연결했다. 매번 별도 디렉터리에 마스크 `077`로 풀고 표의 마스크로 Maven을 실행했다. `repack` 외에는 소스 4개를 `release 8`로 컴파일했다. `/tmp` 실행 제한으로 Jansi 네이티브 라이브러리 로드 오류가 로그에 남았고 Maven 다섯 실행은 모두 종료값 0으로 JAR을 생성했다. 기능 시험·전체 빌드 결과가 아니다.

출력 경로는 매번 새 `build/phase11/33/` 하위 폴더다. 실측은 `tmpllhwmnxg/results.json`의 `center`(경로별 차이와 전체 해시), `repack_vs_original.bytecode_match=true`, `repeat.identical=true`다. 종료값 0은 측정 완료이지 센터 일치가 아니다. 동일 컨테이너의 두 작업 경로에서만 반복했고 다른 파일 시스템·JDK·모듈의 결과나 공급자 환경을 입증하지 않는다. [다른 모듈의 추가 XSD](source-comparison.md), validation 클래스 누락, MVC 빌드 실패는 이 조합으로 해결되지 않는다.
