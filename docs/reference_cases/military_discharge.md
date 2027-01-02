# 군인 전역일 계산기 — 공식 기준 대조 (CQ-17-12)

## 1. 대조 대상

- slug: `military-discharge-date`
- 운영 JS: `data/workspace/_site/military-discharge-date/script.js` (`window.computeResult`)
- 원천 JS: `modules/app_generator.py`의 `_military_js` (AP-9.1, 2027-01-02부터. 그 전에는 `templates/calculators/military_discharge.js`)
- Python 참조: `scripts/verify_engine_parity_gt.py`의 `verify_military`
- 레지스트리: `docs/registry/defense_af.yaml`, `docs/legal_master/defense.yaml`
- 계약: `docs/contract_schema/instances/military-discharge-date.yaml` (test_cases 0건, Tier2-B)

## 2. 공식 기준

- 병역법 제18조(현역의 복무), 제19조(현역 복무기간의 조정), 제30조(사회복무요원의 복무기간 등)
- 병역법 시행령 제27조(현역병의 복무기간 등): "현역병의 복무기간은 입영한 날부터 기산한다."
- 민법 제157조(기간의 기산점), 제160조(역에 의한 계산):
  - 제2항: "주, 월 또는 연의 처음으로부터 기간을 기산하지 아니하는 때에는 최후의 주, 월 또는 연에서 그 기산일에 해당한 날의 전일로 기간이 만료한다."
  - 제3항: "월 또는 연으로 정한 경우에 최종의 월에 해당일이 없는 때에는 그 월의 말일로 기간이 만료한다."
- 복무기간(2026년 기준): 육군·해병대 18개월, 해군 20개월, 공군·사회복무요원 21개월 (병역법 제19조 위임, 국방부 고시·소집업무규정 별표5).

## 3. 계산식

- 전역예정일(만료일) = 입영일 + N개월 (민법 제160조)
  - 최종 월에 입영일과 같은 날이 존재하면: 그 날의 전날
  - 최종 월에 같은 날이 없으면(말일 클램프): 해당 월의 말일
- 총 복무일 = 전역일 − 입영일 + 1
- 남은 일수 = 전역일 − 기준일
- 복무 진행률 = min(100, max(0, round(경과일 / 총 복무일 × 100)))

## 4. 대조 결과

- 계산 로직·복무기간 상수·입력 검증·총 복무일 정의는 공식 기준과 일치.
- **차이(버그)**: 기존 코드는 `입영일 + N개월(말일 클램프) − 1일`을 무조건 적용했다. 이는 민법 제160조 제3항(해당일이 없는 경우 말일 만료)을 위반하여, 말일 클램프가 발생한 경우 결과가 하루 짧았다.
  - 예: 2025-01-31 입대 + 20개월(해군) → 기존 2026-09-29, 정정 2026-09-30
  - 예: 2025-05-31 입대 + 21개월(공군) → 기존 2027-02-27, 정정 2027-02-28
- 수정: 해당일이 존재할 때만 1일을 빼고, 클램프된 경우 말일을 그대로 사용.

## 5. 범위 제외(유지)

- 군기교육 복무 미산입, 복무이탈 미산입, 개인별 복무기간 조정, 전역 보류, 공휴일 이동 없음.

## 6. 법적 근거·표현 제약

- "병무청 공식 산식", "공식 계산법", "법령 기준 전역일" 문구 사용 금지(legal_master forbidden_phrases). 계산기는 관행 계산식 기반 참고용.
- 민법 제160조 제161조(말일이 토요일/공휴일이면 익일 만료)는 병역에 적용하지 않음(개인별 명령에 따름).

## 7. 검증

- `tests/test_military_discharge.py`, `tests/test_d42_date_tier2b_qa.py`, `tests/test_example_builder.py`, `tests/test_cq17_operating_js_regression.py`
- QA 케이스 15건(`modules/app_factory._military_qa_cases`) 전수 통과.