# 4.3.2 시험 수정 세 건의 개별 효과

**같은 조건의 4회 실측 · HOLD 유지.** Linux arm64에서 같은 원본·캐시·홈·14개 시험을 사용하고 한 번에 하나만 바꿨다. XSD는 12건, 홈과 스트림은 각 1건만 미통과에서 통과로 바뀌었다. 각 사본의 나머지 사례는 결과가 모두 같았다(`matched_inputs=true`, `other_changes=[]`). 단일 변경으로는 다른 실패가 남아 네 실행 모두 Maven 종료 1이다. 서버 4종과 validation까지 함께 바꾼 31개 프로젝트의 결과를 세 수정안에 배분하지 않는다.

### 10차 자료와의 교차 대조

[기본 시험](../tests43.md)의 Git 원본과 10차 단일 수정 로그에서 같은 `클래스#메서드`를 대조했다. 아래는 **실행 범위가 다른 관측**이다.

| 시험 입력 하나를 바꾼 사본 | 원본 XML에서 확인한 사례 | 해당 사본의 선별 실행 |
| --- | --- | --- |
| [XSD](security-xsd.md) | `EgovSecurityConfigTest` 12건 모두 `XmlBeanDefinitionStoreException` (설정 XML 28행 선언 해석) | 같은 이름 12건 통과 |
| [홈](file-home.md) | `FilehandlingServiceTest#testCd` 1건 `ComparisonFailure` (고정 경로와 임시 홈) | 같은 이름 1건 통과 |
| [스트림](offline-io.md) | `FilehandlingServiceTest#testIOUtils` 1건 `UnknownHostException` (`commons.apache.org`) | 같은 이름 1건 통과 |

원본은 전체 기본 선택에 `user.home=/tmp`, 홈 사본은 한 메서드에 `/tmp/시험 홈`이었다. 10차는 XML 전체가 아니라 로그에 남은 XML 헤더와 Maven 집계를 사용했다. 파일 시험은 `<testcase>`의 이름을, Security는 Spring의 `After test method` 기록 12개를 대조했다. 다른 시험이 그대로였는지는 확인할 수 없다. [대조기](factors.py)의 `--history`는 두 시험 파일의 단일 수정 사본 해시와 이 기록을 다시 확인하고 `matched_inputs=false` 및 이름별 결과를 출력한다. 종료 1이다.

```bash
mise exec python@3.12.16 -- python -m verification.runtime.controls.factors --history \
  build/phase9/05/original/source43 build/phase10/04/security-l6AX9uUL/test.log \
  build/phase10/05/home-DUT0RFQK/test.log build/phase10/07/io-p8SNNhG5/test.log
```

## 같은 조건으로 다시 측정하기

저장소 루트에서 [로컬 line43 이미지](../container/README.md) `build/phase9/12/line43-arm64.iid`, `build/phase5/runtime/objects.git`, [두 캐시](../tests43.md) `build/phase7/{maven43,maven-control43}`를 준비한다. 아래는 전체 시험이 아니다.

```bash
mise exec python@3.12.16 -- python -m verification.runtime.controls.factors
```

1. `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9` 원본 → XSD만 → 홈만 → 스트림만 순서로 매번 원본 아카이브를 새로 푼다. 각 사본의 두 시험 파일 해시와 실행 간 아카이브·설정·캐시 지문을 대조한다. validation 클래스 추가나 별도 서버 기동은 없다.
2. Linux arm64, Temurin 8u504, Maven 3.9.16, `--network=none`, `/tmp/home`을 고정한다. 매번 별도 컨테이너의 1 GiB 임시 공간에 소스와 캐시를 복사한다. 입력은 읽기 전용이다. `-o -fae clean test`로 두 모듈과 선행 모듈만 빌드한다. 네 번 모두 `-Dtest=EgovSecurityConfigTest,FilehandlingServiceTest#testCd+testIOUtils`다. 선행 모듈에 지정 시험이 없어도 진행하지만 두 대상 XML과 정확히 같은 14개 사례가 없으면 비교를 거부한다.
3. 출력한 `build/phase11/06/factors-*/results.json`의 `runs`에서 원본과 **각 사본을 따로** 비교한다. `cases`는 사례별 결과와 예외 유형, `target_changes`는 해당 수정 대상 중 달라진 이름, `other_changes`는 나머지 사례 중 달라진 이름이다. 변화에 실패·오류·건너뜀도 포함될 수 있으므로 두 결과를 함께 읽는다. 대상만 통과로 바뀌고 나머지가 그대로인지 확인한다. 다른 실패가 남으면 해당 Maven 실행은 실패다.

종료 0은 네 실행에서 모두 Maven 성공과 14건 전부 통과, 1은 결과가 있지만 미통과, 2는 실행·입력·증거 불일치다. 원시 로그와 XML은 로컬에만 보관한다. 시험 가정의 변화를 측정할 뿐 제품 코드, 외부 URL 응답, 다른 OS나 전체 모듈 통과를 증명하지 않는다.
