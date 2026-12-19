# BMI(체질량지수) 계산기 — 공식 기준 대조 (CQ-17-15)

## 1. 대조 대상

- slug: `bmi-calculator`
- 운영 JS: `data/workspace/_site/bmi-calculator/script.js` (`window.computeResult`)
- 원천 JS 생성: `modules/app_generator.py` (slug 분기 `bmi-calculator`: 입력 검증·`pyRound(x, 2)`·`_detail`·`_formula`)
- Python 참조: `content/calculator/example_builder` (Node 러너, `_provide_*` 없음 — formula_engine 경로)
- 레지스트리: `docs/registry/labor_af.yaml` (status=READY, tier=2, source=app_factory) · `docs/registry_auto.yaml` (compute_rules)
- 계약: `docs/contract_schema/instances/bmi-calculator.yaml` (test_cases 5건, status=operator_confirmed)
- 공식 출처: CDC "Calculating BMI" (https://www.cdc.gov/bmi/faq/index.html) 산식 `kg / m²`
- 분류 기준: 대한비만학회(KSSO) 2018 성인 BMI 판정 기준 (https://pmc.ncbi.nlm.nih.gov/articles/PMC6604844/)

## 2. 공식 기준

- CDC 공식: `BMI = 체중(kg) ÷ 신장(m)²`
- 동치 표현: `[체중(kg) ÷ 신장(cm) ÷ 신장(cm)] × 10,000`
- 반올림: CDC는 공식적인 반올림 규칙을 정하지 않는다. 표시용 반올림은 제품 규격이며, 분류 경계 근처에서는 반올림 전 값으로 판정해야 한다.
- KSSO 2018 성인 분류 기준:
  - 저체중: BMI < 18.5
  - 정상체중: 18.5 ≤ BMI < 23.0
  - 비만전단계(과체중): 23.0 ≤ BMI < 25.0
  - 1단계 비만: 25.0 ≤ BMI < 30.0
  - 2단계 비만: 30.0 ≤ BMI < 35.0
  - 3단계 비만: BMI ≥ 35.0
- 적정 체중 범위(정상체중 기준 18.5~22.9): `18.5 × (키(m))²` ~ `22.9 × (키(m))²`

## 3. 계산식

- 입력: `height_cm` (키, cm), `weight_kg` (몸무게, kg)
- 잘못된 입력 → `null` (fail-closed):
  - `height_cm` 또는 `weight_kg`가 유한수가 아님 (NaN/Infinity) → `null`
  - `weight_kg <= 0` → `null`
  - `height_cm < 50` → `null`
- `bmi = pyRound(weight_kg / ((height_cm / 100) ** 2), 2)` (소수 2자리 표시 규격)
- `_formula`: `키 (cm): {height_cm}, 몸무게 (kg): {weight_kg} → 체질량지수 (BMI): {bmi}`
- `_detail`: `계산 과정: {weight_kg} ÷ ({height_cm/100} × {height_cm/100}) = {bmi}`
- 화면 표시 전용 파생(registry/Contract/DB output_schema 미변경):
  - 판정 등급 (`_bmiGrade`, KSSO 2018 기준)
  - 적정 체중 범위 (`_renderBmiWeightRange`, 18.5~22.9 기준, cm→m 환산)
  - 6단계 시각 게이지 (`_renderBmiGauge`, BMI 15~40 범위, 0~100% clamp)

## 4. 대조 결과

- JS 산식 `weight_kg / ((height_cm / 100) ** 2)`은 CDC 공식 `kg / m²`과 정확히 일치한다 (동치 표현 `[kg / cm / cm] × 10,000`과 동일).
- Contract test_cases 5건 모두 일치 (`tests/test_js_engine_expected_parity.py::test_bmi_contract_cases_match_production_js`):
  - 170cm/65kg → 22.49
  - 160cm/50kg → 19.53
  - 180cm/100kg → 30.86
  - 150cm/30kg → 13.33
  - 200cm/150kg → 37.5
- KSSO 2018 분류 기준(6단계)과 화면 판정·게이지·적정 체중 범위가 일치한다.
- 입력 검증(유한수·양수 몸무게·최소 키 50cm)은 fail-closed로 동작한다 (`tests/test_bmi_input_validation.py` 17건).
- **차이 없음**: 공식 산술·입력 검증 모두 CDC/KSSO 기준과 일치. 코드 변경 없음.

## 5. 범위 제외(유지)

- 반올림 2자리는 공식 출처가 아닌 제품 표시 규격이다 (Registry `labor_af.yaml` review_checklist `round(…, 2)`). CDC는 반올림 규칙을 정하지 않으며, 분류 경계 근처에서는 반올림 전 값을 사용해야 한다.
- WHO 국제 기준(18.5/25/30)은 화면 본문·FAQ에서 참고로 사용되며, 결과 카드의 판정 등급·게이지는 KSSO 2018(한국 공식) 기준을 사용한다. 두 기준은 모두 공인된 기준이며, 계산 산식 자체에는 영향이 없다.
- 근육량·체지방률 등 신체 구성은 반영하지 않는다 (BMI의 본질적 한계). notice와 본문에 명시.
- 신장·체중 단위 혼동 방지 안내는 본문·FAQ에 유지.
- `applied_rate_pct` 등 출력 필드 외 내부 계산값 없음.

## 6. 법적 근거·표현 제약

- BMI는 의료/건강 지표이며 법령 기준이 아니다 (`legal_refs: []`, `needs_human_legal: true`).
- 진단·확정 표현 금지. "참고용" notice 유지 (`_NOTICE_BY_SLUG` BMI 전용: "본 결과는 참고용이며, 정확한 건강 상태 진단 및 평가 전문 의료진과 상담하시기 바랍니다.").
- G-HEALTH-DISCLAIMER 게이트(minor) 준수.

## 7. 검증

- `tests/test_bmi_input_validation.py` (17건)
- `tests/test_js_engine_expected_parity.py::test_bmi_contract_cases_match_production_js` (5건)
- `tests/test_step28_155_bmi_notice.py`, `test_step28_164_bmi_detail.py`, `test_step28_165_bmi_weight_range.py`, `test_step28_166_bmi_gauge.py`
- 운영 JS 실행: `data/workspace/_site/bmi-calculator/script.js` `window.computeResult`
- 공식 대조: CDC "Calculating BMI" (kg/m²) · KSSO 2018 성인 BMI 판정 기준