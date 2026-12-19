# 전세 vs 월세 비교 계산기 — 공식 기준 대조 (CQ-17-13)

## 1. 대조 대상

- slug: `jeonse-vs-monthly`
- 운영 JS: `data/workspace/_site/jeonse-vs-monthly/script.js` (`window.computeResult`)
- Python 미러: `modules/formula_engine.execute_formula` (formula dict)
- 레지스트리: `docs/registry/realty_af.yaml` (status=READY, tier=2, source=app_factory)
- 계약: `docs/contract_schema/instances/jeonse-vs-monthly.yaml` (test_cases 없음, Tier2-A)

## 2. 공식 기준

- 주택임대차보호법 제7조의2 (보증금의 월차임 전환): 보증금의 전부 또는 일부를 월 단위 차임으로 전환할 때, 전환되는 금액에 두 비율 중 낮은 비율을 곱한 월차임을 넘을 수 없다.
  - 제1호 비율: 시행령 제9조 제1항 — 연 10%
  - 제2호 비율: 한국은행 기준금리 + 시행령 제9조 제2항 가산이율(연 2%)
- 주택임대차보호법 시행령 제9조 (전월세전환율 상한): 제1호 연 1할(10%), 제2호에 더하는 이율 연 2%
- 법정 상한 = min(연 10%, 기준금리 + 연 2%). 기준금리가 8%를 넘지 않는 한 실제 상한은 기준금리 + 2%.
- 2026-12-19 현재: 한국은행 기준금리 연 3.25%(2026-11-26 인상) → 상한 연 5.25%.

## 3. 계산식

단위: 만원 / %. 출력은 소수점 2자리.

- 전세 월 기회비용 (jeonse_opp_cost) = (전세보증금 − 월세보증금) × 전환율 / 100 / 12
- 월세→전세 환산금액 (wolse_to_jeonse_equiv) = 월세보증금 + 월세금액 × 1200 / 전환율
- 월 비용 우위 (monthly_savings) = 월세금액 − (전세보증금 − 월세보증금) × 전환율 / 100 / 12

경계: 전환율(rate) ≤ 0 → 계산 불가 (null 반환, 0으로 나누기 방지).

## 4. 대조 결과

- 세 공식 모두 운영 JS와 Python 미러(formula_engine)가 일치한다 (tests/test_jeonse_vs_monthly.py 10건 통과).
- 공식 산술은 주택임대차보호법 제7조의2·시행령 제9조와 일치한다.
- **차이(정보 갱신)**: 운영 사이트 안내 문구·FAQ의 법정 상한 표기가 2026년 8월 기준(4.75%, 기준금리 2.75%)으로 고정되어 있어 현재(2026년 11월 26일 기준금리 3.25% → 상한 5.25%)와 어긋났다. 안내 문구·FAQ 예시를 5.25%로 갱신.
- 입력값(rate) 자체는 사용자가 계약 조건에 맞게 입력하는 값이며, 계산기는 고정 상한을 강제하지 않는다(법정 상한은 계약갱신 시에만 적용, 신규계약은 시장 자율).

## 5. 범위 제외(유지)

- 기준금리 시계열 자동 반영 없음(사용자 입력 rate 사용).
- 원 미만 절사(법정 절사) 미적용 — 만원 단위 소수 2자리 출력.
- 신규계약 시장 자율 전환율, 지역별 실거래 전환율 미반영.

## 6. 법적 근거·표현 제약

- "공식 계산법", "법령 기준 전환율" 문구 사용 금지. 계산기는 관행 계산식 기반 참고용.
- 법정 상한은 계약 체결일의 기준금리로 결정되므로, 안내 문구는 "기준일"을 명시해야 한다.

## 7. 검증

- `tests/test_jeonse_vs_monthly.py` (10건)
- `tests/test_example_builder.py` (jeonse parity)
- `tests/test_step28_155_bmi_notice.py` (notice text)
- 운영 JS 실행: `data/workspace/_site/jeonse-vs-monthly/script.js` `window.computeResult`