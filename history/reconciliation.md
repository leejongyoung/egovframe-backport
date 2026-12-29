# 2026-11-17 배포 공지와 FAQ 대조

**11월 추가 조치는 공지 74행, FAQ 75행이다.** 같은 실행환경과 CVE를 기준으로 74행의 차수·제품·등급이 일치한다. FAQ에만 1행이 있고 공지에만 있는 추가 조치는 없다. 각 목록 안에서 중복된 키는 없다.

| 실행환경 | 공지 `egov.2` | FAQ `egov.2` | 버전 변경 (공지 / FAQ) | 추가 조치 합계 (공지 / FAQ) | 공지의 이전 `egov.1` |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5.1.0-Beta-2 | 31 | 32 | 1 / 1 | 32 / 33 | 8 |
| 4.3.2 | 41 | 41 | 1 / 1 | 42 / 42 | 15 |
| 합계 | 72 | 73 | 2 / 2 | 74 / 75 | 23 |

**Micrometer `CVE-2026-40984` (`HIGH`, `egov.2`)**는 4.3.2에서 두 문서 모두에 있다. 5.1.0-Beta-2에서는 FAQ에만 있다. 이 계열에서 공지의 32건은 백포팅 31건과 Jackson 버전 변경 1건이지만, FAQ의 32건은 백포팅만 센 수다. 두 계열의 Jackson `CVE-2026-110879`는 모두 `dependency`로 분리한다.

## 근거와 판단 기준

- [센터 배포 공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972) 1·2절의 (1)~(3) 상세 목록을 기록한 [official.csv](official.csv)는 이전 조치 23행을 포함해 97행이다. 대조에는 (2)와 (3)만 쓴다.
- [센터 FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)의 두 실행환경별 ‘적용 방법’ 절에서 백포팅과 버전 변경 목록을 추출했다. 이전 `egov.1` 상세 목록은 없으므로 [faq.csv](faq.csv)에 공지의 23행을 보충하지 않는다. 설명 속 CVE 인용은 별도 항목이 아니다.
- 한 행은 `(line, cve)` 한 쌍이다. 두 계열에 같은 CVE가 있어도 각각 센다. 차이는 센터의 정정 근거를 확인할 때까지 [공지 기준](README.md)을 유지한다. 이 비교는 설치 여부나 패치 효과를 판정하지 않는다.

## 오프라인으로 다시 대조하기

저장소 루트에서 실행한다. 기본 입력은 두 CSV다. `--input`에는 FAQ 화면에서 실행환경 제목·목록 제목·항목을 줄 단위로 보존한 UTF-8 텍스트를 지정한다. 원문은 저장소에 추가하지 않는다.

```sh
python3 -m tools.reconcile
python3 -m tools.reconcile --check
python3 -m tools.reconcile --input build/faq.txt --check
python3 -m tools.reconcile --input build/faq.txt --emit-csv > build/faq.csv
```

명령은 파일을 수정하지 않는다. `--emit-csv`는 대조 대신 실행환경·차수·제품·CVE·등급만 표준 출력으로 보낸다. 새 자료는 먼저 대조하고 근거와 차이를 검토한 뒤 반영한다. `--check`는 위 차이가 그대로면 성공하고, 차이가 사라지거나 새 불일치가 생기거나 건수가 맞지 않으면 1로 종료한다. 중복 키나 입력 형식 오류는 일반 대조에서도 실패한다.

## 센터 본문이 바뀌었는지 확인하기

**2026-12-29 13:06 KST 재대조:** 센터 직접 조회와 별도 저장한 HTML 대조에서 모두 공지·FAQ는 각 원장과 일치했다(`unchanged`). 5.1.0-Beta-2의 Micrometer 한 행은 여전히 FAQ에만 있었다(`retained`). 공지 누락인지 FAQ 오기인지는 두 목록만으로 판단할 수 없다.

| 센터 자료 | 원장과 일치한 행 | 오프라인 입력 HTML의 SHA-256 |
| --- | ---: | --- |
| [공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972) | 97 (이전 조치 포함) | `01bfd70eb4f4b9204530d8a2fda5afd7fc42ac7d1813badf9a7df93f495eeb2c` |
| [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944) | 75 | `e3a51e680b356e109e61a4a9a5241ed9a99b33116a05b42d86ee2fcf567395eb` |

해시는 저장한 응답 전체를 식별한다. 조회수 등으로 달라질 수 있으므로 조치 변경은 해시가 아니라 상세 행으로 판단한다.

```sh
python3 -m tools.notice_drift --online --strict
python3 -m tools.notice_drift --html build/phase8/13/notice.html build/phase8/13/faq.html --strict
```

`--online`만 센터에 접속한다. `--html`은 공지와 FAQ 순으로 저장한 UTF-8 HTML 두 개를 읽는다. 두 방식 모두 원문이나 원장을 쓰지 않고 JSON을 표준 출력으로 보낸다. 문서 제목·조회수·설명 문구가 아니라 실행환경별 CVE의 추가·삭제와 차수·제품·등급 변경을 찾는다. 두 문서가 똑같이 바뀌어도 각 원장과의 차이가 남는다.

- `notice.status`와 `faq.status`가 `unchanged`면 해당 원장과 일치한다. `changed`면 `changes`에서 원장(`ledger`)과 본문(`observed`)을 대조한다. `null`은 그쪽에 해당 행이 없다는 뜻이다.
- 접속 차단, 본문 잘림, 목록 누락, 중복 키, 표기 건수와 상세 행 수 불일치 등은 `unknown`이다. 삭제로 세지 않고 해당 문서의 `error`를 남긴다.
- `reviewed.status`는 5.1.0-Beta-2의 Micrometer 단독 행만 따로 본다. 기존 차이 유지 시 `retained`, 해소되거나 내용이 달라지면 `changed`, 한쪽이라도 확인하지 못하면 `unknown`이다.

주간 관측은 변경·미확인도 결과로 남긴다. `--strict`를 붙이면 둘 중 하나라도 있으면 종료 코드 1을 반환한다. 정정 여부는 해당 원문에서 확인하고 원장은 자동 갱신하지 않는다.
