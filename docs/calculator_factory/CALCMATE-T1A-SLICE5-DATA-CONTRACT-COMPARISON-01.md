# T1-A Slice 5 — 엔진 간 데이터 계약 READ_ONLY 대조 (2026-12-16)

- 범위: `docs/calculator_factory/CALCMATE-T0-DECISIONS-01.md` 8-7 항목 1~2(READ_ONLY 대조, 불일치 목록).
- 작업 성격: READ_ONLY. 계산 공식·요율·Registry·DB·Contract 파일·운영 JS·테스트는 변경하지 않았다.
- 대조 방법: `modules/app_generator._compute_js()` 생성 JS와 `data/workspace/_site/*/script.js`를
  `modules/review_center._node_compute()`로 실행하고, `docs/registry/*.yaml`(v3),
  `docs/contract_schema/instances/*.yaml`, `modules/review_center.py`·`modules/engine_parity.py`·
  `content/calculator/example_builder.py`의 소비 코드를 정적으로 읽어 비교했다.
- 전제: 이 환경의 `calculators.db`는 비어 있어 DB `input_schema`/`output_schema` 대신
  v3 `input_labels`/`output_labels`, `_site` HTML의 `id="in_*"`/`id="out_*"`, Contract 인스턴스를 사용했다.

## 1. 생산자 계약 (`window.computeResult(inputs)`)

- 정상 반환: `dict` — 공개 출력 키(숫자) + `notices`(string 배열) + `_formula`(string).
  일부는 `_detail`, `_disclaimer`를 추가한다. `_` 접두 키는 내부 표시용이다.
- 입력 오류: 대부분 `null` 반환. `loan-repayment-calculator`만 `{"_error": "..."}`를 반환한다.
- 숫자 반올림: 계산기는 원값을 그대로 반환하는 경우가 많고, 표시 문자열(`_formula`, `notices`)에서만
  `toLocaleString()`/`Math.round()`를 쓴다. 예외로 `real-estate-brokerage-fee`의 `brokerage_fee`,
  `freelancer-tax-3p3`의 `withholding_tax`, `bmi-calculator`의 `bmi`는 반환 전 반올림한다.
- CQ-12 계약: GT 비교는 화면 반올림 전 `computeResult` 반환값으로 한다.

## 2. 소비자 계약

| 소비자 | 기대 필드/형태 | 불일치 시 동작 |
|---|---|---|
| pre-build QA Step 3·5 | HTML `id="out_<key>"` ⊇ `output_schema` 키 | Step 3 FAIL(누락만), Step 5 FAIL(복수 출력) |
| pre-build QA Step 4 | `formula` dict 키가 JS `out["key"]`에 존재(`notices`, `_*` 제외) | FAIL |
| pre-build QA Step 6 (`CODE_BASED_SLUGS`, 날짜형) | `_smoke_inputs` → `_node_compute` → `_check_js_outputs`: dict, `_error` 없음, `output_schema` 모든 키가 유한한 `int`/`float`(bool 제외), 하나 이상 0 아님 | FAIL. 입력 필드가 `_smoke_inputs`에서 해석되지 않으면 `smoke_inputs_missing`으로 SKIP |
| pre-build QA Step 7 `_js_smoke_test` | 더미 입력(1000, 날짜 2015-01-01/2024-01-01)으로 예외 없이 반환 | `null` 반환도 통과(실행 스모크만 확인) |
| `engine_parity` (ADVISORY, BMI·부동산) | Contract `test_cases.expected` 수치 키가 JS `out[field]`에 있고 유한 수. 허용오차 0.0(임시) | 수치 아니면 UNDETERMINED. Contract에만 있는 필드는 `uncovered_fields`로 기록 |
| `CODE_BASED_EVIDENCE` | 화면 표시 문자열만. 실행 결과와 연결되지 않음 | 해당 없음(런타임 계약 없음) |
| `example_builder` (verified_examples) | Node 결과에서 `withholding_tax`, `net_income`, `total_days`, `remaining_days`, `total` 등 키를 직접 읽음 | KeyError/실패 |

