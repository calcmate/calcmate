# AP-1.3 성능 기준선

- 작업 ID: AP-1.3
- 작성일: 2026-12-20
- 기준 HEAD: `d67cd73` (master = origin/master)
- 승인 구분: RO (READ_ONLY 측정)
- 측정 스크립트: `scripts/perf_baseline.py` (기존, 변경 없음)
- 원시 데이터: `docs/calculator_factory/perf_baseline_20261220.json`

## 1. 측정 환경

| 항목 | 값 |
|---|---|
| OS | Windows (win32) |
| Python | 3.12.7 |
| Node | v24.17.0 |
| DB adapter | dual (SQLite 주, Sheets 백업) |
| 측정 대상 | v3 Registry 15개 계산기 |
| 반복 횟수 | build 5회, calc 응답 5회 |

## 2. 집계 지표

| 지표 | 값 |
|---|---|
| 계산기 수 | 15 |
| build_time median of medians | 2.231s |
| build_time p95 of medians | 5.210s |
| node subprocess 호출 수 (per build) | 2 ~ 16 (대부분 4) |
| node subprocess 시간 (median) | 0.771s ~ 6.916s |
| peak memory (median) | 56.7MB ~ 63.4MB |
| DB 쿼리 수 (per build) | 1 (median) |
| DB 쿼리 시간 (median) | 0.004s ~ 0.013s |
| QA 시간 (median) | 0.456s ~ 6.886s |
| calc 응답 시간 (median) | 304.7ms ~ 584.9ms |

## 3. 계산기별 기준선

| slug | build median (s) | node 호출 | node 시간 (s) | peak mem (MB) | QA (s) | calc 응답 (ms) |
|---|---|---|---|---|---|---|
| annual-leave-allowance | 2.304 | 4 | 1.504 | 56.7 | 0.949 | 365.3 |
| annual-leave-remaining | 2.212 | 4 | 1.392 | 57.0 | 0.691 | 315.9 |
| bmi-calculator | 1.853 | 3 | 1.094 | 57.0 | 0.470 | 398.5 |
| four-insurances | 2.098 | 4 | 1.551 | 57.1 | 0.885 | 385.8 |
| freelancer-tax-3p3 | 2.332 | 4 | 1.581 | 57.0 | 0.829 | 584.9 |
| jeonse-vs-monthly | 1.611 | 2 | 0.771 | 56.7 | 0.456 | 377.1 |
| loan-repayment-calculator | 2.193 | 4 | 1.453 | 57.0 | 0.815 | 304.7 |
| military-discharge-date | 7.918 | 16 | 6.916 | 63.2 | 6.886 | 325.8 |
| real-estate-brokerage-fee | 2.727 | 4 | 1.921 | 62.7 | 1.047 | 307.1 |
| severance-pay | 2.163 | 4 | 1.467 | 62.7 | 0.819 | 360.4 |
| unemployment-benefit | 2.231 | 4 | 1.456 | 63.2 | 0.862 | 343.2 |
| weekly-holiday-allowance | 1.783 | 3 | 1.123 | 63.2 | 0.502 | 372.3 |
| 연말정산_환급액_계산기 | 2.423 | 4 | 1.538 | 63.4 | 0.827 | 354.8 |
| 육아휴직_급여_계산기 | 2.885 | 4 | 2.143 | 63.4 | 1.283 | 517.4 |
| 자동차_취등록세_계산기 | 4.049 | 4 | 1.968 | 63.0 | 1.093 | 449.7 |

## 4. 주요 관찰

- **military-discharge-date**가 가장 느림 (build 7.918s, node 16회, QA 6.886s). 사유: Contract 테스트 케이스 0건으로 검증 대상 제외 상태이며, node 호출이 많음. AP-5.5 (node 일괄 실행·병렬화·캐시)의 우선 최적화 대상.
- **자동차_취등록세_계산기** build 4.049s (node 4회지만 node 시간 1.968s + QA 1.093s).
- DB 쿼리는 계산기당 1회, 0.004~0.013s로 DB가 병목이 아님.
- peak memory는 56.7~63.4MB로 안정적.
- calc 응답 시간은 304.7~584.9ms. 사용자 체감 지연 없음.

## 5. 후속 작업 연계

- AP-5.5 (node 일괄 실행·병렬화·캐시)는 이 기준선 대비 개선율로 판정.
- military-discharge-date의 node 16회 호출은 node 일괄 실행 대상 1순위.

## 6. 완료 기준 대조 (AP-1.3)

- 주요 파이프라인 단계 실행 시간 기준선: 완료 (build/node/db/qa/memory/calc 응답).
- 원시 데이터 파일: `perf_baseline_20261220.json`.
- 변경 범위: JSON 1개 + MD 1개. DB/Registry/GT/코드 변경 없음.

## 7. 증거

- `scripts/perf_baseline.py` 실행 (exit 0).
- `docs/calculator_factory/perf_baseline_20261220.json` 생성.
- 본 문서는 READ_ONLY 측정 결과이며 DB/Registry/GT/코드 변경 없음.
