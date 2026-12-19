# 부동산 중개수수료 계산기 — 공식 기준 대조 (CQ-17-14)

## 1. 대조 대상

- slug: `real-estate-brokerage-fee`
- 운영 JS: `data/workspace/_site/real-estate-brokerage-fee/script.js` (`window.computeResult`)
- 원천 JS 생성: `modules/app_generator.py` (slug 분기 `real-estate-brokerage-fee`)
- Python 참조: `content/calculator/example_builder._provide_real_estate_brokerage_fee` (`_BRACKETS`, Node 러너)
- 레지스트리: `docs/registry/realty_af.yaml` (status=READY, tier=2, source=app_factory)
- 계약: `docs/contract_schema/instances/real-estate-brokerage-fee.yaml` (test_cases 5건, status=operator_confirmed)
- 법령 마스터: `docs/legal_master/realty.yaml` (`real_estate_agent_act_rule_20`, confidence=high, last_verified=2026-08-26)

## 2. 공식 기준

- 공인중개사법 제32조제4항: 주택 중개보수는 중개의뢰인 쌍방으로부터 각각 받되, 그 일방으로부터 받을 수 있는 한도는 시행규칙 별표 1과 같다. 그 금액은 시·도 조례로 정하는 요율한도 이내에서 중개의뢰인과 개업공인중개사가 서로 협의하여 결정한다.
- 공인중개사법 시행규칙 제20조제1항·제5항·제6항, 별표 1 (시행 2026. 8. 28., 국토교통부령 제1611호): 주택 중개보수 상한요율(거래내용·거래금액 구간별).
- 제20조제5항제1호: 임대차 중 보증금 외 차임이 있는 경우 거래금액 = 보증금 + (월차임 × 100). 다만 합산액이 5천만원 미만이면 보증금 + (월차임 × 70).
- 제20조제6항: 건축물 중 주택 면적이 1/2 이상이면 주택 요율, 1/2 미만이면 주택 외 요율.

주택 매매·교환 상한요율 (별표 1):

| 거래금액 | 상한요율 | 한도액 |
|---|---|---|
| 5천만원 미만 | 0.6% | 25만원 |
| 5천만원 이상 ~ 2억원 미만 | 0.5% | 80만원 |
| 2억원 이상 ~ 9억원 미만 | 0.4% | — |
| 9억원 이상 ~ 12억원 미만 | 0.5% | — |
| 12억원 이상 ~ 15억원 미만 | 0.6% | — |
| 15억원 이상 | 0.7% | — |

주택 임대차 등 상한요율 (별표 1):

| 거래금액 | 상한요율 | 한도액 |
|---|---|---|
| 5천만원 미만 | 0.5% | 20만원 |
| 5천만원 이상 ~ 1억원 미만 | 0.4% | 30만원 |
| 1억원 이상 ~ 6억원 미만 | 0.3% | — |
| 6억원 이상 ~ 12억원 미만 | 0.4% | — |
| 12억원 이상 ~ 15억원 미만 | 0.5% | — |
| 15억원 이상 | 0.6% | — |

## 3. 계산식

- 입력: `deal_type` (1=매매·교환, 2=임대차), `deal_amount` (거래금액, 원)
- 잘못된 입력 (`deal_amount <= 0` 또는 `deal_type`이 1·2가 아님) → `null` (fail-closed)
- 거래금액 구간에 따라 `rate`, `cap` 결정
- `raw_fee = deal_amount * rate`
- `fee = (cap !== null) ? min(raw_fee, cap) : raw_fee`
- `brokerage_fee = Math.round(fee)` (원 미만 반올림, 프로젝트 정책 결정 2026-12-17)
- `applied_rate_pct = Math.round(rate * 1000) / 10` (표시용, JS 내부 계산; 출력 필드에는 노출되지 않음)
- `_formula`: `{거래유형} 거래금액 {금액}원 — 상한요율 {요율}%(공인중개사법 시행규칙 제20조 별표1){한도액 적용 시 ", 한도액 {한도}원 적용"} = {수수료}원`

## 4. 대조 결과

- JS 구간·요율·한도액·min(cap)·반올림은 공인중개사법 시행규칙 제20조 별표 1과 정확히 일치한다.
- Contract test_cases 5건 모두 일치 (tests/test_js_engine_expected_parity.py).
- T1A QA 3건(무효 입력·매매·임대차) 일치 (tests/test_t1a_actual_js_qa_five_code_based.py).
- Python `_BRACKETS` (example_builder)는 JS 리터럴과 동일하다.
- **차이 없음**: 공식 산술·구간 경계·한도액·입력 검증 모두 시행규칙과 일치. 코드 변경 없음.

## 5. 범위 제외(유지)

- 오피스텔(전용 85㎡ 이하 요건 충족 시 0.5%/0.4%, 그 외 0.9%), 토지·상가 등 주택 외 부동산은 이 계산기 범위 밖 (0.9% 이내 협의).
- 월세→거래금액 환산(보증금 + 월차임 × 100/70)은 사용자가 환산된 금액을 직접 입력하는 방식으로 범위를 한정 (계산기 내부에서 환산하지 않음).
- 부가가치세 별도(10%) 미포함.
- 시·도 조례 요율한도(서울 등) 미반영 — 시행규칙 별표 1이 넘을 수 없는 상한이며, 실제 요율은 협의로 결정.
- 원 미만 처리: 프로젝트 정책(사사오입) 적용. 법령은 원 미만 처리를 명시하지 않음.
- `applied_rate_pct`는 출력 필드에 노출되지 않음 (JS 내부 표시용, Contract output_fields에는 있으나 실제 HTML/JS/DB 어디에도 없음 — STEP 28-133 확정).

## 6. 법적 근거·표현 제약

- "무조건 상한요율이 적용됩니다" 표현 금지 (legal_master forbidden_phrases).
- "협의 없이 요율표대로 지급해야 합니다" 표현 금지 (legal_master forbidden_phrases).
- "공식 계산법", "법령 기준 전환율" 문구 사용 금지. 계산기는 관행 계산식 기반 참고용.
- 반드시 "상한요율" 표현 유지 (확정요율이 아님을 명시). 실제 수수료는 협의로 결정.
- 부가가치세는 별도임을 안내에 유지.

## 7. 검증

- `tests/test_js_engine_expected_parity.py::test_real_estate_brokerage_fee_contract_cases_match_production_js` (5건)
- `tests/test_t1a_actual_js_qa_five_code_based.py` (3건)
- `tests/test_example_builder.py` (cap-binding 검증)
- `tests/test_engine_parity_advisory.py` (advisory, UNVERIFIED 독립성)
- 운영 JS 실행: `data/workspace/_site/real-estate-brokerage-fee/script.js` `window.computeResult`
- 공식 대조: 공인중개사법 시행규칙 제20조 별표 1 (law.go.kr, 시행 2026. 8. 28.)