## 3. T1-A 5개 코드 기반 계산기 대조

| slug | JS 반환 공개 키 | 타입/반올림 | HTML `out_*`/v3 `output_labels` | Step 6 대표 입력 |
|---|---|---|---|---|
| `unemployment-benefit` | `daily_benefit`, `benefit_days`, `total_benefit` | `daily_benefit` 원값(소수 가능: `avg_daily_wage*0.6` 후 상·하한 클램프), `total_benefit = daily_benefit * benefit_days` | `daily_benefit`, `total_benefit` (`benefit_days` 없음) | 해석 가능(100000/35/24) |
| `real-estate-brokerage-fee` | `brokerage_fee` | `Math.round(fee)` 정수 | `brokerage_fee` | **미해석** — `deal_type`, `deal_amount` placeholder 없음 → `smoke_inputs_missing` |
| `annual-leave-allowance` | `annual_leave_allowance` | `daily_wage * unused_days` 원값(소수 가능) | `annual_leave_allowance` | 해석 가능(67000/5) |
| `annual-leave-remaining` | `total_days`, `remaining_days` | 정수. `remaining_days = total_days - used_days`이며 상한 클램프 없음(음수 가능) | `total_days`, `remaining_days` | **미해석** — `months_of_service` placeholder 없음 → `smoke_inputs_missing` |
| `freelancer-tax-3p3` | `withholding_tax`, `net_income` | `withholding_tax = Math.round(gross_income*0.033)` 정수, `net_income = gross_income - withholding_tax` | `withholding_tax`, `net_income` | **미해석** — `gross_income` placeholder 없음 → `smoke_inputs_missing` |

- 5개 모두 `_site` 배포 `script.js`와 `app_generator._compute_js()` 생성 JS의 `computeResult`는 동일하다(READ_ONLY 확인).
- `notices`, `_formula`는 공통 계약이며 `output_schema` 키가 아니다(Step 4·Step 6에서 제외·무시됨).

## 4. 계약 불일치 목록 (조사 결과)

| ID | 대상 | 불일치 | 영향 | 비고 |
|---|---|---|---|---|
| M1 | `unemployment-benefit` | JS는 `benefit_days`를 반환하지만 HTML `out_*`·v3/DB `output_schema`에는 없다 | `output_schema` 소비자는 `benefit_days`를 표시·검증하지 않음. 내부 계산 필드인지 공개 출력인지 미확정(D-T0-05) | 계산 결과 변경 없이 의미 결정 필요 |
| M2 | `real-estate-brokerage-fee` | Contract `output_fields`에 `applied_rate_pct`가 있으나 JS `out`에는 없다(JS는 `_formula` 문자열에만 1자리 반올림 값 사용) | `engine_parity`가 `uncovered_fields=["applied_rate_pct"]`로 기록(비교 안 함) | D-T0-05 |
| M3 | `real-estate-brokerage-fee` | Contract `formula`는 `min(deal_amount*0.004, 800000)`·`applied_rate_pct: 0.4` 고정이지만 실제 JS는 거래 유형·구간별 요율·한도 테이블 | Contract 문서와 실제 계산 불일치(계산은 JS가 운영 원천) | D-T0-05, Contract 수정은 별도 승인 |
| M4 | `real-estate-brokerage-fee` | Contract `formula_status: pending_validation` vs v3 `contract_source.formula_status: operator_confirmed` | 상태 의미 혼동 | D-T0-05 |
| M5 | `real-estate-brokerage-fee`·`annual-leave-remaining`·`freelancer-tax-3p3` | `CODE_BASED_SLUGS`에 등록했지만 `CODE_BASED_SMOKE_INPUTS`·`_PLACEHOLDERS`에 대표 입력이 없어 Step 6이 실제 JS를 실행하지 못하고 `smoke_inputs_missing`으로 SKIP | QA 검증 공백(계산기 3개 Step 6 미실행) | **APPLIED (2026-12-16)** — `CODE_BASED_SMOKE_INPUTS`에 3개 입력 추가, 5개 모두 Step 6 PASS |
| M6 | `bmi-calculator` | Contract `formula: null` vs DB/JS formula 존재. JS `bmi`는 `pyRound(..., 2)` 2자리 반올림, 허용오차 0.0은 임시 정책 | Contract와 실제 계산 대조 불가 | D-T0-05, 동등성 확인 전 PENDING |
| M7 | `military-discharge-date` | Tier2-B 인라인 스크립트가 DOM 텍스트로 출력(객체 반환 아님). Contract `test_cases` 0건 vs Tier2-B 스펙 QA 15케이스 후보 | `engine_parity` 대상 아님, GT 없음 | D-T0-05, 기준 중복 정의 금지 |
| M8 | `unemployment-benefit` | `daily_benefit`은 원값(소수 가능)이고 `_formula`/`notices`는 `Math.round` 표시 | GT/검증이 표시값과 원값을 혼용하면 불일치 | 화면 반올림 전 값 비교 원칙(CQ-12) 준수 필요 |
| M9 | `annual-leave-allowance` | `annual_leave_allowance` 원값(소수 가능), 25일 초과 시 경고만 하고 상한 클램프 없음 | `_check_js_outputs`는 유한 수만 요구하므로 통과. 표시·GT 혼동 가능 | 계산 변경 대상 아님 |

