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
