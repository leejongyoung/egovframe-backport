# 19 · Beta-2 AI 연동 회귀

2026-12-29 KST · **HOLD**. [Beta-2 고정 소스](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1/AI)의 두 연동 모듈을 대상으로, 기존 Phase 8 기준 XML과 [Phase 11 Linux arm64 기본 대조군](../beta-services/README.md)의 XML을 다시 판독했다. 새 Maven·호스팅 실행이 아니다.

| 모듈 | 클래스 | 기준 통과 | 대조 통과 | 누락·결과 차이 |
| --- | ---: | ---: | ---: | ---: |
| LangChain4j | 13 | 57/57 | 57/57 | 0 |
| Spring AI | 12 | 60/60 | 60/60 | 0 |

두 모듈은 문서 읽기·정규화·분할·마스킹, 저장소 쓰기, 질의 변환·검색, 입력 방어와 응답 처리 등을 검사한다. 원본의 `FakeEmbeddingModel`, LangChain4j의 `InMemoryEmbeddingStore`·메모리 HSQLDB, Spring AI의 `RecordingVectorStore` 등을 사용한 계약 시험이다. 외부 모델·운영 저장소 접속이나 응답 품질을 검증하지 않는다.

## 이전 macOS Intel 실행과의 구분

| 이전 실행 · 시도 1 | AI core | LangChain4j | Spring AI |
| --- | --- | --- | --- |
| [원본](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1) | 133/134, 실패 위치 미기록 | 미실행 | 미실행 |
| [1차 대조군](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1) | 134/134 | 57/57 | 60/60 |
| [추가 진단](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1) | 133/134, `linkPatternsAreLinear` 55행 시간 초과 | 미실행 | 미실행 |

`blocked-by-core`는 선행 core 실패와 연동 프로젝트의 reactor `SKIPPED`가 함께 기록된 경우다. 개별 메서드의 `skipped`나 연동 실패가 아니다. [이전 산출물](../native/runs.csv)은 전체 통과 ID가 없는 집계이므로 메서드별 결과를 채우지 않으며, 진단의 원인을 원본에 소급하지 않는다.

## 오프라인 재판독

저장소 루트에서 아래처럼 실행한다. `--macos` 이하를 빼면 두 XML 집합만 비교한다. 호스팅 입력은 앞서 검증·해제한 각 실행 디렉터리다. API 키·네트워크·Maven이 필요 없다.

```sh
mkdir -p build/phase12/19
mise exec python@3.12.16 -- python -B -m verification.runtime.ai-integrations.compare \
  build/phase5/runtime/objects.git build/phase8/05/source51 \
  build/phase11/16/services-GcY6UAhj/default/source \
  --macos build/phase10/hosted-M3p5dBem/52468091367 \
  build/phase11/hosted-NO5kPZz7/52474598740 build/phase11/hosted-NO5kPZz7/52477356831 \
  > build/phase12/19/comparison.json
```

각 모듈의 `target` 외 파일을 Git blob과 대조한다. 고정 태그의 `@Test` 선언으로 만든 `local`의 `methods` 키는 `패키지.클래스#메서드`, 값은 `[기준, 대조]`다. XML에 없는 ID는 `missing`으로 두며 원인을 추정하지 않는다. 종료 0은 두 로컬 입력의 전 메서드 통과, 1은 누락 또는 미통과, 2는 원본·식별자·집계 등 판독 오류다. 이전 macOS 집계는 별도이며 종료 0이 전체 Maven 성공이나 배포 승인을 뜻하지 않는다.