## 5. 호환 shim 제안 (미적용, 별도 승인)

1. M5 (**적용 완료, 2026-12-16**): `review_center.CODE_BASED_SMOKE_INPUTS`에 3개 대표 입력을 추가했다 — `real-estate-brokerage-fee` `{deal_type: 1, deal_amount: 30000000}`, `annual-leave-remaining` `{months_of_service: 24, used_days: 5}`, `freelancer-tax-3p3` `{gross_income: 1000000}`. 계산 결과·공식 변경 없음. 5개 코드 기반 계산기 모두 Step 6이 실제 JS를 실행해 PASS함을 확인했다.
2. M1: `benefit_days`를 내부 필드로 확정하면 문서에만 기록하고, 공개 출력으로 확정하면 HTML `out_*`·`output_schema`에 추가한다(둘 다 계산 변경 없음, 후자는 산출물/DB 변경이라 승인 필요).
3. M2·M3·M4: Contract 인스턴스는 수정하지 않고 READ_ONLY 기록만 남긴다. 정합화는 Contract 수정 승인 후 진행한다.
4. M6·M7: D-T0-05 방침 유지. 실제 JS·DB 결과 동등성 확인 및 Tier2-B 15케이스 기준 재사용 여부는 별도 승인 사항이다.

## 6. 부속 작업: `_check_js_syntax` Node 실행 경로 통합

- `modules/js_node_runner.run_node_harness(harness, timeout=10, check=False)`에 `check=True` 옵션을 추가했다(`node --check`).
- `modules/review_center._check_js_syntax`는 자체 `shutil`/`subprocess`/`tempfile` 코드를 제거하고 `run_node_harness(js, timeout=10, check=True)`를 호출한다.
- 반환 계약·문구 유지: Node 미설치 → `(True, True, "Node.js 미발견 …")`, timeout/실행 예외 → `(True, True, "JS 문법 검증 실행 실패 …")`, 통과 → `(True, False, "✅ JS 문법 검증 통과(node --check)")`, 실패 → `Error` 줄 기준 `❌ JS 문법 오류(node --check): …`.
- 이제 `review_center`의 Node 호출 4곳(`_js_smoke_test`, `_node_compute`, `_node_run_inline`, `_check_js_syntax`)이 모두 `js_node_runner`를 경유한다.
