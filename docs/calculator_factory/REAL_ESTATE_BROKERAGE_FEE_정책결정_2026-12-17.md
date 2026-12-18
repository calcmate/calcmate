# 부동산 중개보수(real-estate-brokerage-fee) 정책 결정 (2026-12-17)

로드맵 9.4 / 9.7 항목 4의 미결 3건을 해결한다.

| # | 정책 항목 | 결정 | 근거 |
|---|---|---|---|
| 1 | 원 미만 처리 (sub-won) | 사사오입(round to nearest won) | 표시 단위 원, JS `Math.round`와 일관 |
| 2 | 한도 min 해석 (limit) | fee와 cap 중 작은 값 사용 (min) | 상한 요율이므로 보수는 상한을 넘지 않음 |
| 3 | 잘못된 입력 정책 (invalid input) | fail-closed + 오류 메시지 | 금전 영향 계산기, 잘못된 결과 방지 |

결정자: 사용자(2026-12-17). DEPLOY_FREEZE 유지.