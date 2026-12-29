# Spring 지원 일정 갱신안 검토

[주간 대조](../.github/workflows/advisories.yml)는 매주 월요일 08:27(KST)에 실행하도록 예약되어 있다. 실행 요약에서 변경 전후 값을 확인하고 `spring-support-review`에서 CSV 갱신안을 받는다(보관 14일). [원장](support.csv)은 자동으로 바뀌지 않는다.

```sh
python3 -m tools.support_calendar --online --output build/phase8/17/support-proposed.csv
diff -u compatibility/support.csv build/phase8/17/support-proposed.csv
```

2026-12-29 [Boot](https://spring.io/page-data/projects/spring-boot/page-data.json)·[Framework](https://spring.io/page-data/projects/spring-framework/page-data.json)·[Security](https://spring.io/page-data/projects/spring-security/page-data.json)·[Integration](https://spring.io/page-data/projects/spring-integration/page-data.json)의 공개 지원표를 조회한 결과, 원장 20개 계열의 최초 공개 월·OSS 종료 월·Enterprise 종료 월이 모두 일치했다.

- 차이가 있으면 제품과 계열별로 `initialRelease`, `ossSupportEnd`, `enterpriseSupportEnd`를 확인한다. 공개표의 월과 [종료 공지](support.md)가 다르면 둘 다 남긴다. 공지에 근거한 `oss_date`가 OSS 상태 비교에서 우선한다.
- 새 계열은 자동 편입하지 않는다. 계약 범위, 상용판 예시, 센터 지원 기간도 갱신 대상이 아니다. 조회 실패, 계열 누락·중복 또는 기간 오류가 있으면 갱신안을 교체하지 않으므로 이전 파일을 이번 결과로 쓰지 않는다.
- 검토한 값만 원장에 반영하고 [기준일별 표](support.md#기준일별-표-생성과-갱신)를 다시 생성한다. `--as-of`는 공개표를 조회하지 않는다.
